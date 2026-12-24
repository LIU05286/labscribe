from __future__ import annotations

import json
import math
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
from dataclasses import asdict, dataclass, replace
from pathlib import Path, PurePosixPath
from typing import Any, Callable

from .audio import load_utterances
from .compat import UTC, datetime
from .config import Settings
from .models import Timeline
from .preferences import PRESET_MAP
from .report.prompt import format_seconds
from .report.providers import OpenAICompatibleProvider
from .report.scientific import (
    build_scientific_messages,
    image_for_model,
    render_scientific_fallback,
    select_scientific_frames,
)
from .review import write_review
from .runtime import ROOT, portable_path, python_executable, resolve_project_path

STAGES = ("capture", "transcribe", "timeline", "report", "review")
SESSION_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_WRITE_LOCK = threading.Lock()


class PipelineError(RuntimeError):
    """Raised when a pipeline stage cannot complete."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    temporary = path.with_suffix(f"{path.suffix}.{threading.get_ident()}.tmp")
    with _WRITE_LOCK:
        temporary.write_text(data, encoding="utf-8")
        try:
            for attempt in range(25):
                try:
                    temporary.replace(path)
                    return
                except PermissionError:
                    if attempt == 24:
                        raise
                    time.sleep(0.02)
        finally:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass


def recover_interrupted_session(session_dir: Path) -> bool:
    """Make a status left by a stopped console explicitly resumable."""
    path = session_dir / "status.json"
    if not path.is_file():
        return False
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return False
    if not isinstance(status, dict) or status.get("state") not in {"pending", "running"}:
        return False
    message = "console stopped before completion; retry to resume the pipeline"
    current = status.get("current_stage")
    stages = status.get("stages")
    if isinstance(current, str) and isinstance(stages, dict):
        stage = stages.get(current)
        if isinstance(stage, dict) and stage.get("status") == "running":
            stage["status"] = "failed"
            stage["error"] = message
            stage["finished_at"] = _now()
    status["state"] = "failed"
    status["current_stage"] = None
    status["error"] = message
    status["updated_at"] = _now()
    _write_json(path, status)
    return True


def _redact_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    redacted = json.loads(json.dumps(messages, ensure_ascii=False))
    for message in redacted:
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for item in content:
            if item.get("type") == "image_url":
                item["image_url"]["url"] = "<data-url-redacted>"
    return redacted


def _ssh_options() -> list[str]:
    options = [
        "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "ConnectTimeout=10",
    ]
    known_hosts = os.environ.get("LABSCRIBE_SSH_KNOWN_HOSTS", "").strip()
    if known_hosts:
        options.extend(["-o", f"UserKnownHostsFile={known_hosts}"])
    return options


@dataclass
class PipelineOptions:
    source: str
    source_b: str = ""
    offset_b: float = 0.0
    tolerance: float = 2.0
    output_root: str = "artifacts/console"
    session_id: str = ""
    title: str = ""
    operator: str = "local"
    provider: str = "mock"
    report_mode: str = "scientific"
    batch_size: int = 6
    model: str = ""
    base_url: str = ""
    capture_mode: str = "board"
    capture_dir: str = ""
    config: str = "configs/board_video.toml"
    board: str = "sunrise@10.42.0.111"
    remote_dir: str = "labscribe"
    asr_path: str = ""
    audio_offset: float = 0.0
    whisper_model: str = "small"
    language: str = "zh"
    duration: float = 0.0
    max_images: int = 0
    auto_sync: bool = False
    recheck_limit: int = 4
    materials: dict | None = None
    image_detail: str = "high"

    def validate(self) -> None:
        if self.capture_mode not in {"local", "board", "board_live", "reuse"}:
            raise ValueError("capture_mode must be local, board, board_live or reuse")
        if self.capture_mode != "board_live" and not self.source.strip():
            raise ValueError("source must not be empty")
        if not self.output_root.strip():
            raise ValueError("output_root must not be empty")
        self.output_root = str(Path(self.output_root).expanduser().resolve())
        if not self.session_id:
            prefix = "rdk_" if self.capture_mode == "board_live" else "video_"
            self.session_id = datetime.now(UTC).strftime(f"{prefix}%Y%m%dT%H%M%S_%f")
        if not SESSION_ID.fullmatch(self.session_id):
            raise ValueError("session_id may contain only letters, digits, '_' and '-'")
        if not self.title:
            self.title = (
                f"RDK 实时实验 {self.session_id}"
                if self.capture_mode == "board_live"
                else Path(self.source).stem
            )
        valid_providers = {"mock", *PRESET_MAP}
        if self.provider not in valid_providers:
            raise ValueError(f"unsupported provider: {self.provider}")
        if self.report_mode not in {"scientific", "atomic_review"}:
            raise ValueError("report_mode must be scientific or atomic_review")
        if self.batch_size < 1:
            raise ValueError("batch_size must be >= 1")
        if self.capture_mode == "reuse" and not self.capture_dir:
            raise ValueError("capture_dir is required in reuse mode")
        if self.capture_mode == "board_live" and self.duration <= 0:
            raise ValueError("RDK 实时采集需要设置大于 0 的采集时长（秒）")
        if self.source_b.strip():
            if self.capture_mode not in {"local", "board"}:
                raise ValueError("双机位仅支持本地视频上传模式")
            if self.report_mode != "atomic_review":
                raise ValueError("双机位融合仅支持“原子事实与交互核验”模式")
        if not math.isfinite(self.offset_b):
            raise ValueError("offset_b must be finite")
        if not math.isfinite(self.tolerance) or self.tolerance < 0:
            raise ValueError("tolerance must be >= 0")
        if self.max_images < 0 or not 0 <= self.recheck_limit <= 30:
            raise ValueError("图片预算不能为负，复查数量应在 0 到 30 之间")
        if self.duration < 0:
            raise ValueError("duration must be >= 0")
        if self.image_detail not in {"low", "high", "auto"}:
            raise ValueError("image_detail must be low, high or auto")

    @property
    def session_dir(self) -> Path:
        return Path(self.output_root) / self.session_id

    def save(self) -> None:
        payload = asdict(self)
        for name in ("source", "source_b", "capture_dir", "asr_path", "config"):
            payload[name] = portable_path(payload[name])
        _write_json(self.session_dir / "run_config.json", payload)

    @classmethod
    def load(cls, session_dir: Path) -> PipelineOptions:
        payload = json.loads((session_dir / "run_config.json").read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("run_config.json must contain an object")
        allowed = set(cls.__dataclass_fields__)
        unknown = sorted(set(payload) - allowed)
        if unknown:
            raise ValueError(f"run_config.json contains unknown fields: {', '.join(unknown)}")
        options = cls(**payload)
        session_path = session_dir.expanduser().resolve()
        if options.session_id != session_path.name:
            raise ValueError("run_config.json session_id does not match the session directory")
        # The explicit resume path is authoritative, including for legacy relative output_root
        # values and sessions moved to another directory.
        options.output_root = str(session_path.parent)
        options.validate()
        return options


class VideoPipeline:
    """Run the complete Stage-A video pipeline with resumable session state."""

    def __init__(
        self, options: PipelineOptions, *, echo: bool = False, api_key: str = ""
    ) -> None:
        options.validate()
        self.options = options
        self.session_dir = options.session_dir
        self.echo = echo
        self._api_key = api_key.strip()
        self.timeline: Timeline | None = None
        self.selected_frames = ()
        self.status: dict[str, Any] = {}

    def _log(self, message: str) -> None:
        line = f"[{_now()}] {message}"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        with (self.session_dir / "run.log").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
        if self.echo:
            print(line, flush=True)

    def _save_status(self) -> None:
        self.status["updated_at"] = _now()
        _write_json(self.session_dir / "status.json", self.status)

    def _set_stage(self, name: str, state: str, *, error: str = "") -> None:
        stage = self.status["stages"][name]
        stage["status"] = state
        if state == "running":
            stage["started_at"] = _now()
            stage["error"] = ""
        if state in {"success", "failed"}:
            stage["finished_at"] = _now()
        if error:
            stage["error"] = error
        self.status["current_stage"] = name if state == "running" else None
        self._save_status()

    def _run_command(self, command: list[str]) -> None:
        self._log("$ " + shlex.join(command))
        environment = os.environ.copy()
        source_path = str(ROOT / "src")
        environment["PYTHONPATH"] = source_path + (
            os.pathsep + environment["PYTHONPATH"] if environment.get("PYTHONPATH") else ""
        )
        environment["PYTHONIOENCODING"] = "utf-8"
        environment["PYTHONUTF8"] = "1"
        with (self.session_dir / "run.log").open("a", encoding="utf-8") as log:
            process = subprocess.Popen(
                command,
                cwd=ROOT,
                env=environment,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            assert process.stdout is not None
            for line in process.stdout:
                log.write(line)
                log.flush()
                if self.echo:
                    print(line, end="", flush=True)
            code = process.wait()
        if code:
            raise PipelineError(f"command exited with code {code}; see run.log")

    def _clear_capture_outputs(self) -> None:
        """Prevent an interrupted capture from appending to its previous manifests."""
        frames = self.session_dir / "frames"
        if frames.is_symlink() or (frames.exists() and not frames.is_dir()):
            frames.unlink()
        elif frames.is_dir():
            shutil.rmtree(frames)
        for name in ("frames.jsonl", "session.json", "capture_summary.json", "motion.jsonl"):
            path = self.session_dir / name
            if path.is_file() or path.is_symlink():
                path.unlink()

    def _capture_single_video(self, source: Path, target_dir: Path, suffix: str = "") -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        if self.options.capture_mode == "local":
            command = [
                str(python_executable()),
                "edge/capture_runner.py",
                "--config",
                str(resolve_project_path(self.options.config)),
                "--out",
                str(target_dir),
                "--source",
                str(source),
                "--trace-motion",
            ]
            if self.options.duration:
                command.extend(["--duration", str(self.options.duration)])
            self._run_command(command)
            return
        self._capture_on_board(source, target_dir=target_dir, suffix=suffix)

    def _capture(self) -> None:
        if self.options.capture_mode == "reuse":
            self._reuse_capture()
            return
        if self.options.capture_mode == "board_live":
            self._clear_capture_outputs()
            self._capture_on_board_live()
            return
        source = resolve_project_path(self.options.source)
        if not source.is_file():
            raise FileNotFoundError(f"video source not found: {source}")
        source_b: Path | None = None
        if self.options.source_b.strip():
            source_b = resolve_project_path(self.options.source_b)
            if not source_b.is_file():
                raise FileNotFoundError(f"camera B video source not found: {source_b}")
        self._clear_capture_outputs()
        cam_b_dir = self.session_dir / "camera_b"
        if cam_b_dir.exists():
            shutil.rmtree(cam_b_dir)
        self._capture_single_video(source, self.session_dir)
        if source_b is not None:
            self._log(f"capture camera B: {source_b}")
            self._capture_single_video(source_b, cam_b_dir, suffix="_b")

    def _reuse_capture(self) -> None:
        source = resolve_project_path(self.options.capture_dir)
        if not source.is_dir():
            raise FileNotFoundError(f"capture directory not found: {source}")
        if source == self.session_dir.resolve():
            raise ValueError("capture_dir must differ from the new session directory")
        if not (source / "frames.jsonl").is_file():
            raise FileNotFoundError(f"capture manifest not found: {source / 'frames.jsonl'}")
        if (source / "frames").is_dir():
            shutil.copytree(source / "frames", self.session_dir / "frames", dirs_exist_ok=True)
        for name in ("frames.jsonl", "session.json", "capture_summary.json", "motion.jsonl"):
            candidate = source / name
            if candidate.is_file():
                shutil.copy2(candidate, self.session_dir / name)
        self._log(f"reused capture artifacts from {source}")

    def _capture_on_board_live(self) -> None:
        options = self.options
        remote_session = f"{options.remote_dir}/runtime/sessions/{options.session_id}"
        self._log(
            f"RDK live capture: board={options.board}, config={options.config}, "
            f"duration={options.duration}s"
        )
        remote_script = "\n".join(
            [
                "set -euo pipefail",
                f"cd \"$HOME\"/{shlex.quote(options.remote_dir)}",
                "rm -rf " + shlex.quote(f"runtime/sessions/{options.session_id}"),
                "PYTHONPATH=src python3 edge/capture_runner.py "
                f"--config {shlex.quote(options.config)} "
                f"--out {shlex.quote(f'runtime/sessions/{options.session_id}')} "
                f"--duration {options.duration} --trace-motion",
            ]
        )
        self._run_command(["ssh", *_ssh_options(), options.board, remote_script])
        if shutil.which("rsync"):
            self._run_command(
                ["rsync", "-az", f"{options.board}:{remote_session}/", f"{self.session_dir}/"]
            )
        elif shutil.which("scp"):
            self._run_command(
                ["scp", "-rp", *_ssh_options(), f"{options.board}:{remote_session}/.", str(self.session_dir)]
            )
        else:
            raise PipelineError("board transfer requires rsync or scp; reinstall the portable tools")

    def _capture_on_board(
        self, source: Path, *, target_dir: Path | None = None, suffix: str = ""
    ) -> None:
        options = self.options
        dest = target_dir or self.session_dir
        dest.mkdir(parents=True, exist_ok=True)
        tag = f"{options.session_id}{suffix}"
        remote_name = f"{tag}{source.suffix.lower()}"
        remote_video = f"{options.remote_dir}/data/videos/{remote_name}"
        remote_session = f"{options.remote_dir}/runtime/sessions/{tag}"
        duration_arg = f" --duration {options.duration}" if options.duration else ""
        remote_parent = PurePosixPath(remote_video).parent.as_posix()
        self._run_command(["ssh", *_ssh_options(), options.board, "mkdir -p " + shlex.quote(remote_parent)])
        if shutil.which("rsync"):
            self._run_command(["rsync", "-az", str(source), f"{options.board}:{remote_video}"])
        elif shutil.which("scp"):
            self._run_command(["scp", "-p", *_ssh_options(), str(source), f"{options.board}:{remote_video}"])
        else:
            raise PipelineError("board transfer requires rsync or scp; reinstall the portable tools")
        remote_script = "\n".join(
            [
                "set -euo pipefail",
                f"cd \"$HOME\"/{shlex.quote(options.remote_dir)}",
                "rm -rf " + shlex.quote(f"runtime/sessions/{tag}"),
                "PYTHONPATH=src python3 edge/capture_runner.py "
                f"--config {shlex.quote(options.config)} "
                f"--out {shlex.quote(f'runtime/sessions/{tag}')} "
                f"--source {shlex.quote(f'data/videos/{remote_name}')} --trace-motion"
                + duration_arg,
            ]
        )
        self._run_command(["ssh", *_ssh_options(), options.board, remote_script])
        if shutil.which("rsync"):
            self._run_command(
                ["rsync", "-az", f"{options.board}:{remote_session}/", f"{dest}/"]
            )
        elif shutil.which("scp"):
            self._run_command(
                ["scp", "-rp", *_ssh_options(), f"{options.board}:{remote_session}/.", str(dest)]
            )
        else:
            raise PipelineError("board transfer requires rsync or scp; reinstall the portable tools")

    def _transcribe(self) -> None:
        output_dir = self.session_dir / "audio"
        output_dir.mkdir(parents=True, exist_ok=True)
        target = output_dir / "asr.json"
        if self.options.asr_path:
            source = resolve_project_path(self.options.asr_path)
            if not source.is_file():
                raise FileNotFoundError(f"ASR input not found: {source}")
            if source != target.resolve():
                shutil.copy2(source, target)
            self._log(f"reused ASR artifacts from {source}")
            return
        if not self.options.source.strip():
            board_audio = self.session_dir / "audio.wav"
            nested_audio = output_dir / "audio.wav"
            media_path = (
                board_audio
                if board_audio.is_file()
                else (nested_audio if nested_audio.is_file() else None)
            )
            if media_path is None:
                _write_json(target, {"utterances": []})
                self._log(
                    "RDK live capture produced no audio track; skipping ASR (pure-visual timeline)"
                )
                return
            source = media_path
        else:
            source = resolve_project_path(self.options.source)
        self._run_command(
            [
                str(python_executable()),
                "host/transcribe.py",
                "--media",
                str(source),
                "--out",
                str(output_dir),
                "--model",
                self.options.whisper_model,
                "--language",
                self.options.language,
            ]
        )

    def _timeline(self) -> None:
        frames_path = self.session_dir / "frames.jsonl"
        frames = [
            json.loads(line)
            for line in frames_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        utterances = list(load_utterances(self.session_dir / "audio" / "asr.json"))
        if self.options.audio_offset:
            utterances = [
                replace(
                    item,
                    start_s=max(0.0, item.start_s + self.options.audio_offset),
                    end_s=max(0.0, item.end_s + self.options.audio_offset),
                )
                for item in utterances
            ]
        session_meta: dict[str, Any] = {}
        session_path = self.session_dir / "session.json"
        if session_path.is_file():
            session_meta = json.loads(session_path.read_text(encoding="utf-8"))
        payload = {
            "meta": {
                "experiment_id": self.options.session_id,
                "title": self.options.title,
                "started_at": session_meta.get("started_at", ""),
                "operator": self.options.operator,
            },
            "frames": frames,
            "utterances": [item.to_dict() for item in utterances],
        }
        self.timeline = Timeline.from_dict(payload)
        _write_json(self.session_dir / "timeline.json", self.timeline.to_dict())
        self._log(
            f"timeline: {len(self.timeline.frames)} frames, "
            f"{len(self.timeline.utterances)} utterances"
        )
        if self.options.source_b.strip():
            cam_b_dir = self.session_dir / "camera_b"
            frames_b_path = cam_b_dir / "frames.jsonl"
            frames_b = [
                json.loads(line)
                for line in frames_b_path.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
            payload_b = {
                "meta": {
                    "experiment_id": f"{self.options.session_id}_b",
                    "title": f"{self.options.title} (机位 B)",
                    "started_at": session_meta.get("started_at", ""),
                    "operator": self.options.operator,
                },
                "frames": frames_b,
                "utterances": [],
            }
            tl_b = Timeline.from_dict(payload_b)
            _write_json(cam_b_dir / "timeline.json", tl_b.to_dict())
            self._log(f"timeline B: {len(tl_b.frames)} frames (shared audio on A)")

    def _resolve_model_credentials(self) -> tuple[str, str, str, dict[str, Any] | None]:
        settings = Settings.load(resolve_project_path(self.options.config))
        preset = PRESET_MAP.get(self.options.provider, {})
        base_url = (
            self.options.base_url
            or os.environ.get("LABSCRIBE_BASE_URL")
            or preset.get("default_base_url")
            or settings.report.base_url
        )
        model = (
            self.options.model
            or os.environ.get("LABSCRIBE_MODEL")
            or settings.report.model
        )
        if not model:
            raise ValueError("请先在设置中填写或选择要使用的模型 ID")
        api_key = self._api_key or os.environ.get("LABSCRIBE_API_KEY", "").strip()
        if not api_key:
            if preset.get("requires_key", True):
                raise ValueError(
                    f"请先在设置中为 {preset.get('name', self.options.provider)} 填写 API Key"
                )
            api_key = "local"
        extra = (
            {"thinking": {"type": os.environ.get("LABSCRIBE_THINKING", "disabled")}}
            if preset.get("supports_thinking")
            else None
        )
        return base_url, model, api_key, extra

    def _stage_atomic_dir(self, source_dir: Path, timeline: Timeline, staging_name: str, label: str) -> Path:
        total_frames = len(timeline.frames)
        selected = select_scientific_frames(timeline, self.options.max_images)
        if len(selected)==total_frames:
            self._log(
                f"atomic review {label}: using all {total_frames} frames "
                f"(batch_size={self.options.batch_size})"
            )
            return source_dir
        work_dir = self.session_dir / staging_name
        # Keep completed inference batches when resuming the report stage.
        work_dir.mkdir(parents=True, exist_ok=True)
        for frame in selected:
            for rel in (frame.path, *frame.rois):
                src = source_dir / rel
                dst = work_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        sampled = Timeline(
            meta=timeline.meta,
            frames=selected,
            utterances=timeline.utterances,
        )
        _write_json(work_dir / "timeline.json", sampled.to_dict())
        self._log(
            f"atomic review {label}: sampled {len(selected)}/{total_frames} frames "
            f"(batch_size={self.options.batch_size})"
        )
        return work_dir

    def _report_atomic_review(self) -> None:
        if self.options.provider == "mock":
            raise PipelineError(
                "原子事实与交互核验模式需要支持读图的远程或本地模型，"
                "不支持离线 Mock；如需查看离线样例，请点击控制台右上角“离线演示”。"
            )
        base_url, model, api_key, extra = self._resolve_model_credentials()
        from host.report_video import build_report as build_atomic_report

        assert self.timeline is not None
        work_dir_a = self._stage_atomic_dir(self.session_dir, self.timeline, "atomic_input", "A")
        work_dir_b: Path | None = None
        if self.options.source_b.strip():
            cam_b_dir = self.session_dir / "camera_b"
            tl_b = Timeline.from_dict(
                json.loads((cam_b_dir / "timeline.json").read_text(encoding="utf-8"))
            )
            work_dir_b = self._stage_atomic_dir(cam_b_dir, tl_b, "atomic_input_b", "B")
        self._log(
            f"atomic review report: model={model}, base_url={base_url}"
            + (f", dual=True (offset_b={self.options.offset_b}s, tolerance={self.options.tolerance}s)" if work_dir_b else "")
        )
        offset = self.options.offset_b
        videos = {k:resolve_project_path(v) for k,v in
                  (("A",self.options.source),("B",self.options.source_b)) if v}
        if work_dir_b and self.options.auto_sync:
            from host.assist import offset_from_audio
            try:
                offset, peak = offset_from_audio(videos["A"], videos["B"])
                self._log(f"audio sync B {offset}s, correlation {peak}")
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                self._log(f"自动同步失败，沿用手动偏移 {offset}s，请复核。{exc}")
        build_atomic_report(
            work_dir_a,
            model=model,
            base_url=base_url,
            camera_b=work_dir_b,
            offset_b=offset,
            materials=self.options.materials,
            videos=videos,
            recheck_limit=self.options.recheck_limit,
            tolerance=self.options.tolerance,
            output=self.session_dir if work_dir_b else None,
            batch_size=self.options.batch_size,
            extra_payload=extra,
            api_key=api_key,
        )
        if work_dir_a != self.session_dir and not work_dir_b:
            for name in (
                "draft_report.html", "draft.id", "model_calls.jsonl", "recheck.json",
                "report.md",
                "lab_note.json",
                "review.json",
                "report.meta.json",
                "sources.json",
                "transcript.md",
                "evidence_index.json",
                "aligned.json",
                "extracted_A.json",
                "scored_A.json",
            ):
                src = work_dir_a / name
                if src.is_file():
                    shutil.copy2(src, self.session_dir / name)
            if (work_dir_a/"recheck").exists():
                shutil.copytree(work_dir_a/"recheck",self.session_dir/"recheck",dirs_exist_ok=True)
        from host.assist import totals
        self._log(f"模型使用统计 {totals(self.session_dir)}")
        self._log(f"atomic review draft: {self.session_dir / 'draft_report.html'}")

    def _report(self) -> None:
        if self.timeline is None:
            self._load_timeline()
        assert self.timeline is not None
        if self.options.report_mode == "atomic_review":
            self._report_atomic_review()
            return
        self.selected_frames = select_scientific_frames(self.timeline, self.options.max_images)
        if not self.selected_frames:
            raise PipelineError("no keyframes are available for report generation")
        messages = build_scientific_messages(self.timeline, self.selected_frames)
        usage: dict[str, Any] | None = None
        annotated_count = 0
        model = "offline-scientific"
        if self.options.provider == "mock":
            report = render_scientific_fallback(self.timeline, self.selected_frames)
        else:
            base_url, model, api_key, extra = self._resolve_model_credentials()
            image_urls: dict[str, str] = {}
            for frame in self.selected_frames:
                source = self.session_dir / frame.path
                if not source.is_file():
                    raise FileNotFoundError(f"selected frame not found: {source}")
                label = format_seconds(frame.timestamp_s)
                annotated = self.session_dir / "annotated_scientific" / (
                    Path(frame.path).stem + "__label.jpg"
                )
                data_url, was_annotated = image_for_model(source, annotated, label)
                image_urls[frame.path] = data_url
                annotated_count += int(was_annotated)
            messages = build_scientific_messages(
                self.timeline,
                self.selected_frames,
                image_urls,
                image_detail=self.options.image_detail,
            )
            provider = OpenAICompatibleProvider(
                base_url=base_url,
                api_key=api_key,
                model=model,
                timeout_s=300.0,
                extra_payload=extra or {},
            )
            report = provider.complete(messages)
            usage = provider.last_usage
        report_dir = self.session_dir / "report"
        report_path = report_dir / "scientific.md"
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        _write_json(report_dir / "scientific.prompt.json", _redact_messages(messages))
        _write_json(
            report_dir / "scientific.meta.json",
            {
                "experiment_id": self.options.session_id,
                "provider": self.options.provider,
                "model": model,
                "frames": [frame.to_dict() for frame in self.selected_frames],
                "attached_image_count": 0 if self.options.provider == "mock" else len(self.selected_frames),
                "annotated_image_count": annotated_count,
                "asr_segments": len(self.timeline.utterances),
                "usage": usage,
                "generated_at": _now(),
            },
        )
        self._log(f"scientific report: {report_path}")

    def _load_timeline(self) -> None:
        payload = json.loads((self.session_dir / "timeline.json").read_text(encoding="utf-8"))
        self.timeline = Timeline.from_dict(payload)

    def _load_selected_frames(self) -> None:
        if self.timeline is None:
            self._load_timeline()
        assert self.timeline is not None
        metadata_path = self.session_dir / "report" / "scientific.meta.json"
        if not metadata_path.is_file():
            self.selected_frames = select_scientific_frames(self.timeline, self.options.max_images)
            return
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        by_path = {frame.path: frame for frame in self.timeline.frames}
        self.selected_frames = tuple(
            by_path[item["path"]] for item in metadata.get("frames", []) if item["path"] in by_path
        )

    def _review(self) -> None:
        if self.options.report_mode == "atomic_review":
            draft = self.session_dir / "draft_report.html"
            if not draft.is_file():
                raise PipelineError(f"atomic review draft not found: {draft}")
            output = self.session_dir / "review.html"
            shutil.copy2(draft, output)
            self._log(f"interactive evidence review: {output}")
            return
        if self.timeline is None:
            self._load_timeline()
        if not self.selected_frames:
            self._load_selected_frames()
        assert self.timeline is not None
        output = write_review(
            self.session_dir,
            self.timeline,
            self.selected_frames,
            self.session_dir / "report" / "scientific.md",
            self.session_dir / "review.html",
            provider=self.options.provider,
        )
        self._log(f"evidence review: {output}")

    def run(self, *, resume: bool = False) -> dict[str, Any]:
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.options.save()
        status_path = self.session_dir / "status.json"
        if resume and status_path.is_file():
            self.status = json.loads(status_path.read_text(encoding="utf-8"))
            self._log("resuming pipeline from recorded stage state")
        else:
            created = _now()
            self.status = {
                "session_id": self.options.session_id,
                "title": self.options.title,
                "source": self.options.source,
                "provider": self.options.provider,
                "model": self.options.model,
                "report_mode": self.options.report_mode,
                "capture_mode": self.options.capture_mode,
                "dual_camera": bool(self.options.source_b.strip()),
                "state": "pending",
                "current_stage": None,
                "created_at": created,
                "updated_at": created,
                "stages": {
                    name: {"status": "pending", "started_at": None, "finished_at": None, "error": ""}
                    for name in STAGES
                },
                "artifacts": {
                    "timeline": "timeline.json",
                    "report": (
                        "lab_note.json"
                        if (self.options.report_mode == "atomic_review" and self.options.source_b.strip())
                        else (
                            "report.md"
                            if self.options.report_mode == "atomic_review"
                            else "report/scientific.md"
                        )
                    ),
                    "review": "review.html",
                    "final_report": "final_report.html",
                    "log": "run.log",
                },
            }
            self._save_status()
        self.status["state"] = "running"
        self.status["error"] = ""
        self._save_status()
        actions: dict[str, Callable[[], None]] = {
            "capture": self._capture,
            "transcribe": self._transcribe,
            "timeline": self._timeline,
            "report": self._report,
            "review": self._review,
        }
        for name in STAGES:
            if resume and self.status["stages"].get(name, {}).get("status") == "success":
                self._log(f"skip completed stage: {name}")
                continue
            self._set_stage(name, "running")
            self._log(f"stage started: {name}")
            try:
                if name=="capture" and self.options.provider!="mock":
                    from host.assist import vision_probe
                    url,model,token,extra = self._resolve_model_credentials()
                    vision_probe(OpenAICompatibleProvider(base_url=url,model=model,
                                                         api_key=token,extra_payload=extra))
                    self._log("视觉自检通过")
                actions[name]()
            except Exception as exc:
                self._set_stage(name, "failed", error=str(exc))
                self.status["state"] = "failed"
                self.status["error"] = f"{name}: {exc}"
                self._save_status()
                self._log(f"stage failed: {name}: {exc}")
                if isinstance(exc, PipelineError):
                    raise
                raise PipelineError(f"{name}: {exc}") from exc
            self._set_stage(name, "success")
            self._log(f"stage completed: {name}")
        self.status["state"] = "success"
        self.status["current_stage"] = None
        self._save_status()
        self._log("pipeline completed")
        return self.status
