# Vision↔motor correlation instrument — plan (2026-08-26)

**Spec:** `docs/specs/2026-08-26-correlation-instrument-design.md`
(approved). Supersedes plan-v1's "Day 12a" entry, which now points here.

## Slice A — phase 1 (gates Day 12's truth session)

- [x] `t_frame` on all perception event payloads (TRACK_UPDATED,
      WAVE_DETECTED, ENTERED; EXITED also carries `t_last_seen`) —
      `perception/detector.py`
- [x] `StatePoller` → `state_fast.csv` in the run dir; achieved-rate and
      error accounting — `tracing/poller.py`
- [x] Runner wiring: poller lifecycle, session-start sync double-flick
      (first antenna motion by construction), WAVE bench events with both
      anchors — `reflex/__main__.py`
- [x] Analysis core + report script: per-wave deltas (frame-anchored and
      publish-anchored), sync-flick onset — `tracing/correlate.py`,
      `scripts/day12/wave_delta.py`
- [x] Synthetic-lag acceptance tests (recovers 130 ms within one sample;
      baseline-not-zero; either-antenna; no-motion → None) + poller tests —
      green on Mac
- [x] Jetson deploy + full test suite — 93 green on-target (2026-08-26)
- [x] `poller_bench.py` gates → **row #28**: 50.0 Hz sustained, 0 errors;
      state_read p50 3.53 ms; disturbance +1.2 ms p50 / +3.2 ms p95 on
      set_target → 50 Hz PASSES (run_0038)
- [x] Solo smoke → **row #29**: 2 synthetic waves, frame→antenna 90.7 /
      110.9 ms; sync flick cmd→onset 108.8 ms; poller held ~50 Hz inside
      the live session (run_0039); `wave_delta.py` report verified
- [x] Adversarial item 1: cross-process monotonic CONFIRMED SHARED on the
      Jetson (child reading inside parent's 32 ms bracket). Item 2:
      contamination flag implemented (time-proximity OR off-rest baseline)
      + 2 tests; flagged waves excluded from report summaries
- [ ] **HUMAN GATE (Pranav):** run the sequence — `./scripts/jetson.sh
      push` → Jetson tests → `head_up.py` → `poller_bench.py` →
      (optionally a short live wave session) → `head_down.py` → `jetson.sh
      pull-results` — and judge the artifacts: state_fast.csv present and
      dense, plausible per-wave deltas, rows frozen with conditions.
      Slice A closes on Pranav's word, not before.

## Slice B — phase 2 (after Day 12's calibration)

- [x] Episode extraction: movement onset/offset via target-x velocity
      with hysteresis (thresholds still calibration candidates — 91
      episodes on run_0042 says they're loose), enters/exits archived
      with t_frame/t_last_seen (11/9 in run_0042)
- [x] Continuous cross-correlation built + synthetic-validated (recovers
      an injected 140 ms closed-loop lag within one 20 ms grid step).
      First real output (run_0042, 87.4 s): **peak lag 220–240 ms,
      coefficient 0.703, unimodal but broad** (the engine's step-cap
      smoothing spreads the response) — PROVISIONAL, not quotable
- [ ] Validation against Day-12 calibration BEFORE any number is quoted
      (blocked on the truth-session redo: propped phone, hand in frame)
- [ ] **HUMAN GATE (Pranav):** reviews the correlation report against the
      truth-session numbers; approves quotability.

## Freeze targets

Poll rate/cost; disturbance; (Day 12) per-wave truth-vs-internal offset;
(slice B) tracking-lag + coefficient rows.
