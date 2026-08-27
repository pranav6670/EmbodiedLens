"""IoU tracker lifecycle tests (pure, Mac-side, test-first)."""

import unittest

from embodiedlens.perception.tracker import IouTracker, iou

BOX_A = (0.40, 0.30, 0.60, 0.90)
BOX_A_MOVED = (0.42, 0.30, 0.62, 0.90)   # high IoU with BOX_A
BOX_B = (0.05, 0.30, 0.20, 0.85)         # disjoint from BOX_A


class TestIou(unittest.TestCase):
    def test_identical(self):
        self.assertAlmostEqual(iou(BOX_A, BOX_A), 1.0)

    def test_disjoint(self):
        self.assertEqual(iou(BOX_A, BOX_B), 0.0)

    def test_partial(self):
        self.assertGreater(iou(BOX_A, BOX_A_MOVED), 0.7)


class TestTrackerLifecycle(unittest.TestCase):
    def setUp(self):
        self.tr = IouTracker(confirm_hits=3, max_misses=4)

    def test_confirm_after_hits_fires_entered_once(self):
        u1 = self.tr.update([(BOX_A, 0.9)])
        u2 = self.tr.update([(BOX_A, 0.9)])
        u3 = self.tr.update([(BOX_A, 0.9)])
        self.assertEqual((u1.entered, u2.entered), ([], []))
        self.assertEqual(len(u1.tracks), 0)  # tentative: not exposed
        self.assertEqual(u3.entered, [1])
        self.assertEqual([t.id for t in u3.tracks], [1])
        u4 = self.tr.update([(BOX_A, 0.9)])
        self.assertEqual(u4.entered, [])  # entered fires exactly once

    def test_moving_person_keeps_id(self):
        for _ in range(3):
            self.tr.update([(BOX_A, 0.9)])
        u = self.tr.update([(BOX_A_MOVED, 0.9)])
        self.assertEqual([t.id for t in u.tracks], [1])
        self.assertEqual(u.tracks[0].bbox, BOX_A_MOVED)

    def test_two_people_two_ids(self):
        for _ in range(3):
            u = self.tr.update([(BOX_A, 0.9), (BOX_B, 0.8)])
        self.assertEqual(sorted(t.id for t in u.tracks), [1, 2])

    def test_exit_after_max_misses(self):
        for _ in range(3):
            self.tr.update([(BOX_A, 0.9)])
        exited = []
        for _ in range(5):  # max_misses=4 -> exits on the 5th empty frame
            exited += self.tr.update([]).exited
        self.assertEqual(exited, [1])

    def test_coasting_survives_short_occlusion(self):
        for _ in range(3):
            self.tr.update([(BOX_A, 0.9)])
        self.tr.update([])  # one missed frame
        u = self.tr.update([(BOX_A_MOVED, 0.9)])
        self.assertEqual([t.id for t in u.tracks], [1])
        self.assertEqual(u.exited, [])

    def test_tentative_vanishing_is_silent(self):
        self.tr.update([(BOX_A, 0.9)])  # single-frame false positive
        for _ in range(6):
            u = self.tr.update([])
            self.assertEqual((u.entered, u.exited, u.tracks), ([], [], []))

    def test_ids_never_reused(self):
        for _ in range(3):
            self.tr.update([(BOX_A, 0.9)])
        for _ in range(5):
            self.tr.update([])  # person 1 exits
        for _ in range(3):
            u = self.tr.update([(BOX_A, 0.9)])  # same spot, new person
        self.assertEqual([t.id for t in u.tracks], [2])


if __name__ == "__main__":
    unittest.main()
