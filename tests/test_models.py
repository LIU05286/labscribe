from __future__ import annotations

import json
import unittest
from pathlib import Path

from labscribe.models import ContractError, Timeline

ROOT = Path(__file__).resolve().parents[1]


class TimelineContractTests(unittest.TestCase):
    def test_demo_timeline_is_valid_and_sorted(self) -> None:
        payload = json.loads((ROOT / "examples/demo_timeline.json").read_text(encoding="utf-8"))
        payload["frames"].reverse()
        timeline = Timeline.from_dict(payload)
        self.assertEqual([frame.timestamp_s for frame in timeline.frames], [8.0, 28.5, 43.0])
        self.assertEqual(timeline.critical_event_count, 2)
        self.assertEqual(timeline.utterances[-1].text[:4], "记录关键")

    def test_unknown_field_is_rejected(self) -> None:
        payload = {
            "meta": {"experiment_id": "exp", "title": "demo"},
            "frames": [{"timestamp_s": 1.0, "path": "frame.jpg", "typo": True}],
            "utterances": [],
        }
        with self.assertRaises(ContractError):
            Timeline.from_dict(payload)

    def test_negative_timestamp_is_rejected(self) -> None:
        payload = {
            "meta": {"experiment_id": "exp", "title": "demo"},
            "frames": [{"timestamp_s": -0.1, "path": "frame.jpg"}],
            "utterances": [],
        }
        with self.assertRaises(ContractError):
            Timeline.from_dict(payload)

    def test_invalid_utterance_range_is_rejected(self) -> None:
        payload = {
            "meta": {"experiment_id": "exp", "title": "demo"},
            "frames": [],
            "utterances": [{"start_s": 5.0, "end_s": 4.0, "text": "invalid"}],
        }
        with self.assertRaises(ContractError):
            Timeline.from_dict(payload)


if __name__ == "__main__":
    unittest.main()

