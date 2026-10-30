from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from labscribe.cli import main

ROOT = Path(__file__).resolve().parents[1]


class CliTests(unittest.TestCase):
    def test_demo_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "demo"
            self.assertEqual(main(["demo", "--out", str(output)]), 0)
            self.assertTrue((output / "report.md").is_file())
            self.assertTrue((output / "timeline.json").is_file())
            metadata = json.loads((output / "report.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(metadata["provider"], "mock")
            self.assertEqual(metadata["critical_event_count"], 2)

    def test_build_report_from_example(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "report"
            code = main(
                [
                    "build-report",
                    "--timeline",
                    str(ROOT / "examples/demo_timeline.json"),
                    "--out",
                    str(output),
                    "--provider",
                    "mock",
                ]
            )
            self.assertEqual(code, 0)
            report = (output / "report.md").read_text(encoding="utf-8")
            self.assertIn("## 数据与读数", report)


if __name__ == "__main__":
    unittest.main()

