"""Slice-B glue tests: ArbiterRunner against MockReachyController and a
fake publisher — intent execution, the freeze-and-hold stop path, latch
enforcement, torque refusal, and IntentController's event mapping."""

import unittest

from embodiedlens.arbiter.core import PRIORITY
from embodiedlens.arbiter.intents import IntentController
from embodiedlens.arbiter.runner import ArbiterRunner
from embodiedlens.events import Event
from embodiedlens.reachy import MockReachyController


class FakePub:
    def __init__(self):
        self.published = []

    def publish(self, e):
        self.published.append(e)


def intent(owner, priority, action, resources, params):
    return Event(type="INTENT", source=owner,
                 payload={"owner": owner, "priority": priority,
                          "resources": resources, "action": action,
                          "params": params, "t_mono": 1.0})


class TestArbiterRunner(unittest.TestCase):
    def setUp(self):
        self.c = MockReachyController()
        self.pub = FakePub()
        self.r = ArbiterRunner(self.c, self.pub)

    def set_targets(self):
        return [x for x in self.c.calls if x[0] == "set_target"]

    def test_granted_intent_executes_set_target(self):
        # 0.05 rad from measured: inside the amendment's slew ceiling, so
        # it must pass through EXACTLY (the clamp never engages on a
        # well-behaved stream)
        a = self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                                 {"head_pose": {"yaw": 0.05}}))
        self.assertEqual(a, "executed")
        self.assertEqual(self.set_targets()[-1][1]["yaw"], 0.05)

    def test_rejected_intent_moves_nothing_and_emits(self):
        self.r.handle(intent("remote", 80, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.1}}))
        n = len(self.set_targets())
        a = self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                                 {"head_pose": {"yaw": 0.9}}))
        self.assertEqual(a, "rejected")
        self.assertEqual(len(self.set_targets()), n)
        self.assertIn("LEASE_REJECTED",
                      [e.type for e in self.pub.published])

    def test_stop_freezes_at_measured_pose_and_latches(self):
        self.c.state.head_pose["yaw"] = 0.37
        a = self.r.handle(Event(type="SAFETY_STOP", source="estop",
                                payload={"source": "estop", "reason": "t"}))
        self.assertEqual(a, "stopped")
        self.assertIn(("stop",), self.c.calls)         # moves cancelled
        self.assertEqual(self.set_targets()[-1][1]["yaw"], 0.37)  # hold HERE
        # latched: further intents execute nothing
        n = len(self.c.calls)
        self.assertEqual(self.r.handle(intent("reflex", 50, "set_target",
                                              ["HEAD"],
                                              {"head_pose": {"yaw": 0.9}})),
                         "rejected")
        self.assertEqual(len(self.c.calls), n)

    def test_release_then_intent_executes(self):
        self.r.handle(Event(type="SAFETY_STOP", source="e",
                            payload={"source": "e", "reason": "t"}))
        self.r.handle(Event(type="SAFETY_RELEASE", source="pranav",
                            payload={"source": "pranav"}))
        a = self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                                 {"head_pose": {"yaw": 0.1}}))
        self.assertEqual(a, "executed")

    def test_torque_intents_refused(self):
        for act in ("wake_up", "goto_sleep", "set_motor_mode"):
            a = self.r.handle(intent("anyone", 100, act, [], {}))
            self.assertEqual(a, "refused")
        self.assertEqual([x for x in self.c.calls
                          if x[0] in ("wake_up", "goto_sleep",
                                      "set_motor_mode")], [])


class TestIntentController(unittest.TestCase):
    def setUp(self):
        self.pub = FakePub()
        self.ic = IntentController(self.pub, "reflex",
                                   PRIORITY["SOCIAL_REFLEX"])

    def last(self):
        return self.pub.published[-1].payload

    def test_set_target_maps_resources(self):
        self.ic.set_target(head_pose={"yaw": 0.1}, body_yaw=0.05)
        p = self.last()
        self.assertEqual(p["action"], "set_target")
        self.assertEqual(p["resources"], ["HEAD", "BODY"])
        self.assertEqual(p["priority"], 50)

    def test_antennas_map_to_both_antenna_resources(self):
        self.ic.set_antennas(1.0, 1.0, duration=0.15)  # composes via goto
        p = self.last()
        self.assertEqual(p["action"], "goto")
        self.assertEqual(p["resources"], ["ANTENNA_LEFT", "ANTENNA_RIGHT"])
        self.assertEqual(p["params"]["duration"], 0.15)

    def test_neutral_pose_claims_head_body_antennas(self):
        self.ic.neutral_pose()
        self.assertEqual(self.last()["resources"],
                         ["HEAD", "BODY", "ANTENNA_LEFT", "ANTENNA_RIGHT"])

    def test_torque_and_state_are_not_intents(self):
        for fn in (self.ic.wake_up, self.ic.goto_sleep, self.ic.get_state):
            with self.assertRaises(NotImplementedError):
                fn()
        with self.assertRaises(NotImplementedError):
            self.ic.set_motor_mode("enabled")


class TestEngineReseed(unittest.TestCase):
    def test_reseed_sets_cmds_from_pose_with_clamps(self):
        from embodiedlens.reflex.engine import ReflexEngine
        eng = ReflexEngine(MockReachyController())
        eng.cmd_yaw = 1.0
        eng.reseed({"head_pose": {"yaw": 0.3, "pitch": -0.1},
                    "body_yaw": 0.25})
        self.assertAlmostEqual(eng.cmd_yaw, 0.3)
        self.assertAlmostEqual(eng.cmd_pitch, -0.1)
        self.assertAlmostEqual(eng.cmd_body, 0.25)
        eng.reseed({"head_pose": {"yaw": 9.0, "pitch": 9.0}, "body_yaw": 0})
        self.assertLessEqual(eng.cmd_yaw, 1.2 + 1e-9)   # clamped


