from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class ContractError(ValueError):
    """Raised when a timeline payload violates the shared contract."""


def _mapping(value: Any, name: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ContractError(f"{name} must be an object")
    return value


def _reject_unknown(data: dict[str, Any], allowed: set[str], name: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ContractError(f"{name} contains unknown fields: {', '.join(unknown)}")


def _string(value: Any, name: str, *, default: str | None = None) -> str:
    if value is None and default is not None:
        return default
    if not isinstance(value, str):
        raise ContractError(f"{name} must be a string")
    return value


def _number(value: Any, name: str, *, default: float | None = None) -> float:
    if value is None and default is not None:
        return default
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{name} must be a number")
    return float(value)


def _boolean(value: Any, name: str, *, default: bool = False) -> bool:
    if value is None:
        return default
    if not isinstance(value, bool):
        raise ContractError(f"{name} must be a boolean")
    return value


@dataclass(frozen=True)
class ExperimentMeta:
    experiment_id: str
    title: str
    started_at: str = ""
    operator: str = ""

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ExperimentMeta:
        data = _mapping(payload, "meta")
        _reject_unknown(data, {"experiment_id", "title", "started_at", "operator"}, "meta")
        experiment_id = _string(data.get("experiment_id"), "meta.experiment_id")
        title = _string(data.get("title"), "meta.title")
        if not experiment_id.strip():
            raise ContractError("meta.experiment_id must not be empty")
        if not title.strip():
            raise ContractError("meta.title must not be empty")
        return cls(
            experiment_id=experiment_id,
            title=title,
            started_at=_string(data.get("started_at"), "meta.started_at", default=""),
            operator=_string(data.get("operator"), "meta.operator", default=""),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "title": self.title,
            "started_at": self.started_at,
            "operator": self.operator,
        }


@dataclass(frozen=True)
class FrameRecord:
    timestamp_s: float
    path: str
    camera: str = "main"
    sharpness: float = 0.0
    motion: float = 0.0
    critical: bool = False
    rois: tuple[str, ...] = ()
    capture_reason: str = "periodic"

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> FrameRecord:
        data = _mapping(payload, "frame")
        _reject_unknown(
            data,
            {
                "timestamp_s",
                "path",
                "camera",
                "sharpness",
                "motion",
                "critical",
                "rois",
                "capture_reason",
            },
            "frame",
        )
        timestamp_s = _number(data.get("timestamp_s"), "frame.timestamp_s")
        path = _string(data.get("path"), "frame.path")
        if timestamp_s < 0:
            raise ContractError("frame.timestamp_s must be >= 0")
        if not path.strip():
            raise ContractError("frame.path must not be empty")
        rois = data.get("rois", [])
        if not isinstance(rois, list) or any(not isinstance(item, str) for item in rois):
            raise ContractError("frame.rois must be an array of strings")
        return cls(
            timestamp_s=timestamp_s,
            path=path,
            camera=_string(data.get("camera"), "frame.camera", default="main"),
            sharpness=_number(data.get("sharpness"), "frame.sharpness", default=0.0),
            motion=_number(data.get("motion"), "frame.motion", default=0.0),
            critical=_boolean(data.get("critical"), "frame.critical"),
            rois=tuple(rois),
            capture_reason=_string(
                data.get("capture_reason"), "frame.capture_reason", default="periodic"
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp_s": self.timestamp_s,
            "path": self.path,
            "camera": self.camera,
            "sharpness": self.sharpness,
            "motion": self.motion,
            "critical": self.critical,
            "rois": list(self.rois),
            "capture_reason": self.capture_reason,
        }


@dataclass(frozen=True)
class Utterance:
    start_s: float
    end_s: float
    text: str
    critical: bool = False
    source: str = "asr"

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Utterance:
        data = _mapping(payload, "utterance")
        _reject_unknown(
            data, {"start_s", "end_s", "text", "critical", "source"}, "utterance"
        )
        start_s = _number(data.get("start_s"), "utterance.start_s")
        end_s = _number(data.get("end_s"), "utterance.end_s")
        text = _string(data.get("text"), "utterance.text")
        if start_s < 0:
            raise ContractError("utterance.start_s must be >= 0")
        if end_s < start_s:
            raise ContractError("utterance.end_s must be >= start_s")
        if not text.strip():
            raise ContractError("utterance.text must not be empty")
        return cls(
            start_s=start_s,
            end_s=end_s,
            text=text,
            critical=_boolean(data.get("critical"), "utterance.critical"),
            source=_string(data.get("source"), "utterance.source", default="asr"),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "start_s": self.start_s,
            "end_s": self.end_s,
            "text": self.text,
            "critical": self.critical,
            "source": self.source,
        }


@dataclass(frozen=True)
class Timeline:
    meta: ExperimentMeta
    frames: tuple[FrameRecord, ...]
    utterances: tuple[Utterance, ...]

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Timeline:
        data = _mapping(payload, "timeline")
        _reject_unknown(data, {"meta", "frames", "utterances"}, "timeline")
        meta = ExperimentMeta.from_dict(data.get("meta"))
        frames_data = data.get("frames")
        utterances_data = data.get("utterances")
        if not isinstance(frames_data, list):
            raise ContractError("timeline.frames must be an array")
        if not isinstance(utterances_data, list):
            raise ContractError("timeline.utterances must be an array")
        frames = tuple(
            sorted(
                (FrameRecord.from_dict(item) for item in frames_data),
                key=lambda x: x.timestamp_s,
            )
        )
        utterances = tuple(
            sorted((Utterance.from_dict(item) for item in utterances_data), key=lambda x: x.start_s)
        )
        return cls(meta=meta, frames=frames, utterances=utterances)

    @property
    def critical_event_count(self) -> int:
        return sum(frame.critical for frame in self.frames) + sum(
            utterance.critical for utterance in self.utterances
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "meta": self.meta.to_dict(),
            "frames": [frame.to_dict() for frame in self.frames],
            "utterances": [utterance.to_dict() for utterance in self.utterances],
        }

