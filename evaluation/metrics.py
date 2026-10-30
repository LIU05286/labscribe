from __future__ import annotations

import math
from dataclasses import asdict, dataclass

from labscribe.models import Timeline


@dataclass(frozen=True)
class SamplingComparison:
    duration_s: float
    fixed_interval_s: float
    fixed_frame_count: int
    adaptive_frame_count: int
    frame_reduction_pct: float
    tokens_per_frame: int
    fixed_image_tokens: int
    adaptive_image_tokens: int
    token_reduction_pct: float
    critical_frame_count: int

    def to_dict(self) -> dict[str, float | int]:
        return asdict(self)


def compare_sampling(
    timeline: Timeline,
    *,
    duration_s: float,
    fixed_interval_s: float = 1.0,
    tokens_per_frame: int = 512,
) -> SamplingComparison:
    if duration_s < 0:
        raise ValueError("duration_s must be >= 0")
    if fixed_interval_s <= 0:
        raise ValueError("fixed_interval_s must be > 0")
    if tokens_per_frame < 0:
        raise ValueError("tokens_per_frame must be >= 0")
    fixed_count = int(math.floor(duration_s / fixed_interval_s)) + 1
    adaptive_count = len(timeline.frames)
    frame_reduction = 0.0
    if fixed_count:
        frame_reduction = (fixed_count - adaptive_count) / fixed_count * 100.0
    fixed_tokens = fixed_count * tokens_per_frame
    adaptive_tokens = adaptive_count * tokens_per_frame
    token_reduction = 0.0
    if fixed_tokens:
        token_reduction = (fixed_tokens - adaptive_tokens) / fixed_tokens * 100.0
    return SamplingComparison(
        duration_s=duration_s,
        fixed_interval_s=fixed_interval_s,
        fixed_frame_count=fixed_count,
        adaptive_frame_count=adaptive_count,
        frame_reduction_pct=round(frame_reduction, 2),
        tokens_per_frame=tokens_per_frame,
        fixed_image_tokens=fixed_tokens,
        adaptive_image_tokens=adaptive_tokens,
        token_reduction_pct=round(token_reduction, 2),
        critical_frame_count=sum(frame.critical for frame in timeline.frames),
    )

