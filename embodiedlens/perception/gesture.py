"""Wave detection — pure temporal logic over pose keypoints (plan Day 10).

A wave = a RAISED wrist (above the elbow; image y grows downward)
oscillating laterally: ≥ MIN_DIRECTION_CHANGES sign flips of significant
x-steps within WINDOW_S, with total amplitude ≥ MIN_AMPLITUDE. Lowering the
hand clears the history. One detection per track per COOLDOWN_S.

Inherent property, stated openly: an oscillation IS a temporal pattern, so
detection lags wave ONSET by ~1 wave period (~0.5–1 s) by construction —
this is algorithmic lag, distinct from compute latency, and it is why the
blueprint's "wave onset → antenna motion < 150 ms" cannot hold as written
(spec question flagged Day 10; the 150 ms budget applies from
WAVE_DETECTED onward).

Constants are borrowed priors until protocol P2 measures hit/miss rates:
- WINDOW_S 1.2 — holds ~1.5 wave cycles at a casual ~1.5 Hz wave.
- MIN_DIRECTION_CHANGES 3 — 1.5 cycles; 2 would halve the lag but admits
  single back-and-forth arm swings (walking) as waves.
- MIN_AMPLITUDE 0.02 (normalized x ≈ 38 px @1920) — below this, keypoint
  jitter oscillates on its own.
- MIN_STEP 0.004 — per-frame x-steps smaller than this are jitter, ignored.
- COOLDOWN_S 2.0 — one event per deliberate wave.
Each is invalidated/replaced by P2 measurements (hit rate, false positives).
"""

from collections import deque

WINDOW_S = 1.2
MIN_DIRECTION_CHANGES = 3
MIN_AMPLITUDE = 0.02
MIN_STEP = 0.004
COOLDOWN_S = 2.0


class WaveDetector:
    def __init__(self, window_s: float = WINDOW_S,
                 min_direction_changes: int = MIN_DIRECTION_CHANGES,
                 min_amplitude: float = MIN_AMPLITUDE,
                 min_step: float = MIN_STEP,
                 cooldown_s: float = COOLDOWN_S):
        self.window_s = window_s
        self.min_changes = min_direction_changes
        self.min_amplitude = min_amplitude
        self.min_step = min_step
        self.cooldown_s = cooldown_s
        self._hist: dict[tuple[int, str], deque] = {}
        self._last_fire: dict[int, float] = {}

    def observe(self, track_id: int, side: str, t: float,
                wrist_x: float, wrist_y: float, elbow_y: float,
                kp_conf: float) -> float | None:
        """Feed one wrist sample; returns a confidence when a wave fires."""
        key = (track_id, side)
        if wrist_y >= elbow_y:  # hand not raised: not a wave candidate
            self._hist.pop(key, None)
            return None
        h = self._hist.setdefault(key, deque())
        h.append((t, wrist_x, kp_conf))
        while h and t - h[0][0] > self.window_s:
            h.popleft()
        if t - self._last_fire.get(track_id, -1e9) < self.cooldown_s:
            return None
        xs = [x for _, x, _ in h]
        if len(xs) < 4 or max(xs) - min(xs) < self.min_amplitude:
            return None
        changes = 0
        last_dir = 0
        prev = xs[0]
        for x in xs[1:]:
            dx = x - prev
            if abs(dx) < self.min_step:
                continue
            direction = 1 if dx > 0 else -1
            if last_dir and direction != last_dir:
                changes += 1
            last_dir = direction
            prev = x
        if changes >= self.min_changes:
            self._last_fire[track_id] = t
            confs = [c for _, _, c in h]
            h.clear()
            return round(sum(confs) / len(confs), 3)
        return None

    def forget(self, track_id: int) -> None:
        """Drop state for an exited track."""
        for side in ("left", "right"):
            self._hist.pop((track_id, side), None)
        self._last_fire.pop(track_id, None)
