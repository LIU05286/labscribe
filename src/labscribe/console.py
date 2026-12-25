from __future__ import annotations

import json
import mimetypes
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import parse_qs, unquote, urlparse
import urllib.error
import urllib.request

from .console_page import CONSOLE_PAGE
from .pipeline import (
    ROOT,
    SESSION_ID,
    PipelineError,
    PipelineOptions,
    VideoPipeline,
    recover_interrupted_session,
)
from .preferences import PRESET_MAP, UserPreferences

VIDEO_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".m4v"}
BOARD_CONFIGS = {
    "configs/board.toml",
    "configs/board_single.toml",
    "configs/board_gesture.toml",
}
SESSION_ROUTE = re.compile(r"^/api/sessions/([A-Za-z0-9_-]+)$")
RETRY_ROUTE = re.compile(r"^/api/sessions/([A-Za-z0-9_-]+)/retry$")
LOG_ROUTE = re.compile(r"^/api/sessions/([A-Za-z0-9_-]+)/log$")
FINAL_REPORT_ROUTE = re.compile(r"^/api/sessions/([A-Za-z0-9_-]+)/final-report$")
FILE_ROUTE = re.compile(r"^/sessions/([A-Za-z0-9_-]+)/files/(.+)$")
DEMO_FILES = {
    "Videos2026-11-23_145600_469.mp4",
    "host/README.md",
}


class ConsoleError(ValueError):
    """Raised for invalid local-console requests."""


