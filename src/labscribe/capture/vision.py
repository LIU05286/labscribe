from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from ..config import ROIConfig


def _cv2() -> Any:
    try:
        import cv2
    except ImportError as exc:
        raise RuntimeError('camera support requires: pip install -e ".[edge]"') from exc
    return cv2


def open_camera(index: int, width: int, height: int, fps: int) -> Any:
    cv2 = _cv2()
    camera = cv2.VideoCapture(index)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, width)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
    camera.set(cv2.CAP_PROP_FPS, fps)
    camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    if not camera.isOpened():
        camera.release()
        raise RuntimeError(f"unable to open camera index {index}")
    return camera


def warm_up_camera(camera: Any, frames: int) -> None:
    for _ in range(frames):
        ok, _ = camera.read()
        if not ok:
            raise RuntimeError("camera failed during warm-up")


def drain_camera(camera: Any, reads: int) -> None:
    for _ in range(reads):
        camera.read()


def read_frame(camera: Any) -> Any:
    ok, frame = camera.read()
    if not ok:
        raise RuntimeError("camera read failed")
    return frame


def gray_thumbnail(frame: Any, width: int = 320) -> Any:
    cv2 = _cv2()
    height, current_width = frame.shape[:2]
    if current_width > width:
        scale = width / current_width
        frame = cv2.resize(frame, (width, max(1, int(height * scale))))
    return cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)


def motion_score(previous_gray: Any, current_gray: Any) -> float:
    cv2 = _cv2()
    if previous_gray.shape != current_gray.shape:
        current_gray = cv2.resize(current_gray, (previous_gray.shape[1], previous_gray.shape[0]))
    difference = cv2.absdiff(previous_gray, current_gray)
    return float(difference.mean() / 255.0)


def laplacian_sharpness(gray: Any) -> float:
    cv2 = _cv2()
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


def crop_rois(frame: Any, rois: tuple[ROIConfig, ...]) -> dict[str, Any]:
    height, width = frame.shape[:2]
    crops: dict[str, Any] = {}
    for roi in rois:
        left = min(max(roi.x, 0), width)
        top = min(max(roi.y, 0), height)
        right = min(max(roi.x + roi.width, left), width)
        bottom = min(max(roi.y + roi.height, top), height)
        if right > left and bottom > top:
            crops[roi.name] = frame[top:bottom, left:right].copy()
    return crops


def save_frame(frame: Any, path: str | Path, quality: int = 92) -> Path:
    cv2 = _cv2()
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(target), frame, [cv2.IMWRITE_JPEG_QUALITY, quality]):
        raise RuntimeError(f"failed to write frame: {target}")
    return target


def timestamped_frame_name(timestamp_s: float, wallclock: datetime, suffix: str = ".jpg") -> str:
    return f"frame_{timestamp_s:010.3f}s_{wallclock:%Y%m%dT%H%M%S%f}{suffix}"

