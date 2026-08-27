"""Wave-detector logic tests (pure, Mac-side, synthetic trajectories)."""

import math
import unittest

from embodiedlens.perception.gesture import WaveDetector

RAISED_Y, ELBOW_Y = 0.30, 0.45   # wrist above elbow (image y down)
LOWERED_Y = 0.60


def feed_sine(wd, track=1, side="right", t0=0.0, seconds=1.5, hz=1.5,
              amp=0.05, fps=25, wrist_y=RAISED_Y):
    """Simulated waving wrist at 25 Hz observation; returns first firing."""
    n = int(seconds * fps)
    for i in range(n):
        t = t0 + i / fps
        x = 0.5 + amp * math.sin(2 * math.pi * hz * (t - t0))
        conf = wd.observe(track, side, t, x, wrist_y, ELBOW_Y, kp_conf=0.9)
        if conf is not None:
            return t - t0, conf
    return None, None


class TestWaveDetector(unittest.TestCase):
    def test_wave_fires_within_window(self):
        lag, conf = feed_sine(WaveDetector())
        self.assertIsNotNone(lag)
        self.assertLess(lag, 1.5)       # fires before the feed ends
        self.assertGreater(lag, 0.3)    # cannot fire faster than ~1 period
        self.assertGreater(conf, 0.5)

    def test_static_raised_hand_never_fires(self):
        wd = WaveDetector()
        for i in range(50):
            self.assertIsNone(wd.observe(1, "right", i / 25, 0.5,
                                         RAISED_Y, ELBOW_Y, 0.9))

    def test_lowered_oscillation_never_fires(self):
        lag, _ = feed_sine(WaveDetector(), wrist_y=LOWERED_Y)
        self.assertIsNone(lag)

    def test_monotonic_drift_never_fires(self):
        wd = WaveDetector()
        for i in range(50):  # walking: x drifts one way, no direction change
            self.assertIsNone(wd.observe(1, "right", i / 25, 0.3 + i * 0.004,
                                         RAISED_Y, ELBOW_Y, 0.9))

    def test_jitter_below_amplitude_never_fires(self):
        wd = WaveDetector()
        for i in range(50):  # keypoint noise: ±0.005 around a point
            x = 0.5 + (0.005 if i % 2 else -0.005)
            self.assertIsNone(wd.observe(1, "right", i / 25, x,
                                         RAISED_Y, ELBOW_Y, 0.9))

    def test_cooldown_blocks_then_allows(self):
        wd = WaveDetector(cooldown_s=2.0)
        lag1, _ = feed_sine(wd)
        self.assertIsNotNone(lag1)
        lag2, _ = feed_sine(wd, t0=lag1 + 0.1)     # inside cooldown
        self.assertIsNone(lag2)
        lag3, _ = feed_sine(wd, t0=lag1 + 2.5)     # cooldown expired
        self.assertIsNotNone(lag3)

    def test_lowering_hand_clears_history(self):
        wd = WaveDetector()
        # half a wave raised, then lowered once, then half a wave again:
        # the two halves must NOT stitch into one wave
        for i in range(8):
            wd.observe(1, "right", i / 25,
                       0.5 + 0.05 * math.sin(2 * math.pi * 1.5 * i / 25),
                       RAISED_Y, ELBOW_Y, 0.9)
        wd.observe(1, "right", 9 / 25, 0.5, LOWERED_Y, ELBOW_Y, 0.9)
        fired = False
        for i in range(10, 18):
            if wd.observe(1, "right", i / 25,
                          0.5 + 0.05 * math.sin(2 * math.pi * 1.5 * i / 25),
                          RAISED_Y, ELBOW_Y, 0.9):
                fired = True
        self.assertFalse(fired)

    def test_two_tracks_independent(self):
        wd = WaveDetector()
        lag, _ = feed_sine(wd, track=1)
        self.assertIsNotNone(lag)
        lag2, _ = feed_sine(wd, track=2, t0=0.0)  # other track, own cooldown
        self.assertIsNotNone(lag2)


class TestPlausiblePerson(unittest.TestCase):
    def test_phantom_furniture_rejected(self):
        from embodiedlens.perception.personhood import plausible_person
        # the Day-10 phantom: every keypoint < 0.19
        self.assertFalse(plausible_person([0.18, 0.07, 0.1] + [0.05] * 14))

    def test_real_person_passes(self):
        from embodiedlens.perception.personhood import plausible_person
        confs = [0.9, 0.85, 0.8] + [0.2] * 14  # head visible, rest occluded
        self.assertTrue(plausible_person(confs))

    def test_boundary_needs_two(self):
        from embodiedlens.perception.personhood import plausible_person
        self.assertFalse(plausible_person([0.9] + [0.1] * 16))
        self.assertTrue(plausible_person([0.9, 0.31] + [0.1] * 15))


class TestTrackerMatches(unittest.TestCase):
    def test_matches_map_detections_to_track_ids(self):
        from embodiedlens.perception.tracker import IouTracker
        tr = IouTracker()
        a = (0.4, 0.3, 0.6, 0.9)
        b = (0.05, 0.3, 0.2, 0.85)
        u1 = tr.update([(a, 0.9), (b, 0.8)])
        self.assertEqual(set(u1.matches.keys()), {0, 1})
        ids_first = u1.matches
        u2 = tr.update([(b, 0.8), (a, 0.9)])  # swapped order
        self.assertEqual(u2.matches[0], ids_first[1])  # b keeps its id
        self.assertEqual(u2.matches[1], ids_first[0])  # a keeps its id


if __name__ == "__main__":
    unittest.main()
