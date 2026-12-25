import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from evaluation.calibrate import calibration
from host.confidence import strength
from host.finalize import compose


class EvidenceTests(unittest.TestCase):
    def test_strength(self):
        row = dict(kind="equipment", evidence=["f"], frames={"f":{"score":2}})
        q = dict(brightness=130, edge_std=30, focus=120)
        evidence = {"f":dict(type="image", start_s=1, quality=q)}
        good = strength(row, evidence)["index"]
        q["focus"] = 5
        self.assertLess(strength(row, evidence)["index"], good)
        q["focus"] = 120
        row["speech_relation"] = "conflict"
        evidence["u"] = dict(type="speech")
        row["evidence"].append("u")
        self.assertLessEqual(strength(row, evidence)["index"], 49)

    def test_precision(self):
        event = dict(id="e", relation="same", kind="equipment", start_s=2, review="", combined_index=70)
        truth = [dict(id="a", kind="equipment", start_s=1, end_s=3)]
        events = [event, dict(event, id="b", combined_index=None, relation="conflict")]
        bands = calibration(events, truth, {"e":"a","b":None})["bands"]
        self.assertEqual(bands["70-84"]["precision"], 1)
        self.assertEqual(bands["unscored"]["precision"], 0)
        self.assertIsNone(bands["85-100"]["precision"])

    def test_compose(self):
        rows = [dict(id="E001", status="ok", text="移动烧杯", evidence=["A:U001"])]
        materials = {"protocol":{"text":"移动烧杯。"},
                     "background":{"file":"b.pdf","pages":[{"label":"p2","text":"烧杯"}]}}
        provider = Mock()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"sources.json").write_text(json.dumps({"A":{"index":{"U001":{
                "type":"speech","text":"移动烧杯"}}}}))
            for supported in (False, True):
                provider.complete.side_effect = [
                    json.dumps({"steps":[dict(status="一致", refs=["E001"], reason="相符")]}),
                    json.dumps({"摘要":dict(text="移动烧杯。", refs=["E001"], citations=["B1"])}),
                    json.dumps({"checks":[dict(supported=supported, reason="口述")]})]
                if not supported:
                    with self.assertRaisesRegex(ValueError, "核验未通过"):
                        compose(provider, rows, materials, "", root)
                    continue
                out = compose(provider, rows, materials, "", root)
                self.assertIn("p2", out["摘要"]["sources"][0]["source"])
                self.assertIn("一致", out["规程对照"]["comparison"][0])
                self.assertTrue((root/"sentence_audit.json").exists())

class MergedReviewTests(unittest.TestCase):
    def test_only_remove_obsolete_prompt(self):
        from host.evidence_fusion import combine
        a = dict(kind="operation", subject="夹具", text="调整夹具", times=[2],
                 score=1, index=58, review="综合证据分偏低，请核对原始记录。", evidence=["F001"])
        b = dict(a, score=2, index=92, review="")
        views = {"A": a, "B": b}
        self.assertFalse(combine(views, "same")["review"])
        self.assertTrue(combine(views, "conflict")["review"])
        self.assertTrue(combine({"A":a}, "single")["review"])
        b["review"] = "请确认夹具型号"
        self.assertEqual(combine(views, "same")["review"], b["review"])
        a["speech_relation"] = "conflict"
        self.assertIn(a["review"], combine(views, "same")["review"])
