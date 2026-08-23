# Worklog — Day 4 (2026-08-23) — test target + untouched baseline (row #1)

**Status:** shipped — rows #1–#7 frozen · **Tests:** 8 → 8

## Goal

The naive capture→detect→dispatch pipeline, measured untouched, before any
optimization exists — the denominator for everything that follows. Plus
jtop, at Pranav's request.

## What was built

- jtop (jetson-stats 7.2.1) installed system-wide: service + TUI + Python
  API, all working on L4T R39. `JtopSampler` added to the harness — additive
  `jtop.csv` per run (per-engine utilization, fan, rails); tegrastats stays
  primary. Tests 8/8 both platforms.
- `scripts/day4/baseline.py` — the untouched pipeline: stock YOLO11n at
  defaults on pip-default torch, 1080p MJPG camera, single process, REST
  antenna-nudge dispatch on person detection (cooldown 10 s), first
  inference isolated as its own stage.

## What was measured

Rows #1–#7 frozen (see `docs/numbers.md` for conditions):
per-frame e2e p50 39.5 ms (~25 FPS steady), capture p50 10.8 ms, detect p50
28.6 ms, cold-JIT first inference 38.2 s vs warm-cache 3.2 s, system load
(2.3 GB RAM / 22 % GPU / 53.8 °C / 8.3 W), and a repeat-run detect check
within 1 %.

## Decisions

- The "CUDA out of the box" first impression was WRONG and the record shows
  the correction: pip torch 2.13.0+cu130 ships no sm_87 (Orin) kernels —
  `cuda_available: True` is a mirage; inference runs through PTX JIT
  (one-time 38 s compile, persistently cached in `~/.nv/ComputeCache`,
  GPU genuinely active afterwards at ~22 %). Measured with a 60 s probe
  (run_0005) before deciding, instead of switching stacks on the warning
  alone. This IS the untouched baseline; NVIDIA's Jetson torch wheels and
  TensorRT are future optimizations to be measured against it.
- Dispatch stage: declared unknown, not faked — no person entered the frame
  in either canonical run (Pranav away from the desk). One person-present
  run completes it whenever he's next at the robot.

## Dead ends and gotchas

- jtop's pip install no longer installs the systemd unit — needs
  `sudo jtop --install-service`, then a fresh login for the `jtop` group;
  first client connection after service start can stall (warm-up), fine
  afterwards.
- Ubuntu 24.04 PEP 668: system pip needs `--break-system-packages` for the
  jetson-stats service install.
- run_0004's 12 s sanity budget was consumed entirely by the 38 s cold JIT —
  a "12-second run" lasted one frame. Time-budgeted runs must budget for
  cold starts.

## Addendum (same day) — "I waved, nothing happens" → dispatch row closed

Pranav waved after the runs had ended (nothing was listening — the always-on
reflex is Week 2), but the report exposed a real trap: a live snapshot
through the baseline camera path showed the camera facing the hallway with a
person-at-the-desk rendered as a giant underexposed near-field blob (mean
frame brightness 41.8/255) — auto-exposure meters on the bright background
and crushes near subjects to black. Nobody standing at the desk was ever
detectable. Fix for measurement: stand 2–3 m away on the camera axis;
feedback loop = the antenna nudge itself ("walk until it twitches").
run_0008: 1088/2033 person-frames, 15 dispatches → rows #8–#9 frozen
(dispatch p50 4.1 ms; person-present detect +1.4 ms vs empty). Diagnostic
snapshot kept OUT of the repo (raw capture of a person — contract).

**Carry-forward for Week 2 (Day 9):** detection must be verified at
realistic distances and lighting, including the near-field/AE failure mode;
manual exposure control is a candidate lever. Added to plan backlog.

## Artifacts

- `docs/results/run_0004..0008/` — cold-JIT discovery, 60 s probe, the
  canonical 180 s baseline, the repeat run, the person-present run.
- `scripts/day4/baseline.py`, `embodiedlens/tracing/jtopstats.py`.
