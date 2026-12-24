from __future__ import annotations

import argparse
import json
import os
import sys
from .compat import UTC, datetime
from pathlib import Path
from typing import Any

from .config import ConfigError, Settings
from .demo import demo_timeline
from .models import ContractError, FrameRecord, Timeline
from .pipeline import PipelineOptions, VideoPipeline
from .report import OpenAICompatibleProvider, build_messages, load_image_data_url
from .report.fallback import render_fallback_report
from .runtime import ROOT, configure_runtime


def _read_timeline(path: str | Path) -> Timeline:
    source = Path(path)
    try:
        payload: Any = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"unable to read timeline {source}: {exc}") from exc
    if not isinstance(payload, dict):
        raise ContractError("timeline root must be an object")
    return Timeline.from_dict(payload)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def _redacted_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    redacted = json.loads(json.dumps(messages, ensure_ascii=False))
    for message in redacted:
        content = message.get("content")
        if not isinstance(content, list):
            continue
        for item in content:
            if item.get("type") == "image_url":
                item["image_url"]["url"] = "<data-url-redacted>"
    return redacted


def _select_images(
    timeline: Timeline,
    *,
    media_root: Path,
    limit: int,
) -> tuple[dict[str, str], list[str]]:
    """挑送入多模态模型的帧：人工标记 > 每段动作的峰值帧 > 时间轴均匀补足。

    板端一次实验可能留下上百张关键帧，全塞给模型既贵又没必要；
    这里保证"每段动作都有代表帧"，再用时间均匀采样补齐。
    """
    from .report.digest import motion_events

    chosen: list[FrameRecord] = []
    seen: set[str] = set()

    def take(frame: FrameRecord) -> None:
        if frame.path not in seen and len(chosen) < limit:
            seen.add(frame.path)
            chosen.append(frame)

    for frame in sorted(timeline.frames, key=lambda f: f.timestamp_s):
        if frame.critical:
            take(frame)

    events = motion_events(timeline)
    for event in events:
        in_event = [
            f for f in timeline.frames if event.start_s <= f.timestamp_s <= event.end_s
        ]
        # 每个机位各取一张峰值帧，双机位才不会只剩一个视角
        for camera in sorted({f.camera for f in in_event}):
            same_camera = [f for f in in_event if f.camera == camera]
            if same_camera:
                take(max(same_camera, key=lambda f: f.motion))

    ordered = sorted(timeline.frames, key=lambda f: f.timestamp_s)
    if ordered and len(chosen) < limit:
        step = max(1, len(ordered) // max(1, limit - len(chosen)))
        for frame in ordered[::step]:
            take(frame)

    data_urls: dict[str, str] = {}
    skipped: list[str] = []
    for frame in chosen:
        source = Path(frame.path)
        candidate = source if source.is_absolute() else media_root / source
        if not candidate.is_file():
            skipped.append(frame.path)
            continue
        data_urls[frame.path] = load_image_data_url(candidate)
    return data_urls, skipped


def _capture_context(settings: Settings) -> str:
    """把板端采集参数写进 prompt，避免模型把"未提供定义"当成信息缺失。"""
    capture = settings.capture
    cameras = capture.active_cameras()
    camera_lines = [
        f"- 机位 `{camera.name}`：video{camera.index}，{camera.width}×{camera.height} @ "
        f"{camera.fps}fps，ROI="
        + ("、".join(roi.name for roi in camera.rois) or "无")
        for camera in cameras
    ]
    return (
        "【采集链路参数（板端实测配置，可直接引用）】\n"
        f"- 共 {len(cameras)} 路摄像头，板端 RDK S100 用 CPU 做轻量筛选，重推理在主机侧完成。\n"
        + "\n".join(camera_lines)
        + "\n"
        f"- 关键帧策略：静置期每 {capture.baseline_interval_s:.2f}s 一张；"
        f"任一路画面变化超过阈值即升频到每 {capture.burst_interval_s:.2f}s 一张；"
        "人工/物理触发立即抓拍。\n"
        f"- motion = 画面变化像素占比：320 像素宽灰度缩略图，高斯模糊后取帧间差，"
        f"灰度差 > {capture.motion_pixel_delta} 记为变化像素；取多机位最大值。"
        f"本次阈值 {capture.motion_threshold:.3f}，触发后保持 {capture.motion_hold_s:.2f}s 高频。\n"
        f"- sharpness = 同尺寸灰度图的拉普拉斯方差（取多机位最大值），"
        f"低于 {capture.blur_threshold:.1f} 判为模糊丢弃；运行中会按场景中位数自适应上调。\n"
        "- 图像证据按机位命名：文件名前缀为重机位名（如 top__ / side__），每条证据都标了 FRAME[机位]。"
    )


def _report_metadata(
    timeline: Timeline,
    *,
    provider: str,
    model: str,
    prompt_version: str,
    attached_image_count: int,
    text_only: bool = False,
    usage: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "experiment_id": timeline.meta.experiment_id,
        "generated_at": datetime.now(UTC).isoformat(),
        "provider": provider,
        "model": model,
        "frame_count": len(timeline.frames),
        "utterance_count": len(timeline.utterances),
        "critical_event_count": timeline.critical_event_count,
        "prompt_version": prompt_version,
        "attached_image_count": attached_image_count,
        "text_only": text_only,
        **({"usage": usage} if usage else {}),
    }


def _write_report_bundle(
    *,
    timeline: Timeline,
    report_markdown: str,
    messages: list[dict[str, Any]],
    output_dir: Path,
    metadata: dict[str, Any],
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "report.md").write_text(report_markdown, encoding="utf-8")
    _write_json(output_dir / "report.meta.json", metadata)
    _write_json(output_dir / "prompt.json", _redacted_messages(messages))


def _load_dotenv(path: Path = Path(".env")) -> None:
    """把仓库根目录 .env 里的 KEY=VALUE 读进环境变量（不覆盖已有值）。"""
    if not path.is_file():
        return
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def _load_settings(path: str | None) -> Settings:
    return Settings.load(path) if path else Settings.load()


def cmd_demo(args: argparse.Namespace) -> int:
    settings = _load_settings(args.config)
    timeline = demo_timeline()
    output_dir = Path(args.out)
    messages = build_messages(timeline)
    report = render_fallback_report(timeline)
    metadata = _report_metadata(
        timeline,
        provider="mock",
        model="offline-template",
        prompt_version=settings.report.prompt_version,
        attached_image_count=0,
    )
    _write_json(output_dir / "timeline.json", timeline.to_dict())
    _write_report_bundle(
        timeline=timeline,
        report_markdown=report,
        messages=messages,
        output_dir=output_dir,
        metadata=metadata,
    )
    print(f"demo report: {output_dir / 'report.md'}")
    print(f"demo timeline: {output_dir / 'timeline.json'}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    settings = _load_settings(args.config)
    summary = {
        "experiment_title": settings.experiment.title,
        "capture": {
            "resolution": [settings.capture.width, settings.capture.height],
            "warmup_frames": settings.capture.warmup_frames,
            "baseline_interval_s": settings.capture.baseline_interval_s,
            "burst_interval_s": settings.capture.burst_interval_s,
            "roi_count": len(settings.capture.rois),
        },
        "report": {
            "provider": settings.report.provider,
            "model": settings.report.model,
            "prompt_version": settings.report.prompt_version,
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def cmd_build_report(args: argparse.Namespace) -> int:
    settings = _load_settings(args.config)
    timeline_path = Path(args.timeline)
    timeline = _read_timeline(timeline_path)
    provider_name = args.provider or settings.report.provider
    model = args.model or settings.report.model
    base_url = args.base_url or settings.report.base_url
    output_dir = Path(args.out)
    media_root = Path(args.media_root) if args.media_root else timeline_path.parent

    # DeepSeek-V4.1-Flash 是原生多模态（model id: deepseek-flash），图片走 image_url
    text_only = bool(args.text_only)
    if provider_name == "deepseek":
        base_url = (
            args.base_url or os.environ.get("LABSCRIBE_BASE_URL") or "https://api.deepseek.com"
        )
        model = args.model or os.environ.get("LABSCRIBE_MODEL") or "deepseek-flash"

    image_data_urls: dict[str, str] = {}
    skipped_images: list[str] = []
    if args.attach_images and not text_only:
        image_data_urls, skipped_images = _select_images(
            timeline, media_root=media_root, limit=args.max_images
        )
    elif args.attach_images and text_only:
        print(
            "note: 纯文本上游（deepseek/--text-only）不会附带图像，已改用结构化摘要",
            file=sys.stderr,
        )
    messages = build_messages(
        timeline,
        image_data_urls=image_data_urls,
        text_only=text_only,
        image_detail=args.image_detail,
        capture_context=_capture_context(settings),
    )

    usage: dict[str, Any] | None = None
    if provider_name == "mock":
        report = render_fallback_report(timeline)
        effective_model = "offline-template"
    elif provider_name in {"openai", "deepseek"}:
        api_key = os.environ.get("LABSCRIBE_API_KEY", "")
        if not api_key:
            raise ValueError(
                "LABSCRIBE_API_KEY is required for the openai/deepseek provider "
                "(可在 .env 里写 LABSCRIBE_API_KEY=...)"
            )
        extra: dict[str, Any] = {}
        thinking = os.environ.get("LABSCRIBE_THINKING", "disabled").strip().lower()
        if thinking in {"enabled", "disabled"}:
            extra["thinking"] = {"type": thinking}
        effort = os.environ.get("LABSCRIBE_REASONING_EFFORT", "").strip().lower()
        if effort in {"low", "high", "max"}:
            extra["reasoning_effort"] = effort
        masked = f"…{api_key[-4:]}" if len(api_key) > 8 else "…"
        print(
            f"provider={provider_name} base_url={base_url} model={model} "
            f"auth=APIKey{masked}（不使用账户登录凭证）",
            file=sys.stderr,
        )
        provider = OpenAICompatibleProvider(
            base_url=base_url,
            api_key=api_key,
            model=model,
            extra_payload=extra,
        )
        report = provider.complete(messages)
        effective_model = model
        usage = provider.last_usage
    else:
        raise ValueError(f"unsupported provider: {provider_name}")

    metadata = _report_metadata(
        timeline,
        provider=provider_name,
        model=effective_model,
        prompt_version=settings.report.prompt_version,
        attached_image_count=len(image_data_urls),
        text_only=text_only,
        usage=usage,
    )
    _write_report_bundle(
        timeline=timeline,
        report_markdown=report,
        messages=messages,
        output_dir=output_dir,
        metadata=metadata,
    )
    if skipped_images:
        print(f"skipped missing images: {len(skipped_images)}", file=sys.stderr)
    print(f"report: {output_dir / 'report.md'}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    options = PipelineOptions(
        source=args.source,
        output_root=args.output_root,
        session_id=args.session_id or "",
        title=args.title or "",
        operator=args.operator,
        provider=args.provider,
        model=args.model or "",
        base_url=args.base_url or "",
        capture_mode="reuse" if args.capture_dir else args.capture_mode,
        capture_dir=args.capture_dir or "",
        config=args.config,
        board=args.board,
        remote_dir=args.remote_dir,
        asr_path=args.asr or "",
        audio_offset=args.audio_offset,
        whisper_model=args.whisper_model,
        language=args.language,
        duration=args.duration,
        max_images=args.max_images,
        image_detail=args.image_detail,
    )
    pipeline = VideoPipeline(options, echo=True)
    pipeline.run()
    print(f"session: {options.session_dir}")
    print(f"scientific report: {options.session_dir / 'report' / 'scientific.md'}")
    print(f"evidence review: {options.session_dir / 'review.html'}")
    return 0


def cmd_resume(args: argparse.Namespace) -> int:
    session_dir = Path(args.session_dir)
    options = PipelineOptions.load(session_dir)
    pipeline = VideoPipeline(options, echo=True)
    pipeline.run(resume=True)
    print(f"session: {options.session_dir}")
    print(f"scientific report: {options.session_dir / 'report' / 'scientific.md'}")
    print(f"evidence review: {options.session_dir / 'review.html'}")
    return 0


def cmd_console(args: argparse.Namespace) -> int:
    from .console import serve_console

    serve_console(
        host=args.host,
        port=args.port,
        output_root=Path(args.output_root),
        video_dir=Path(args.video_dir),
        board=args.board,
        remote_dir=args.remote_dir,
        config=args.config,
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="labscribe",
        description="Multimodal lab recording and report generation",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    demo_parser = subparsers.add_parser("demo", help="generate an offline demo bundle")
    demo_parser.add_argument("--config", help="TOML configuration path")
    demo_parser.add_argument("--out", default="artifacts/demo", help="output directory")
    demo_parser.set_defaults(handler=cmd_demo)

    validate_parser = subparsers.add_parser("validate", help="validate runtime configuration")
    validate_parser.add_argument("--config", help="TOML configuration path")
    validate_parser.set_defaults(handler=cmd_validate)

    report_parser = subparsers.add_parser("build-report", help="build a report from a timeline")
    report_parser.add_argument("--timeline", required=True, help="timeline JSON path")
    report_parser.add_argument("--out", default="artifacts/report", help="output directory")
    report_parser.add_argument("--config", help="TOML configuration path")
    report_parser.add_argument("--provider", choices=["mock", "openai", "deepseek"])
    report_parser.add_argument("--model")
    report_parser.add_argument("--base-url")
    report_parser.add_argument("--attach-images", action="store_true")
    report_parser.add_argument("--max-images", type=int, default=12)
    report_parser.add_argument("--media-root", help="base directory for relative frame paths")
    report_parser.add_argument(
        "--text-only",
        action="store_true",
        help="不发送图像，仅用结构化摘要生成报告（纯文本模型 / 省钱模式）",
    )
    report_parser.add_argument(
        "--image-detail",
        choices=["low", "high", "auto"],
        default="high",
        help="图片精细度：high 用于读仪器小字",
    )
    report_parser.set_defaults(handler=cmd_build_report)

    run_parser = subparsers.add_parser("run", help="run the complete Stage-A video pipeline")
    run_parser.add_argument("--source", required=True, help="local experiment video")
    run_parser.add_argument("--output-root", default="artifacts/console")
    run_parser.add_argument("--session-id")
    run_parser.add_argument("--title")
    run_parser.add_argument("--operator", default="local")
    run_parser.add_argument("--provider", choices=["mock", "deepseek", "openai"], default="mock")
    run_parser.add_argument("--model")
    run_parser.add_argument("--base-url")
    run_parser.add_argument("--capture-mode", choices=["local", "board"], default="board")
    run_parser.add_argument(
        "--capture-dir",
        help="reuse an existing capture session instead of running capture again",
    )
    run_parser.add_argument("--config", default="configs/board_video.toml")
    run_parser.add_argument("--board", default="sunrise@10.42.0.111")
    run_parser.add_argument("--remote-dir", default="labscribe")
    run_parser.add_argument("--asr", help="reuse an existing Whisper/normalized ASR JSON")
    run_parser.add_argument("--audio-offset", type=float, default=0.0)
    run_parser.add_argument("--whisper-model", default="small")
    run_parser.add_argument("--language", default="zh")
    run_parser.add_argument("--duration", type=float, default=0.0)
    run_parser.add_argument("--max-images", type=int, default=0)
    run_parser.add_argument("--image-detail", choices=["low", "high", "auto"], default="high")
    run_parser.set_defaults(handler=cmd_run)

    resume_parser = subparsers.add_parser("resume", help="resume a failed or partial session")
    resume_parser.add_argument("--session-dir", required=True)
    resume_parser.set_defaults(handler=cmd_resume)

    console_parser = subparsers.add_parser("console", help="open the local Stage-A console")
    console_parser.add_argument("--host", default="127.0.0.1")
    console_parser.add_argument("--port", type=int, default=8765)
    console_parser.add_argument("--video-dir", default="data/videos")
    console_parser.add_argument("--output-root", default="artifacts/console")
    console_parser.add_argument("--board", default="sunrise@10.42.0.111")
    console_parser.add_argument("--remote-dir", default="labscribe")
    console_parser.add_argument("--config", default="configs/board_video.toml")
    console_parser.set_defaults(handler=cmd_console)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    configure_runtime()
    _load_dotenv(ROOT / ".env")
    try:
        if getattr(args, "max_images", 1) < (0 if hasattr(args,"capture_mode") else 1):
            raise ValueError("--max-images must be >= 1")
        return int(args.handler(args))
    except (ConfigError, ContractError, ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

