from __future__ import annotations

import argparse
import json
import statistics
import subprocess
import time
from collections import deque
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from labscribe.capture import AdaptiveSampler
from labscribe.capture.devices import resolve_index
from labscribe.capture.triggers import pop_trigger_markers
from labscribe.capture.vision import (
    crop_rois,
    open_video,
    video_fps,
    dot_pattern_ratio,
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
from labscribe.compat import UTC
from labscribe.config import CameraConfig, Settings
from labscribe.models import FrameRecord


DOT_WARN_RATIO = 0.02


def _append_jsonl(path: Path, payload: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, ensure_ascii=False) + "\n")


def _reset_uvc() -> None:
    """重载 uvcvideo：双机位反复开关后，第二次会话常常起不来流，重载驱动可恢复。"""
    for cmd in (
        ["sudo", "-n", "modprobe", "-r", "uvcvideo"],
        ["sleep", "2"],
        ["sudo", "-n", "modprobe", "uvcvideo"],
        ["sleep", "3"],
    ):
        try:
            subprocess.run(cmd, check=False, timeout=20, capture_output=True)
        except (OSError, subprocess.TimeoutExpired):
            print(f"warn: reset step failed: {' '.join(cmd)}", flush=True)
            return


def _resolve_index(camera_config: CameraConfig, events: dict[str, list[str]]) -> int:
    """配置写 match 时按 USB 路径实时解析 /dev/videoN；失败回退到 index。"""
    if not camera_config.match:
        return camera_config.index
    resolved = resolve_index(camera_config.match)
    if resolved is None:
        events.setdefault(camera_config.name, []).append("match_fallback")
        print(
            f"warn: camera {camera_config.name} 未匹配到 USB 路径 {camera_config.match}，"
            f"回退到 index={camera_config.index}",
            flush=True,
        )
        return camera_config.index
    print(f"camera {camera_config.name}: match {camera_config.match} -> video{resolved}", flush=True)
    return resolved


def _open_with_retry(camera_config: CameraConfig, settings: Settings) -> Any:
    """打开并预热；失败就等 2 秒再试一次。"""
    last_error: Exception | None = None
    for attempt in range(2):
        handle = open_camera(
            camera_config.index,
            camera_config.width,
            camera_config.height,
            camera_config.fps,
        )
        try:
            warm_up_camera(handle, settings.capture.warmup_frames)
            drain_camera(handle, settings.capture.drain_reads)
            return handle
        except RuntimeError as exc:  # 预热失败：多半是上一轮会话残留
            last_error = exc
            print(f"warn: camera {camera_config.name} warm-up failed (attempt {attempt + 1})", flush=True)
            handle.release()
            time.sleep(2)
    raise RuntimeError(f"camera {camera_config.name} unavailable: {last_error}")


