from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field


@dataclass(frozen=True)
class SamplingDecision:
    capture: bool
    reason: str
    interval_s: float | None = None


@dataclass
class AdaptiveSampler:
    baseline_interval_s: float = 3.0
    burst_interval_s: float = 0.25
    motion_threshold: float = 0.08
    blur_threshold: float = 80.0
    _next_allowed_s: float = field(default=float("-inf"), init=False, repr=False)

    def __post_init__(self) -> None:
        if self.baseline_interval_s <= 0 or self.burst_interval_s <= 0:
            raise ValueError("sampling intervals must be positive")
        if self.burst_interval_s > self.baseline_interval_s:
            raise ValueError("burst interval must not exceed baseline interval")
        if self.motion_threshold < 0 or self.blur_threshold < 0:
            raise ValueError("sampling thresholds must be >= 0")

    def decide(
        self,
        timestamp_s: float,
        *,
        motion: float = 0.0,
        sharpness: float = 100.0,
        critical: bool = False,
    ) -> SamplingDecision:
        if timestamp_s < 0:
            raise ValueError("timestamp_s must be >= 0")
        if critical:
            self._next_allowed_s = timestamp_s + self.burst_interval_s
            return SamplingDecision(True, "manual_trigger", self.burst_interval_s)
        if sharpness < self.blur_threshold:
            return SamplingDecision(False, "blurred")
        if timestamp_s < self._next_allowed_s:
            return SamplingDecision(False, "cooldown")
        interval = (
            self.burst_interval_s
            if motion >= self.motion_threshold
            else self.baseline_interval_s
        )
        reason = "motion" if interval == self.burst_interval_s else "periodic"
        self._next_allowed_s = timestamp_s + interval
        return SamplingDecision(True, reason, interval)

    def should_capture(
        self,
        timestamp_s: float,
        *,
        motion: float = 0.0,
        sharpness: float = 100.0,
        critical: bool = False,
    ) -> bool:
        return self.decide(
            timestamp_s, motion=motion, sharpness=sharpness, critical=critical
        ).capture


def normalized_frame_difference(previous: Sequence[float], current: Sequence[float]) -> float:
    if len(previous) != len(current):
        raise ValueError("frames must have equal length")
    if not previous:
        return 0.0
    total = sum(
        abs(float(left) - float(right))
        for left, right in zip(previous, current, strict=True)
    )
    return total / (len(previous) * 255.0)

