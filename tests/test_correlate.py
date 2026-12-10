"""Correlation instrument tests (spec Addendum C acceptance): the
synthetic-lag contract — inject a known lag, recover it within one sample
interval — plus poller behavior, all robot-free."""

import os
import tempfile
import time
import unittest

from embodiedlens.reachy import MockReachyController
from embodiedlens.tracing.correlate import (
    first_deviation, sync_flick, wave_deltas)
from embodiedlens.tracing.poller import StatePoller

DT = 0.02  # 50 Hz synthetic sampling


def synthetic_states(t0: float, onset: float, n: int = 200,
                     value: float = 1.0) -> list[dict]:
    """Antennas at REST until `onset`, then stepped to `value` (rest is
    ANTENNA_REST since 2026-08-28 — a 0 baseline now reads off-rest)."""
    from embodiedlens.reachy.interface import ANTENNA_REST
    out = []
    for i in range(n):
        t = t0 + i * DT
        out.append({"t_unix": 1000.0 + t, "t_mono": t,
                    "head_yaw": 0.0, "head_pitch": 0.0, "body_yaw": 0.0,
                    "ant_l": value if t >= onset else ANTENNA_REST[0],
                    "ant_r": value if t >= onset else ANTENNA_REST[1]})
    return out


class TestSyntheticLagRecovery(unittest.TestCase):
    def test_recovers_injected_lag_within_one_sample(self):
        injected_ms = 130.0
        t_event = 1.0
        states = synthetic_states(0.0, t_event + injected_ms / 1e3)
        events = [{"type": "WAVE",
                   "payload": {"t_frame": t_event,
                               "t_pub_unix": 1000.0 + t_event}}]
        (w,) = wave_deltas(events, states)
        self.assertAlmostEqual(w["delta_from_frame_ms"], injected_ms,
                               delta=DT * 1e3)
        self.assertAlmostEqual(w["delta_from_publish_ms"], injected_ms,
                               delta=DT * 1e3)

    def test_no_motion_yields_none(self):
        states = synthetic_states(0.0, onset=999.0)  # never moves
        events = [{"type": "WAVE", "payload": {"t_frame": 1.0,
                                               "t_pub_unix": 1001.0}}]
        (w,) = wave_deltas(events, states)
        self.assertIsNone(w["delta_from_frame_ms"])

    def test_baseline_is_pre_event_not_zero(self):
        # antennas already parked at 0.8 before the event: onset is the
        # departure from THAT baseline, not from zero
        states = synthetic_states(0.0, onset=0.0, value=0.8)
        for s in states:
            if s["t_mono"] >= 2.5:
                s["ant_l"] = s["ant_r"] = 0.2
        events = [{"type": "WAVE", "payload": {"t_frame": 2.0,
                                               "t_pub_unix": 1002.0}}]
        (w,) = wave_deltas(events, states)
        self.assertAlmostEqual(w["delta_from_frame_ms"], 500.0,
                               delta=DT * 1e3)

    def test_earlier_antenna_wins(self):
        states = synthetic_states(0.0, onset=999.0)
        for s in states:  # only the LEFT antenna moves, at t=1.2
            if s["t_mono"] >= 1.2:
                s["ant_l"] = 1.0
        t = first_deviation(states, "ant_l", "t_mono", 1.0)
        self.assertAlmostEqual(t, 1.2, delta=DT)
        events = [{"type": "WAVE", "payload": {"t_frame": 1.0,
                                               "t_pub_unix": 1001.0}}]
        (w,) = wave_deltas(events, states)
        self.assertAlmostEqual(w["delta_from_frame_ms"], 200.0,
                               delta=DT * 1e3)

    def test_second_wave_inside_guard_is_flagged(self):
        states = synthetic_states(0.0, onset=1.1, n=300)
        events = [{"type": "WAVE", "payload": {"t_frame": 1.0,
                                               "t_pub_unix": 1001.0}},
                  {"type": "WAVE", "payload": {"t_frame": 2.2,
                                               "t_pub_unix": 1002.2}}]
        w1, w2 = wave_deltas(events, states)
        self.assertFalse(w1["baseline_contaminated"])
        self.assertTrue(w2["baseline_contaminated"])  # 1.2 s after w1

    def test_off_rest_baseline_is_flagged(self):
        # antennas parked at 0.8 through the baseline window: flagged even
        # with no prior wave on record
        states = synthetic_states(0.0, onset=0.0, value=0.8)
        events = [{"type": "WAVE", "payload": {"t_frame": 2.0,
                                               "t_pub_unix": 1002.0}}]
        (w,) = wave_deltas(events, states)
        self.assertTrue(w["baseline_contaminated"])

    def test_sync_flick_onset(self):
        states = synthetic_states(0.0, onset=1.35)
        events = [{"type": "SYNC_FLICK",
                   "payload": {"t_mono": 1.0, "t_unix": 1001.0}}]
        s = sync_flick(events, states)
        self.assertAlmostEqual(s["onset_t_mono"], 1.35, delta=DT)


