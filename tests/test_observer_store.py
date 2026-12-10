"""A1 (spec 2026-08-28 observability): ingest gate, seq, ring, JSONL
rotation. Named tests cover adversarial item 6 (disk cap: oldest-not-
active deletion) and the sampling gate that is the disturbance lever."""

import json
import os
import tempfile
import unittest

from embodiedlens.events import Event
from embodiedlens.observer.store import (DOWNSAMPLE_HZ, DOWNSAMPLE_TYPES,
                                         EventStore, RING_SIZE)


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def ev(type_="LEASE_GRANTED", payload=None, t_unix=1000.0):
    return Event(type=type_, source="test", payload=payload or {},
                 t_unix=t_unix)


class TestGateAndSeq(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.clock = Clock()
        self.s = EventStore(self.dir, now=self.clock,
                            wall=lambda: 1000.0 + self.clock.t)

    def test_safety_and_arbitration_pass_100_percent(self):
        for t in ("LEASE_GRANTED", "LEASE_REVOKED", "LEASE_REJECTED",
                  "STOP_ACTIVE", "STOP_RELEASED", "ARBITER_ALIVE",
                  "INTENT", "SAFETY_STOP", "WAVE_DETECTED", "SETTLE"):
            for _ in range(50):
                self.clock.t += 0.001  # 1000 Hz burst
                self.assertIsNotNone(self.s.ingest("arbiter", ev(t)),
                                     f"{t} must never be dropped")

    def test_tracks_downsampled_to_5hz(self):
        kept = 0
        for i in range(100):  # 20 Hz for 5 s
            self.clock.t += 0.05
            if self.s.ingest("perception",
                             ev("PERSON_TRACK_UPDATED")) is not None:
                kept += 1
        self.assertLessEqual(kept, 5.5 * 5)   # ≤ 5 Hz (+slack)
        self.assertGreaterEqual(kept, 4 * 5)  # but not starved

    def test_seq_strictly_monotonic_across_types(self):
        seqs = []
        for i in range(20):
            self.clock.t += 0.3
            f = self.s.ingest("arbiter", ev())
            seqs.append(f["seq"])
        self.assertEqual(seqs, sorted(set(seqs)))

    def test_frame_resolves_t_mono_from_payload_or_offset(self):
        f = self.s.ingest("arbiter", ev(payload={"t_mono": 42.5}))
        self.assertEqual(f["t_mono"], 42.5)
        # no payload t_mono: derived from t_unix via the store's offset
        f2 = self.s.ingest("arbiter", ev(t_unix=1000.0 + self.clock.t))
        self.assertAlmostEqual(f2["t_mono"], self.clock.t, delta=0.01)


class TestRingAndRotation(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.clock = Clock()
        self.s = EventStore(self.dir, now=self.clock,
                            wall=lambda: 1000.0 + self.clock.t)

    def test_ring_bounded(self):
        for i in range(RING_SIZE + 500):
            self.clock.t += 0.001
            self.s.ingest("arbiter", ev())
        ring = self.s.ring()
        self.assertEqual(len(ring), RING_SIZE)
        self.assertEqual(ring[-1]["seq"], RING_SIZE + 500 - 1)

    def test_jsonl_lines_match_results_shape(self):
        self.s.ingest("arbiter", ev(payload={"owner": "reflex"}))
        self.s.close()
        (fname,) = [f for f in os.listdir(self.dir) if f.endswith(".jsonl")]
        (line,) = open(os.path.join(self.dir, fname)).read().splitlines()
        d = json.loads(line)
        for k in ("seq", "t_mono", "t_unix", "channel", "type", "payload"):
            self.assertIn(k, d)
        self.assertEqual(d["payload"]["owner"], "reflex")

    def test_rotation_deletes_oldest_never_active(self):
        # adversarial 6: three boot files, cap forces deletion of the OLDEST
        for i in range(3):
            path = os.path.join(self.dir, f"events-000{i}.jsonl")
            with open(path, "w") as f:
                f.write("x" * 1000)
        s = EventStore(self.dir, now=self.clock,
                       wall=lambda: 1000.0 + self.clock.t,
                       max_bytes=2500)  # forces eviction of oldest file(s)
        s.ingest("arbiter", ev())
        s.close()
        left = sorted(os.listdir(self.dir))
        self.assertNotIn("events-0000.jsonl", left)      # oldest gone
        self.assertTrue(any(f != "events-0001.jsonl" and f.endswith(".jsonl")
                            for f in left))              # active survived
        self.assertTrue(s.active_path and
                        os.path.exists(s.active_path))   # never self-deleted


if __name__ == "__main__":
    unittest.main()
