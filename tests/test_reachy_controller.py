"""Mac-side tests: composed-move logic via the mock; REST bookkeeping via an
injected fake transport (R12 — mirrors prove logic, the robot proves
integration)."""

import unittest
import urllib.error

from embodiedlens.reachy import MockReachyController, RealReachyController
from embodiedlens.reachy.interface import RobotState


class TestComposedMoves(unittest.TestCase):
    def setUp(self):
        self.c = MockReachyController()

    def gotos(self):
        return [c for c in self.c.calls if c[0] == "goto"]

    def test_look_at_builds_head_pose(self):
        self.c.look_at(yaw=0.4, pitch=-0.1)
        (_, head, ant, yaw, dur), = self.gotos()
        self.assertEqual(head, {"yaw": 0.4, "pitch": -0.1})
        self.assertIsNone(ant)

    def test_neutral_rests_antennas_off_vertical(self):
        # vendor INIT offset ±10° — exactly 0 is the backlash-oscillation
        # point (adopted 2026-08-28)
        from embodiedlens.reachy.interface import ANTENNA_REST
        self.c.neutral_pose()
        g = [x for x in self.c.calls if x[0] == "goto"][-1]
        self.assertEqual(tuple(g[2]), ANTENNA_REST)
        self.assertEqual(g[1]["yaw"], 0)
        self.assertEqual(g[3], 0.0)

    def test_neutral_zeroes_head_and_body(self):
        # (antennas deliberately NOT zero — see the rest-pose test above)
        self.c.neutral_pose()
        (_, head, ant, yaw, dur), = self.gotos()
        self.assertEqual(yaw, 0.0)
        self.assertTrue(all(v == 0 for v in head.values()))

    def test_nod_dips_pitch_and_returns(self):
        self.c.nod(dips=2)
        pitches = [g[1]["pitch"] for g in self.gotos()]
        self.assertEqual(pitches, [0.20, 0.0, 0.20, 0.0])
        self.assertEqual(sum(1 for c in self.c.calls if c[0] == "sleep"), 4)

    def test_shake_head_ends_centered(self):
        self.c.shake_head()
        yaws = [g[1]["yaw"] for g in self.gotos()]
        self.assertEqual(yaws, [0.30, -0.30, 0.0])

    def test_stop_reports_running_count(self):
        self.c.set_antennas(0.3, -0.3)
        self.c.set_body_yaw(0.2)
        self.assertEqual(self.c.stop(), 2)
        self.assertEqual(self.c.stop(), 0)

    def test_nod_preserves_current_gaze(self):
        # Daemon zeroes omitted axes (verified Day 5): nodding while looking
        # left must keep looking left.
        c = MockReachyController(state=RobotState(
            timestamp=0.0,
            head_pose={"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0.0, "yaw": 0.3},
            antennas=[0.0, 0.0], body_yaw=0.0, control_mode="enabled", doa={}))
        c.nod(dips=1)
        gotos = [call for call in c.calls if call[0] == "goto"]
        self.assertTrue(all(g[1]["yaw"] == 0.3 for g in gotos))
        self.assertEqual([g[1]["pitch"] for g in gotos], [0.20, 0.0])


class FakeTransport:
    """Replays the daemon's verified response shapes; records requests."""

    def __init__(self):
        self.requests: list[tuple] = []
        self.running = [{"uuid": "aaa"}, {"uuid": "bbb"}]
        self.fail_stop_uuids: set[str] = set()  # simulate the Day-5 500 race

    def __call__(self, path, payload=None):
        self.requests.append((path, payload))
        if path == "/api/move/goto":
            return {"uuid": "uuid-123"}
        if path == "/api/move/set_target":
            return {}
        if path == "/api/move/running":
            return self.running
        if path in ("/api/move/play/wake_up", "/api/move/play/goto_sleep"):
            return {"uuid": "play-uuid"}
        if path.startswith("/api/motors/set_mode/"):
            return {"status": "ok"}
        if path == "/api/move/stop":
            if payload["uuid"] in self.fail_stop_uuids:
                raise urllib.error.HTTPError(path, 500, "Internal Server Error",
                                             None, None)
            return {"message": "stopped"}
        if path == "/api/state/full":
            return {"timestamp": 12.5,
                    "head_pose": {"x": 0.001, "roll": 0.02, "pitch": 0.05,
                                  "y": 0, "z": 0, "yaw": 0.1},
                    "antennas_position": [-0.003, -0.001],
                    "body_yaw": 0.06,
                    "control_mode": "enabled",
                    "doa": {"angle": 1.25, "speech_detected": False}}
        raise AssertionError(f"unexpected path {path}")


class TestRealControllerBookkeeping(unittest.TestCase):
    def setUp(self):
        self.t = FakeTransport()
        self.c = RealReachyController(transport=self.t)

    def test_goto_sends_only_given_fields_and_returns_uuid(self):
        uid = self.c.goto(antennas=(0.3, -0.3), duration=0.5)
        self.assertEqual(uid, "uuid-123")
        # (the envelope's lazy init makes a state read first — inspect the
        # goto request itself, not requests[0])
        path, body = [r for r in self.t.requests if r[0] == "/api/move/goto"][0]
        self.assertEqual(body, {"duration": 0.5, "antennas": [0.3, -0.3]})
        self.assertNotIn("head_pose", body)

    def test_stop_cancels_each_running_move(self):
        n = self.c.stop()
        self.assertEqual(n, 2)
        stops = [r for r in self.t.requests if r[0] == "/api/move/stop"]
        self.assertEqual([r[1]["uuid"] for r in stops], ["aaa", "bbb"])

    def test_stop_survives_finished_move_500(self):
        # Verified Day 5: the daemon 500s when a listed move finishes before
        # the stop arrives — best-effort: keep cancelling the rest.
        self.t.fail_stop_uuids = {"aaa"}
        n = self.c.stop()
        self.assertEqual(n, 1)  # bbb still cancelled
        stops = [r for r in self.t.requests if r[0] == "/api/move/stop"]
        self.assertEqual(len(stops), 2)

    def test_set_target_uses_target_prefixed_fields(self):
        self.c.set_target(head_pose={"yaw": 0.1, "pitch": 0.0},
                          antennas=(0.2, -0.2), body_yaw=0.05)
        path, body = self.t.requests[-1]
        self.assertEqual(path, "/api/move/set_target")
        self.assertEqual(body["target_antennas"], [0.2, -0.2])
        self.assertEqual(body["target_body_yaw"], 0.05)
        self.assertEqual(body["target_head_pose"]["yaw"], 0.1)
        self.assertNotIn("duration", body)

    def test_plays_post_to_daemon_play_routes(self):
        self.assertEqual(self.c.wake_up(), "play-uuid")
        self.assertEqual(self.c.goto_sleep(), "play-uuid")
        paths = [r[0] for r in self.t.requests]
        self.assertIn("/api/move/play/wake_up", paths)
        self.assertIn("/api/move/play/goto_sleep", paths)

    def test_plays_invalidate_envelope_yaw_cache(self):
        # a play moves the head outside our bookkeeping: the next enveloped
        # command must re-read state instead of trusting stale fallbacks
        self.c.goto(head_pose={"yaw": 0.5})  # lazy-inits the cache
        reads_before = sum(1 for r in self.t.requests
                           if r[0] == "/api/state/full")
        self.c.goto_sleep()
        self.c.goto(head_pose={"yaw": 0.1})
        reads_after = sum(1 for r in self.t.requests
                          if r[0] == "/api/state/full")
        self.assertEqual(reads_after, reads_before + 1)

    def test_set_motor_mode_posts_and_rejects_unknown(self):
        self.c.set_motor_mode("enabled")
        self.assertIn(("/api/motors/set_mode/enabled", {}), self.t.requests)
        with self.assertRaises(ValueError):
            self.c.set_motor_mode("full_power")  # not a daemon mode

    def test_get_state_parses_daemon_shape(self):
        s = self.c.get_state()
        self.assertEqual(s.body_yaw, 0.06)
        self.assertEqual(s.antennas, [-0.003, -0.001])
        self.assertAlmostEqual(s.head_pose["pitch"], 0.05)
        self.assertFalse(s.doa["speech_detected"])

    def test_get_state_tolerates_null_doa(self):
        # Observed on the real daemon (Day 5): "doa": null in some audio
        # states — must parse to {}, never None (teleop reads doa.get()).
        base = self.t("/api/state/full", None)

        def transport(path, payload=None):
            if path == "/api/state/full":
                return {**base, "doa": None}
            raise AssertionError(path)
        c = RealReachyController(transport=transport)
        self.assertEqual(c.get_state().doa, {})


if __name__ == "__main__":
    unittest.main()