class TestStatePoller(unittest.TestCase):
    def test_streams_rows_and_reports_rate(self):
        with tempfile.TemporaryDirectory() as d:
            p = StatePoller(MockReachyController(), d, hz=100.0)
            p.start()
            time.sleep(0.3)
            p.stop()
            self.assertGreater(p.samples, 10)
            self.assertEqual(p.errors, 0)
            self.assertIsNotNone(p.achieved_hz())
            with open(os.path.join(d, "state_fast.csv")) as f:
                lines = f.read().splitlines()
            self.assertEqual(
                lines[0],
                "t_unix,t_mono,head_yaw,head_pitch,body_yaw,ant_l,ant_r")
            self.assertEqual(len(lines) - 1, p.samples)
            self.assertEqual(len(lines[1].split(",")), 7)

    def test_survives_get_state_errors(self):
        class Flaky(MockReachyController):
            def get_state(self):
                raise ConnectionError("daemon hiccup")
        with tempfile.TemporaryDirectory() as d:
            p = StatePoller(Flaky(), d, hz=100.0)
            p.start()
            time.sleep(0.25)
            p.stop()
            self.assertGreater(p.errors, 0)
            self.assertEqual(p.samples, 0)  # counted, not crashed



class TestTrackingLag(unittest.TestCase):
    def test_recovers_injected_closed_loop_lag(self):
        # rate chases error with a 140 ms lag: recover it within one grid step
        import math
        from embodiedlens.tracing.correlate import tracking_lag
        DT, LAG, K = 0.02, 0.14, 0.8
        n = 1500  # 30 s
        err = [0.25 * math.sin(2 * math.pi * 0.3 * i * DT)
               + 0.10 * math.sin(2 * math.pi * 0.9 * i * DT + 1.0)
               for i in range(n)]
        lagk = int(LAG / DT)
        yaw, y = [], 0.0
        for i in range(n):
            e = err[i - lagk] if i >= lagk else 0.0
            y += K * e * DT
            yaw.append(y)
        events = [{"type": "TRACKS",
                   "payload": {"t_frame": i * DT,
                               "tracks": [{"id": 1, "conf": 0.9,
                                           "bbox": [0, 0, 0, 0],
                                           "nose": [0.5 - err[i], 0.4]}]}}
                  for i in range(n)]
        states = [{"t_unix": 0.0, "t_mono": i * DT, "head_yaw": yaw[i],
                   "head_pitch": 0.0, "body_yaw": 0.0,
                   "ant_l": 0.0, "ant_r": 0.0} for i in range(n)]
        r = tracking_lag(events, states)
        self.assertIsNotNone(r)
        self.assertAlmostEqual(r["peak_lag_s"], LAG, delta=0.021)
        self.assertGreater(r["peak_coefficient"], 0.9)

    def test_movement_episodes_from_velocity(self):
        from embodiedlens.tracing.correlate import movement_episodes
        # still 2 s, move 1 s at 0.3/s, still 2 s
        vis = []
        x, t = 0.3, 0.0
        for i in range(250):
            t = i * 0.02
            if 2.0 <= t < 3.0:
                x += 0.3 * 0.02
            vis.append({"type": "TRACKS",
                        "payload": {"t_frame": t,
                                    "tracks": [{"id": 1, "conf": 0.9,
                                                "bbox": [0, 0, 0, 0],
                                                "nose": [x, 0.4]}]}})
        eps = movement_episodes(vis)
        self.assertEqual(len(eps), 1)
        self.assertAlmostEqual(eps[0]["t_onset"], 2.0, delta=0.1)
        self.assertAlmostEqual(eps[0]["t_offset"], 3.0, delta=0.1)


if __name__ == "__main__":
    unittest.main()