def _read_with_recovery(
    camera_config: CameraConfig,
    handle: Any,
    settings: Settings,
    events: dict[str, list[str]],
) -> tuple[Any, Any | None]:
    """读帧失败时先重试，再重开设备；仍失败就放弃该机位，别拖垮整段采集。"""
    for _ in range(3):
        try:
            return handle, read_frame(handle)
        except RuntimeError:
            continue
    events.setdefault(camera_config.name, []).append("reopen")
    try:
        handle.release()
    except Exception:  # noqa: BLE001 - 设备已经异常，忽略释放错误
        pass
    try:
        fresh = open_camera(
            camera_config.index,
            camera_config.width,
            camera_config.height,
            camera_config.fps,
        )
        warm_up_camera(fresh, max(5, settings.capture.warmup_frames // 3))
        drain_camera(fresh, settings.capture.drain_reads)
        return fresh, read_frame(fresh)
    except Exception:  # noqa: BLE001 - UVC 掉线时任何异常都算失效
        events.setdefault(camera_config.name, []).append("uvc_reset")
        _reset_uvc()
        try:
            fresh = open_camera(
                camera_config.index,
                camera_config.width,
                camera_config.height,
                camera_config.fps,
            )
            warm_up_camera(fresh, max(5, settings.capture.warmup_frames // 3))
            drain_camera(fresh, settings.capture.drain_reads)
            return fresh, read_frame(fresh)
        except Exception:  # noqa: BLE001
            events.setdefault(camera_config.name, []).append("lost")
            return None, None


def _percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return ordered[index]


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Capture adaptive keyframes on RDK S100 (single or dual camera)"
    )
    parser.add_argument("--config", required=True, help="TOML configuration path")
    parser.add_argument("--out", required=True, help="session output directory")
    parser.add_argument("--duration", type=float, default=0.0, help="seconds; 0 means until Ctrl+C")
    parser.add_argument(
        "--trigger-dir",
        default="runtime/triggers",
        help="trigger marker directory",
    )
    parser.add_argument("--jpeg-quality", type=int, default=92)
    parser.add_argument(
        "--trace-motion",
        action="store_true",
        help="每帧都把 motion/sharpness 写进 motion.jsonl（用于阈值标定与曲线复盘）",
    )
    parser.add_argument(
        "--source",
        help="用视频文件替代摄像头（板端跑离线回放，例如 --source data/videos/test.mp4）",
    )
    parser.add_argument(
        "--reset-cameras",
        action="store_true",
        help="采集前重载 uvcvideo（双机位连续跑多次时，驱动会残留坏状态）",
    )
    return parser


def _run_video_source(
    args: argparse.Namespace,
    settings: Settings,
    source: Path,
) -> int:
    """把视频文件当采集源：板端解码、抽帧、写证据，时间轴用帧号/帧率换算。"""
    output_dir = Path(args.out)
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames_path = output_dir / "frames.jsonl"
    motion_path = output_dir / "motion.jsonl"
    camera = settings.capture.active_cameras()[0]

    capture = open_video(source)
    fps = video_fps(capture, float(camera.fps))
    sampler = AdaptiveSampler(
        baseline_interval_s=settings.capture.baseline_interval_s,
        burst_interval_s=settings.capture.burst_interval_s,
        motion_threshold=settings.capture.motion_threshold,
        blur_threshold=settings.capture.blur_threshold,
        motion_hold_s=settings.capture.motion_hold_s,
        interrupt_on_motion=settings.capture.interrupt_on_motion,
    )
    base_blur = settings.capture.blur_threshold
    recent_sharpness: deque[float] = deque(maxlen=60)
    motions: list[float] = []
    dots: list[float] = []
    reason_counts: dict[str, int] = {}
    saved = 0
    index = 0
    started_at = datetime.now(UTC).isoformat()
    (output_dir / "session.json").write_text(
        json.dumps(
            {
                "started_at": started_at,
                "source": "video",
                "source_path": str(source),
                "video_fps": fps,
                "host": __import__("socket").gethostname(),
                "cameras": [{"name": camera.name, "index": camera.index}],
                "baseline_interval_s": settings.capture.baseline_interval_s,
                "burst_interval_s": settings.capture.burst_interval_s,
                "motion_threshold": settings.capture.motion_threshold,
                "motion_pixel_delta": settings.capture.motion_pixel_delta,
                "experiment_title": settings.experiment.title,
                "operator": settings.experiment.operator,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    previous_gray = None
    try:
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            index += 1
            elapsed_s = index / fps
            if args.duration > 0 and elapsed_s > args.duration:
                break
            gray = gray_thumbnail(frame)
            motion = 0.0 if previous_gray is None else motion_score(
                previous_gray, gray, pixel_delta=settings.capture.motion_pixel_delta
            )
            sharpness = laplacian_sharpness(gray)
            previous_gray = gray
            dot_ratio = dot_pattern_ratio(frame)
            motions.append(motion)
            dots.append(dot_ratio)
            recent_sharpness.append(sharpness)
            if len(recent_sharpness) >= 15:
                sampler.blur_threshold = max(base_blur, 0.25 * statistics.median(recent_sharpness))
            decision = sampler.decide(elapsed_s, motion=motion, sharpness=sharpness)
            reason_counts[decision.reason] = reason_counts.get(decision.reason, 0) + 1
            if args.trace_motion:
                _append_jsonl(
                    motion_path,
                    {
                        "timestamp_s": round(elapsed_s, 3),
                        "motion": round(motion, 5),
                        "sharpness": round(sharpness, 2),
                        "dot_ratio": round(dot_ratio, 4),
                        "blur_threshold": round(sampler.blur_threshold, 1),
                        "capture": decision.capture,
                        "reason": decision.reason,
                    },
                )
            if not decision.capture:
                continue
            wallclock = datetime.now(UTC)
            filename = timestamped_frame_name(elapsed_s, wallclock)
            frame_path = frames_dir / filename
            save_frame(frame, frame_path, quality=args.jpeg_quality)
            roi_paths: list[str] = []
            for roi_name, crop in crop_rois(frame, camera.rois).items():
                roi_path = frames_dir / f"{frame_path.stem}__{roi_name}.jpg"
                save_frame(crop, roi_path, quality=args.jpeg_quality)
                roi_paths.append(roi_path.relative_to(output_dir).as_posix())
            record = FrameRecord(
                timestamp_s=elapsed_s,
                path=frame_path.relative_to(output_dir).as_posix(),
                camera=camera.name,
                sharpness=sharpness,
                motion=motion,
                critical=False,
                rois=tuple(roi_paths),
                capture_reason=decision.reason,
            )
            _append_jsonl(frames_path, record.to_dict())
            saved += 1
    finally:
        capture.release()

    summary = {
        "started_at": started_at,
        "source": "video",
        "source_path": str(source),
        "host": __import__("socket").gethostname(),
        "video_fps": fps,
        "frames_read": index,
        "keyframes_saved": saved,
        "reasons": reason_counts,
        "motion_mean": round(sum(motions) / len(motions), 5) if motions else 0.0,
        "motion_p95": round(_percentile(motions, 0.95), 5),
        "motion_max": round(max(motions), 5) if motions else 0.0,
        "dot_ratio_mean": round(sum(dots) / len(dots), 4) if dots else 0.0,
    }
    (output_dir / "capture_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False))
    print(f"saved {saved} keyframes to {output_dir}（视频回放，板端处理）")
    return 0


def run(args: argparse.Namespace) -> int:
    settings = Settings.load(args.config)
    if getattr(args, "source", None):
        return _run_video_source(args, settings, Path(args.source))
    output_dir = Path(args.out)
    frames_dir = output_dir / "frames"
    frames_dir.mkdir(parents=True, exist_ok=True)
    frames_path = output_dir / "frames.jsonl"
    motion_path = output_dir / "motion.jsonl"
    trigger_dir = Path(args.trigger_dir)

    camera_configs: tuple[CameraConfig, ...] = settings.capture.active_cameras()
    sampler = AdaptiveSampler(
        baseline_interval_s=settings.capture.baseline_interval_s,
        burst_interval_s=settings.capture.burst_interval_s,
        motion_threshold=settings.capture.motion_threshold,
        blur_threshold=settings.capture.blur_threshold,
        motion_hold_s=settings.capture.motion_hold_s,
        interrupt_on_motion=settings.capture.interrupt_on_motion,
    )
    base_blur_threshold = settings.capture.blur_threshold

    camera_events: dict[str, list[str]] = {}
    if args.reset_cameras:
        print("resetting uvcvideo before capture ...", flush=True)
        _reset_uvc()
    cameras: list[tuple[CameraConfig, Any]] = []
    resolved_indices: dict[str, int] = {}
    for camera_config in camera_configs:
        index = _resolve_index(camera_config, camera_events)
        if index != camera_config.index:
            camera_config = replace(camera_config, index=index)
        try:
            handle = _open_with_retry(camera_config, settings)
        except RuntimeError as exc:
            print(f"warn: camera {camera_config.name} 打不开，跳过：{exc}", flush=True)
            camera_events.setdefault(camera_config.name, []).append("open_failed")
            continue
        resolved_indices[camera_config.name] = index
        cameras.append((camera_config, handle))
    if not cameras:
        print("error: 没有可用机位（检查 USB 连接、或先跑 scripts/find_cameras.py）", flush=True)
        return 2
    active_names = {cfg.name for cfg, _ in cameras}

    motions: list[float] = []
    dot_values: list[float] = []
    dot_rounds = 0
    per_camera_motion: dict[str, list[float]] = {name: [] for name in active_names}
    recent_sharpness: deque[float] = deque(maxlen=60)
    saved_count = 0
    read_rounds = 0
    reason_counts: dict[str, int] = {}
    try:
        started_monotonic = time.monotonic()
        started_at = datetime.now(UTC).isoformat()
        previous_gray: dict[str, Any] = {}
        session_path = output_dir / "session.json"
        session_path.write_text(
            json.dumps(
                {
                    "started_at": started_at,
                    "resolved_camera_index": resolved_indices,
            "cameras": [
                        {
                            "name": cfg.name,
                            "index": cfg.index,
                            "resolution": [cfg.width, cfg.height],
                            "fps": cfg.fps,
                            "rois": [roi.name for roi in cfg.rois],
                        }
                        for cfg, _ in cameras
                    ],
                    "warmup_frames": settings.capture.warmup_frames,
                    "baseline_interval_s": settings.capture.baseline_interval_s,
                    "burst_interval_s": settings.capture.burst_interval_s,
                    "motion_threshold": settings.capture.motion_threshold,
                    "blur_threshold": settings.capture.blur_threshold,
                    "motion_pixel_delta": settings.capture.motion_pixel_delta,
                    "motion_hold_s": settings.capture.motion_hold_s,
                    "interrupt_on_motion": settings.capture.interrupt_on_motion,
                    "experiment_title": settings.experiment.title,
                    "operator": settings.experiment.operator,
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
            frames = []
            surviving: list[tuple[CameraConfig, Any]] = []
            for camera_config, handle in cameras:
                new_handle, frame = _read_with_recovery(
                    camera_config, handle, settings, camera_events
                )
                if frame is None:
                    print(f"warn: camera {camera_config.name} lost, continuing without it", flush=True)
                    continue
                surviving.append((camera_config, new_handle))
                frames.append((camera_config, frame))
            cameras = surviving
            if not frames:
                print("error: all cameras lost", flush=True)
                return 2
            read_rounds += 1
            elapsed_s = time.monotonic() - started_monotonic

            camera_motion: dict[str, float] = {}
            camera_sharpness: dict[str, float] = {}
            camera_dots: dict[str, float] = {}
            for camera_config, frame in frames:
                gray = gray_thumbnail(frame)
                previous = previous_gray.get(camera_config.name)
                camera_motion[camera_config.name] = (
                    0.0
                    if previous is None
                    else motion_score(
                        previous, gray, pixel_delta=settings.capture.motion_pixel_delta
                    )
                )
                camera_sharpness[camera_config.name] = laplacian_sharpness(gray)
                camera_dots[camera_config.name] = dot_pattern_ratio(frame)
                previous_gray[camera_config.name] = gray

            # 任一机位看到变化就升频；任一机位足够清晰就算可用
            dot_ratio = max(camera_dots.values())
            dot_rounds += 1 if dot_ratio > DOT_WARN_RATIO else 0
            dot_values.append(dot_ratio)
            motion = max(camera_motion.values())
            sharpness = max(camera_sharpness.values())
            motions.append(motion)
            for name, value in camera_motion.items():
                per_camera_motion[name].append(value)

            recent_sharpness.append(sharpness)
            if len(recent_sharpness) >= 15:
                # 相对本场景的清晰度中位数做自适应：换场景/换布光不用重新拍阈值
                sampler.blur_threshold = max(
                    base_blur_threshold, 0.25 * statistics.median(recent_sharpness)
                )

            triggers = pop_trigger_markers(trigger_dir)
            decision = sampler.decide(
                elapsed_s,
                motion=motion,
                sharpness=sharpness,
                critical=bool(triggers),
            )
            reason_counts[decision.reason] = reason_counts.get(decision.reason, 0) + 1
            if args.trace_motion:
                _append_jsonl(
                    motion_path,
                    {
                        "timestamp_s": round(elapsed_s, 3),
                        "motion": round(motion, 5),
                        "camera_events": camera_events,
            "motion_by_camera": {
                            name: round(value, 5) for name, value in camera_motion.items()
                        },
                        "sharpness": round(sharpness, 2),
                        "dot_ratio": round(dot_ratio, 4),
                        "sharpness_by_camera": {
                            name: round(value, 2) for name, value in camera_sharpness.items()
                        },
                        "blur_threshold": round(sampler.blur_threshold, 1),
                        "capture": decision.capture,
                        "reason": decision.reason,
                    },
                )
            if not decision.capture:
                continue

            wallclock = datetime.now(UTC)
            for camera_config, frame in frames:
                filename = timestamped_frame_name(elapsed_s, wallclock)
                stem = f"{camera_config.name}__{filename}"
                frame_path = frames_dir / stem
                save_frame(frame, frame_path, quality=args.jpeg_quality)
                roi_paths: list[str] = []
                for roi_name, crop in crop_rois(frame, camera_config.rois).items():
                    roi_path = frames_dir / f"{Path(stem).stem}__{roi_name}.jpg"
                    save_frame(crop, roi_path, quality=args.jpeg_quality)
                    roi_paths.append(roi_path.relative_to(output_dir).as_posix())
                record = FrameRecord(
                    timestamp_s=elapsed_s,
                    path=frame_path.relative_to(output_dir).as_posix(),
                    camera=camera_config.name,
                    sharpness=camera_sharpness[camera_config.name],
                    motion=camera_motion[camera_config.name],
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
                        "motion": round(motion, 4),
                        "critical": bool(triggers),
                        "cameras": [cfg.name for cfg, _ in frames],
                    },
                    ensure_ascii=False,
                ),
                flush=True,
            )
        summary = {
            "started_at": started_at,
            "duration_s": round(time.monotonic() - started_monotonic, 2),
            "cameras": [cfg.name for cfg, _ in cameras],
            "rounds_read": read_rounds,
            "keyframes_saved": saved_count,
            "reasons": reason_counts,
            "dot_ratio_mean": round(sum(dot_values) / len(dot_values), 4) if dot_values else 0.0,
            "dot_ratio_max": round(max(dot_values), 4) if dot_values else 0.0,
            "dotted_rounds": dot_rounds,
            "motion_mean": round(sum(motions) / len(motions), 5) if motions else 0.0,
            "motion_p95": round(_percentile(motions, 0.95), 5),
            "motion_max": round(max(motions), 5) if motions else 0.0,
            "motion_by_camera": {
                name: {
                    "mean": round(sum(values) / len(values), 5) if values else 0.0,
                    "p95": round(_percentile(values, 0.95), 5),
                    "max": round(max(values), 5) if values else 0.0,
                }
                for name, values in per_camera_motion.items()
            },
        }
        (output_dir / "capture_summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if dot_rounds:
            print(
                f"warn: {dot_rounds} 轮画面出现 IR 点阵（占比均值 "
                f"{summary['dot_ratio_mean']:.3f}），彩色画质受影响；"
                "可物理遮挡 RealSense 的 IR 投影窗口，或用 librealsense 关闭 emitter",
                flush=True,
            )
        print(json.dumps(summary, ensure_ascii=False))
        print(f"saved {saved_count} keyframes to {output_dir}")
        return 0
    except KeyboardInterrupt:
        print("capture stopped by user")
        return 0
    finally:
        for _, handle in cameras:
            handle.release()


def main() -> int:
    return run(_build_parser().parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
