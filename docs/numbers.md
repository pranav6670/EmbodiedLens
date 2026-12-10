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
| 16 | Capture process sustained throughput (real-time plane resident: V4L2 read → decode → shm publish) | 60.02 FPS mean · 59.81 FPS min window across 595 one-second windows; 1 dropped frame / 36011 (spec ≥25 FPS: PASS, 2.4×) | Jetson MAXN_SUPER, 1080p60 MJPG, 10-minute single session, no detector/GPU load; read p50 14.3 ms INCLUDES blocking on the 60 Hz camera clock (not CPU cost); shm write p50 1.7 ms | `docs/results/run_0015/` |
| 17 | Frame age at a cross-process consumer (shm seqlock read path, the Day-9 detector's) | p50 12.3 ms · p95 19.6 ms · p99 22.6 ms · max 24.1 ms; 0 torn reads in 2927 samples | same run as #16; consumer sampling at 5 Hz; age = consumer monotonic now − t_mono stamped at cap.read() return; sensor-to-read latency NOT included (unmeasured, see declared unknowns) | `docs/results/run_0015/` (incl. `reader_ages.json`) |

| 18 | Detect stage in the real pipeline, concurrent with the 60 FPS capture process (shm hand-off) | p50 31.2 ms · p95 31.9 ms · p99 33.0 ms (+2.6 ms vs standalone #3 — the measured capture-contention cost); pipeline ~27 processed FPS (3279 processed / 3922 skipped by latest-wins) | Jetson MAXN_SUPER, YOLO11n defaults (PTX JIT), 120 s single session, person moving in scene; frame age at detect p50 11.8 ms corroborates #17 | `docs/results/run_0016/` |
| 19 | Tracker update (greedy IoU, confirm/coast lifecycle) vs the ≤20 ms SLO | p50 0.049 ms · p95 0.072 ms · p99 0.085 ms — **SLO PASS ×278** | same run as #18, n = 3279, 1–2 concurrent tracks; margin reflects the deliberately simple tracker — re-measure when association gets heavier | `docs/results/run_0016/` |
| 20 | System load with BOTH real-time residents (capture 60 FPS + detector ~27 FPS) | RAM max 2381/7546 MB · GPU mean 25.3 % · temp max 55.2 °C · power mean 9.35 W | same run as #18, 123 tegrastats samples | `docs/results/run_0016/` |
| 21 | Person detection rate by distance + track-ID stability (protocol P1 v2) | 2 m: 0.776 (conf 0.86) · 1 m: 1.00 (conf 0.68, but 4 track IDs in 20 s — churn) · 3–4 m: 0.112 (conf 0.80 when hit) · <0.5 m: 0.00 in 599 frames (Day-4 AE trap CONFIRMED) · walk-across: 0.958 (conf 0.46, 2 IDs over two passes) | P1 v2 (docs/12_benchmark_methodology.md): n = 1 subject, 1 session, 1 room, lights on (frame brightness ~61/255), subject-judged distances guided by the antenna visibility indicator; ~600 processed frames/phase | `docs/results/day9_distance_protocol.json` + `run_0016` |

| 22 | Pose-model pipeline (Day-10 stack: YOLO11n-pose feeds tracker AND wave logic), concurrent with 60 FPS capture | detect(pose) p50 34.5 ms · p95 35.5 ms (+3.3 ms vs boxes-only #18 — the measured price of keypoints); gesture logic p50 0.52 ms; tracker p50 0.05 ms; ~24 processed FPS; RAM 2458 MB · GPU 23.6 % · 54.7 °C · 9.2 W | Jetson MAXN_SUPER, 65 s single session, EMPTY scene (latency ≈ content-independent to first order; person-present gesture cost lands with P2); warm PTX cache (first inference 3.3 s) | `docs/results/run_0017/` |

| 23 | Wave-gesture hit rate, protocol P2, first live session | **6/6 waves detected** (subject-reported 1:1 flick correspondence, 0 false alarms reported), event confidences 0.94–0.97, all right hand, single track | P2 conditions; **n = 6 (protocol targets 20 — deviation stated)**, 1 subject/session, robot repositioned to face the living space; 5 of 6 events spaced at exactly the 2.0 s cooldown — consistent with continuous waving re-firing per cooldown OR rapid discrete waves; phantom gate simultaneously rejected 238 furniture detections in the same session | `docs/results/day10_wave_session.json` + `run_0019/` |

| 24 | Wave-gesture live session 2 (both hands + distractors), protocol P2 | 10 fires: **8 during deliberate waves** (6 right-side, 4 left-side events overall; no missed waves reported) + **2 false positives on non-waves — a thumbs-up and a dab** (dab photo-confirmed in the fire frame, conf 0.79 vs 0.91–0.98 for true waves) | P2 conditions, 1 subject/session, robot facing living space, frames auto-saved; performed-wave count not explicitly recorded (subject-reported attribution); events mostly cooldown-paced (2.0 s floor) | `docs/results/day10_wave_session.json` + `captures/debug/20260823-154228/` (fire photos, local only — contains a person) |

| 25 | Pose-model swap: YOLO26n-pose replacing YOLO11n-pose (one change, vs #22) | detect p50 35.4 ms · p95 36.6 ms (≈ #22's 34.5/35.5); gesture 0.19 ms; **anomalies flagged, unexplained:** GPU mean 12.5 % (vs 23.6 %), RAM 2061 MB (vs 2458), power 7.7 W (vs 9.2), processed FPS 18.4 (vs ~24) — same latency with half the GPU and a slower loop is not yet understood | Jetson MAXN_SUPER, 70 s empty scene, warm-ish JIT (first inference 1.18 s), concurrent 60 FPS capture; artifact config mislabels the model "YOLO11n" (label bug, fixed after; weights file verified yolo26n-pose.pt) | `docs/results/run_0021/` |

| 26 | Wave-reflex dispatch proxy: WAVE_DETECTED event publish → reflex handler start (bus + queue + drain) | p50 0.6 ms · p95 0.7 ms · max 0.7 ms | n = 7 (Pranav's live session, run_0026, 42 s); EXCLUDES the motor REST call (~5 ms, row #10), the daemon's ~20 ms control quantum, and physical antenna motion — the truth instrument (Day 12, iPhone 240 fps) measures the full chain per spec Addendum B | `docs/results/run_0026/` |
| 27 | Orient fluidity, engine v7 (world-frame gaze + lazy body follow) — first computed fluidity metrics (retro Day-11 debt) | body participation in **99 %** of 868 orient events, commanded body range −1.12..+0.90 rad (measured body tracked it, STATE); head-yaw saturation dwell **6.0 %** at the ±1.2 rad gaze limit (v3's limit-cycle conviction was 53 % at ±0.6); yaw-step sign reversals 6 % (no hunting); \|err_x\| mean 0.139 during body motion (includes active pursuit of a moving subject — settled square-ups show err_x ≤ 0.03 while the body still slews, the glued-gaze property) | n = 1 session (run_0037, 60 s, lights on, 1 subject, Pranav live); 8 wave-backs (dispatch p50 0.59 ms, consistent with #26); 1 grace-neutral; feel verdict is Pranav's, not this row's — this row only quantifies the motion signature | `docs/results/run_0037/` |
| 28 | StatePoller gates (correlation instrument slice A): sustained rate, read cost, disturbance | sustained **50.0 Hz achieved** (1500 samples / 30 s, 0 errors); state_read p50 3.53 ms · p95 4.81 ms (n = 200); **disturbance: set_target p50 5.01 → 6.20 ms, p95 6.67 → 9.90 ms with the poller running** (n = 361 / 353) — +3.2 ms p95, inside a 20 ms streaming period → 50 Hz PASSES its gate | Jetson MAXN_SUPER, robot awake and idle (±0.02 rad yaw wiggle at 20 Hz for the set_target phases), daemon via systemd, single client + poller on one FastAPI server | `docs/results/run_0038/` |
| 29 | Internal wave-reflex delta — the correlation instrument's first output (solo smoke, NOT truth) | frame→antenna **90.7 / 110.9 ms** (n = 2); sync-flick cmd→observed onset 108.8 ms; poller held ~50 Hz inside the live reflex session (1406 samples / ~28 s) | SYNTHETIC WAVE_DETECTED events (t_frame stamped at publish — zero recognition component, frame≈publish anchors by construction); motion onset = daemon-REPORTED antennas crossing 0.05 rad on a 20 ms poller grid, not physical truth; neither wave baseline-contaminated (5 s spacing). Day 12's iPhone session calibrates the offset | `docs/results/run_0039/` |

| 30 | Internal wave-reflex latency, REAL waves — the correlation instrument's first live-session output | publish→antenna **p50 99.9 ms · p95 108.0 ms · max 108.0 ms** (vs Addendum B requirement p95 ≤ 150 ms, stretch ≤ 100 ms — internally UNDER requirement, at the stretch's edge); frame→antenna (adds detection) p50 148.4 · p95 164.3 ms | n = 15 real waves (16 fired; 1 auto-excluded by the baseline-contamination flag — fired mid-flutter of the prior wave), Pranav live, lights on, 93 s clean session, 0 engine/state errors; onset = daemon-REPORTED antennas on a 50 Hz poller grid — NOT physical truth; the truth offset is unmeasured (the session video was a walking shot: hand never in frame, so wave-onset annotation is impossible — protocol deviation recorded, 1-minute propped-phone redo owed) | `docs/results/run_0042/` |

| 31 | Safety-stop latency through the arbiter: SAFETY_STOP decision → freeze dispatched + daemon-acked (spec 2026-08-27 freeze target, SLO ≤ 50 ms) | **p50 16.19 · p95 18.35 · p99 25.79 · max 28.87 ms** (n = 100) — **SLO MET at 2× headroom**; corroborated by the one live mid-tracking stop in the same evening's demo: 17.6 ms | 100 automated stop/release cycles (scripts/day13/stop_latency_session.py), robot awake and idle, dedicated arbiter process; ack = REST accept of cancel-all + set_target(measured freeze pose); Jetson MAXN_SUPER, daemon 1.9.0, host-perf pack (Day 13b) NOT yet applied | `docs/results/run_0047/` (live corroboration `run_0044/`) |
| 32 | Arbitration overhead on the streaming path: intent publish → arbiter receive (hop), and arbiter execute (REST) | hop **p50 5.80 · p95 10.21 · p99 18.82 ms** (n = 2199); execute p50 5.02 · p95 8.61 · p99 13.08 ms (n = 2200) — execution matches direct set_target (#12 p50 4.2, #28 5.01), so arbitration adds ~one hop ≈ **+6 ms p50** on the 20 Hz tracking stream | live tracking session (Pranav, lights on), first arbiter process of the slice-B evening; corroborating restarted-arbiter sample: hop p50 5.77 (n = 650); Jetson MAXN_SUPER, pre-host-perf | `docs/results/run_0044/` (corrob. `run_0046/`) |
| 33 | Wave-reflex latency THROUGH the arbiter, REAL waves (row #30 successor, same instrument) | publish→antenna **p50 117.2 · p95 129.1 · max 133.1 ms** — budget p95 ≤ 150 ms MET; stretch ≤ 100 ms now LOST; **arbitration costs +17 ms p50 like-for-like vs #30's direct topology**; frame→antenna p50 166.6 · p95 190.6 ms | n = 20 real waves (22 fired; 1 excluded: published 1 s after the kill-test SIGKILL — no executor alive, flutter correctly never ran; 1 flagged baseline-contaminated); same onset caveat as #30 (daemon-reported antennas, 50 Hz poller grid, not physical truth); session included stop/kill interference windows — clean-session re-run owed if the number is load-bearing; pre-host-perf | `docs/results/run_0045/` |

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
- Wave-detector hit rate at protocol scale: first session frozen as #23 at
  n = 6 (6/6); the 20-wave protocol run, left-hand waves, and
  distractor-heavy false-positive characterization remain open.
- Sensor-to-read latency (photon → cap.read() return): unmeasurable without
  hardware/V4L2 buffer timestamps; all frame-age figures start the clock at
  read() return. The iPhone-240fps external instrument bounds it implicitly
  when the reflex SLO is measured (Day 12).
