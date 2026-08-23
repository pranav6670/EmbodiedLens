# EmbodiedLens — Numbers freeze table

The single source of truth for every quotable number. Anything derived (README,
blog, report, slide, commit message) quotes ONLY rows from this file. A number
not in this table does not exist yet.

Rules for this file:
- One row per claim. Append, never overwrite; supersede with a new row and mark
  the old one `superseded by #N`.
- `conditions` is mandatory: device/environment, sample size, session count,
  what was NOT varied.
- Per-run only. Never pool runs captured under different conditions; quote each
  run and say so.
- `source` is a path to the raw artifact (CSV, trace, log, screenshot). No
  artifact, no row.

Row #1 is reserved for the untouched baseline, captured by the measurement
harness (Task 1 of the first implementation plan) before any optimization
exists.

## Frozen (append-only)

Shared conditions for rows #1–#6, frozen 2026-08-23 ("baseline-0823"):
Jetson Orin Nano Super 8 GB, MAXN_SUPER, L4T R39.2.1; Reachy camera
1920×1080@60 MJPG (delivered, direct V4L2); ultralytics 8.4.127 YOLO11n at
defaults (imgsz 640) on pip-default torch 2.13.0+cu130 — which ships no
sm_87 kernels, so inference runs through persistently-cached PTX JIT with
the GPU active (~22%); naive single-process loop, no queueing, no TensorRT,
no tuning; single session; empty scene (no person in frame — dispatch path
unexercised); reachy-mini-daemon running, robot idle.

| # | claim | value | conditions | source |
|---|-------|-------|------------|--------|
| 1 | UNTOUCHED BASELINE — per-frame end-to-end latency of the naive capture→YOLO11n(default)→dispatch pipeline | p50 39.5 ms · p95 41.8 ms · p99 42.8 ms (≈25 FPS steady state; 4419 frames/180.0 s = 24.5 FPS incl. one 3.2 s warm-up frame) | baseline-0823; n = 4419 frames, one 180 s run | `docs/results/run_0006/` |
| 2 | Baseline capture stage (V4L2 read, 1080p MJPG) | p50 10.8 ms · p95 11.3 ms · p99 11.6 ms | baseline-0823; n = 4419 | `docs/results/run_0006/` |
| 3 | Baseline detect stage (YOLO11n default, steady state) | p50 28.6 ms · p95 30.4 ms · p99 31.4 ms | baseline-0823; n = 4418 (first inference excluded, see #4–5) | `docs/results/run_0006/` |
| 4 | First inference of a fresh process, COLD PTX JIT cache (first run ever on this machine) | 38.20 s | baseline-0823 detector stack; n = 1, run_0004 (12 s sanity run consumed by it) | `docs/results/run_0004/` |
| 5 | First inference of a fresh process, WARM PTX JIT cache | 3.18 s (corroborating run_0005: 3.30 s; n = 1 each, quoted per-run) | baseline-0823; cache at `~/.nv/ComputeCache` persisted across processes | `docs/results/run_0006/`, `run_0005/` |
| 6 | System under baseline load, 180 s | RAM max 2311/7546 MB · GPU mean 22.0 % · temp max 53.8 °C · power mean 8.32 W (VDD_IN) | baseline-0823; tegrastats 1 Hz, 180 samples; jtop cross-log in artifact | `docs/results/run_0006/` |
| 7 | Baseline detect stage, independent repeat run (reproducibility check of #3) | p50 28.3 ms · p95 30.3 ms — within 1 % of #3 | baseline-0823 but a separate 90 s session ~10 min later, n = 2179; still empty scene | `docs/results/run_0007/` |

## Declared unknowns

Things deliberately NOT measured yet, so silence is never mistaken for a claim:

- Standing guard: every latency, FPS, accuracy, power, and memory figure in
  `EmbodiedLens_Execution_Blueprint.pdf` (SLO table, 150 ms wave-reflex
  target, ≥25 FPS camera, demo confidences) is a TARGET or ILLUSTRATION,
  never quotable as a result.
- Dispatch stage latency inside the baseline pipeline: no person entered the
  frame during run_0006, so the detect→REST-goto path produced zero samples
  (REST goto latency alone was ~5–7 ms in Day-2 artifacts, not frozen).
- Person-present detect latency (whether scene content shifts YOLO timing).
- Camera frames skipped by the naive loop (camera delivers 60 FPS, loop
  consumes ~25; which frames are dropped is not instrumented).
- Run-to-run variance: rows are single sessions — partially closed for the
  detect stage by #7 (two sessions, within 1 %); still open for everything
  else.
