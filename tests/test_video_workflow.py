import unittest

from host.process_video import select_frames
from host.report_video import validate_observations


class VideoWorkflowTests(unittest.TestCase):
    def test_budget_preserves_boundaries_and_anchor(self):
        scores = [(0.03, 100.0)] * 81
        chosen = select_frames(scores, 7, [10.0])
        self.assertEqual(len(chosen), 7)
        self.assertEqual(chosen[0], "start")
        self.assertEqual(chosen[40], "anchor")
        self.assertEqual(chosen[80], "end")

    def test_report_rejects_unknown_reference(self):
        payload = {"observations": [
            {"kind": "operation", "text": "移动玻璃容器", "evidence": ["F999"]}
        ]}
        with self.assertRaisesRegex(ValueError, "unsupported evidence"):
            validate_observations(payload, {"F001": {"start_s": 0}})
