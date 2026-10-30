from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from labscribe.capture import AdaptiveSampler
from labscribe.capture.triggers import pop_trigger_markers
from labscribe.capture.vision import (
    crop_rois,
    drain_camera,
    gray_thumbnail,
    laplacian_sharpness,
    motion_score,
    open_camera,
    read_frame,
    save_frame,
    timestamped_frame_name,
    warm_up_camera,
)
from labscribe.config import Settings
from labscribe.models import FrameRecord


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Capture adaptive keyframes on Orange Pi")
    parser.add_argument("--config", required=True, help="TOML configuration path")
    parser.add_argument("--out", required=True, help="session output directory")
    parser.add_argument("--duration", type=float, default=0.0, help="seconds; 0 means until Ctrl+C")
    parser.add_argument(
        "--trigger-dir",
        default="runtime/triggers",
        help="trigger marker directory",
    )
    parser.add_argument("--jpeg-quality", type=int, default=92)
    return parser


def run(args: argparse.Namespace) -> int:
    settings = Settings.load(args.config)
    output_dir = Path(args.out)
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames_path = output_dir / "frames.jsonl"
    trigger_dir = Path(args.trigger_dir)
    sampler = AdaptiveSampler(
        baseline_interval_s=settings.capture.baseline_interval_s,
        burst_interval_s=settings.capture.burst_interval_s,
        motion_threshold=settings.capture.motion_threshold,
        blur_threshold=settings.capture.blur_threshold,
    )
    camera = open_camera(
        settings.capture.camera_index,
        settings.capture.width,
        settings.capture.height,
        settings.capture.fps,
    )
    try:
        warm_up_camera(camera, settings.capture.warmup_frames)
        drain_camera(camera, settings.capture.drain_reads)
        started_monotonic = time.monotonic()
        started_at = datetime.now(UTC).isoformat()
        previous_gray = None
        saved_count = 0
        session_path = output_dir / "session.json"
        session_path.write_text(
            json.dumps(
                {
                    "started_at": started_at,
                    "camera_index": settings.capture.camera_index,
                    "resolution": [settings.capture.width, settings.capture.height],
                    "fps": settings.capture.fps,
                    "warmup_frames": settings.capture.warmup_frames,
                    "baseline_interval_s": settings.capture.baseline_interval_s,
                    "burst_interval_s": settings.capture.burst_interval_s,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        while True:
            if args.duration > 0 and time.monotonic() - started_monotonic >= args.duration:
                break
            frame = read_frame(camera)
            elapsed_s = time.monotonic() - started_monotonic
            gray = gray_thumbnail(frame)
            motion = 0.0 if previous_gray is None else motion_score(previous_gray, gray)
            sharpness = laplacian_sharpness(gray)
            previous_gray = gray
            triggers = pop_trigger_markers(trigger_dir)
            decision = sampler.decide(
                elapsed_s,
                motion=motion,
                sharpness=sharpness,
                critical=bool(triggers),
            )
            if not decision.capture:
                continue
            wallclock = datetime.now(UTC)
            filename = timestamped_frame_name(elapsed_s, wallclock)
            frame_path = frames_dir / filename
            save_frame(frame, frame_path, quality=args.jpeg_quality)
            roi_paths: list[str] = []
            for roi_name, crop in crop_rois(frame, settings.capture.rois).items():
                roi_filename = f"{frame_path.stem}__{roi_name}.jpg"
                roi_path = frames_dir / roi_filename
                save_frame(crop, roi_path, quality=args.jpeg_quality)
                roi_paths.append(roi_path.relative_to(output_dir).as_posix())
            record = FrameRecord(
                timestamp_s=elapsed_s,
                path=frame_path.relative_to(output_dir).as_posix(),
                sharpness=sharpness,
                motion=motion,
                critical=bool(triggers),
                rois=tuple(roi_paths),
                capture_reason=decision.reason,
            )
            _append_jsonl(frames_path, record.to_dict())
            saved_count += 1
            print(
                json.dumps(
                    {
                        "timestamp_s": round(elapsed_s, 3),
                        "reason": decision.reason,
                        "critical": record.critical,
                        "frame": record.path,
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
        print(f"saved {saved_count} keyframes to {output_dir}")
        return 0
    except KeyboardInterrupt:
        print("capture stopped by user")
        return 0
    finally:
        camera.release()


def main() -> int:
    return run(_build_parser().parse_args())


if __name__ == "__main__":
    raise SystemExit(main())

