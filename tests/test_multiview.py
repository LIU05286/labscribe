import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from host.confidence import score
from host.evidence_fusion import fuse
from host.observation_extractor import validate_observations
from host.report_video import build_report


def claim(name="量杯", support="direct"):
    return {"kind": "equipment", "text": name, "subject": "左侧容器名称",
            "value": name, "review": "", "evidence": ["F001"],
            "frames": {"F001": {"support": support, "reason": "轮廓与标记"}}}


def scored(t=1, **kwargs):
    return dict(score(claim(**kwargs), {"F001": {"type": "image"}}), times=[t])


class FusionTests(unittest.TestCase):
    def test_agreement_does_not_add_scores(self):
        e, = fuse([scored(support="partial")], [scored(support="partial")])
        self.assertEqual(e["relation"], "same")
        self.assertTrue(e["review"])
        self.assertEqual(e["evidence"], ["A:F001", "B:F001"])

    def test_conflicting_equipment_is_not_resolved_by_high_score(self):
        e, = fuse([scored()], [scored(name="烧杯", support="partial")])
        self.assertEqual(e["relation"], "conflict")
        self.assertFalse(e["text"])
        self.assertTrue(e["review"])

    def test_occlusion_is_not_a_contradiction(self):
        e, = fuse([scored(support="none")], [scored()])
        self.assertEqual(e["relation"], "limited")
        e, = fuse([scored(support="none")], [scored(support="none")])
        self.assertEqual(e["relation"], "unseen")
        self.assertTrue(e["review"])

    def test_old_records_and_speech_not_scored(self):
        row = dict(claim(), frames={}, evidence=["U001", "F001"])
        out = score(row, {"U001": {"type": "speech"}, "F001": {"type": "image"}})
        self.assertIsNone(out["score"])
        self.assertEqual(list(out["frames"]), ["F001"])

    def test_reject_frame_not_in_evidence(self):
        row = dict(claim(), evidence=["U001"])
        with self.assertRaises(ValueError):
            validate_observations({"observations": [row]}, {"U001": {"type": "speech"}})

    def test_nearest_match_once_and_keep_unmatched(self):
        out = fuse([scored(0), scored(1), scored(8)], [scored(1.1)])
        self.assertEqual([r["relation"] for r in out], ["unmatched", "same", "unmatched"])

    def test_measurements_disagree(self):
        x = dict(scored(), kind="measurement", number=15, unit="cm")
        e, = fuse([x], [dict(x, number=16)])
        self.assertEqual(e["relation"], "conflict")
        self.assertNotIn("number", e)

    @patch("host.report_video.OpenAICompatibleProvider")
    def test_local_model_requests_and_offset(self, provider):
        with tempfile.TemporaryDirectory() as temp:
            a, b = (Path(temp) / c for c in "AB")
            for path, t in [(a, 1), (b, 10)]:
                path.mkdir()
                (path / "image.jpg").write_bytes(b"test")
                (path / "timeline.json").write_text(json.dumps({
                    "meta": {"title": "标题</script>", "experiment_id": "run"},
                    "frames": [{"path": "image.jpg", "timestamp_s": t}], "utterances": []
                }))
            complete = provider.return_value.complete
            complete.side_effect = [
                json.dumps({"observations": [claim()]}),
                json.dumps({"observations": [claim("玻璃杯")]}),
                json.dumps({"matches": [{"a": 0, "b": 0, "relation": "conflict"}]})
            ]
            build_report(a, camera_b=b, offset_b=-9, model="vl", base_url="http://localhost/v1")
            self.assertEqual(complete.call_count, 3)
            for call in complete.call_args_list[:2]:
                self.assertEqual(call.args[0][1]["content"][-1]["type"], "image_url")
            out = a / "dual-report"
            event, = json.loads((out / "lab_note.json").read_text())["events"]
            self.assertEqual(event["relation"], "conflict")
            self.assertEqual(event["views"]["B"]["times"], [1])
            self.assertNotIn("标题</script>", (out / "draft_report.html").read_text())
