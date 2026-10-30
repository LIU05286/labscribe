from __future__ import annotations

from dataclasses import dataclass

from ..models import FrameRecord, Timeline, Utterance


@dataclass(frozen=True)
class TimelineBlock:
    timestamp_s: float
    frame: FrameRecord | None
    utterances: tuple[Utterance, ...]

    @property
    def critical(self) -> bool:
        return bool(self.frame and self.frame.critical) or any(
            utterance.critical for utterance in self.utterances
        )


def align_timeline(timeline: Timeline, window_s: float = 3.0) -> tuple[TimelineBlock, ...]:
    if window_s < 0:
        raise ValueError("window_s must be >= 0")
    blocks: list[TimelineBlock] = []
    matched: set[Utterance] = set()
    for frame in timeline.frames:
        nearby = tuple(
            utterance
            for utterance in timeline.utterances
            if utterance.start_s <= frame.timestamp_s + window_s
            and utterance.end_s >= frame.timestamp_s - window_s
        )
        matched.update(nearby)
        blocks.append(TimelineBlock(frame.timestamp_s, frame, nearby))
    for utterance in timeline.utterances:
        if utterance.critical and utterance not in matched:
            midpoint = (utterance.start_s + utterance.end_s) / 2.0
            blocks.append(TimelineBlock(midpoint, None, (utterance,)))
    return tuple(sorted(blocks, key=lambda block: block.timestamp_s))

