"""A2 (spec 2026-08-28 observability): server-side span builder (pinned
decision 3). Includes adversarial item 4 (lost REVOKED on the
at-most-once bus → 'assumed' close, never silently wrong) and a
REAL-DATA fixture: replaying run_0045's archived lease events must
reproduce the known 2026-08-28 steal timeline."""

import json
import os
import unittest

from embodiedlens.observer.spans import ASSUME_AFTER_S, SpanBuilder


def fr(type_, payload, t):
    """A gated frame as the store emits it (only the keys spans uses)."""
    return {"seq": 0, "t_mono": t, "t_unix": 1000.0 + t,
            "channel": "arbiter", "type": type_, "source": "arbiter",
            "payload": payload}


def grant(owner, resources, t, priority=50):
    return fr("LEASE_GRANTED", {"owner": owner, "resources": resources,
                                "priority": priority, "pose": {}}, t)


def revoke(owner, resource, by, t):
    return fr("LEASE_REVOKED", {"owner": owner, "resource": resource,
                                "by": by}, t)


class TestSpanBuilder(unittest.TestCase):
    def setUp(self):
        self.b = SpanBuilder()

    def test_grant_then_revoke_closes_a_span(self):
        self.assertEqual(self.b.feed(grant("reflex", ["HEAD", "BODY"], 1.0)),
                         [])
        (s,) = self.b.feed(revoke("reflex", "HEAD", "remote", 2.5))
        self.assertEqual((s.resource, s.owner, s.t_start, s.t_end,
                          s.end_reason),
                         ("HEAD", "reflex", 1.0, 2.5, "revoked"))
        self.assertEqual([o.resource for o in self.b.open_spans()], ["BODY"])

    def test_ttl_and_stop_end_reasons(self):
        self.b.feed(grant("reflex", ["HEAD"], 1.0))
        (s,) = self.b.feed(revoke("reflex", "HEAD", "ttl", 1.7))
        self.assertEqual(s.end_reason, "ttl")
        self.b.feed(grant("idle", ["BODY"], 2.0, priority=20))
        (s2,) = self.b.feed(revoke("idle", "BODY", "stop", 2.2))
        self.assertEqual(s2.end_reason, "stop")

    def test_renewal_silence_keeps_span_open(self):
        self.b.feed(grant("reflex", ["HEAD"], 1.0))
        # plenty of unrelated traffic later — the lease renews silently
        self.b.feed(fr("INTENT", {"owner": "reflex"}, 50.0))
        self.assertEqual(len(self.b.open_spans()), 1)

    def test_stop_latch_is_one_span_despite_republish(self):
        self.b.feed(fr("STOP_ACTIVE", {"source": "estop"}, 5.0))
        for t in (6.0, 7.0, 8.0):  # 1 Hz republish must not spawn spans
            self.b.feed(fr("STOP_ACTIVE", {"source": "republish"}, t))
        (s,) = self.b.feed(fr("STOP_RELEASED", {"source": "estop"}, 9.0))
        self.assertEqual((s.resource, s.t_start, s.t_end), ("STOP", 5.0, 9.0))

    def test_lost_revoke_closes_assumed_on_contradicting_alive(self):
        # adversarial 4: REVOKED lost on the at-most-once bus
        self.b.feed(grant("reflex", ["HEAD"], 1.0))
        # ALIVE says zero leases, long after 2xTTL of silence
        t = 1.0 + ASSUME_AFTER_S + 0.1
        (s,) = self.b.feed(fr("ARBITER_ALIVE", {"lease_count": 0}, t))
        self.assertEqual(s.end_reason, "assumed")
        self.assertEqual(self.b.open_spans(), [])

    def test_alive_within_grace_does_not_assume(self):
        self.b.feed(grant("reflex", ["HEAD"], 1.0))
        self.assertEqual(
            self.b.feed(fr("ARBITER_ALIVE", {"lease_count": 0}, 1.5)), [])
        self.assertEqual(len(self.b.open_spans()), 1)

    def test_regrant_over_stale_open_closes_assumed(self):
        self.b.feed(grant("reflex", ["HEAD"], 1.0))
        closed = self.b.feed(grant("idle", ["HEAD"], 4.0, priority=20))
        self.assertEqual([(s.owner, s.end_reason) for s in closed],
                         [("reflex", "assumed")])


class TestRealSessionFixture(unittest.TestCase):
    """The 2026-08-28 slice-B session, replayed: the steal timeline the
    lease archive proved must fall out of the builder unchanged."""

    RUN = "docs/results/run_0045/events.jsonl"

    @unittest.skipUnless(os.path.exists(RUN), "run_0045 artifact not local")
    def test_run_0045_steal_timeline_reproduced(self):
        b = SpanBuilder()
        closed = []
        with open(self.RUN) as f:
            lines = f.readlines()
        for line in lines:
            d = json.loads(line)
            if d["type"].startswith(("LEASE_", "STOP_", "ARBITER_")):
                closed += b.feed({"t_mono": d["t_unix"],  # archive is wall
                                  "type": d["type"],
                                  "payload": d.get("payload", {})})
        closed += b.open_spans()
        steals = [s for s in closed if s.owner == "idle-contender"
                  and s.resource == "HEAD"]
        self.assertEqual(len(steals), 4)          # the 4 P5 steals
        self.assertTrue(all(s.priority == 20 for s in steals))
        stops = [s for s in closed if s.resource == "STOP"]
        self.assertEqual(len(stops), 1)           # the P6 latch, once
        self.assertGreater(stops[0].t_end - stops[0].t_start, 3.0)
        reflex_head = [s for s in closed
                       if s.owner == "reflex" and s.resource == "HEAD"]
        self.assertGreater(len(reflex_head), 5)   # steal/reclaim churn


if __name__ == "__main__":
    unittest.main()
