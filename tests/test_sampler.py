from __future__ import annotations

import unittest

from labscribe.capture import AdaptiveSampler, normalized_frame_difference


class AdaptiveSamplerTests(unittest.TestCase):
    def make_sampler(self) -> AdaptiveSampler:
        return AdaptiveSampler(
            baseline_interval_s=3.0,
            burst_interval_s=0.25,
            motion_threshold=0.08,
            blur_threshold=50.0,
        )

    def test_periodic_capture_and_cooldown(self) -> None:
        sampler = self.make_sampler()
        first = sampler.decide(0.0, sharpness=100.0)
        self.assertTrue(first.capture)
        self.assertEqual(first.reason, "periodic")
        self.assertFalse(sampler.decide(1.0, sharpness=100.0).capture)
        self.assertTrue(sampler.decide(3.0, sharpness=100.0).capture)

    def test_motion_switches_to_burst_interval(self) -> None:
        sampler = self.make_sampler()
        self.assertTrue(sampler.decide(0.0, motion=0.2, sharpness=100.0).capture)
        self.assertFalse(sampler.decide(0.1, motion=0.2, sharpness=100.0).capture)
        decision = sampler.decide(0.25, motion=0.2, sharpness=100.0)
        self.assertTrue(decision.capture)
        self.assertEqual(decision.reason, "motion")

    def test_blurred_frame_is_dropped(self) -> None:
        sampler = self.make_sampler()
        decision = sampler.decide(0.0, sharpness=10.0)
        self.assertFalse(decision.capture)
        self.assertEqual(decision.reason, "blurred")

    def test_critical_trigger_bypasses_cooldown_and_blur(self) -> None:
        sampler = self.make_sampler()
        self.assertTrue(sampler.decide(0.0, sharpness=100.0).capture)
        decision = sampler.decide(0.1, sharpness=0.0, critical=True)
        self.assertTrue(decision.capture)
        self.assertEqual(decision.reason, "manual_trigger")

    def test_normalized_frame_difference(self) -> None:
        self.assertAlmostEqual(normalized_frame_difference([0, 0], [255, 255]), 1.0)
        with self.assertRaises(ValueError):
            normalized_frame_difference([0], [0, 1])


if __name__ == "__main__":
    unittest.main()