class ConsoleStore:
    def __init__(
        self,
        *,
        output_root: Path,
        video_dir: Path,
        board: str,
        remote_dir: str,
        config: str,
        settings_path: Path | None = None,
    ) -> None:
        self.output_root = output_root.expanduser().resolve()
        self.video_dir = video_dir.expanduser().resolve()
        self.board = board
        self.remote_dir = remote_dir
        self.config = config
        self.preferences = UserPreferences(
            settings_path or self.output_root.parent / "settings.json",
            board=board,
            remote_dir=remote_dir,
        )
        self.output_root.mkdir(parents=True, exist_ok=True)
        self.video_dir.mkdir(parents=True, exist_ok=True)
        for directory in self.output_root.iterdir():
            if directory.is_dir() and not directory.is_symlink():
                recover_interrupted_session(directory)
        self._jobs: dict[str, threading.Thread] = {}
        self._pending: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def videos(self) -> list[dict[str, str]]:
        if not self.video_dir.is_dir():
            return []
        videos = []
        for path in sorted(self.video_dir.rglob("*")):
            if path.is_file() and path.suffix.lower() in VIDEO_EXTENSIONS:
                videos.append(
                    {
                        "name": path.relative_to(self.video_dir).as_posix(),
                        "label": f"{path.name} · {path.stat().st_size / 1024 / 1024:.1f} MB",
                    }
                )
        return videos

    def upload_video(self, name: Any, stream: BinaryIO, length: int) -> dict[str, str]:
        if not isinstance(name, str):
            raise ConsoleError("video filename is required")
        clean_name = name.replace("\\", "/").split("/")[-1].strip()
        if not clean_name or clean_name in {".", ".."}:
            raise ConsoleError("invalid video filename")
        if Path(clean_name).suffix.lower() not in VIDEO_EXTENSIONS:
            raise ConsoleError("unsupported video format")
        if length <= 0 or length > 20 * 1024**3:
            raise ConsoleError("video must be between 1 byte and 20 GiB")
        target = self.video_dir / clean_name
        if target.exists():
            for index in range(1, 1000):
                candidate = self.video_dir / f"{target.stem}_{index}{target.suffix}"
                if not candidate.exists():
                    target = candidate
                    break
            else:
                raise ConsoleError("too many videos with the same filename")
        temporary: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                dir=self.video_dir, prefix=".upload-", suffix=".part", delete=False
            ) as handle:
                temporary = Path(handle.name)
                remaining = length
                while remaining:
                    chunk = stream.read(min(1024 * 1024, remaining))
                    if not chunk:
                        raise ConsoleError("video upload ended unexpectedly")
                    handle.write(chunk)
                    remaining -= len(chunk)
            temporary.replace(target)
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()
        return {
            "name": target.relative_to(self.video_dir).as_posix(),
            "label": f"{target.name} · {target.stat().st_size / 1024 / 1024:.1f} MB",
        }

    def _session_dir(self, session_id: str) -> Path:
        if not SESSION_ID.fullmatch(session_id):
            raise ConsoleError("invalid session id")
        return self.output_root / session_id

    def _read_status(self, session_dir: Path) -> dict[str, Any] | None:
        path = session_dir / "status.json"
        if not path.is_file():
            return None
        for attempt in range(5):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(payload, dict):
                    if (session_dir/"model_calls.jsonl").exists():
                        from host.assist import totals
                        payload["usage"] = totals(session_dir)
                    payload["has_final_report"] = (session_dir / "final_report.html").is_file()
                    return payload
                return None
            except PermissionError:
                if attempt == 4:
                    return None
                time.sleep(0.015)
            except (OSError, json.JSONDecodeError):
                return None
        return None

    def sessions(self) -> list[dict[str, Any]]:
        result = []
        for directory in self.output_root.iterdir():
            if not directory.is_dir():
                continue
            status = self._read_status(directory)
            if status is not None:
                result.append(status)
        with self._lock:
            known = {item.get("session_id") for item in result}
            result.extend(
                value for key, value in self._pending.items() if key not in known
            )
        return sorted(result, key=lambda item: item.get("updated_at", ""), reverse=True)

    def status(self, session_id: str) -> dict[str, Any]:
        status = self._read_status(self._session_dir(session_id))
        if status is not None:
            return status
        with self._lock:
            if session_id in self._pending:
                return self._pending[session_id]
        raise ConsoleError("session not found")

    def log(self, session_id: str) -> str:
        path = self._session_dir(session_id) / "run.log"
        if not path.is_file():
            return ""
        text = path.read_text(encoding="utf-8", errors="replace")
        return text[-30000:]

    def _source_path(self, name: Any) -> Path:
        if not isinstance(name, str) or not name.strip():
            raise ConsoleError("source is required")
        source = (self.video_dir / name).resolve()
        try:
            source.relative_to(self.video_dir)
        except ValueError as exc:
            raise ConsoleError("source must stay inside the configured video directory") from exc
        if not source.is_file() or source.suffix.lower() not in VIDEO_EXTENSIONS:
            raise ConsoleError("source video not found")
        return source

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        provider = str(payload.get("provider", "mock"))
        report_mode = str(payload.get("report_mode", "scientific"))
        capture_mode = str(payload.get("capture_mode", "local"))
        if capture_mode == "board_live":
            source_str = ""
            source_b_str = ""
            offset_b = 0.0
            tolerance = 2.0
            default_title = ""
            try:
                duration = float(payload.get("duration", 60))
            except (TypeError, ValueError) as exc:
                raise ConsoleError("采集时长必须是有效数字（秒）") from exc
            if duration <= 0 or duration > 7200:
                raise ConsoleError("采集时长需在 1 到 7200 秒之间")
            config_path = str(payload.get("board_config") or "configs/board.toml")
            if config_path not in BOARD_CONFIGS:
                raise ConsoleError("不支持的板端机位配置文件")
        else:
            source = self._source_path(payload.get("source"))
            source_str = str(source)
            raw_b = payload.get("source_b")
            source_b_str = str(self._source_path(raw_b)) if isinstance(raw_b, str) and raw_b.strip() else ""
            try:
                offset_b = float(payload.get("offset_b", 0.0))
                tolerance = float(payload.get("tolerance", 2.0))
            except (TypeError, ValueError) as exc:
                raise ConsoleError("时间偏移和匹配容差必须是有效数字") from exc
            if source_b_str and report_mode != "atomic_review":
                raise ConsoleError("双机位融合仅支持“原子事实与交互核验”模式")
            default_title = source.stem + ("（双机位）" if source_b_str else "")
            duration = 0.0
            config_path = self.config
        board = str(payload.get("board") or "").strip()[:200] or self.board
        remote_dir = str(payload.get("remote_dir") or "").strip()[:200] or self.remote_dir
        if capture_mode in {"board", "board_live"} and (not board or not remote_dir):
            raise ConsoleError("请填写 RDK SSH 地址和板端项目目录")
        title = str(payload.get("title") or default_title).strip()[:160]
        operator = str(payload.get("operator") or "local").strip()[:80]
        if report_mode == "atomic_review" and provider == "mock":
            raise ConsoleError(
                "原子事实与交互核验模式不支持离线 Mock，请选择一个已配置的模型商"
            )
        model = ""
        base_url = ""
        api_key = ""
        if provider != "mock":
            if provider not in PRESET_MAP:
                raise ConsoleError(f"不支持的模型商：{provider}")
            requested_model = str(payload.get("model") or "").strip()[:200]
            base_url, model, api_key, preset = self.preferences.resolve_provider(
                provider, model_override=requested_model
            )
            if preset["requires_key"] and (not api_key or api_key == "local"):
                raise ConsoleError(f"请先在右上角“设置”中为 {preset['name']} 填写 API 密钥")
            if not model:
                raise ConsoleError(f"请先在右上角“设置”中为 {preset['name']} 添加或选择模型")
        requested_id = str(payload.get("session_id") or "").strip()
        if requested_id:
            if not SESSION_ID.fullmatch(requested_id):
                raise ConsoleError("invalid session id")
            existing = self._read_status(self._session_dir(requested_id))
            if existing is None:
                raise ConsoleError("draft session not found")
            if existing.get("state") != "draft":
                raise ConsoleError("only a draft session can be started with session_id")
                from host.protocol import attachments
        materials = attachments(payload.get("materials") or {})
        if materials and report_mode!="atomic_review":
            raise ConsoleError("附加资料需要选择核对后生成科学报告模式")
        options = PipelineOptions(
            materials=materials,
            max_images=int(payload.get("max_images",0)),
            batch_size=int(payload.get("batch_size",6)),
            auto_sync=bool(payload.get("auto_sync",False)),
            recheck_limit=int(payload.get("recheck_limit",4)),
            source=source_str,
            source_b=source_b_str,
            offset_b=offset_b,
            tolerance=tolerance,
            output_root=str(self.output_root),
            session_id=requested_id,
            title=title,
            operator=operator,
            provider=provider,
            report_mode=report_mode,
            capture_mode=capture_mode,
            model=model,
            base_url=base_url,
            duration=duration,
            board=board,
            remote_dir=remote_dir,
            config=config_path,
        )
        options.validate()
        pending = {
            "session_id": options.session_id,
            "title": options.title,
            "source": options.source,
            "provider": options.provider,
            "report_mode": options.report_mode,
            "capture_mode": options.capture_mode,
            "state": "pending",
            "current_stage": None,
            "stages": {},
        }
        with self._lock:
            self._pending[options.session_id] = pending
        self._start(options, resume=False, api_key=api_key)
        return pending

    def create_draft(self, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        from .compat import UTC, datetime
        from .pipeline import STAGES, _write_json

        now = datetime.now(UTC)
        session_id = now.strftime("exp_%Y%m%dT%H%M%S_%f")
        iso = now.isoformat()
        raw_title = (payload or {}).get("title") if isinstance(payload, dict) else ""
        title = str(raw_title or "未命名实验").strip()[:160] or "未命名实验"
        prefs = self.preferences.public()
        session_dir = self._session_dir(session_id)
        session_dir.mkdir(parents=True, exist_ok=True)
        status = {
            "session_id": session_id,
            "title": title,
            "source": "",
            "provider": prefs.get("active_provider", "mock"),
            "report_mode": "scientific",
            "capture_mode": "local",
            "dual_camera": False,
            "state": "draft",
            "current_stage": None,
            "created_at": iso,
            "updated_at": iso,
            "stages": {
                name: {"status": "pending", "started_at": None, "finished_at": None, "error": ""}
                for name in STAGES
            },
            "artifacts": {
                "timeline": "timeline.json",
                "report": "report/scientific.md",
                "review": "review.html",
                "final_report": "final_report.html",
                "log": "run.log",
            },
            "has_final_report": False,
            "error": "",
        }
        _write_json(session_dir / "status.json", status)
        return status

    def delete(self, session_id: str) -> dict[str, str]:
        session_dir = self._session_dir(session_id)
        with self._lock:
            running = self._jobs.get(session_id)
            if running is not None and running.is_alive():
                raise ConsoleError("该实验正在运行中，无法删除")
            self._pending.pop(session_id, None)
        if not session_dir.exists():
            raise ConsoleError("session not found")
        for attempt in range(10):
            try:
                shutil.rmtree(session_dir)
                break
            except PermissionError:
                if attempt == 9:
                    raise ConsoleError("删除失败：部分文件正被占用，请稍后重试")
                time.sleep(0.05)
        return {"deleted": session_id}

    def review_action(self, sid, action, data):
        from host.finalize import reviewed, compose, word, validate_sections
        from host.assist import Meter
        from .pipeline import _write_json
        from .report.providers import OpenAICompatibleProvider
        root = self._session_dir(sid)
        state = data.get("state")
        rows = reviewed(root,state)
        options = PipelineOptions.load(root)
        if action=="compose":
            if options.provider=="mock":
                raise ConsoleError("当前是离线演示。可直接核对与导出，或启动时用 --model 指定本地 Ollama 模型。")
            base, _, token, _ = self.preferences.resolve_provider(options.provider)
            if base.rstrip("/")!=options.base_url.rstrip("/"):
                raise ConsoleError("模型地址发生变化，请核对设置后重试")
            url,model,key,extra = VideoPipeline(options,api_key=token)._resolve_model_credentials()
            provider = OpenAICompatibleProvider(base_url=url,model=model,api_key=key,extra_payload=extra)
            return compose(Meter(provider,root,[model,url,extra]),rows,options.materials,state.get("purpose"),root)
        validate_sections(state.get("sections",{}),rows)
        if action=="word":
            return word(state,rows,options.materials)
        partial = any(not r["status"] for r in rows)
        snapshot = dict(state,events=rows,partial=partial)
        if action=="save":
            _write_json(root/"reviewed.json",snapshot)
            return {"saved":True}
        if not partial and not any(r["status"]=="ok" for r in rows):
            raise ConsoleError("正式报告至少需要一条已确认记录")
        name = "partial_report" if partial else "final_report"
        result = self.save_final_report(sid,data["html"].encode("utf-8"),name)
        _write_json(root/(name+".json"),snapshot)
        _write_json(root/"reviewed.json",snapshot)
        return result

    def save_final_report(self, session_id: str, html_bytes: bytes, name="final_report") -> dict[str, Any]:
        session_dir = self._session_dir(session_id)
        if not session_dir.is_dir():
            raise ConsoleError("session not found")
        if not html_bytes or len(html_bytes) > 100 * 1024 * 1024:
            raise ConsoleError("最终报告文件为空或超过 100 MiB 上限")
        target = session_dir / (name+".html")
        tmp = session_dir / f"final_report.{threading.get_ident()}.tmp"
        tmp.write_bytes(html_bytes)
        try:
            for attempt in range(20):
                try:
                    tmp.replace(target)
                    break
                except PermissionError:
                    if attempt == 19:
                        raise ConsoleError("保存最终报告失败：文件被占用")
                    time.sleep(0.02)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass
        return {"saved": True, "path": target.name, "size": len(html_bytes)}

    def fetch_provider_models(self, payload: dict[str, Any]) -> dict[str, Any]:
        pid = str(payload.get("provider") or "").strip()
        if pid not in PRESET_MAP:
            raise ConsoleError(f"不支持的模型商：{pid}")
        saved_url, _, saved_key, preset = self.preferences.resolve_provider(pid)
        base_url = str(payload.get("base_url") or "").strip() or saved_url
        api_key = str(payload.get("api_key") or "").strip() or saved_key
        if preset["requires_key"] and (not api_key or api_key == "local"):
            raise ConsoleError("请先填写或保存 API 密钥后再获取模型列表")
        root_url = base_url.rstrip("/")
        if root_url.endswith("/chat/completions"):
            root_url = root_url[: -len("/chat/completions")]
        endpoint = f"{root_url}/models"
        headers = {"User-Agent": "labscribe/0.2", "Accept": "application/json"}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        req = urllib.request.Request(endpoint, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=15.0) as resp:
                body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:400]
            raise ConsoleError(f"获取模型列表失败（HTTP {exc.code}）：{detail}") from exc
        except urllib.error.URLError as exc:
            raise ConsoleError(f"无法连接到 {endpoint}：{exc.reason}") from exc
        except OSError as exc:
            raise ConsoleError(f"请求超时或网络错误：{exc}") from exc
        try:
            data = json.loads(body)
        except json.JSONDecodeError as exc:
            raise ConsoleError("接口返回的不是合法 JSON") from exc
        items = data.get("data") if isinstance(data, dict) else data
        if not isinstance(items, list) and isinstance(data, dict):
            items = data.get("models")
        if not isinstance(items, list):
            raise ConsoleError("接口返回格式中未找到模型列表（data/models）")
        seen: set[str] = set()
        models: list[dict[str, str]] = []
        for row in items:
            if isinstance(row, dict):
                mid = str(row.get("id") or row.get("name") or "").strip()
                name = str(row.get("name") or row.get("display_name") or mid).strip() or mid
            elif isinstance(row, str):
                mid = name = row.strip()
            else:
                continue
            if mid and mid not in seen:
                seen.add(mid)
                models.append({"id": mid[:200], "name": name[:200]})
        models.sort(key=lambda m: m["id"].lower())
        return {"models": models[:250], "total": len(models), "endpoint": endpoint}

    def retry(self, session_id: str) -> dict[str, Any]:
        session_dir = self._session_dir(session_id)
        status = self.status(session_id)
        if status.get("state") not in {"failed", "pending"}:
            raise ConsoleError("only a failed or pending session can be resumed")
        options = PipelineOptions.load(session_dir)
        api_key = ""
        if options.provider != "mock" and options.provider in PRESET_MAP:
            base_url, model, api_key, _ = self.preferences.resolve_provider(options.provider)
            if not options.base_url:
                options.base_url = base_url
            if not options.model:
                options.model = model
        self._start(options, resume=True, api_key=api_key)
        return status

    def _start(self, options: PipelineOptions, *, resume: bool, api_key: str = "") -> None:
        session_id = options.session_id
        with self._lock:
            running = self._jobs.get(session_id)
            if running is not None and running.is_alive():
                raise ConsoleError("session is already running")

            def target() -> None:
                try:
                    VideoPipeline(options, api_key=api_key).run(resume=resume)
                except Exception as exc:
                    if isinstance(exc, PipelineError):
                        current = self._read_status(options.session_dir)
                        if current is not None and current.get("state") == "failed":
                            return
                    # Guard against unexpected errors outside the stage try/except.
                    tb = traceback.format_exc()
                    try:
                        log_path = options.session_dir / "run.log"
                        log_path.parent.mkdir(parents=True, exist_ok=True)
                        with log_path.open("a", encoding="utf-8") as handle:
                            handle.write(f"\n[UNHANDLED] {exc}\n{tb}\n")
                    except OSError:
                        pass
                    print(f"[LabScribe] session {session_id} crashed:\n{tb}", file=sys.stderr, flush=True)
                    current = self._read_status(options.session_dir)
                    if current is None or current.get("state") in {"pending", "running"}:
                        from .pipeline import _write_json
                        current = current or {
                            "session_id": session_id,
                            "title": options.title,
                            "state": "failed",
                            "stages": {},
                        }
                        current["state"] = "failed"
                        current["current_stage"] = None
                        current["error"] = f"{type(exc).__name__}: {exc}"
                        try:
                            _write_json(options.session_dir / "status.json", current)
                        except OSError:
                            pass
                finally:
                    with self._lock:
                        self._pending.pop(session_id, None)

            thread = threading.Thread(
                target=target,
                name=f"labscribe-{session_id}",
                daemon=True,
            )
            self._jobs[session_id] = thread
            thread.start()

    def file_path(self, session_id: str, relative: str) -> Path:
        session_dir = self._session_dir(session_id).resolve()
        target = (session_dir / unquote(relative)).resolve()
        try:
            target.relative_to(session_dir)
        except ValueError as exc:
            raise ConsoleError("invalid artifact path") from exc
        if not target.is_file():
            raise ConsoleError("artifact not found")
        return target


class ConsoleServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"

    def __init__(self, address: tuple[str, int], store: ConsoleStore) -> None:
        self.store = store
        super().__init__(address, ConsoleHandler)


class ConsoleHandler(BaseHTTPRequestHandler):
    server: ConsoleServer

    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, payload: Any, status: int = 200) -> None:
        self._send(
            status,
            json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def _text(self, text: str, status: int = 200) -> None:
        self._send(status, text.encode("utf-8"), "text/plain; charset=utf-8")

    def _require_loopback(self) -> None:
        if self.client_address[0] not in {"127.0.0.1", "::1"}:
            raise ConsoleError("settings and shutdown are available only on this computer")

    def _payload(self, limit=1024*1024) -> dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ConsoleError("invalid Content-Length") from exc
        if length <= 0 or length > limit:
            raise ConsoleError("请求为空或超出大小限制")
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ConsoleError("request body must be valid JSON") from exc
        if not isinstance(payload, dict):
            raise ConsoleError("request body must be a JSON object")
        return payload

    def do_GET(self) -> None:  # noqa: N802 - stdlib HTTP handler API
        path = urlparse(self.path).path
        try:
            if path == "/" and getattr(self.server, "demo_url", None):
                self.send_response(302)
                self.send_header("Location", self.server.demo_url)
                self.end_headers()
                return
            if path == "/":
                self._send(200, CONSOLE_PAGE.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/favicon.ico":
                self._send(204, b"", "image/x-icon")
                return
            if path == "/api/health":
                self._json({"service": "labscribe", "version": "0.2.0"})
                return
            if path == "/api/settings":
                self._json(self.server.store.preferences.public())
                return
            if path == "/api/videos":
                self._json({"videos": self.server.store.videos()})
                return
            if path == "/api/sessions":
                self._json({"sessions": self.server.store.sessions()})
                return
            match = SESSION_ROUTE.fullmatch(path)
            if match:
                self._json(self.server.store.status(match.group(1)))
                return
            match = LOG_ROUTE.fullmatch(path)
            if match:
                self._json({"log": self.server.store.log(match.group(1))})
                return
            match = FILE_ROUTE.fullmatch(path)
            if match:
                artifact = self.server.store.file_path(match.group(1), match.group(2))
                content_type = mimetypes.guess_type(artifact.name)[0] or "application/octet-stream"
                if artifact.suffix == ".md":
                    content_type = "text/markdown"
                if content_type.startswith("text/") or artifact.suffix in {".json", ".md"}:
                    content_type += "; charset=utf-8"
                self._send(200, artifact.read_bytes(), content_type)
                return
            if path == "/demo" or path.startswith("/demo/"):
                if unquote(path) in {"/demo", "/demo/", "/demo/开始使用.html"}:
                    self.send_response(302)
                    self.send_header("Location", "/demo/deliverables/index.html")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                rel = unquote(path[len("/demo/"):]).lstrip("/")
                if rel == "交接报告.md":
                    rel = "deliverables/交接报告.md"
                if rel in DEMO_FILES or rel.startswith("deliverables/"):
                    root = ROOT.resolve()
                    target = (root / rel).resolve()
                    if target.is_relative_to(root) and target.is_file():
                        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
                        if target.suffix == ".md":
                            content_type = "text/markdown"
                        if content_type.startswith("text/") or target.suffix in {".json", ".md"}:
                            content_type += "; charset=utf-8"
                        self._send(200, target.read_bytes(), content_type)
                        return
                self._json({"error": "demo file not found"}, 404)
                return
            self._json({"error": "not found"}, 404)
        except ConsoleError as exc:
            self._json({"error": str(exc)}, 400)
        except OSError as exc:
            self._json({"error": str(exc)}, 500)

    def do_POST(self) -> None:  # noqa: N802 - stdlib HTTP handler API
        path = urlparse(self.path).path
        try:
            if path == "/api/settings":
                self._require_loopback()
                self._json(self.server.store.preferences.update(self._payload()))
                return
            if path == "/api/providers/models":
                self._require_loopback()
                self._json(self.server.store.fetch_provider_models(self._payload()))
                return
            if path == "/api/videos":
                name = parse_qs(urlparse(self.path).query).get("name", [""])[0]
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise ConsoleError("invalid Content-Length") from exc
                self._json(self.server.store.upload_video(name, self.rfile, length), 201)
                return
            if path == "/api/shutdown":
                self._require_loopback()
                self._json({"stopping": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            if path == "/api/sessions/draft":
                body = self._payload() if int(self.headers.get("Content-Length", "0") or "0") > 0 else {}
                self._json(self.server.store.create_draft(body), 201)
                return
            if path == "/api/sessions":
                result = self.server.store.create(self._payload(48*1024**2))
                self._json(result, 202)
                return
            match = RETRY_ROUTE.fullmatch(path)
            if match:
                result = self.server.store.retry(match.group(1))
                self._json(result, 202)
                return
            action = re.fullmatch(r"/api/sessions/([A-Za-z0-9_-]+)/(compose|word|save|publish)",path)
            if action:
                self._require_loopback()
                try:
                    value = self.server.store.review_action(*action.groups(),self._payload(110*1024**2))
                except (RuntimeError,ImportError,KeyError,TypeError,OSError) as exc:
                    raise ConsoleError(str(exc)) from exc
                if isinstance(value,bytes):
                    self._send(200,value,"application/vnd.openxmlformats-officedocument.wordprocessingml.document")
                else:
                    self._json(value)
                return
            match = FINAL_REPORT_ROUTE.fullmatch(path)
            if match:
                self._require_loopback()
                if (self.server.store._session_dir(match.group(1))/"draft.id").exists():
                    raise ConsoleError("新版核对页请使用带状态的导出")
                try:
                    length = int(self.headers.get("Content-Length", "0"))
                except ValueError as exc:
                    raise ConsoleError("invalid Content-Length") from exc
                if length <= 0 or length > 100 * 1024 * 1024:
                    raise ConsoleError("最终报告大小无效或超过 100 MiB")
                body = self.rfile.read(length)
                self._json(self.server.store.save_final_report(match.group(1), body), 200)
                return
            self._json({"error": "not found"}, 404)
        except ConsoleError as exc:
            self._json({"error": str(exc)}, 400)
        except ValueError as exc:
            self._json({"error": str(exc)}, 400)
        except OSError as exc:
            self._json({"error": str(exc)}, 500)

    def do_DELETE(self) -> None:  # noqa: N802 - stdlib HTTP handler API
        path = urlparse(self.path).path
        try:
            self._require_loopback()
            match = SESSION_ROUTE.fullmatch(path)
            if match:
                self._json(self.server.store.delete(match.group(1)))
                return
            self._json({"error": "not found"}, 404)
        except ConsoleError as exc:
            self._json({"error": str(exc)}, 400)
        except OSError as exc:
            self._json({"error": str(exc)}, 500)

    def log_message(self, format_string: str, *args: Any) -> None:
        # Keep routine polling out of the terminal; startup and pipeline logs remain visible.
        if not self.path.startswith("/api/sessions"):
            super().log_message(format_string, *args)


def create_console_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8765,
    output_root: Path = Path("artifacts/console"),
    video_dir: Path = Path("data/videos"),
    board: str = "sunrise@10.42.0.111",
    remote_dir: str = "labscribe",
    config: str = "configs/board_video.toml",
    settings_path: Path | None = None,
) -> ConsoleServer:
    store = ConsoleStore(
        output_root=output_root,
        video_dir=video_dir,
        board=board,
        remote_dir=remote_dir,
        config=config,
        settings_path=settings_path,
    )
    return ConsoleServer((host, port), store)


def serve_console(**kwargs: Any) -> None:
    server = create_console_server(**kwargs)
    host, port = server.server_address
    print(f"LabScribe console: http://{host}:{port}")
    print(f"Project root: {ROOT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
