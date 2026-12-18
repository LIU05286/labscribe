from __future__ import annotations

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # RDK S100 板端为 Python 3.10
    import tomli as tomllib  # type: ignore[no-redef]

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


class ConfigError(ValueError):
    """Raised when a runtime configuration is invalid."""


@dataclass(frozen=True)
class ExperimentConfig:
    title: str = "Multimodal lab report assistant"
    operator: str = ""


@dataclass(frozen=True)
class ROIConfig:
    name: str
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class CameraConfig:
    name: str = "main"
    index: int = 0
    match: str = ""   # 按 USB 路径片段定位，如 "4-2"；优先于 index
    width: int = 1920
    height: int = 1080
    fps: int = 30
    rois: tuple[ROIConfig, ...] = ()


@dataclass(frozen=True)
class CaptureConfig:
    camera_index: int = 0
    width: int = 1920
    height: int = 1080
    fps: int = 30
    warmup_frames: int = 30
    drain_reads: int = 3
    baseline_interval_s: float = 3.0
    burst_interval_s: float = 0.25
    motion_threshold: float = 0.08
    blur_threshold: float = 80.0
    motion_hold_s: float = 0.8
    motion_pixel_delta: int = 18
    interrupt_on_motion: bool = True
    rois: tuple[ROIConfig, ...] = ()
    cameras: tuple[CameraConfig, ...] = ()

    def active_cameras(self) -> tuple[CameraConfig, ...]:
        """多机位优先；否则把单机位字段包装成一个名为 main 的相机。"""
        if self.cameras:
            return self.cameras
        return (
            CameraConfig(
                name="main",
                index=self.camera_index,
                width=self.width,
                height=self.height,
                fps=self.fps,
                rois=self.rois,
            ),
        )


@dataclass(frozen=True)
class ReportConfig:
    provider: str = "mock"
    model: str = "qwen-vl-max"
    base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    asr_provider: str = "whisper"
    prompt_version: str = "v1"


@dataclass(frozen=True)
class Settings:
    experiment: ExperimentConfig = field(default_factory=ExperimentConfig)
    capture: CaptureConfig = field(default_factory=CaptureConfig)
    report: ReportConfig = field(default_factory=ReportConfig)

    @classmethod
    def load(cls, path: str | Path | None = None) -> Settings:
        if path is None:
            settings = cls()
            settings.validate()
            return settings
        config_path = Path(path)
        if not config_path.is_file():
            raise ConfigError(f"config file not found: {config_path}")
        try:
            data = tomllib.loads(config_path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"invalid TOML: {exc}") from exc
        settings = cls(
            experiment=_parse_experiment(data.get("experiment", {})),
            capture=_parse_capture(data.get("capture", {})),
            report=_parse_report(data.get("report", {})),
        )
        settings.validate()
        return settings

    def validate(self) -> None:
        capture = self.capture
        if capture.camera_index < 0:
            raise ConfigError("capture.camera_index must be >= 0")
        if capture.width <= 0 or capture.height <= 0 or capture.fps <= 0:
            raise ConfigError("capture dimensions and fps must be positive")
        if capture.warmup_frames < 0 or capture.drain_reads < 0:
            raise ConfigError("capture warmup and drain counts must be >= 0")
        if capture.baseline_interval_s <= 0 or capture.burst_interval_s <= 0:
            raise ConfigError("capture intervals must be positive")
        if capture.burst_interval_s > capture.baseline_interval_s:
            raise ConfigError("capture.burst_interval_s must be <= baseline_interval_s")
        if capture.motion_threshold < 0 or capture.blur_threshold < 0:
            raise ConfigError("capture thresholds must be >= 0")
        if capture.motion_hold_s < 0:
            raise ConfigError("capture.motion_hold_s must be >= 0")
        for roi in capture.rois:
            _validate_roi(roi, "capture.roi")
        names: set[str] = set()
        for camera in capture.active_cameras():
            _validate_camera(camera)
            if camera.name in names:
                raise ConfigError(f"duplicate capture camera name: {camera.name}")
            names.add(camera.name)
            for roi in camera.rois:
                _validate_roi(roi, f"capture.cameras[{camera.name}].roi")
        if self.report.provider not in {"mock", "openai", "deepseek"}:
            raise ConfigError("report.provider must be 'mock', 'openai' or 'deepseek'")
        if not self.report.model.strip():
            raise ConfigError("report.model must not be empty")


def _table(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ConfigError(f"{name} must be a TOML table")
    return value


def _integer(table: dict[str, Any], key: str, default: int, name: str) -> int:
    value = table.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int):
        raise ConfigError(f"{name}.{key} must be an integer")
    return value


