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
    """平缓期低频、动作期高频的抽帧决策器。

    两个关键行为：
      * ``motion`` 超过 ``motion_threshold`` 时切到 ``burst_interval_s`` 高频连拍；
      * 低频冷却期内一旦出现明显动作（``interrupt_on_motion``），立即打断冷却抓拍，
        避免"挥手两秒、下一次采样却在 3 秒后"的漏检。
    """

    baseline_interval_s: float = 3.0
    burst_interval_s: float = 0.25
    motion_threshold: float = 0.08
    blur_threshold: float = 80.0
    motion_hold_s: float = 0.8
    interrupt_on_motion: bool = True
    _next_allowed_s: float = field(default=float("-inf"), init=False, repr=False)
    _last_capture_s: float = field(default=float("-inf"), init=False, repr=False)
    _last_motion_s: float = field(default=float("-inf"), init=False, repr=False)

    def __post_init__(self) -> None:
        if self.baseline_interval_s <= 0 or self.burst_interval_s <= 0:
            raise ValueError("sampling intervals must be positive")
        if self.burst_interval_s > self.baseline_interval_s:
            raise ValueError("burst interval must not exceed baseline interval")
        if self.motion_threshold < 0 or self.blur_threshold < 0:
            raise ValueError("sampling thresholds must be >= 0")
        if self.motion_hold_s < 0:
            raise ValueError("motion_hold_s must be >= 0")

    def _capture(self, timestamp_s: float, reason: str, interval_s: float) -> SamplingDecision:
        self._next_allowed_s = timestamp_s + interval_s
        self._last_capture_s = timestamp_s
        return SamplingDecision(True, reason, interval_s)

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
            return self._capture(timestamp_s, "manual_trigger", self.burst_interval_s)
        if sharpness < self.blur_threshold:
            return SamplingDecision(False, "blurred")
        moving_now = motion >= self.motion_threshold
        if moving_now:
            self._last_motion_s = timestamp_s
        moving = moving_now or (timestamp_s - self._last_motion_s) <= self.motion_hold_s
        interval = self.burst_interval_s if moving else self.baseline_interval_s
        if timestamp_s < self._next_allowed_s:
            if (
                self.interrupt_on_motion
                and moving_now
                and timestamp_s - self._last_capture_s >= self.burst_interval_s
            ):
                return self._capture(timestamp_s, "motion_interrupt", self.burst_interval_s)
            return SamplingDecision(False, "cooldown")
        if not moving and self._last_capture_s > float("-inf"):
            # 从高频回落：不要继承 burst 的冷却，第一张平缓帧要等满 baseline
            settle_at = self._last_capture_s + self.baseline_interval_s
            if timestamp_s < settle_at:
                self._next_allowed_s = settle_at
                return SamplingDecision(False, "settle")
        reason = "motion" if moving else "periodic"
        return self._capture(timestamp_s, reason, interval)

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
