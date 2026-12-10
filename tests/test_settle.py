"""F5b detect-and-settle (spec 2026-08-27 Amendment, approved 2026-08-28):
after an antenna gesture, watch ~1 s of state samples; a hunting servo
(bistable stiction limit cycle, runs 0048-0050) gets a rest re-goto —
the re-roll — bounded to MAX_RETRIES per gesture."""

import unittest

from embodiedlens.reachy import MockReachyController
from embodiedlens.reachy.interface import ANTENNA_REST, RobotState
from embodiedlens.reflex.settle import (APPROACH_OFFSETS, AntennaSettle,
                                        CHECK_DELAY_S, HUNT_SD_MIN,
                                        MAX_RETRIES, RETURN_DELAY_S,
                                        WINDOW_S)


def state(ant_l: float, ant_r: float) -> RobotState:
    return RobotState(timestamp=0.0,
                      head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                                 "pitch": 0, "yaw": 0},
                      antennas=[ant_l, ant_r], body_yaw=0.0,
                      control_mode="enabled", doa={})


class Harness:
    """Scripted clock + antenna feed; drives one full watch window."""

    def __init__(self):
        self.c = MockReachyController()
        self.t = 0.0
        self.feed = lambda i: (ANTENNA_REST[0], ANTENNA_REST[1])
        self._i = 0
        self.s = AntennaSettle(self.c, self._read, now=lambda: self.t)

    def _read(self) -> RobotState:
        l, r = self.feed(self._i)
        self._i += 1
        return state(l, r)

    def run_window(self, n_samples: int = 40):
        """gesture already signalled: step through the window at ~40 Hz."""
        self.t += CHECK_DELAY_S + 0.001
        out = None
        for _ in range(n_samples):
            out = self.s.tick()
            self.t += WINDOW_S / n_samples
        self.t += 0.01
        return self.s.tick()  # window closes: the verdict tick

    def finish_settle_move(self):
        """After a 'reroll': let phase 2 (the directional return) fire."""
        self.t += RETURN_DELAY_S + 0.01
        self.s.tick()

    def rest_gotos(self):
        return [x for x in self.c.calls
                if x[0] == "goto" and x[2] is not None
                and tuple(x[2]) == ANTENNA_REST]

    def approach_gotos(self):
        offsets = [round(x[2][0] - ANTENNA_REST[0], 9) for x in self.c.calls
                   if x[0] == "goto" and x[2] is not None
                   and tuple(x[2]) != ANTENNA_REST]
        return offsets  # the per-attempt excursion sizes, in order


def hunting_feed(i: int):
    # ~half the samples alternate sign: zc-rate far above threshold, sd
    # well above HUNT_SD_MIN — the measured hunt shape (sd 0.002-0.004)
    wobble = 0.003 if i % 2 == 0 else -0.003
    return (ANTENNA_REST[0], ANTENNA_REST[1] + wobble)


class TestAntennaSettle(unittest.TestCase):
    def setUp(self):
        self.h = Harness()

    def test_idle_ticks_do_nothing(self):
        for _ in range(5):
            self.assertIsNone(self.h.s.tick())
        self.assertEqual(self.h.c.calls, [])  # not even a state read

    def test_quiet_antennas_clear_without_motion(self):
        self.h.s.gesture_done()
        self.assertEqual(self.h.run_window(), "clear")
        self.assertEqual(self.h.rest_gotos(), [])

    def test_hunting_antenna_triggers_directional_settle(self):
        self.h.feed = hunting_feed
        self.h.s.gesture_done()
        self.assertEqual(self.h.run_window(), "reroll")
        # phase 1 (excursion) fired at the verdict; phase 2 after the delay
        self.assertEqual(self.h.approach_gotos(), [APPROACH_OFFSETS[0]])
        self.assertEqual(len(self.h.rest_gotos()), 0)
        self.h.finish_settle_move()
        self.assertEqual(len(self.h.rest_gotos()), 1)

    def test_retries_are_bounded_and_escalate_then_gives_up(self):
        self.h.feed = hunting_feed
        self.h.s.gesture_done()
        for _ in range(MAX_RETRIES):
            self.assertEqual(self.h.run_window(), "reroll")
            self.h.finish_settle_move()
        self.assertEqual(self.h.run_window(), "gave_up")
        # excursions escalate toward wave-scale (run_0062: hard hunts
        # resist small moves, a full wave cleared one instantly)
        self.assertEqual(self.h.approach_gotos(),
                         list(APPROACH_OFFSETS[:MAX_RETRIES]))
        self.assertEqual(len(self.h.rest_gotos()), MAX_RETRIES)
        # and it goes quiet — no endless re-watching
        self.assertIsNone(self.h.s.tick())

    def test_new_gesture_resets_retries(self):
        self.h.feed = hunting_feed
        self.h.s.gesture_done()
        for _ in range(MAX_RETRIES):
            self.h.run_window()
            self.h.finish_settle_move()
        self.h.run_window()  # gave_up
        self.h.s.gesture_done()  # a NEW external gesture
        self.assertEqual(self.h.run_window(), "reroll")

    def test_insufficient_samples_is_not_a_verdict(self):
        self.h.s.gesture_done()
        self.assertEqual(self.h.run_window(n_samples=5), "insufficient")
        self.assertEqual(self.h.rest_gotos(), [])

    def test_tiny_noise_below_sd_floor_is_clear(self):
        # quantization-level wobble (sd < HUNT_SD_MIN) alternates signs but
        # must NOT count as a hunt
        self.h.feed = lambda i: (ANTENNA_REST[0],
                                 ANTENNA_REST[1]
                                 + (HUNT_SD_MIN / 4 if i % 2 == 0
                                    else -HUNT_SD_MIN / 4))
        self.h.s.gesture_done()
        self.assertEqual(self.h.run_window(), "clear")

    def test_events_carry_the_evidence(self):
        seen = []
        self.h.s = AntennaSettle(self.h.c, self.h._read,
                                 on_event=seen.append, now=lambda: self.h.t)
        self.h.feed = hunting_feed
        self.h.s.gesture_done()
        self.h.run_window()
        (ev,) = seen
        self.assertEqual(ev["action"], "reroll")
        self.assertGreaterEqual(ev["ant_r"]["zc_per_s"], 8.0)
        self.assertGreaterEqual(ev["n"], 20)


if __name__ == "__main__":
    unittest.main()