def _number(table: dict[str, Any], key: str, default: float, name: str) -> float:
    value = table.get(key, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ConfigError(f"{name}.{key} must be a number")
    return float(value)


def _boolean(table: dict[str, Any], key: str, default: bool, name: str) -> bool:
    value = table.get(key, default)
    if not isinstance(value, bool):
        raise ConfigError(f"{name}.{key} must be a boolean")
    return value


def _text(table: dict[str, Any], key: str, default: str, name: str) -> str:
    value = table.get(key, default)
    if not isinstance(value, str):
        raise ConfigError(f"{name}.{key} must be a string")
    return value


def _parse_experiment(value: Any) -> ExperimentConfig:
    table = _table(value, "experiment")
    return ExperimentConfig(
        title=_text(table, "title", ExperimentConfig.title, "experiment"),
        operator=_text(table, "operator", ExperimentConfig.operator, "experiment"),
    )


def _validate_roi(roi: ROIConfig, scope: str) -> None:
    if not roi.name.strip():
        raise ConfigError(f"{scope} name must not be empty")
    if roi.x < 0 or roi.y < 0 or roi.width <= 0 or roi.height <= 0:
        raise ConfigError(f"{scope} has invalid geometry: {roi.name}")


def _validate_camera(camera: CameraConfig) -> None:
    if not camera.name.strip():
        raise ConfigError("capture camera name must not be empty")
    if not camera.match and camera.index < 0:
        raise ConfigError(
            f"capture camera {camera.name}: index must be >= 0（或用 match 指定 USB 路径）"
        )
    if camera.width <= 0 or camera.height <= 0 or camera.fps <= 0:
        raise ConfigError(f"capture camera {camera.name}: dimensions and fps must be positive")


def _parse_capture(value: Any) -> CaptureConfig:
    table = _table(value, "capture")
    rois_value = table.get("roi", [])
    if not isinstance(rois_value, list):
        raise ConfigError("capture.roi must be an array of tables")
    rois = tuple(_parse_roi(item, index) for index, item in enumerate(rois_value))
    return CaptureConfig(
        camera_index=_integer(table, "camera_index", CaptureConfig.camera_index, "capture"),
        width=_integer(table, "width", CaptureConfig.width, "capture"),
        height=_integer(table, "height", CaptureConfig.height, "capture"),
        fps=_integer(table, "fps", CaptureConfig.fps, "capture"),
        warmup_frames=_integer(table, "warmup_frames", CaptureConfig.warmup_frames, "capture"),
        drain_reads=_integer(table, "drain_reads", CaptureConfig.drain_reads, "capture"),
        baseline_interval_s=_number(
            table, "baseline_interval_s", CaptureConfig.baseline_interval_s, "capture"
        ),
        burst_interval_s=_number(
            table, "burst_interval_s", CaptureConfig.burst_interval_s, "capture"
        ),
        motion_threshold=_number(
            table, "motion_threshold", CaptureConfig.motion_threshold, "capture"
        ),
        blur_threshold=_number(table, "blur_threshold", CaptureConfig.blur_threshold, "capture"),
        motion_hold_s=_number(table, "motion_hold_s", CaptureConfig.motion_hold_s, "capture"),
        motion_pixel_delta=_integer(
            table, "motion_pixel_delta", CaptureConfig.motion_pixel_delta, "capture"
        ),
        interrupt_on_motion=_boolean(
            table, "interrupt_on_motion", CaptureConfig.interrupt_on_motion, "capture"
        ),
        rois=rois,
        cameras=_parse_cameras(table.get("cameras", []), rois),
    )


def _parse_cameras(value: Any, default_rois: tuple[ROIConfig, ...]) -> tuple[CameraConfig, ...]:
    if not isinstance(value, list):
        raise ConfigError("capture.cameras must be an array of tables")
    cameras: list[CameraConfig] = []
    for index, item in enumerate(value):
        name = f"capture.cameras[{index}]"
        table = _table(item, name)
        rois_value = table.get("roi", [])
        if not isinstance(rois_value, list):
            raise ConfigError(f"{name}.roi must be an array of tables")
        cameras.append(
            CameraConfig(
                name=_text(table, "name", f"cam{index}", name),
                index=_integer(table, "index", index, name),
                match=_text(table, "match", "", name),
                width=_integer(table, "width", 1920, name),
                height=_integer(table, "height", 1080, name),
                fps=_integer(table, "fps", 30, name),
                rois=tuple(_parse_roi(roi, i) for i, roi in enumerate(rois_value))
                if rois_value
                else default_rois,
            )
        )
    return tuple(cameras)


def _parse_roi(value: Any, index: int) -> ROIConfig:
    name = f"capture.roi[{index}]"
    table = _table(value, name)
    return ROIConfig(
        name=_text(table, "name", "", name),
        x=_integer(table, "x", 0, name),
        y=_integer(table, "y", 0, name),
        width=_integer(table, "width", 0, name),
        height=_integer(table, "height", 0, name),
    )


def _parse_report(value: Any) -> ReportConfig:
    table = _table(value, "report")
    return ReportConfig(
        provider=_text(table, "provider", ReportConfig.provider, "report"),
        model=_text(table, "model", ReportConfig.model, "report"),
        base_url=_text(table, "base_url", ReportConfig.base_url, "report"),
        asr_provider=_text(table, "asr_provider", ReportConfig.asr_provider, "report"),
        prompt_version=_text(table, "prompt_version", ReportConfig.prompt_version, "report"),
    )

