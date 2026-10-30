from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from labscribe.demo import demo_timeline
from labscribe.report import build_messages, load_image_data_url, render_fallback_report
from labscribe.report.prompt import SYSTEM_PROMPT


class PromptTests(unittest.TestCase):
    def test_prompt_keeps_critical_note_and_evidence(self) -> None:
        messages = build_messages(demo_timeline())
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("未观察到", str(messages[0]["content"]))
        user_content = str(messages[1]["content"])
        self.assertIn("[CRITICAL_NOTE]", user_content)
        self.assertIn("frame_0043.000s.jpg", user_content)
        self.assertIn("十二点四毫升", user_content)

    def test_multimodal_content_contains_image_url(self) -> None:
        messages = build_messages(
            demo_timeline(),
            image_data_urls={"frame.jpg": "data:image/jpeg;base64,AAAA"},
        )
        content = messages[1]["content"]
        self.assertIsInstance(content, list)
        self.assertTrue(any(item["type"] == "image_url" for item in content))

    def test_image_data_url(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "frame.jpg"
            path.write_bytes(b"fake-image")
            data_url = load_image_data_url(path)
        self.assertTrue(data_url.startswith("data:image/jpeg;base64,"))

    def test_fallback_report_has_sections_and_critical_evidence(self) -> None:
        report = render_fallback_report(demo_timeline())
        self.assertIn("## 实验概要", report)
        self.assertIn("## 待人工确认", report)
        self.assertIn("frame_0043.000s.jpg", report)
        self.assertIn("十二点四毫升", report)
        self.assertIn(SYSTEM_PROMPT.splitlines()[0], SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()

