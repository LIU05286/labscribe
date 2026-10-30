from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .config import ConfigError, Settings
from .demo import demo_timeline
from .models import ContractError, FrameRecord, Timeline
from .report import OpenAICompatibleProvider, build_messages, load_image_data_url
from .report.fallback import render_fallback_report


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
    ordered: tuple[FrameRecord, ...] = tuple(
        sorted(timeline.frames, key=lambda frame: (not frame.critical, frame.timestamp_s))
    )
    data_urls: dict[str, str] = {}
    skipped: list[str] = []
    for frame in ordered:
        if len(data_urls) >= limit:
            break
        source = Path(frame.path)
        candidate = source if source.is_absolute() else media_root / source
        if not candidate.is_file():
            skipped.append(frame.path)
            continue
        data_urls[frame.path] = load_image_data_url(candidate)
    return data_urls, skipped


def _report_metadata(
    timeline: Timeline,
    *,
    provider: str,
    model: str,
    prompt_version: str,
    attached_image_count: int,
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

    image_data_urls: dict[str, str] = {}
    skipped_images: list[str] = []
    if args.attach_images:
        image_data_urls, skipped_images = _select_images(
            timeline, media_root=media_root, limit=args.max_images
        )
    messages = build_messages(timeline, image_data_urls=image_data_urls)

    if provider_name == "mock":
        report = render_fallback_report(timeline)
        effective_model = "offline-template"
    elif provider_name == "openai":
        api_key = os.environ.get("LABSCRIBE_API_KEY", "")
        if not api_key:
            raise ValueError("LABSCRIBE_API_KEY is required for the openai provider")
        provider = OpenAICompatibleProvider(
            base_url=base_url,
            api_key=api_key,
            model=model,
        )
        report = provider.complete(messages)
        effective_model = model
    else:
        raise ValueError(f"unsupported provider: {provider_name}")

    metadata = _report_metadata(
        timeline,
        provider=provider_name,
        model=effective_model,
        prompt_version=settings.report.prompt_version,
        attached_image_count=len(image_data_urls),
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
    report_parser.add_argument("--provider", choices=["mock", "openai"])
    report_parser.add_argument("--model")
    report_parser.add_argument("--base-url")
    report_parser.add_argument("--attach-images", action="store_true")
    report_parser.add_argument("--max-images", type=int, default=12)
    report_parser.add_argument("--media-root", help="base directory for relative frame paths")
    report_parser.set_defaults(handler=cmd_build_report)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if getattr(args, "max_images", 1) < 1:
            raise ValueError("--max-images must be >= 1")
        return int(args.handler(args))
    except (ConfigError, ContractError, ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

