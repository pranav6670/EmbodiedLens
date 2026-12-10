"""A4 (spec 2026-08-28 observability): SSE hub logic, framework-free —
adversarial 1 (slow client never blocks ingest; drop-oldest + visible
counter) and adversarial 2 (catch-up/live seq dedupe contract)."""

import unittest

from embodiedlens.observer.hub import CLIENT_QUEUE, SseHub


def frame(seq):
    return {"seq": seq, "t_mono": float(seq), "type": "X", "payload": {}}


class TestSseHub(unittest.TestCase):
    def setUp(self):
        self.h = SseHub()

    def test_catchup_then_live_no_gap_no_dupe(self):
        ring = [frame(i) for i in range(5)]
        c = self.h.attach(ring)
        # events 3,4 arrive again live (the classic snapshot race) + new 5
        for i in (3, 4, 5):
            self.h.broadcast(frame(i))
        seqs = [f["seq"] for f in c.drain()]
        self.assertEqual(seqs, [0, 1, 2, 3, 4, 5])  # complete, no dupes

    def test_slow_client_drops_oldest_never_blocks(self):
        c = self.h.attach([])
        for i in range(CLIENT_QUEUE + 300):
            self.h.broadcast(frame(i))   # returns instantly regardless
        out = c.drain()
        self.assertEqual(len(out), CLIENT_QUEUE)
        self.assertEqual(out[-1]["seq"], CLIENT_QUEUE + 300 - 1)  # newest kept
        self.assertEqual(c.dropped, 300)  # visible counter (adversarial 1)

    def test_detach_stops_delivery(self):
        c = self.h.attach([])
        self.h.detach(c)
        self.h.broadcast(frame(1))
        self.assertEqual(c.drain(), [])

    def test_many_clients_isolated(self):
        a = self.h.attach([])
        b = self.h.attach([])
        self.h.broadcast(frame(1))
        a.drain()
        self.h.broadcast(frame(2))
        self.assertEqual([f["seq"] for f in a.drain()], [2])
        self.assertEqual([f["seq"] for f in b.drain()], [1, 2])


if __name__ == "__main__":
    unittest.main()
