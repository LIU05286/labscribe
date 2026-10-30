from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from labscribe.capture.triggers import pop_trigger_markers, write_trigger_marker


class TriggerTests(unittest.TestCase):
    def test_markers_are_consumed_once(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            write_trigger_marker(directory, source="foot_switch", note="first")
            write_trigger_marker(directory, source="gpio_17", note="second")
            markers = pop_trigger_markers(directory)
            self.assertEqual(len(markers), 2)
            self.assertEqual({marker.source for marker in markers}, {"foot_switch", "gpio_17"})
            self.assertEqual(pop_trigger_markers(directory), ())
            self.assertEqual(list(Path(directory).glob("trigger_*.json")), [])

    def test_missing_directory_returns_empty_tuple(self) -> None:
        self.assertEqual(pop_trigger_markers("/path/that/does/not/exist"), ())


if __name__ == "__main__":
    unittest.main()

