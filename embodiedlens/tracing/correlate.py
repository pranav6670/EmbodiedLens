"""Correlation analysis (spec Addendum C) — phase 1: discrete wave deltas.

Pure functions over run artifacts (events.jsonl WAVE/SYNC_FLICK rows +
state_fast.csv), so the synthetic-lag acceptance test runs with no robot:
inject a known lag, recover it to within one sample interval.

Clock discipline: frame-anchored deltas use t_mono (the clock that stamps
frames and poller rows); publish-anchored deltas use wall t_unix. Never
mix the two in one subtraction.

Phase 2 (continuous cross-correlation, episode extraction) extends this
module after Day 12's truth calibration validates the approach.
"""

import csv
import json
import os

from embodiedlens.reachy.interface import ANTENNA_REST

ANTENNA_THRESHOLD = 0.05   # rad — wave-back swings to 1.0, this is generous
BASELINE_WINDOW_S = 0.5    # median over this window before the event
CONTAMINATION_GUARD_S = 2.0  # a prior wave's flutter (~0.9 s) + settle can
# still be in flight this long — a wave inside it gets FLAGGED, not
# silently reported (spec adversarial item 2)


def load_states(path: str) -> list[dict]:
    with open(path) as f:
        return [{k: float(v) for k, v in row.items()}
                for row in csv.DictReader(f)]


def load_events(path: str, types: set[str] | None = None) -> list[dict]:
    out = []
    with open(path) as f:
        for line in f:
            e = json.loads(line)
            if types is None or e.get("type") in types:
                out.append(e)
    return out


