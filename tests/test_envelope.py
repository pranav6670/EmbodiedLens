"""Envelope clamping (pure) + its enforcement inside RealReachyController.
Limits per Pollen core-concept.md; the yaw-delta rule is the one whose
violation produced real head-body contact on Day 5."""

import math
import unittest

from embodiedlens.reachy import RealReachyController
from embodiedlens.reachy.envelope import (
    HEAD_PITCH_ROLL_LIMIT, YAW_DELTA_LIMIT, clamp_command)
from tests.test_reachy_controller import FakeTransport


class TestClampCommand(unittest.TestCase):
    def test_pitch_clamped_to_40_degrees(self):
        pose, _, reasons = clamp_command({"pitch": 1.0}, None,
                                         fallback_head_yaw=0.0,
                                         fallback_body_yaw=0.0)
        self.assertAlmostEqual(pose["pitch"], HEAD_PITCH_ROLL_LIMIT)
        self.assertTrue(reasons)

    def test_head_yaw_pulled_toward_body(self):
        pose, _, reasons = clamp_command({"yaw": 1.5}, None,
                                         fallback_head_yaw=0.0,
                                         fallback_body_yaw=0.0)
        self.assertAlmostEqual(pose["yaw"], YAW_DELTA_LIMIT)
        self.assertIn("yaw delta", " ".join(reasons))

    def test_body_only_command_respects_delta_with_current_head(self):
        _, body, reasons = clamp_command(None, 1.4,
                                         fallback_head_yaw=0.1,
                                         fallback_body_yaw=0.0)
        self.assertAlmostEqual(abs(0.1 - body), YAW_DELTA_LIMIT, places=6)
        self.assertTrue(reasons)

    def test_inside_envelope_untouched(self):
        pose, body, reasons = clamp_command(
            {"pitch": 0.3, "yaw": 0.9}, 0.5,
            fallback_head_yaw=0.0, fallback_body_yaw=0.0)
        self.assertEqual(reasons, [])
        self.assertEqual(pose["yaw"], 0.9)
        self.assertEqual(body, 0.5)

    def test_both_yaws_commanded_head_gives_way(self):
        pose, body, _ = clamp_command({"yaw": -0.6}, 1.4,
                                      fallback_head_yaw=0.0,
                                      fallback_body_yaw=0.0)
        self.assertAlmostEqual(body, 1.4)
        self.assertAlmostEqual(pose["yaw"], 1.4 - YAW_DELTA_LIMIT, places=6)


class TestControllerEnforcesEnvelope(unittest.TestCase):
    def test_set_target_is_clamped_and_counted(self):
        t = FakeTransport()
        c = RealReachyController(transport=t)
        c.set_target(head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                                "pitch": 0.0, "yaw": -0.6},
                     antennas=(0.0, 0.0), body_yaw=1.4)
        path, body = t.requests[-1]
        self.assertEqual(path, "/api/move/set_target")
        self.assertAlmostEqual(body["target_head_pose"]["yaw"],
                               1.4 - YAW_DELTA_LIMIT, places=6)
        self.assertEqual(c.clamp_count, 1)
        self.assertTrue(c.last_clamp)

    def test_goto_pitch_never_exceeds_limit(self):
        t = FakeTransport()
        c = RealReachyController(transport=t)
        c.goto(head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                          "pitch": math.radians(55), "yaw": 0.0}, duration=0.5)
        _, body = t.requests[-1]
        self.assertAlmostEqual(body["head_pose"]["pitch"],
                               HEAD_PITCH_ROLL_LIMIT, places=6)


if __name__ == "__main__":
    unittest.main()
