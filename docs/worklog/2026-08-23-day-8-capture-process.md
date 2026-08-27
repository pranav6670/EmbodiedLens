# Worklog — Day 8 (2026-08-23) — camera capture process

**Status:** shipped — acceptance PASS (≥25 FPS sustained, 2.4× margin) ·
**Tests:** 40 → 44

## Goal

The real-time plane's first resident: sustained capture with live
FPS/age/drop metrics, frames handed off via shared memory, telemetry on the
bus.

## What was built

- `embodiedlens/perception/framestore.py` — latest-frame shm store:
  double-buffered seqlock (odd = mid-write), latest-wins semantics (the
  real-time plane wants the freshest frame, never a backlog), stale-segment
  replacement on create (same unclean-death lesson as the bus ipc file),
  and the bpo-38119 resource-tracker unregister so consumers exit clean.
  Mac-unit-tested (roundtrip, latest-wins, mid-write slot skipped, stale
  replacement).
- `embodiedlens/perception/camera.py` — the capture process: V4L2 1080p60
  MJPG → shm publish + 1 Hz §10 telemetry on channel "camera" (supersedes
  the Day-7 probe); per-frame read/shm-write stages under Bench; drops
  inferred from inter-frame gaps > 1.5× nominal period.
- `scripts/day8/capture_acceptance.py` — spawns capture, attaches the store
  FROM A SECOND PROCESS (the Day-9 detector's exact read path), samples at
  5 Hz, writes `reader_ages.json` into the capture run's artifact.

## What was measured

Rows #16–#17 (run_0015, 10 min): 60.02 FPS mean / 59.81 min window across
595 windows, 1 drop in 36011 frames; consumer-side frame age p50 12.3 ms /
p95 19.6 ms with 0 torn reads in 2927 cross-process samples. shm write of a
6.2 MB frame: p50 1.7 ms (naive tobytes() copy — measured fine, not
pre-optimized).

## Decisions

- Frames never ride the event bus (6.2 MB vs 300 B); shm seqlock is the
  hand-off. Latest-wins, no queue: dropped-for-freshness is correct
  real-time behavior and is counted, not hidden.
- read_ms (p50 14.3) mostly measures BLOCKING on the camera's 60 Hz clock —
  stated in row #16's conditions so it is never misread as CPU cost.
- Sensor-to-read latency declared unknown (no hardware timestamps); the
  Day-12 iPhone instrument bounds it end-to-end implicitly.

## Dead ends and gotchas

- CPython bpo-38119: attaching to shared memory registers it with the
  attaching process's resource tracker → bogus "leaked shared_memory"
  warning on every consumer exit. FrameView unregisters after attach.

## Artifacts

- `docs/results/run_0015/` (incl. reader_ages.json) — the acceptance run.
- `embodiedlens/perception/`, `scripts/day8/`, `tests/test_framestore.py`.
