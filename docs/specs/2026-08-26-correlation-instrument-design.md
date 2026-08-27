# Vision↔motor correlation instrument — design (2026-08-26)

**Status:** Approved (Pranav: "spec (b) in full, plan in two phases", then
"okay plan", then "approve the amendment, restructure addendum c") —
restructured from spec Addendum C (2026-08-26) into the per-decision
spec+plan convention; the addendum stub in the main spec points here.
**Paired plan:** `docs/plans/2026-08-26-correlation-instrument.md`

## Origin

Pranav, 2026-08-26: "we should be able to find enter time, movement time,
exit time, etc. For movement or motion, use optical flow or any kind of
tracking of bboxes of a person, we need maximum correlation."

## Purpose

A continuous, annotation-free internal instrument for the vision→motor
chain: correlate the perception timeline against the measured motor
timeline, calibrated ONCE per configuration against the external truth
instrument (iPhone 240 fps, spec Addendum B). After calibration the
internal number is quotable as truth ± frozen offset. It never replaces
the external instrument (self-grading blind spots: photon→read latency is
a declared unknown; daemon-reported angles lag physical motion by up to a
control quantum) — it extends one truth session across all future runs.

## Pinned decisions (with rejected alternatives)

1. **Vision signal = the reflex engine's own gaze target** (nose-x,
   upper-bbox fallback — the exact `engine._orient` definition), so
   correlation against the motor response is maximal by construction.
   REJECTED: dense optical flow (new GPU cost; the tracker/keypoint signal
   already exists at detector rate) — reopened only if the frozen peak-
   coefficient row is weak. REJECTED: raw bbox centroid (Day-11 evidence:
   centroid stares at the torso; the engine doesn't consume it).
2. **enter(t) = capture time of the frame where a track is CONFIRMED**
   (the stimulus the robot actually responds to); `enter_raw` (first raw
   detection) recorded alongside. REJECTED: first-detection-only (the
   robot cannot respond before confirmation; deltas would embed the 3-frame
   confirm window as if it were reflex time).
3. **Frame-time provenance:** every perception event carries `t_frame`
   (capture t_mono; exits also carry `t_last_seen`). One host, one
   monotonic clock (charter spec §6).
4. **Motor timeline via StatePoller:** dedicated thread, target 50 Hz,
   streaming to `state_fast.csv` in the run dir, crash-proof appends.
   Rate is gated by measurement (sustained cost, achieved Hz, disturbance
   — get_state and set_target share one FastAPI server). REJECTED:
   deriving motor motion from commanded values (commands aren't physics;
   Day-11's limp-motor incident proved the difference).
5. **Phone↔host alignment = session-start antenna double-flick**, visible
   in the iPhone frame AND in state_fast.csv. Must be the first antenna
   motion of the session. REJECTED: clock-sync protocols (needless
   precision plumbing for a visual instrument).
6. **Correlation method (phase 2):** resample target-x and measured head
   world-yaw onto a common clock; lag at the cross-correlation peak (on
   detrended/derivative signals) = end-to-end tracking latency; peak
   coefficient = signal quality. Discrete per-episode deltas for enter and
   WAVE events.

## Adversarial checklist (design time — each answered before truth numbers are quoted)

1. Do FrameStore's and the poller's `t_mono` share a clock? (Both
   `time.monotonic()` = CLOCK_MONOTONIC, same host, same boot — verify
   cross-process once on the Jetson.)
2. Overlapping waves: a second WAVE inside the ~0.9 s flutter finds
   antennas OFF baseline — the baseline median window (0.5 s) is then
   contaminated. Analysis must flag waves whose baseline window overlaps a
   prior flutter, not silently report them.
3. Does 50 Hz polling slow set_target? (Disturbance row gates this.)
4. Can the sync flick be mistaken for a wave-back in the footage? (No —
   it precedes any person in frame by construction; verify in Day 12.)
5. Constant daemon-report lag calibrates away; VARIABLE lag doesn't —
   check the per-wave offset SPREAD at Day 12, not just its mean.
6. Does drain-to-latest drop WAVE events? (No — waves are all handled;
   only track updates coalesce. Re-verify if the loop changes.)
7. GIL contention: does the poller degrade the reflex loop (or vice
   versa)? achieved_hz in a REAL session, not just the bench, answers it.
8. SIGKILL mid-session: rows flush every 50 (~1 s max loss) — acceptable;
   kill-test pattern exists.

## Out of scope

Optical flow (reopen condition above); automated iPhone-video analysis
(manual scrubbing at n = 20–30, annotation cost recorded per Day 12);
episode semantics for multi-person scenes (single-subject sessions only
until a spec revisits it).

## Phasing

- **Phase 1 (plan slice A, gates Day 12):** decisions 2–5 + discrete wave
  delta analysis — the smallest set that makes the truth session
  calibrable.
- **Phase 2 (plan slice B, after Day 12):** decision 6 — episode
  extraction + continuous cross-correlation, run in every session;
  quotable only after Day 12's calibration validates it.

## Verification record

- 2026-08-26: phase 1 implemented (detector `t_frame`/`t_last_seen`,
  `tracing/poller.py`, runner wiring incl. sync flick + WAVE bench events,
  `tracing/correlate.py`, `scripts/day12/wave_delta.py`,
  `scripts/day12/poller_bench.py`). Synthetic-lag acceptance test recovers
  a 130 ms injected lag within one 20 ms sample; full suite green on Mac.
- 2026-08-26 (later, "go ahead, we can"): 93 tests green ON TARGET.
  Adversarial #1 closed: cross-process monotonic SHARED (child reading
  inside the parent's 32 ms bracket). Adversarial #2 closed: contamination
  flag (time-proximity OR off-rest baseline) + tests. Gates frozen as
  row #28 (50.0 Hz sustained, 0 errors; disturbance +3.2 ms p95 → PASS)
  and row #29 (solo smoke: 2 synthetic waves 90.7/110.9 ms frame→antenna,
  sync flick 108.8 ms, poller ~50 Hz inside the live session). Slice A
  awaits ONLY the human gate.
