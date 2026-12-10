"""Arbiter slice-A tests (spec 2026-08-27) — written FIRST, per the plan.

Pure logic, injectable clock and state-reader, no robot. The centerpiece
is the blueprint §13 five-way deliberate conflict run TWICE with
bit-identical event transcripts (the determinism phase gate). Adversarial
checklist items 3, 4, 5 are named tests.
"""

import unittest

from embodiedlens.arbiter.core import (
    LEASE_TTL_S, PRIORITY, RESOURCES, Arbiter)


class Harness:
    """Deterministic clock + pose source + event transcript."""

    def __init__(self):
        self.t = 1000.0
        self.pose = {"yaw": 0.0, "pitch": 0.0, "body": 0.0}
        self.events = []

    def now(self):
        return self.t

    def read_pose(self):
        return dict(self.pose)

    def on_event(self, type_, payload):
        self.events.append((type_, dict(payload)))

    def make(self):
        return Arbiter(state_reader=self.read_pose, on_event=self.on_event,
                       now=self.now)


def five_way(h, a):
    """The blueprint's deliberate conflict, as a scripted sequence."""
    out = []
    out.append(a.request("tracker", PRIORITY["SOCIAL_REFLEX"],
                         ["HEAD", "BODY"]))          # tracker LOOK_LEFT
    h.t += 0.1
    out.append(a.request("idle", PRIORITY["IDLE"], ["HEAD"]))   # idle TILT
    h.t += 0.1
    out.append(a.request("vlm", PRIORITY["CONVERSATION"], ["HEAD"]))  # NOD
    h.t += 0.1
    out.append(a.request("remote", PRIORITY["REMOTE_MANUAL"],
                         ["HEAD"]))                  # remote LOOK_RIGHT
    h.t += 0.1
    out.append(a.stop("safety", "test"))             # safety STOP
    h.t += 0.1
    out.append(a.request("tracker", PRIORITY["SOCIAL_REFLEX"], ["HEAD"]))
    h.t += 0.1
    out.append(a.release("pranav"))
    h.t += 0.1
    out.append(a.request("tracker", PRIORITY["SOCIAL_REFLEX"], ["HEAD"]))
    return out


class TestFiveWayDeterminism(unittest.TestCase):
    def test_same_sequence_same_safe_outcome_twice(self):
        runs = []
        for _ in range(2):
            h = Harness()
            a = h.make()
            outcomes = five_way(h, a)
            runs.append((outcomes, h.events))
        self.assertEqual(runs[0], runs[1])  # bit-identical transcripts

    def test_five_way_resolution_is_the_safe_one(self):
        h = Harness()
        a = h.make()
        r = five_way(h, a)
        self.assertEqual(r[0][0], "granted")    # tracker takes HEAD+BODY
        self.assertEqual(r[1][0], "rejected")   # idle loses to tracker
        self.assertEqual(r[2][0], "granted")    # vlm preempts tracker HEAD
        self.assertEqual(r[3][0], "granted")    # remote preempts vlm
        self.assertEqual(r[4][0], "stopped")    # stop latches
        self.assertEqual(r[5][0], "rejected")   # tracker blocked by latch
        self.assertEqual(r[6][0], "released")
        self.assertEqual(r[7][0], "granted")    # tracker resumes after release
        # tracker kept BODY through the HEAD preemptions
        self.assertNotIn("BODY", [e[1].get("resource") for e in h.events
                                  if e[0] == "LEASE_REVOKED"
                                  and e[1].get("owner") == "tracker"
                                  and e[1].get("by") != "stop"])


