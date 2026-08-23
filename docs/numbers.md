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
| 8 | Baseline dispatch stage: person detected → REST goto issued (non-blocking, uuid returned) | p50 4.1 ms · p95 73.4 ms (n = 15 — small; p95 is the max) | baseline-0823 stack; person-present 90 s session, person at ~2–3 m in camera axis, 5 s cooldown | `docs/results/run_0008/` |
| 9 | Baseline detect stage with a person in frame (content-dependence check of #3) | p50 30.0 ms · p95 31.6 ms — +1.4 ms (~5 %) vs empty scene | baseline-0823 stack; n = 2032 frames, 1088 with a person (moving/waving) | `docs/results/run_0008/` |
| 10 | Motor command → ack: REST goto round-trip until the daemon returns the move uuid (RealReachyController) | p50 5.5 ms · p95 7.0 ms · p99 7.4 ms (one 81.8 ms outlier) | Jetson MAXN_SUPER, daemon 1.9.0 on localhost; antenna micro-moves ±0.03 rad/0.2 s at 0.4 s spacing; n = 100, single session, robot otherwise idle | `docs/results/run_0009/` |
| 11 | Full state read → parsed RobotState (`/api/state/full` via RealReachyController) | p50 8.7 ms · p95 10.2 ms · p99 10.5 ms | same session as #10, n = 100 interleaved with the gotos | `docs/results/run_0009/` |
| 12 | Streaming-path command latency: `set_target` REST call (the 50 Hz control path) | p50 4.2 ms · p95 5.8 ms · p99 6.0 ms · max 8.3 ms | Jetson MAXN_SUPER, daemon 1.9.0 localhost; antenna micro-targets at 50 Hz pace, n = 100, single session (run also re-measured goto-ack p50 5.2 / state-read p50 8.8 — corroborates #10–#11) | `docs/results/run_0010/` |
| 13 | Bus transport, Unix domain socket: publish→deliver, 1 pub → 1 sub, ~300 B JSON events | p50 0.13 ms · p95 0.19 ms · p99 0.23 ms · max 0.61 ms; burst 22.3 k events/s; 23000/23000 delivered | Jetson MAXN_SUPER, cross-process monotonic stamps, 2900 steady events @ 200 Hz (100 warm-up excluded), single session, quiet system | `docs/results/run_0011/` |
| 14 | Bus transport, ZeroMQ PUB/SUB (ipc): publish→deliver, same protocol as #13 | p50 0.27 ms · p95 0.32 ms · p99 0.46 ms · max 0.87 ms; burst 19.9 k events/s; 23000/23000 delivered | as #13 | `docs/results/run_0012/` |
| 15 | Bus transport, prototype SPSC shared-memory ring (50 µs poll): same protocol as #13 | p50 0.17 ms · p95 0.24 ms · p99 0.26 ms · max 0.38 ms; burst 24.1 k events/s; 23000/23000 delivered | as #13; single-consumer prototype, stated in artifact config | `docs/results/run_0013/` |

## Declared unknowns

Things deliberately NOT measured yet, so silence is never mistaken for a claim:

- Standing guard: every latency, FPS, accuracy, power, and memory figure in
  `EmbodiedLens_Execution_Blueprint.pdf` (SLO table, 150 ms wave-reflex
  target, ≥25 FPS camera, demo confidences) is a TARGET or ILLUSTRATION,
  never quotable as a result.
- Dispatch stage latency inside the baseline pipeline — closed by #8
  (run_0008, person-present) after diagnosing why earlier runs had an empty
  scene: the camera faces the hallway and a person at the desk is a
  crushed-black near-field blob under auto-exposure.
- Person-present detect latency — closed by #9 (+1.4 ms vs empty scene).
- Camera frames skipped by the naive loop (camera delivers 60 FPS, loop
  consumes ~25; which frames are dropped is not instrumented).
- Run-to-run variance: rows are single sessions — partially closed for the
  detect stage by #7 (two sessions, within 1 %); still open for everything
  else.
