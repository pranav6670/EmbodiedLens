"""FrameStore seqlock tests (Mac-side; shared_memory works everywhere)."""

import struct
import time
import unittest
import uuid

from embodiedlens.perception.framestore import _SEQ, FrameStore, FrameView


class TestFrameStore(unittest.TestCase):
    def setUp(self):
        self.name = f"el_test_{uuid.uuid4().hex[:8]}"
        self.store = FrameStore(max_bytes=64, name=self.name)
        self.view = FrameView(max_bytes=64, name=self.name)

    def tearDown(self):
        self.view.close()
        self.store.close(unlink=True)

    def test_empty_returns_none(self):
        self.assertIsNone(self.view.latest())

    def test_latest_wins(self):
        t = time.monotonic()
        self.store.write(b"frame-one!" + b"\x00" * 6, 4, 2, t)
        self.store.write(b"frame-two!" + b"\x00" * 6, 4, 2, t + 0.016)
        self.store.write(b"frame-three!" + b"\x00" * 4, 4, 2, t + 0.033)
        data, w, h, seq, t_mono = self.view.latest()
        self.assertTrue(data.startswith(b"frame-three!"))
        self.assertEqual((w, h), (4, 2))
        self.assertEqual(seq, 6)  # 3 writes × 2
        self.assertAlmostEqual(t_mono, t + 0.033, places=6)

    def test_mid_write_slot_skipped(self):
        t = time.monotonic()
        self.store.write(b"good", 2, 1, t)       # slot 1 (seq 2)
        self.store.write(b"newer", 2, 1, t + 1)  # slot 0 (seq 4)
        # simulate the writer caught mid-write on slot 0 (odd seq)
        base = 0 * self.store.slot_bytes
        _SEQ.pack_into(self.store.shm.buf, base, 5)
        data, _, _, seq, _ = self.view.latest()
        self.assertEqual(data, b"good")  # falls back to the consistent slot
        self.assertEqual(seq, 2)

    def test_stale_segment_replaced_on_create(self):
        # a second writer with the same name must not crash (unclean-death
        # recovery, same lesson as the bus ipc file)
        store2 = FrameStore(max_bytes=64, name=self.name)
        store2.write(b"fresh", 1, 1, time.monotonic())
        view2 = FrameView(max_bytes=64, name=self.name)
        self.assertEqual(view2.latest()[0], b"fresh")
        view2.close()
        store2.close(unlink=True)
        self.store.shm.close()  # original segment was replaced; just unmap
        self.store.close = lambda unlink=True: None


if __name__ == "__main__":
    unittest.main()
