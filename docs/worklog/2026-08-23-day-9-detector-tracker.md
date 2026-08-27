# Worklog — Day 9 (2026-08-23) — person detector + tracker

**Status:** shipped — tracker SLO PASS ×278; rows #18–#21 frozen ·
**Tests:** 44 → 54

## Goal

The real-time plane detects and tracks people: detector consuming the shm
frame store, test-first IoU tracker with stable IDs, PERSON_* events on the
bus; tracker p95 vs ≤20 ms measured CONCURRENT with capture; plus the
Day-4 backlog item (detection across distances/lighting, live subject).

## What was built

- `embodiedlens/perception/tracker.py` — greedy-IoU tracker,
  confirm(3)/coast(15) lifecycle, IDs never reused; Kalman-free v1 by
  explicit R13 choice (no eval yet to justify a motion model). 11 tests,
  written first, green on Mac.
- `embodiedlens/perception/detector.py` — latest-wins frame consumer →
  YOLO11n (baseline stack) → tracker → PERSON_ENTERED/EXITED/TRACK_UPDATED
  on channel "perception" + §10 telemetry.
- `scripts/day9/` — concurrent acceptance orchestrator, distance protocol
  (v1 + v2), `snaps.py` (annotated JPEGs for human eyes, pulled into
  git-ignored `captures/` — raw people-captures never enter the repo).
- Protocol P1 written into `docs/12_benchmark_methodology.md` BEFORE the
  measurement (pin #3), then amended to v2 with the failure recorded.

## What was measured

Rows #18–#21: detect in-pipeline p50 31.2 ms (+2.6 vs standalone — the
capture-contention cost, now a number); tracker p95 0.072 ms (SLO ×278,
margin honestly attributed to the tracker's simplicity); both residents:
2.4 GB / 25 % GPU / 55 °C / 9.4 W; detection-by-distance: 1 m perfect,
2 m 0.78, 3–4 m 0.11, <0.5 m 0.00 (AE trap confirmed, n = 599), walk 0.96.
ID stability findings: 4 IDs in 20 s at 1 m (large-bbox churn), 2 IDs
across two walk passes — the tracker eval's first real inputs.

## Decisions

- Protocol v2's visibility indicator (antennas half-raised while tracked)
  turned the robot into its own viewfinder — the fix for "the subject
  cannot know where the camera looks". This is a keeper pattern for every
  future human-in-the-loop protocol.
- `snaps.py` + git-ignored `captures/` = the standing way for Pranav to see
  detector output until the iOS Live view (Week 5).

## Dead ends and gotchas

- **P1 v1 produced all zeros**: every subject position was outside the
  camera's FOV (snapshot-verified — the camera faces the hallway; the
  subject positioned relative to the robot's body). Protocol design flaw,
  kept in the methodology doc as the v2 rationale.
- **I killed a healthy run**: diagnosed "stuck" from a silent task log and
  SIGINT'd the v1 protocol 13 seconds before it would have finished —
  mtime forensics proved it was exactly on schedule; the log was buffered
  downstream. Liveness gets judged on the machine (pgrep/mtimes), never on
  a possibly-buffered log.
- "Random antenna movement" report = the v2 visibility indicator honestly
  flickering at the detection boundary during near/walk — verified
  afterwards: no processes, no moves, antennas stone-still at 0.00.
- `push --delete` deleted Jetson-side model weights (`yolo11n.pt`) every
  sync → silent re-download each run. Fixed: `*.pt` excluded, with the
  gotcha comment in jetson.sh.

## Artifacts

- `docs/results/run_0016/` (acceptance) +
  `docs/results/day9_distance_protocol.json` (P1 v2).
- `embodiedlens/perception/{tracker,detector}.py`, `scripts/day9/`,
  `tests/test_tracker.py`.
