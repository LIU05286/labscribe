from __future__ import annotations

import unittest

from labscribe.audio import align_timeline
from labscribe.models import ExperimentMeta, FrameRecord, Timeline, Utterance


class AlignmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.timeline = Timeline(
            meta=ExperimentMeta("exp-1", "alignment"),
            frames=(
                FrameRecord(10.0, "frame-10.jpg"),
                FrameRecord(20.0, "frame-20.jpg", critical=True),
            ),
            utterances=(
                Utterance(9.0, 12.0, "加入五克样品"),
                Utterance(50.0, 52.0, "记录关键现象，溶液变蓝", critical=True),
            ),
        )

    def test_nearby_speech_is_attached_to_frame(self) -> None:
        blocks = align_timeline(self.timeline, window_s=3.0)
        first = blocks[0]
        self.assertEqual(first.frame.path, "frame-10.jpg")
        self.assertEqual(first.utterances[0].text, "加入五克样品")

    def test_orphan_critical_utterance_is_preserved(self) -> None:
        blocks = align_timeline(self.timeline, window_s=3.0)
        orphan = blocks[-1]
        self.assertIsNone(orphan.frame)
        self.assertTrue(orphan.critical)
        self.assertEqual(orphan.utterances[0].start_s, 50.0)

    def test_negative_window_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            align_timeline(self.timeline, window_s=-1.0)

    def test_unmatched_ordinary_speech_is_preserved(self) -> None:
        speech = Utterance(60.0, 61.0, "普通语音")
        timeline = Timeline(self.timeline.meta, self.timeline.frames, (speech,))
        orphan = align_timeline(timeline)[-1]
        self.assertIsNone(orphan.frame)
        self.assertEqual(orphan.utterances, (speech,))


if __name__ == "__main__":
    unittest.main()