class TestLeaseMechanics(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.a = self.h.make()

    def test_equals_never_preempt(self):
        self.a.request("one", 50, ["HEAD"])
        r = self.a.request("two", 50, ["HEAD"])
        self.assertEqual(r[0], "rejected")
        self.assertEqual(r[1]["held_by"], "one")

    def test_renewal_extends_ttl_silence_expires(self):
        self.a.request("one", 50, ["HEAD"])
        self.h.t += 0.5
        self.a.request("one", 50, ["HEAD"])      # renew at t+0.5
        self.h.t += 0.5
        self.a.tick()                             # t+1.0 < renewal+TTL
        r = self.a.request("two", 20, ["HEAD"])   # lower prio: still held
        self.assertEqual(r[0], "rejected")
        self.h.t += LEASE_TTL_S + 0.01            # silence past TTL
        self.a.tick()
        r = self.a.request("two", 20, ["HEAD"])
        self.assertEqual(r[0], "granted")

    def test_multi_resource_grant_is_atomic(self):
        self.a.request("holder", 60, ["BODY"])
        r = self.a.request("wants_both", 50, ["HEAD", "BODY"])
        self.assertEqual(r[0], "rejected")        # BODY blocked -> nothing granted
        r2 = self.a.request("third", 20, ["HEAD"])
        self.assertEqual(r2[0], "granted")        # HEAD was never taken

    def test_preemption_emits_revoke_for_old_holder(self):
        self.a.request("low", 40, ["HEAD"])
        self.a.request("high", 80, ["HEAD"])
        revs = [e for e in self.h.events if e[0] == "LEASE_REVOKED"]
        self.assertEqual(revs[-1][1]["owner"], "low")
        self.assertEqual(revs[-1][1]["by"], "high")

    def test_unknown_resource_rejected(self):
        r = self.a.request("x", 50, ["ELBOW"])
        self.assertEqual(r[0], "rejected")
        self.assertIn("ELBOW", r[1]["reason"])
        self.assertEqual(set(RESOURCES) & {"ELBOW"}, set())


class TestStopLatch(unittest.TestCase):
    def setUp(self):
        self.h = Harness()
        self.a = self.h.make()

    def test_adversarial_3_stop_beats_queued_intent(self):
        # arrival order decides: stop processed first, the intent that was
        # 'simultaneous' is rejected by the latch
        self.a.stop("watchdog", "test")
        r = self.a.request("tracker", 50, ["HEAD"])
        self.assertEqual(r[0], "rejected")
        self.assertEqual(r[1]["reason"], "stop_latched")

    def test_adversarial_4_two_stops_one_release(self):
        self.a.stop("a", "r1")
        r2 = self.a.stop("b", "r2")
        self.assertEqual(r2[0], "stopped")        # idempotent, still one latch
        self.assertEqual(self.a.release("pranav")[0], "released")
        self.assertFalse(self.a.stop_latched)
        self.assertEqual(self.a.release("pranav")[0], "noop")

    def test_stop_revokes_everything_and_freeze_pose_is_measured(self):
        self.a.request("tracker", 50, ["HEAD", "BODY"])
        self.h.pose["yaw"] = 0.42                  # robot mid-swivel
        r = self.a.stop("pranav", "too close")
        self.assertEqual(r[0], "stopped")
        self.assertEqual(r[1]["freeze_pose"]["yaw"], 0.42)
        self.assertEqual(self.a.leases, {})

    def test_adversarial_5_regrant_carries_moved_pose(self):
        self.a.request("tracker", 50, ["HEAD"])
        self.a.request("remote", 80, ["HEAD"])     # preempted
        self.h.pose["yaw"] = 0.5                   # robot moved meanwhile
        self.h.t += LEASE_TTL_S + 0.01
        self.a.tick()                              # remote went quiet
        r = self.a.request("tracker", 50, ["HEAD"])
        self.assertEqual(r[0], "granted")
        self.assertEqual(r[1]["pose"]["yaw"], 0.5)  # reality, not recollection
        grants = [e for e in self.h.events if e[0] == "LEASE_GRANTED"]
        self.assertEqual(grants[-1][1]["pose"]["yaw"], 0.5)


if __name__ == "__main__":
    unittest.main()