if __name__ == "__main__":
    unittest.main()


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class TestAmendmentF1toF4(unittest.TestCase):
    """Spec Amendment 2026-08-28, adversarial items 12-15 + hold + alive."""

    def setUp(self):
        self.c = MockReachyController()
        self.pub = FakePub()
        self.clock = FakeClock()
        self.r = ArbiterRunner(self.c, self.pub, now=self.clock)

    def set_targets(self):
        return [x for x in self.c.calls if x[0] == "set_target"]

    def events(self, t):
        return [e for e in self.pub.published if e.type == t]

    # -- hold (A2) ----------------------------------------------------------

    def test_hold_renews_lease_without_motion(self):
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD", "BODY"],
                             {"head_pose": {"yaw": 0.01}}))
        n_moves = len(self.c.calls)
        self.clock.t = 0.5   # past nothing yet; TTL is 0.6
        a = self.r.handle(intent("reflex", 50, "hold", ["HEAD", "BODY"], {}))
        self.assertEqual(a, "held")
        self.assertEqual(len(self.c.calls), n_moves)  # NOTHING dispatched
        self.clock.t = 1.0   # 0.5 s after the hold: lease still alive
        self.r.tick()
        self.assertEqual([e for e in self.events("LEASE_REVOKED")], [])

    def test_hold_from_non_holder_acquires_and_stays_preemptable(self):
        # item 14: hold acts as acquire; an IDLE camper is preempted
        a = self.r.handle(intent("idler", 20, "hold", ["HEAD"], {}))
        self.assertEqual(a, "held")
        a = self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                                 {"head_pose": {"yaw": 0.01}}))
        self.assertEqual(a, "executed")
        revoked = self.events("LEASE_REVOKED")
        self.assertEqual(revoked[-1].payload["owner"], "idler")

    # -- slew clamp (A1) ------------------------------------------------------

    def test_far_set_target_is_clamped_stepwise(self):
        # item 12: measured yaw 0.0 -> intent 0.9 dispatches 0.12, then 0.24
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.9}}))
        self.assertAlmostEqual(self.set_targets()[-1][1]["yaw"], 0.12)
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.9}}))
        self.assertAlmostEqual(self.set_targets()[-1][1]["yaw"], 0.24)

    def test_normal_steps_pass_unclamped(self):
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.05}}))
        self.assertAlmostEqual(self.set_targets()[-1][1]["yaw"], 0.05)

    def test_acquisition_reanchors_to_measured(self):
        # robot moved while unleased: the new holder's first command clamps
        # from MEASURED reality, not from a stale anchor
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.05}}))
        self.clock.t = 2.0  # lease expires
        self.r.tick()
        self.c.state.head_pose["yaw"] = 0.5   # robot moved (e.g. a play)
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.9}}))
        self.assertAlmostEqual(self.set_targets()[-1][1]["yaw"], 0.62)

    def test_body_and_antenna_clamps(self):
        self.r.handle(intent("reflex", 50, "set_target",
                             ["BODY", "ANTENNA_LEFT", "ANTENNA_RIGHT"],
                             {"body_yaw": 0.9, "antennas": [1.0, -1.0]}))
        st = self.set_targets()[-1]
        self.assertAlmostEqual(st[3], 0.12)                   # body
        # antennas clamp from measured rest (mock state antennas [0, 0])
        self.assertAlmostEqual(st[2][0], 0.35)
        self.assertAlmostEqual(st[2][1], -0.35)

    def test_stop_freeze_is_never_clamped(self):
        # item 13: drive the anchor far from where the robot "is", then stop
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.12}}))
        self.c.state.head_pose["yaw"] = 0.55   # reality disagrees
        self.r.handle(Event(type="SAFETY_STOP", source="e",
                            payload={"source": "e", "reason": "t"}))
        self.assertEqual(self.set_targets()[-1][1]["yaw"], 0.55)  # exact

    def test_goto_duration_floor(self):
        # item 15: an instantaneous goto is a set_target in disguise
        self.r.handle(intent("reflex", 50, "goto", ["ANTENNA_LEFT",
                                                    "ANTENNA_RIGHT"],
                             {"antennas": [1.0, 1.0], "duration": 0.01}))
        g = [x for x in self.c.calls if x[0] == "goto"][-1]
        self.assertAlmostEqual(g[4], 0.1)

    # -- heartbeat (A4) --------------------------------------------------------

    def test_alive_heartbeat_at_1hz(self):
        self.r.tick()
        self.assertEqual(len(self.events("ARBITER_ALIVE")), 1)
        self.clock.t = 0.5
        self.r.tick()
        self.assertEqual(len(self.events("ARBITER_ALIVE")), 1)
        self.clock.t = 1.1
        self.r.tick()
        alive = self.events("ARBITER_ALIVE")
        self.assertEqual(len(alive), 2)
        self.assertIn("latched", alive[-1].payload)
        self.assertIn("lease_count", alive[-1].payload)

    def test_alive_carries_live_lease_table_with_ttl(self):
        # renewals are silent on the bus: the heartbeat is the only
        # truthful who-owns-what-now source (observability addendum)
        self.r.handle(intent("reflex", 50, "set_target", ["HEAD"],
                             {"head_pose": {"yaw": 0.01}}))
        self.clock.t = 0.2
        self.r.tick()
        (lease,) = self.events("ARBITER_ALIVE")[-1].payload["leases"]
        self.assertEqual((lease["resource"], lease["owner"],
                          lease["priority"]), ("HEAD", "reflex", 50))
        self.assertAlmostEqual(lease["expires_in_s"], 0.4, places=2)
