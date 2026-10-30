from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from labscribe.config import ConfigError, Settings

ROOT = Path(__file__).resolve().parents[1]


class SettingsTests(unittest.TestCase):
    def test_default_config(self) -> None:
        settings = Settings.load(ROOT / "configs/default.toml")
        self.assertEqual(settings.capture.warmup_frames, 30)
        self.assertEqual(settings.capture.burst_interval_s, 0.25)
        self.assertEqual(len(settings.capture.rois), 3)
        self.assertEqual(settings.report.provider, "mock")

    def test_invalid_interval_order_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.toml"
            path.write_text(
                "[capture]\nbaseline_interval_s = 1.0\nburst_interval_s = 2.0\n",
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                Settings.load(path)

    def test_invalid_roi_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.toml"
            path.write_text(
                '[[capture.roi]]\nname = "beaker"\nx = 0\ny = 0\nwidth = 0\nheight = 10\n',
                encoding="utf-8",
            )
            with self.assertRaises(ConfigError):
                Settings.load(path)

    def test_missing_config_is_rejected(self) -> None:
        with self.assertRaises(ConfigError):
            Settings.load("/path/that/does/not/exist.toml")


if __name__ == "__main__":
    unittest.main()

