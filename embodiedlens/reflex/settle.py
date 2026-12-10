"""F5b — antenna detect-and-settle (spec 2026-08-27 Amendment, approved
2026-08-28 "approve F5b, build it right away").

The measured phenomenon (runs 0048-0050): after ANY antenna move, each
servo independently either settles or enters a persistent ~13 Hz
stiction/backlash hunt — the visible flutter. Onset is a per-move
lottery (ending speed irrelevant); the hunt persists for minutes; only
another move re-rolls it. So: after every antenna gesture, WATCH the
antennas for ~1 s, and if one is hunting, re-goto rest — bounded
retries, because each re-roll is itself a lottery ticket.

Lives in the reflex runner (the behavior that makes gestures owns their
cleanup; the arbiter never originates motion — spec decision 7).
Non-blocking by design: one state read per runner-loop iteration, and
only while a watch window is open (a burst-read would re-create F1's
lease starvation). Loop cadence ~30-60 Hz zc-counts a 13 Hz hunt fine;
aliasing UNDERCOUNTS, and the threshold sits 3x below the measured hunt
rate, so an undercount still convicts.
"""

import statistics
import time

from embodiedlens.reachy.interface import ANTENNA_REST

CHECK_DELAY_S = 0.8    # gesture handler returns with the final rest goto
                       # still in flight (~0.2-1.0 s): let it land + settle
WINDOW_S = 1.0
MIN_SAMPLES = 20       # below this the window can't judge (loop was busy)
HUNT_ZC_PER_S = 8.0    # measured: quiet <= 3.4 zc/s, hunts >= 21.8 zc/s
HUNT_SD_MIN = 0.0015   # rad — the VISIBILITY floor, rig-tuned (run_0056):
                       # real hunts measure sd >= 0.0023, decaying/noise
                       # wobbles <= 0.00094 — this sits in the measured gap.
                       # We fix the visible flutter; sub-visible micro-
                       # dither is left to decay on its own.
MAX_RETRIES = 4        # rig-tuned 2026-08-28: directional rolls clear
                       # ~75% each (run_0054) — 4 retries puts residual
                       # hunt odds per gesture near 0.4%; worst case is
                       # ~12 s of visible-but-intentional settle twitches
# Settle move v2+escalation — DIRECTIONAL APPROACH (rig verifies
# 2026-08-28): a plain rest re-goto is just another lottery ticket
# (run_0052: 9 rerolls, 2 gave-ups in 9 gestures). Classic
# anti-backlash: leave rest by a real excursion, then re-approach
# slowly from ONE consistent side (probe run_0049). v2's fixed 0.15 rad
# cleared soft hunts (~75%/roll, run_0054) but a HARD hunt survived
# five straight small settles and yielded instantly to the next
# full-amplitude wave (run_0062) — so retries ESCALATE toward
# wave-scale. Verified in ONE batched session at the live gate.
APPROACH_OFFSETS = (0.15, 0.35, 0.6, 0.9)  # rad, per retry, both joints
APPROACH_DURATION_S = 0.25
RETURN_DELAY_S = 0.35        # let the approach land before returning
SETTLE_DURATION_S = 0.45     # the slow, directional return to rest


def _channel_stats(vals: list[float], dur: float) -> dict:
    mean = statistics.mean(vals)
    d = [v - mean for v in vals]
    zc = sum(1 for a, b in zip(d, d[1:]) if a * b < 0)
    return {"sd": round(statistics.pstdev(vals), 5),
            "zc_per_s": round(zc / dur, 1) if dur > 0 else 0.0}


class AntennaSettle:
    def __init__(self, controller, read_state, on_event=None,
                 now=time.monotonic):
        self._c = controller        # motion (IntentController in prod)
        self._read = read_state     # () -> RobotState, read-only client
        self._on_event = on_event   # callback(dict) — bench evidence
        self._now = now
        self._check_at: float | None = None
        self._return_at: float | None = None  # settle move's second phase
        self._samples: list[tuple[float, float, float]] = []
        self._retries_left = MAX_RETRIES

    def gesture_done(self, delay: float = CHECK_DELAY_S) -> None:
        """An EXTERNAL antenna gesture finished: open a watch window (and
        grant a fresh retry budget). Pass a larger delay for gestures
        whose final goto is still long in flight (neutral: ~1.0 s)."""
        self._retries_left = MAX_RETRIES
        self._schedule(delay)

    def _schedule(self, delay: float) -> None:
        self._check_at = self._now() + delay
        self._samples = []

    def tick(self) -> str | None:
        """Call every runner-loop iteration. Non-blocking except one state
        read while the watch window is open. Returns None (idle or
        collecting) | 'clear' | 'reroll' | 'gave_up' | 'insufficient'."""
        now = self._now()
        if self._return_at is not None:
            if now < self._return_at:
                return None
            # phase 2 of the settle move: the slow directional return
            self._return_at = None
            self._c.set_antennas(*ANTENNA_REST, duration=SETTLE_DURATION_S)
            self._schedule(CHECK_DELAY_S)  # and watch how it landed
            return None
        if self._check_at is None:
            return None
        if now < self._check_at:
            return None
        if now < self._check_at + WINDOW_S:
            try:
                s = self._read()
                self._samples.append((now, float(s.antennas[0]),
                                      float(s.antennas[1])))
            except Exception:  # noqa: BLE001 — degradation doctrine: a
                pass           # missed sample never kills the runner
            return None
        # window closed: judge
        self._check_at = None
        samples, self._samples = self._samples, []
        if len(samples) < MIN_SAMPLES:
            self._emit("insufficient", samples, None, None)
            return "insufficient"
        dur = samples[-1][0] - samples[0][0]
        stats_l = _channel_stats([s[1] for s in samples], dur)
        stats_r = _channel_stats([s[2] for s in samples], dur)
        hunting = any(st["zc_per_s"] >= HUNT_ZC_PER_S
                      and st["sd"] >= HUNT_SD_MIN
                      for st in (stats_l, stats_r))
        if not hunting:
            self._emit("clear", samples, stats_l, stats_r)
            return "clear"
        if self._retries_left <= 0:
            # loud give-up: visible in the run artifact, tuned at the rig
            self._emit("gave_up", samples, stats_l, stats_r)
            return "gave_up"
        self._retries_left -= 1
        # settle move phase 1: a real excursion away from rest, escalating
        # toward wave-scale on later retries (hard hunts resist small moves)
        attempt = MAX_RETRIES - self._retries_left - 1  # 0-based
        offset = APPROACH_OFFSETS[min(attempt, len(APPROACH_OFFSETS) - 1)]
        self._c.set_antennas(ANTENNA_REST[0] + offset,
                             ANTENNA_REST[1] + offset,
                             duration=APPROACH_DURATION_S)
        self._return_at = self._now() + RETURN_DELAY_S  # ... phase 2 in tick
        self._emit("reroll", samples, stats_l, stats_r)
        return "reroll"

    def _emit(self, action: str, samples, stats_l, stats_r) -> None:
        if self._on_event:
            self._on_event({"action": action, "n": len(samples),
                            "ant_l": stats_l, "ant_r": stats_r,
                            "retries_left": self._retries_left})
