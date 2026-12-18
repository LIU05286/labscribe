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


def open_video(path: str | Path) -> Any:
    """把视频文件当成"摄像头"：返回 cv2.VideoCapture 和它的原生 fps。"""
    cv2 = _cv2()
    capture = cv2.VideoCapture(str(path))
    if not capture.isOpened():
        capture.release()
        raise RuntimeError(f"unable to open video: {path}")
    return capture


def video_fps(capture: Any, default: float = 30.0) -> float:
    cv2 = _cv2()
    fps = float(capture.get(cv2.CAP_PROP_FPS) or 0.0)
    return fps if fps > 0 else default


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


def motion_score(
    previous_gray: Any,
    current_gray: Any,
    *,
    pixel_delta: int = 18,
    blur: int = 9,
) -> float:
    """画面变化比例：先高斯去噪，再统计灰度差超过 pixel_delta 的像素占比。

    相比"平均绝对差 / 255"，这个指标对自动曝光的整体漂移不敏感，只对
    局部真实变化（手、器皿、液面）有反应，数值也直观：0.05 表示 5% 像素在动。
    """
    cv2 = _cv2()
    if previous_gray.shape != current_gray.shape:
        current_gray = cv2.resize(current_gray, (previous_gray.shape[1], previous_gray.shape[0]))
    if blur and blur >= 3:
        kernel = (int(blur) | 1, int(blur) | 1)
        previous_blurred = cv2.GaussianBlur(previous_gray, kernel, 0)
        current_blurred = cv2.GaussianBlur(current_gray, kernel, 0)
    else:
        previous_blurred, current_blurred = previous_gray, current_gray
    difference = cv2.absdiff(previous_blurred, current_blurred)
    _, mask = cv2.threshold(difference, int(pixel_delta), 255, cv2.THRESH_BINARY)
    return float(cv2.countNonZero(mask)) / float(mask.size)


def dot_pattern_ratio(frame: Any, *, width: int = 320, threshold: int = 22) -> float:
    """估算画面里"紫红色点阵"的像素占比。

    RealSense 的 IR 投影器在部分会话里会漏进彩色流，画面布满紫红色小点。
    点阵像素满足 (R+B)/2 - G > threshold，干净画面通常 < 0.005，点阵画面约 0.05。
    """
    cv2 = _cv2()
    height, current_width = frame.shape[:2]
    if current_width > width:
        scale = width / current_width
        frame = cv2.resize(frame, (width, max(1, int(height * scale))))
    blue, green, red = cv2.split(frame.astype("float32"))
    magenta = ((red + blue) / 2.0 - green) > threshold
    return float(magenta.mean())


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

