"""Reflex engine tests — Day-11 design v7 (v1 head semantics + nose target
+ lazy body follow): per-event proportional nudges, statue inside the
deadband, body slewing toward the world gaze, grace-neutral, wave-back.
The iteration history lives in worklog day 11."""

import unittest

from embodiedlens.events import Event
from embodiedlens.reachy import MockReachyController
from embodiedlens.reflex.engine import (
    BODY_FOLLOW_DEADBAND, BODY_MAX_STEP, DEADBAND, GRACE_S, MAX_HEAD_STEP,
    NOSE_TARGET_CY, ORIENT_YAW_LIMIT, ReflexEngine)


def track_event(cx: float, cy: float, conf: float = 0.9,
                nose=None) -> Event:
    w, h = 0.2, 0.5
    return Event(type="PERSON_TRACK_UPDATED", source="perception",
                 payload={"tracks": [{"id": 1, "conf": conf,
                                      "bbox": [cx - w / 2, cy - h / 2,
                                               cx + w / 2, cy + h / 2],
                                      "nose": nose}]})


class TestReflexEngine(unittest.TestCase):
    def setUp(self):
        self.c = MockReachyController()
        self.eng = ReflexEngine(self.c)

    def set_targets(self):
        return [x for x in self.c.calls if x[0] == "set_target"]

    def test_wave_back_flutters_and_records_latency(self):
        a = self.eng.handle(Event(type="WAVE_DETECTED", source="perception",
                                  payload={"track_id": 1, "side": "right"}))
        self.assertEqual(a, "wave_back")
        antenna_gotos = [x for x in self.c.calls
                         if x[0] == "goto" and x[2] is not None]
        self.assertGreaterEqual(len(antenna_gotos), 4)
        self.assertEqual(len(self.eng.wave_latencies_ms), 1)

    def test_orient_toward_image_left_increases_yaw(self):
        self.eng.handle(track_event(cx=0.3, cy=0.5, nose=[0.2, 0.45]))
        self.assertGreater(self.eng.cmd_yaw, 0.0)
        (st,) = self.set_targets()
        self.assertAlmostEqual(st[1]["yaw"], self.eng.cmd_yaw)

    def test_orient_toward_image_right_decreases_yaw(self):
        self.eng.handle(track_event(cx=0.7, cy=0.5, nose=[0.8, 0.45]))
        self.assertLess(self.eng.cmd_yaw, 0.0)

    def test_face_low_pitches_down_face_high_pitches_up(self):
        self.eng.handle(track_event(cx=0.5, cy=0.6,
                                    nose=[0.5, NOSE_TARGET_CY + 0.2]))
        self.assertGreater(self.eng.cmd_pitch, 0.0)  # + pitch = look down
        eng2 = ReflexEngine(MockReachyController())
        eng2.handle(track_event(cx=0.5, cy=0.3,
                                nose=[0.5, NOSE_TARGET_CY - 0.2]))
        self.assertLess(eng2.cmd_pitch, 0.0)

    def test_deadband_is_the_lock_no_commands_on_target(self):
        for _ in range(20):  # face centered: statue, zero commands
            a = self.eng.handle(track_event(
                cx=0.5, cy=0.5,
                nose=[0.5 + DEADBAND / 2, NOSE_TARGET_CY + DEADBAND / 2]))
            self.assertIsNone(a)
        self.assertEqual(self.set_targets(), [])

    def test_per_event_step_is_capped(self):
        self.eng.handle(track_event(cx=0.05, cy=0.5, nose=[0.02, 0.45]))
        self.assertLessEqual(abs(self.eng.cmd_yaw), MAX_HEAD_STEP + 1e-9)

    def test_yaw_authority_clamped(self):
        for _ in range(40):
            self.eng.handle(track_event(cx=0.05, cy=0.5, nose=[0.02, 0.45]))
        self.assertLessEqual(abs(self.eng.cmd_yaw), ORIENT_YAW_LIMIT + 1e-9)

    def test_fallback_face_estimate_without_nose(self):
        # bbox center low, no nose: face estimate sits in the upper bbox,
        # so pitch reacts to the FACE, not the torso (the Day-11 head-down fix)
        self.eng.handle(track_event(cx=0.5, cy=0.62, nose=None))
        self.assertLess(self.eng.cmd_pitch, 0.15)

    def test_grace_returns_to_neutral_once_and_resets(self):
        self.eng.handle(track_event(cx=0.3, cy=0.5, nose=[0.2, 0.45]))
        t0 = self.eng._last_seen
        self.assertIsNone(self.eng.tick(now=t0 + GRACE_S - 0.1))
        self.assertEqual(self.eng.tick(now=t0 + GRACE_S + 0.1), "neutral")
        self.assertIsNone(self.eng.tick(now=t0 + GRACE_S + 5))
        self.assertEqual(self.eng.cmd_yaw, 0.0)

    # -- body follow (v7) ----------------------------------------------------

    def drive_gaze_left(self, n):
        for _ in range(n):
            self.eng.handle(track_event(cx=0.05, cy=0.5, nose=[0.02, 0.45]))

    def test_body_follows_gaze_slowly_and_never_leads(self):
        self.drive_gaze_left(6)  # cmd_yaw ≈ 0.30, past the follow deadband
        self.assertGreater(self.eng.cmd_body, 0.0)
        self.assertLess(self.eng.cmd_body, self.eng.cmd_yaw)
        (_, head, _, body) = self.set_targets()[-1]
        self.assertAlmostEqual(body, self.eng.cmd_body)
        self.assertAlmostEqual(head["yaw"], self.eng.cmd_yaw)

    def test_body_step_is_capped_per_event(self):
        self.drive_gaze_left(8)
        bodies = [c[3] for c in self.set_targets()]
        steps = [b2 - b1 for b1, b2 in zip(bodies, bodies[1:])]
        self.assertTrue(all(abs(s) <= BODY_MAX_STEP + 1e-9 for s in steps))

    def test_body_ignores_small_gaze_offsets(self):
        self.eng.handle(track_event(cx=0.42, cy=0.5, nose=[0.44, 0.45]))
        self.assertGreater(self.eng.cmd_yaw, 0.0)  # head nudged...
        self.assertEqual(self.eng.cmd_body, 0.0)   # ...body can't be bothered

    def test_body_keeps_squaring_up_while_gaze_is_locked(self):
        self.drive_gaze_left(6)
        yaw_at_lock = self.eng.cmd_yaw
        # face now centered: gaze locked, body still catching up
        a = self.eng.handle(track_event(
            cx=0.5, cy=0.5, nose=[0.5, NOSE_TARGET_CY]))
        self.assertEqual(a, "follow")
        self.assertEqual(self.eng.cmd_yaw, yaw_at_lock)  # gaze untouched
        # feed locked events until the body settles; then true statue
        for _ in range(200):
            a = self.eng.handle(track_event(
                cx=0.5, cy=0.5, nose=[0.5, NOSE_TARGET_CY]))
            if a is None:
                break
        self.assertIsNone(a)
        self.assertLessEqual(abs(self.eng.cmd_yaw - self.eng.cmd_body),
                             BODY_FOLLOW_DEADBAND + BODY_MAX_STEP)

    def test_locked_statue_sends_hold_keepalive_after_interval(self):
        # Amendment 2026-08-28 A2: the stare keepalive is a HOLD intent —
        # renews the lease with ZERO motor traffic (a same-pose set_target
        # re-arms daemon IK and rings the loose right antenna gearbox, F5)
        self.drive_gaze_left(2)
        for _ in range(3):  # settle body follow far enough for pure lock
            self.eng.handle(track_event(cx=0.5, cy=0.5,
                                        nose=[0.5, NOSE_TARGET_CY]))
        n = len(self.set_targets())
        self.eng._last_cmd_t -= 10.0  # simulate 10 s of locked staring
        a = self.eng.handle(track_event(cx=0.5, cy=0.5,
                                        nose=[0.5, NOSE_TARGET_CY]))
        self.assertEqual(a, "hold")
        self.assertEqual(len(self.set_targets()), n)  # NO motor traffic
        holds = [x for x in self.c.calls if x[0] == "hold"]
        self.assertEqual(holds[-1][1], ("HEAD", "BODY"))

    def test_wave_back_interleaves_holds(self):
        # Amendment 2026-08-28 A2/F1: the wave-back blocks ~0.9 s > the
        # 600 ms lease TTL — it must renew HEAD/BODY on its beats or an
        # idle contender steals the head mid-gesture (lease timeline,
        # slice-B session)
        self.eng.handle(Event(type="WAVE_DETECTED", source="perception",
                              payload={"track_id": 1, "side": "right"}))
        holds = [x for x in self.c.calls if x[0] == "hold"]
        self.assertGreaterEqual(len(holds), 3)
        self.assertTrue(all(h[1] == ("HEAD", "BODY") for h in holds))

    def test_grace_neutral_resets_body(self):
        self.drive_gaze_left(6)
        t0 = self.eng._last_seen
        self.assertEqual(self.eng.tick(now=t0 + GRACE_S + 0.1), "neutral")
        self.assertEqual(self.eng.cmd_body, 0.0)

    def test_highest_confidence_track_wins(self):
        e = Event(type="PERSON_TRACK_UPDATED", source="perception",
                  payload={"tracks": [
                      {"id": 1, "conf": 0.5, "bbox": [0.0, 0.2, 0.2, 0.8],
                       "nose": [0.1, 0.3]},
                      {"id": 2, "conf": 0.9, "bbox": [0.7, 0.2, 0.9, 0.8],
                       "nose": [0.8, 0.3]}]})
        self.eng.handle(e)
        self.assertLess(self.eng.cmd_yaw, 0.0)  # followed id 2 (image right)


if __name__ == "__main__":
    unittest.main()