def first_deviation(states: list[dict], value_key: str, time_key: str,
                    t_after: float, threshold: float = ANTENNA_THRESHOLD,
                    baseline_window_s: float = BASELINE_WINDOW_S) -> float | None:
    """Time (in time_key's clock) of the first sample after t_after whose
    value deviates from the pre-event baseline by more than threshold.
    Baseline = median of samples in [t_after - window, t_after]; falls back
    to the last sample before t_after (or 0.0) when the window is empty."""
    base_vals = sorted(s[value_key] for s in states
                       if t_after - baseline_window_s <= s[time_key] <= t_after)
    if base_vals:
        baseline = base_vals[len(base_vals) // 2]
    else:
        before = [s[value_key] for s in states if s[time_key] <= t_after]
        baseline = before[-1] if before else 0.0
    for s in states:
        if s[time_key] > t_after and abs(s[value_key] - baseline) > threshold:
            return s[time_key]
    return None


def _antenna_onset(states: list[dict], time_key: str,
                   t_after: float) -> float | None:
    """Earlier of the two antennas' first deviations (either may lead)."""
    onsets = [t for k in ("ant_l", "ant_r")
              if (t := first_deviation(states, k, time_key, t_after))
              is not None]
    return min(onsets) if onsets else None


def wave_deltas(events: list[dict], states: list[dict]) -> list[dict]:
    """Per WAVE event: internal reflex latency, both anchors.

    - delta_from_frame_ms:   frame CAPTURE (t_frame, mono) -> antenna onset.
      The full internal chain (detection + bus + dispatch + daemon + motor
      feedback); compare with the truth instrument.
    - delta_from_publish_ms: event PUBLISH (wall) -> antenna onset. The
      Addendum-B reflex-latency half (WAVE_DETECTED -> antenna motion).
    """
    out = []
    prev_t_frame = None
    for e in events:
        if e.get("type") != "WAVE":
            continue
        p = e.get("payload", {})
        row: dict = {"t_frame": p.get("t_frame"),
                     "t_pub_unix": p.get("t_pub_unix")}
        if p.get("t_frame") is not None:
            t = p["t_frame"]
            # contamination (spec adversarial item 2): a prior wave's
            # flutter may still be in flight (time proximity), or the
            # antennas measurably aren't at rest in the baseline window
            base = sorted(s["ant_l"] for s in states
                          if t - BASELINE_WINDOW_S <= s["t_mono"] <= t)
            # rest is ANTENNA_REST, not 0 (vendor INIT ±10°, adopted
            # 2026-08-28) — comparing against 0 flagged every wave of the
            # first arbiter session as contaminated (found 2026-08-28)
            off_rest = bool(base) and abs(
                base[len(base) // 2] - ANTENNA_REST[0]) > ANTENNA_THRESHOLD
            row["baseline_contaminated"] = (
                (prev_t_frame is not None
                 and t - prev_t_frame < CONTAMINATION_GUARD_S) or off_rest)
            prev_t_frame = t
            t_on = _antenna_onset(states, "t_mono", t)
            row["delta_from_frame_ms"] = (
                None if t_on is None else (t_on - t) * 1e3)
        if p.get("t_pub_unix") is not None:
            t_on = _antenna_onset(states, "t_unix", p["t_pub_unix"])
            row["delta_from_publish_ms"] = (
                None if t_on is None else (t_on - p["t_pub_unix"]) * 1e3)
        out.append(row)
    return out


def sync_flick(events: list[dict], states: list[dict]) -> dict | None:
    """The phone<->host alignment anchor: command time of the session-start
    flick and the poller-observed antenna onset that the 240 fps footage
    shows. (Pranav annotates the phone frame of first antenna motion; that
    frame corresponds to onset_t_mono.)"""
    for e in events:
        if e.get("type") == "SYNC_FLICK":
            p = e["payload"]
            onset = _antenna_onset(states, "t_mono", p["t_mono"])
            return {"cmd_t_mono": p["t_mono"], "cmd_t_unix": p["t_unix"],
                    "onset_t_mono": onset}
    return None


def analyze_run(run_dir: str) -> dict:
    states = load_states(os.path.join(run_dir, "state_fast.csv"))
    events = load_events(os.path.join(run_dir, "events.jsonl"),
                         types={"WAVE", "SYNC_FLICK"})
    return {"sync": sync_flick(events, states),
            "waves": wave_deltas(events, states),
            "state_samples": len(states)}


# -- slice B: continuous vision<->motor correlation (spec decisions 3+6) ----
#
# The vision signal is the engine's own gaze error (0.5 - target_x); the
# motor signal is the measured head yaw RATE. In the closed loop the rate
# chases the error, so the lag at the cross-correlation peak IS the
# end-to-end vision->motor latency. Provisional until Day 12's truth
# calibration validates the instrument (plan slice B human gate).

XCORR_GRID_S = 0.02        # resample step (matches the 50 Hz poller)
XCORR_MAX_LAG_S = 1.0
MOVE_ONSET_TX_PER_S = 0.15  # movement-episode threshold — calibration
MOVE_OFFSET_TX_PER_S = 0.05  # candidates, frozen only from session data
MOVE_MIN_DUR_S = 0.2


def vision_series(events: list[dict]) -> list[tuple[float, float]]:
    """(t_frame, target_x) from TRACKS events — best-conf track, nose-x
    with bbox-center fallback (the engine's own target definition)."""
    out = []
    for e in events:
        if e.get("type") != "TRACKS":
            continue
        p = e["payload"]
        tracks = p.get("tracks") or []
        if not tracks or p.get("t_frame") is None:
            continue
        best = max(tracks, key=lambda t: t.get("conf", 0.0))
        nose = best.get("nose")
        tx = nose[0] if nose else (best["bbox"][0] + best["bbox"][2]) / 2.0
        out.append((p["t_frame"], tx))
    return out


def _resample(series: list[tuple[float, float]], t0: float, t1: float,
              dt: float, max_gap: float = 0.3):
    """Zero-order-hold resample; None where the source has a gap."""
    out, j = [], 0
    t = t0
    while t <= t1:
        while j + 1 < len(series) and series[j + 1][0] <= t:
            j += 1
        if series[j][0] <= t <= series[j][0] + max_gap:
            out.append(series[j][1])
        else:
            out.append(None)
        t += dt
    return out


def _pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 20:
        return None
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    if sxx <= 0 or syy <= 0:
        return None
    return sxy / (sxx * syy) ** 0.5

def tracking_lag(events: list[dict], states: list[dict]) -> dict | None:
    """Cross-correlate gaze error against head-yaw rate; returns the lag
    at the peak, the peak coefficient, and the correlation curve."""
    vis = vision_series(events)
    if len(vis) < 50 or len(states) < 100:
        return None
    yaw = [(s["t_mono"], s["head_yaw"]) for s in states]
    t0 = max(vis[0][0], yaw[0][0])
    t1 = min(vis[-1][0], yaw[-1][0])
    if t1 - t0 < 5.0:
        return None
    dt = XCORR_GRID_S
    err = [None if v is None else 0.5 - v
           for v in _resample(vis, t0, t1, dt)]
    y = _resample(yaw, t0, t1, dt, max_gap=0.1)
    rate = [None if (a is None or b is None) else (b - a) / dt
            for a, b in zip(y, y[1:])]
    max_k = int(XCORR_MAX_LAG_S / dt)
    curve = []
    for k in range(max_k + 1):
        pairs = [(e, r) for e, r in zip(err[: len(rate) - k], rate[k:])
                 if e is not None and r is not None]
        c = _pearson([p[0] for p in pairs], [p[1] for p in pairs])
        curve.append((round(k * dt, 3), None if c is None else round(c, 4)))
    valid = [(lag, c) for lag, c in curve if c is not None]
    if not valid:
        return None
    peak_lag, peak_c = max(valid, key=lambda lc: lc[1])
    return {"peak_lag_s": peak_lag, "peak_coefficient": peak_c,
            "n_grid": len(err), "span_s": round(t1 - t0, 1),
            "curve": curve}


def movement_episodes(events: list[dict]) -> list[dict]:
    """Movement onset/offset from the target-x velocity with hysteresis
    (thresholds are declared calibration candidates)."""
    vis = vision_series(events)
    eps, state, start = [], "still", None
    for (ta, xa), (tb, xb) in zip(vis, vis[1:]):
        gap = tb - ta
        if gap <= 0 or gap > 0.3:
            continue
        v = abs(xb - xa) / gap
        if state == "still" and v > MOVE_ONSET_TX_PER_S:
            state, start = "moving", ta
        elif state == "moving" and v < MOVE_OFFSET_TX_PER_S:
            if tb - start >= MOVE_MIN_DUR_S:
                eps.append({"t_onset": round(start, 3),
                            "t_offset": round(tb, 3),
                            "dur_s": round(tb - start, 2)})
            state = "still"
    return eps


def analyze_tracking(run_dir: str) -> dict:
    states = load_states(os.path.join(run_dir, "state_fast.csv"))
    events = load_events(os.path.join(run_dir, "events.jsonl"),
                         types={"TRACKS", "ENTER", "EXIT"})
    enters = [e["payload"] for e in events if e["type"] == "ENTER"]
    exits = [e["payload"] for e in events if e["type"] == "EXIT"]
    return {"lag": tracking_lag(events, states),
            "movement_episodes": movement_episodes(events),
            "enters": enters, "exits": exits}
