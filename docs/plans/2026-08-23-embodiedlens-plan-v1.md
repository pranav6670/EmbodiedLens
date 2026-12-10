# EmbodiedLens — Week-by-Day Build Plan (2026-08-23)

**FROZEN 2026-08-28 (Pranav: "make PLAN.MD ... as opposed to having it
inside plans"): superseded as the living document by `/PLAN.md` at the
repo root, which carries Weeks 0–2 verbatim from here plus the rolling-
wave weeks and the migrated backlog. This file stays as the dated record
of the plan as originally written and amended through 2026-08-28 — per
the never-delete rule. No further edits land here.**

**Status: v1 — APPROVED (Pranav, 2026-08-23; amendment: commits land at week
gates, not day closes).** Task-ordered per spec pin #5:
"Week N / Day N" are **ordinal unit labels, not calendar dates** — a "day" is
one focused unit of work. If replaced, this file is marked superseded — never
deleted.

**Goal:** ship the senior-systems stop point of
`docs/specs/2026-08-22-embodiedlens-spec.md` (APPROVED v1) on the real rig.

**Architecture:** Python-first multi-process runtime on the Jetson Orin Nano
Super (8 GB) hosting a Reachy Mini Lite over USB; bounded-latency real-time
plane + async cognitive plane over a typed IPC event bus; iOS app for local
observability and remote telepresence. (Spec §5.)

**Spec:** `docs/specs/2026-08-22-embodiedlens-spec.md` — this plan argues from
it; read both.

**41 units of work.** At the stated pace (1–2 h weekday evenings + a weekend
block ≈ 2–3 units/week) that is roughly 3.5–5 calendar months to the senior
stop — arithmetic, not a promise; measured velocity from the worklog
supersedes this line after Week 0.

## Global constraints (every day inherits these)

- Numbers quoted only from frozen `docs/numbers.md` rows, per-run, conditions
  attached. Blueprint figures are targets, never results.
- Python multi-process (spec pin #2); native rewrites only on a frozen row
  proving an SLO miss.
- The VLM never moves earlier in this ordering (blueprint §57); it lands Day 21.
- Models never output joint angles; nothing bypasses safety arbitration;
  identity persists only with explicit consent (invariant candidates — they
  graduate to CLAUDE.md as their code lands).
- Pure logic is developed test-first on the Mac (unit tests + CLI mirrors);
  integration only counts on the Jetson/robot. Mirrors prove logic, never
  integration.
- Every threshold ships with an evidence comment (what set it, what would
  invalidate it).
- Never commit: secrets, raw captures of people, embeddings, PersonMemory,
  home network details.
- Each day closes with: worklog + retrospective entries and its Freeze rows
  (if any). Each **week gate** closes with a commit authored
  `pranav6670 <pranavnat24@gmail.com>` (standing rule per Pranav, 2026-08-23);
  push only when Pranav asks.
- A meaty day (usually L) gets its own just-in-time dated mini spec/plan in
  `docs/specs/` + `docs/plans/`, gated by Pranav — the LocalLens per-day
  pattern.

## Legend

| Status | ⬜ not started | 🟡 in progress | ✅ done | ⏭ cut | 🚫 blocked |
|---|---|---|---|---|---|

| Effort | Meaning |
| --- | --- |
| S | ~1 weeknight (1–2 h) — single file, well-scoped |
| M | ~2–3 weeknights or a half weekend block (~3–4 h) |
| L | a full weekend block (5–6 h+) — new hardware/framework contact, expect surprises |

Each day: **Goal · Tasks · Deliverable · Acceptance · Freeze · Effort**.
As days complete, a **Result** paragraph with measured numbers and honest
caveats is prepended to the day (LocalLens convention). Inserted days ("Day
N+"), reframed days, and deferred days are marked, never deleted.

---

## Week 0 — Ground truth (this is the kickoff's **Task 1**: harness + test target + untouched baseline)

Goal of the week: a proven Mac→Jetson→robot loop, a measurement harness, and
numbers.md row #1 — before any feature or optimization exists.

### ✅ Day 1 — Jetson access + environment record (DONE)

**Result (2026-08-23):** Key-auth loop live via alias `embodiedlens-jetson`;
`scripts/jetson.sh` push → remote-run → (pull-results armed) round trip
demonstrated on aarch64. Environment recorded verbatim: **L4T R39.2.1**
(Ubuntu 24.04.4, kernel 6.8-tegra), CUDA 13.2, TensorRT 10.16.2, Python
3.12.3, nvpmodel **MAXN_SUPER**, tegrastats present (no jtop), 6.4 GiB RAM
free at idle, 915 GB NVMe. Bonus: the Reachy Mini already enumerates on USB
(camera `38fb:1002` · audio `38fb:1001` · CH34x serial `1a86:55d3` behind an
internal hub) — Day 2 starts warm. Open: 300–570 ms LAN ping RTT (n = 2),
cause unconfirmed. See `docs/worklog/2026-08-23-day-1-jetson-access.md`.

- SSH from the Mac; record hostname/user (as placeholders in public files),
  JetPack/L4T, Ubuntu, Python, CUDA/TensorRT versions, `nvpmodel` power modes,
  `tegrastats` availability.
- Write the sync-and-run script (rsync + ssh wrapper); document its gotchas in
  the worklog the moment it works (CLAUDE.md pipeline rule).
- **Deliverable:** one command on the Mac syncs the repo and runs a script on
  the Jetson, output returned.
- **Acceptance:** round trip demonstrated; versions recorded in worklog;
  retro debt #2 ("SSH loop unproven") closed by artifact.
- **Freeze:** — (environment facts go in the worklog, not the freeze table).
- **Effort:** S

### ✅ Day 2 — Reachy Mini Lite bring-up on ARM64 (DONE)

**Result (2026-08-23):** SDK-on-ARM64 **verified** — `reachy-mini 1.9.0`
(PyPI, uv venv, Python 3.12) on L4T R39.2.1; official udev rules + dialout;
daemon 1.9.0 drives the robot on `/dev/ttyACM0` (8 motors: body + 6-motor
Stewart head + antennas; ~50 Hz control loop). **§7.6 gate PASS on run 3:**
618 s continuous, 23 cycles, 0 API failures, 0 incidents; camera 1920×1080
direct-V4L2 60.02 FPS mean (min window 59.99). Runs 1–2 kept as diagnosed
harness FAILs (wrong HTTP verb, then wrong stop semantics —
`/api/move/stop` cancels a specific MoveUUID; goto→stop-by-uuid verified to
halt motion mid-flight, stop REST ~7 ms). Daemon media server needs the
GStreamer webrtc rust plugin (deferred → Week 6); DoA works regardless; no
IMU on the Lite. Topology pinned in spec Addendum A. See
`docs/worklog/2026-08-23-day-2-reachy-bringup.md` +
`docs/results/day2_gate_run{1,2,3}/`.

- Install the Reachy Mini SDK on the Jetson; record whether ARM64/JetPack
  works out of the box (spec pin #1's verify-at-bring-up list: SDK, power,
  cabling).
- USB connect; exercise every capability the ReachyController interface (§9)
  will wrap: head pose, antennas, body yaw, neutral, stop, state reads,
  camera frame, audio state.
- Run the reliability gate from spec §7.6: one 10-minute continuous session,
  every API exercised, camera at nominal FPS, zero disconnects/resets.
- **Deliverable:** gate log + a spec addendum note pinning the verified
  topology facts.
- **Acceptance:** spec §7.6 gate passes on the first recorded attempt or the
  failure is recorded and diagnosed (R6 — dead ends stay in the record).
- **Freeze:** — (gate is pass/fail; its log is the artifact).
- **Effort:** M

### ✅ Day 3 — Measurement harness core (DONE)

**Result (2026-08-23):** `embodiedlens/tracing/` born (Bench façade,
nearest-rank percentiles, tolerant tegrastats parser, run_NNNN store;
stdlib-only) with 8 tests green on **both** Mac and Jetson — the dual-platform
run caught an environment-dependent test assertion. §38 schema confirmed
with one amendment (power/memory folded into system.csv), recorded in
`docs/results/README.md`. On-target selftests: run_0001–0003 (0002 exposed a
corrupted git-provenance stamp — `git rev-parse HEAD` prints "HEAD" in a
commit-less repo; fixed with `--verify --quiet`; run_0003 is canonical and
complete). `jetson.sh push` now stamps `.sync_meta.json` provenance into the
synced tree. See `docs/worklog/2026-08-23-day-3-harness.md`.

- Per-stage monotonic timers (one clock source, spec §6), FPS + dropped-frame
  counters, `tegrastats` sampler (CPU/GPU/RAM/temp/power), event counters.
- `run_NNNN/` artifact writer: `config.json` (git commit, power mode,
  temperature at start, models loaded, resolution), `latency.csv`,
  `system.csv`, `summary.json` — confirm or amend the §38 schema and record
  the decision in `docs/results/README.md`.
- One-command bench runner (the reproduction path, R10).
- Pure parts (timer math, percentile computation, CSV schema) unit-tested on
  the Mac first.
- **Deliverable:** a bench run produces a complete `run_NNNN/` artifact.
- **Acceptance:** artifact opens and is complete; schema decision recorded;
  percentile math unit-tested (p50/p95/p99 verified against known inputs).
- **Freeze:** — (the harness measures; Day 4 freezes).
- **Effort:** M

### ✅ Day 4 — Test target + untouched baseline (numbers.md row #1) (DONE)

**Result (2026-08-23):** Rows #1–#7 frozen from `run_0004–0007`. The
untouched pipeline (stock YOLO11n defaults on pip torch, 1080p MJPG, single
process): **per-frame e2e p50 39.5 ms / p95 41.8 ms ≈ 25 FPS steady**
(capture 10.8 ms, detect 28.6 ms, repeat run within 1 %). Headline
discovery: pip torch 2.13.0+cu130 has no sm_87 kernels — "CUDA available"
runs via PTX JIT (38.2 s cold compile, 3.2 s with the persistent cache, GPU
genuinely active ~22 % after). System under load: 2.3 GB RAM, 53.8 °C,
8.3 W. Dispatch stage = declared unknown (empty scene both runs; one
person-present run completes it). jtop installed (service+TUI+API on R39) +
`JtopSampler` in the harness. See worklog day 4.

- Naive single-process pipeline, deliberately untouched: camera capture →
  off-the-shelf person detector at default settings → one motor dispatch call
  on detection. No tuning, no TensorRT conversion beyond what the stock model
  ships, no threading work.
- Instrument it with the Day-3 harness; capture a full run.
- Freeze row #1 (untouched baseline headline) + supporting rows: camera FPS,
  per-stage latency p50/p95, RAM/GPU/temp under load.
- **Deliverable:** `docs/results/run_0001/` + frozen rows.
- **Acceptance:** row #1 exists with artifact + conditions; retro debt #1
  closed by artifact; every later optimization now has its denominator.
- **Freeze:** #1 untouched baseline; camera FPS; stage latencies; system
  telemetry under load.
- **Effort:** M

**Week 0 gate:** rows frozen; loop, SDK, and harness all demonstrated by
artifacts. The measured RAM headroom number starts informing model-size
decisions from here on.
**GATE PASSED 2026-08-23** — rows #1–#7 frozen; `scripts/jetson.sh` loop,
§7.6 robot gate (PASS run 3), and harness selftests all artifact-backed.
First commit made at this gate per the weekly cadence rule (33bd9a4).
Carry-over closed same day: rows #8–#9 (dispatch + person-present detect,
run_0008) after diagnosing the camera-framing/auto-exposure trap — lands in
Week 1's commit.

---

## Week 1 — Robot foundation (blueprint §45 wk1, §58)

Goal of the week: Jetson fully controls Reachy; events and telemetry exist;
no AI.

### ✅ Day 5 — ReachyController wrapper + teleop (DONE — gate passed hands-on)

**Result (2026-08-23):** `embodiedlens/reachy/` shipped — `ReachyController`
ABC (one core `goto()` primitive mirroring the daemon, §9 conveniences
composed), `RealReachyController` over REST (chosen over the SDK client on
Day-2 evidence: non-blocking uuids, working stop, no import tax),
`MockReachyController` for Mac tests. Tests 8 → 17, green both platforms.
Rows #10–#12 frozen: goto→ack p50 5.5 ms; state read p50 8.7 ms;
set_target (50 Hz streaming path) p50 4.2 ms. Pranav's hands-on gate run
moved everything AND caught three defects the benches never touched —
jerky stacked gotos (→ teleop v2: 50 Hz set_target streamer with
smoothing; second run: "a bit smoother" — accepted), stop() 500-race on
finished moves (→ best-effort cancel), partial-pose axis zeroing (→
nod/shake merge current pose; verified on robot). Second run also exposed
**real head-body contact at extreme poses** → workspace envelope
(`envelope.py`, Pollen's documented limits incl. the 65° yaw-delta rule)
now enforced on every motion command; verified on-robot (115° commanded
delta settles at 65°). Tests 8 → 27, green both platforms. **§9 gate
PASSED** (two hands-on runs: arrows moved Reachy, state printed live).

- `ReachyController` interface per §9 (lookAt, setHeadPose, nod, shakeHead,
  setAntennas, setBodyYaw, neutralPose, stop + state APIs), vendor SDK behind
  it; `MockReachyController` for Mac-side tests.
- Keyboard teleop script on the Jetson.
- **Deliverable / Acceptance:** §9 phase gate — keyboard arrows move Reachy
  while robot state prints continuously.
- **Freeze:** command→SDK-ack latency (first motor-path number).
- **Effort:** M

### ✅ Day 6 — Event bus v1 (the transport decision) (DONE)

**Result (2026-08-23):** Rows #13–#15 frozen (run_0011–0013): UDS p50
0.13 ms, ZMQ ipc p50 0.27 ms, prototype shm-ring p50 0.17 ms — all ≤0.9 ms
worst case, 23000/23000 delivered each. Latency did not discriminate, so
**ZeroMQ PUB/SUB won on operational grounds** (N-sub fan-out + automatic
reconnect). Bus v1 shipped (`embodiedlens/events/`): versioned §6 Event
schema, per-channel ipc endpoints, type filtering, at-most-once semantics
stated. **Restart acceptance PASS**: subscriber restart resumes; publisher
SIGKILL + replacement rebinds with the same subscriber receiving, zero
reconnect code. Two silent-failure bugs found and fixed by the acceptance
test: zmq fork-unsafe context (per-PID guard) and stale ipc file on unclean
death (unlink-on-bind). Tests 27 → 36. pyzmq = first runtime dependency.
See `docs/worklog/2026-08-23-day-6-event-bus.md`.

- Typed `Event` (§6) as a versioned schema; pub/sub across two OS processes.
- Bench the candidate transports from spec §8 (Unix domain socket, ZeroMQ,
  shared-memory ring) with the Day-3 harness; pick by measurement; record the
  decision + evidence.
- **Deliverable:** two processes exchanging typed events; transport decision
  note.
- **Acceptance:** bus survives publisher/subscriber restart (first graceful-
  degradation seed).
- **Freeze:** bus publish→deliver p50/p95 per candidate (per-run rows, one per
  transport).
- **Effort:** M

### ✅ Day 7 — Telemetry service + terminal dashboard (DONE — §10 gate PASS)

**Result (2026-08-23):** `embodiedlens/telemetry/` (TelemetryEmitter with
timed op() + error path, trace_id helper; telemetry rides each process's
own bus channel as TELEMETRY events). Dashboard + two interim probes
(robot heartbeat + camera FPS, each labeled with its replacement day).
**§10 gate artifact:** `docs/results/day7_dashboard.txt` — all six fields
live (60.0 FPS, GPU/RAM/temp/power, events/sec, antenna_blink COMPLETED
with trace_id, robot pose+mode). Tests 36 → 40. See worklog day 7.

- Every component emits timestamp/component/operation/latency/queue-wait/
  status with a `trace_id` (§10); telemetry is its own subscriber process.
- Terminal dashboard: FPS, GPU, RAM, events/sec, last action, Reachy state.
- **Deliverable / Acceptance:** §10 phase gate — the dashboard shows all six
  live.
- **Freeze:** —
- **Effort:** S

---

**Week 1 GATE PASSED 2026-08-23** — Jetson fully controls Reachy through
the §9 boundary (envelope-guarded, hands-on teleop gate), typed events flow
across processes on a measured transport with restart resilience, and §10
telemetry + dashboard are live (gate artifact in docs/results). No AI, as
specified. Second commit at this gate.

## Week 2 — Real-time perception + reflex (blueprint §45 wk2)
**CLOSED 2026-08-26 by Pranav ("close week 2 with all detailed
observations") with one item explicitly carried forward: Day 12's truth
half (propped-phone 240 fps redo — the walking-shot video could not show
the waving hand). Everything else delivered; week-gate commit made at
this close. Detailed observations: worklog days 8–12a + the Week 2
closing entry in the retrospective.**

Goal of the week: the §58 week-1 demo — walk in, be noticed, wave, get an
immediate antenna wave — with every number logged.

### ✅ Day 8 — Camera capture process (DONE — acceptance PASS)

**Result (2026-08-23):** Capture process shipped
(`embodiedlens/perception/camera.py`) with a double-buffered seqlock
frame store (frames never ride the bus; latest-wins). Rows #16–#17 frozen
(run_0015, 10 min): **60.02 FPS mean / 59.81 min window, 1 drop in 36011
frames** (≥25 FPS acceptance ×2.4); cross-process consumer frame age p50
12.3 ms / p95 19.6 ms, 0 torn reads in 2927 samples. shm write 1.7 ms
(naive copy, measured before optimizing). Sensor-to-read latency declared
unknown. Tests 40 → 44. See worklog day 8.

- Capture thread + frame scheduler (timestamps, frame age, dropped frames) as
  the real-time plane's first resident process; publishes to the bus.
- **Deliverable:** sustained capture with live FPS/age/drop metrics.
- **Acceptance:** ≥25 FPS sustained (spec §4.2) over a 10-minute run, or the
  miss is frozen and diagnosed.
- **Freeze:** sustained camera FPS + frame age.
- **Effort:** M

### ✅ Day 9 — Person detector + tracker (DONE)

**Result (2026-08-23):** Rows #18–#21 frozen. Detector in-pipeline p50
31.2 ms concurrent with 60 FPS capture (+2.6 ms contention cost, measured);
**tracker p95 0.072 ms — SLO ≤20 ms PASS ×278** (margin = tracker
simplicity, stated); both residents: 2.4 GB / 25 % GPU / 55 °C / 9.4 W.
Protocol P1 v2 (methodology doc, live subject, robot-as-viewfinder antenna
indicator): 1 m 1.00 · 2 m 0.78 · 3–4 m 0.11 · <0.5 m 0.00 (AE trap
confirmed n=599) · walk 0.96; ID-churn findings feed the tracker eval.
P1 v1's all-zero failure (subject outside FOV) and my false-kill of a
healthy run (buffered log) are both in the record. Tests 44 → 54.
Backlog: manual-exposure evaluation still open (lighting fixed the mid
range; near-field remains dead). See worklog day 9.

- Off-the-shelf person detector accelerated for the Jetson (TensorRT
  conversion is in scope only as needed to run — selection criteria per spec
  §6); tracker with stable IDs; PERSON_ENTERED/EXITED/TRACK_UPDATED events.
- Tracker association math developed test-first on the Mac.
- **Deliverable:** stable track IDs on a live person; events on the bus.
- **Acceptance:** tracker p95 vs ≤20 ms (spec §4.2), measured concurrent with
  capture.
- **Freeze:** detector latency; tracker p95; RAM/GPU with both loaded.
- **Effort:** L

### ✅ Day 10 — Wave detector (DONE — first live session 6/6)

**Result (2026-08-23):** Detector now runs YOLO11n-pose (one inference →
boxes for the tracker + wrists/elbows for the wave logic). Pure oscillation
detector (`gesture.py`), constants evidence-noted against P2; 9 new tests
(63 total). Row #22: pose pipeline p50 34.5 ms (+3.3 vs boxes-only),
gesture logic 0.5 ms, ~24 FPS. **Spec tension flagged for Pranav:** "wave
onset → antenna motion < 150 ms" is unreachable by construction (a wave is
a temporal pattern, ~1 period to recognize); proposed split = recognition
lag (measured) + reflex latency (150 ms budget from WAVE_DETECTED) —
**approved, spec Addendum B.** The failed sessions exposed and fixed a
phantom-person false positive (keypoint-gated personhood, 396/396 gated on
an empty scene). After Pranav repositioned the robot: **first live session
6/6 waves at conf 0.94–0.97 (row #23, n = 6)**, the gate rejecting 238
phantoms in the same session. Full 20-wave P2 run stays a declared unknown.

- Wave gesture detector (start deliberately small, §11) → WAVE_DETECTED with
  confidence; threshold carries its evidence comment.
- **Deliverable:** reliable WAVE_DETECTED on the bus from a live wave.
- **Acceptance:** manual 20-wave session: hit/miss counts recorded (protocol
  per spec pin #3 — this is the first accuracy protocol in
  `docs/12_benchmark_methodology.md`).
- **Freeze:** gesture pipeline latency; wave hit-rate (n, conditions).
- **Effort:** M

### ✅ Day 11 — Reflex engine (DONE — closed by Pranav's live verdict on
v7: "feels natural now, body moves smoothly with the head." History: a
first close was rejected the same evening for deferring body
participation without his sign-off; the reopen produced the frame fact
and v7 — see Result below and worklog addendum 2.)

**Result (2026-08-25, revised after reopen):** Reflexes live with no model
in the path: wave → antenna flutter, person → face-targeted orient (nose
keypoint), gone → neutral; dispatch proxy frozen (row #26: p50 0.6 ms,
n=7). The orient went through SIX live-judged iterations (full table in
worklog day 11); a premature close deferring body participation was
rejected by Pranav the same evening. The reopen produced the FRAME FACT
(worklog addendum 2): commanded head pose is WORLD-frame — body motion
never moves the gaze (verified physically: body swept 21° under a fixed
head target, measured head yaw held within ~3°). v7 = v1's verified head
tracking + a decoupled lazy body channel slewing toward the world gaze
(engine.py header). Closed by Pranav's live verdict on run_0037 ("feels
natural now, body moves smoothly with the head"); fluidity metrics frozen
as row #27 (body in 99 % of orient events, saturation dwell 6 % vs v3's
53 %, no hunting, gaze glued during square-ups).
Also shipped en route: YOLO26 swap (row #25), crash-proof streaming Bench,
daemon systemd service + readiness guard, angle telemetry (ORIENT/STATE
timeseries). FP mode #3 (phone-in-hand) and churn-resets-cooldown found in
the final session, backlogged. Original plan's WAVE→reflex mapping
demonstrated live many times over.

- Deterministic event→action map (§12): WAVE→ANTENNA_WAVE, PERSON_ENTERED→
  smooth orient, PERSON_LOST→neutral; minimal priority check (safety stop
  beats everything) pending full arbitration (Day 13).
- **Deliverable:** robot visibly reacts to wave/enter/leave with no model in
  the path.
- **Acceptance:** reflex works with the VLM process not even running (proof
  of the two-plane rule — invariant candidate #1 becomes testable).
- **Freeze:** proxy reflex latency (detector-fire→dispatch), continuous from
  today.
- **Effort:** M

### ✅ Day 12a — Correlation instrument, phase 1 (approved by Pranav
2026-08-26 — spec Addendum C; RESTRUCTURED same day into the per-decision
pair per the process amendment: authoritative plan is
`docs/plans/2026-08-26-correlation-instrument.md`. Slice A delivered and
measured (rows #28–#30); gate closed by Pranav running the live sessions
himself and closing the week ("close week 2..."). Slice B built the same
night, provisional 220–240 ms tracking lag, quotability blocked on the
truth redo. Entry below frozen as written.)

Prep that makes Day 12's truth session calibrable: internal timelines on
both sides of the chain, recorded in the same run artifact.

- `t_frame` (capture t_mono) added to all perception event payloads
  (TRACK_UPDATED, WAVE_DETECTED, ENTERED, EXITED).
- StatePoller: dedicated thread streaming measured angles to
  `state_fast.csv` at a measured-not-assumed rate — gate: sustained poll
  cost + achieved Hz + disturbance check (set_target p95 with/without
  poller) frozen BEFORE the truth session uses it.
- Session-start antenna double-flick as the phone↔host clock sync marker.
- Discrete wave delta analysis: WAVE_DETECTED (t_frame + publish) → first
  antenna deviation in state_fast.csv.
- **Deliverable:** a wave session run dir from which per-wave internal
  latency is computable offline; kill-safe.
- **Acceptance:** synthetic-lag unit test recovers a known lag; a live
  smoke run (can be solo/scripted motion) yields a plausible delta.
- **Freeze:** poll rate + cost + disturbance rows.
- **Effort:** M

### 🟡 Day 12 — First truth session (the 150 ms number) — INTERNAL HALF
DONE (row #30: publish→antenna p50 99.9 / p95 108.0 ms, n=15 real waves,
run_0042); TRUTH HALF CARRIED FORWARD past the Week-2 close (Pranav,
2026-08-26): the session video was a handheld walking shot with the
waving hand never in frame — annotation impossible, protocol deviation
recorded in row #30's conditions. Owed: a 1-minute PROPPED-phone 240 fps
take, subject in frame, ~8 waves; then the truth rows + proxy-vs-truth
offset + slice B validation unblock. Demo clip also still owed.

- iPhone 17 Pro 240 fps session per spec pin #3: n = 20–30 waves, hand and
  antennas in frame; annotate onset frames; compute wave-onset→antenna-onset.
- Freeze the reflex SLO row (vs p95 ≤ 150 ms) and the proxy-vs-truth offset
  row.
- Record the §58 week-1 demo clip (walk in → notice → track → wave →
  immediate antenna wave, telemetry logging alongside).
- **Deliverable:** annotated truth-session artifact + demo clip.
- **Acceptance:** reflex p95 quoted from the frozen row; annotation cost per
  trial recorded (retro's open question about this instrument gets its
  answer).
- **Freeze:** reflex p95 (truth); proxy offset; per-trial annotation cost.
- **Effort:** M

**Week 2 gate:** §58 demo artifact exists; reflex row frozen against the
150 ms requirement.

---

## Week 3 — Arbitration + social robot (blueprint §45 wk3)

Goal of the week: deliberate conflicts resolve deterministically; the robot
has legible social states and a local voice loop.

### ⬜ Day 13 — Action arbitration + resource leases

- Priority ladder (§13) + time-bounded leases (HEAD, BODY, ANTENNA_L/R,
  SPEAKER, CAMERA) with owner/priority/expiry; pure logic test-first on Mac.
- Deliberate-conflict test suite: tracker wants LOOK_LEFT, remote wants
  LOOK_RIGHT, VLM wants NOD, idle wants TILT, safety wants STOP.
- **Deliverable / Acceptance:** §13 phase gate — same input sequence always
  produces the same safe outcome (test run recorded).
- **Freeze:** safety-stop p99 (decision→dispatch+ack) vs ≤50 ms.
- **Effort:** L

### ⬜ Day 14 — SocialState machine

- Deterministic state machine (§14: IDLE/AWARE/CURIOUS/LISTENING/FRIENDLY/
  HAPPY/CONFUSED/CAUTIOUS/SLEEPY) with valence/arousal/confidence/familiarity/
  engagement latents; SOCIAL_STATE_CHANGED events. Test-first on Mac.
- **Deliverable:** state transitions driven by live perception events.
- **Acceptance:** transition table unit-tested; live states visible in
  telemetry.
- **Freeze:** —
- **Effort:** M

### ⬜ Day 15 — ExpressionEngine

- Map state → head tilt, motion speed/amplitude, antenna amplitude/frequency,
  body yaw, pauses (§14); TTS prosody hooks stubbed until Day 17.
- Record the §14 gate video: idle, curious, happy, confused, listening.
- **Deliverable / Acceptance:** §14 phase gate — a viewer identifies most
  states without labels (viewer's guesses recorded as the artifact, n stated).
- **Freeze:** state-identification hit-rate (n, viewer count).
- **Effort:** M

### ⬜ Day 16 — Audio in: VAD + ASR + DoA

- Audio process owns the mics: VAD, local ASR (candidates benched within
  measured RAM headroom, spec §6), coarse direction-of-arrival;
  SPEECH_STARTED→orient reflex wired.
- **Deliverable:** live transcript events + robot orients toward speech.
- **Acceptance:** ASR-final vs ≤500 ms after speech end (spec §4.2).
- **Freeze:** ASR latency; VAD trigger latency; RAM with audio stack loaded.
- **Effort:** L

### ⬜ Day 17 — TTS + deterministic voice commands

- Local TTS; §15 command set before any LLM: look at me, look left, go to
  sleep, wake up, what do you see, who am I.
- **Deliverable:** full voice loop, no model in the path beyond ASR/TTS.
- **Acceptance:** speech-end→action-start vs ≤500 ms; speech-end→first-TTS-
  audio measured.
- **Freeze:** simple-command latency; TTS time-to-first-audio.
- **Effort:** M

**Week 3 gate:** stranger enters → curious expression → greeting (§45 wk3
artifact, recorded).

---

## Week 4 — Memory, identity, first VLM (blueprint §45 wk4) → **MVP milestone**

Goal of the week: hero demos A and B are real; the §54 portfolio MVP exists.

### ⬜ Day 18 — Temporary identity + face embeddings

- Anonymous person_N tracks; face embedding computed for live matching only;
  nothing unconsented touches disk (spec §4.4).
- **Deliverable:** identity-memory search over an (empty) consented store.
- **Acceptance:** disk inspected after a session with a stranger: zero
  identity artifacts persisted.
- **Freeze:** embedding+match latency.
- **Effort:** M

### ⬜ Day 19 — Consent flow + PersonMemory + forget

- The §16 lifecycle: ask → explicit verbal yes (transcript+timestamp stored
  as consent evidence) → PersonMemory persists; "forget Alex" / "forget all
  people" from voice; episodes anonymized on forget (spec §4.4).
- **Deliverable / Acceptance:** §16 phase gate demonstrated end-to-end:
  unknown → consent → remembered → return → recognized → deleted → unknown
  again (recorded).
- **Freeze:** —
- **Effort:** M

### ⬜ Day 20 — Episodic memory + retrieval

- Sensory rolling buffer (§17), working memory, episodic store (structured
  events + selected evidence + embeddings + confidence — never every frame);
  retrieval: query → relevant episodes → evidence (§18).
- **Deliverable:** episodes form during live sessions; retrieval returns
  grounded evidence.
- **Acceptance:** storage growth per hour measured (feeds the two-hour-run
  requirement).
- **Freeze:** retrieval latency; storage growth/hour.
- **Effort:** L

### ⬜ Day 21 — Local VLM (its scheduled first appearance)

- Candidate VLMs shadow-benched within *measured* RAM headroom (spec §6);
  event-driven invocation only, §19–20 boundaries enforced (semantic actions
  → ActionCompiler → safety validator; never joint angles).
- **Deliverable:** VLM answers a visual query with evidence + confidence;
  reflexes provably unaffected while it runs.
- **Acceptance:** VLM response vs ≤2 s per model+quant; real-time plane
  latencies re-measured with VLM under load (the two-plane claim gets its
  first hostile test).
- **Freeze:** VLM prefill/decode latency, peak RAM, per model+quant; tracker
  p95 with VLM saturating the GPU.
- **Effort:** L

### ⬜ Day 22 — Memory eval + MVP demo

- Versioned query set v1 (n ≥ 50, spec §4.5); measure Recall@1/@5, MRR,
  answer accuracy, false-memory rate.
- Record hero demos A and B as unedited takes.
- **Deliverable / Acceptance:** §54 **MVP milestone gate** — hero A + B clips
  exist; memory rows frozen.
- **Freeze:** Recall@1/@5, MRR, false-memory rate (query-set v1).
- **Effort:** M

---

## Week 5 — iOS local observability (blueprint §45 wk5, §22)

Goal of the week: full robot state visible and controllable from the iPhone
on the LAN.

### ⬜ Day 23 — Server process (API + telemetry WebSocket) — **Effort:** M
- Local API + WS telemetry stream from the bus; auth even on LAN.
- **Acceptance:** WS delivers ≥5 Hz telemetry (spec §4.2). **Freeze:** UI
  telemetry rate + server overhead on the Jetson.

### ⬜ Day 24 — SwiftUI app: Home + System screens — **Effort:** L
- Local discovery, §22 screens 1 + 5 (robot/social/action state; CPU/GPU/RAM/
  temp/power/queues). Target device: iPhone 17 Pro.
- **Acceptance:** live state on the phone matches the terminal dashboard.

### ⬜ Day 25 — Live screen — **Effort:** M
- Camera view + boxes + identity/gesture badges + perf HUD (§22 screen 2).
- **Acceptance:** overlay latency subjectively usable; HUD numbers match
  telemetry. **Freeze:** camera→phone display latency (proxy).

### ⬜ Day 26 — Timeline + Memory screens — **Effort:** M
- Event trace (§22 screen 3); people/episodes/forget controls + privacy state
  (screen 4). Forget from iOS exercises the Day-19 path.
- **Week 5 gate / Acceptance:** §45 wk5 artifact — full robot state visible
  and controllable from the iPhone on LAN (recorded).

---

## Week 6 — Remote telepresence (blueprint §45 wk6, §23–25)

Goal of the week: hero demo C's transport layer — secure remote control with
the privacy model on.

### ⬜ Day 27 — Private overlay + remote API path — **Effort:** M
- One-session Tailscale trial (spec §7.10 decision point); daemon and API
  never internet-exposed; remote auth.
- **Acceptance:** overlay decision recorded with evidence; port scan from WAN
  shows nothing listening.

### ⬜ Day 28 — Remote control + head lease — **Effort:** M
- Remote commands (look L/R/U/D, center, look around, pause/resume autonomy)
  through arbitration at REMOTE_MANUAL priority; lease expiry returns control.
- **Acceptance:** §23 phase gate — from an external network, the robot moves
  safely; autonomous tracking provably cannot fight the user (conflict test).

### ⬜ Day 29 — WebRTC video — **Effort:** L
- Hardware-encoded camera → WebRTC → iPhone; diagnostics expose bitrate,
  resolution, FPS, RTT, packet loss, camera-to-screen latency (§24).
- **Freeze:** remote video camera→screen latency + FPS (per network
  condition, per-run).

### ⬜ Day 30 — Remote privacy model — **Effort:** S
- REMOTE_SESSION_STARTED/ENDED events, visible robot indication while remote
  viewing is active, §25 settings, no persistent remote video by default.
- **Week 6 gate / Acceptance:** remote session demo from off-LAN with the
  privacy indicator visible (recorded).

---

## Week 7 — Intelligent runtime (blueprint §45 wk7, §26–30)

Goal of the week: the robot re-observes when uncertain instead of guessing,
under a scheduler that respects heat and power.

### ⬜ Day 31 — Event-driven cognitive router — **Effort:** M
- §21 outcomes (IGNORE/REFLEX/MEMORY_ONLY/FAST_MODEL/VLM/ACTIVE_OBSERVATION/
  ASK_HUMAN); importance thresholds carry evidence comments.
- **Freeze:** VLM calls/minute, routed vs periodic (the §21 comparison, first
  cut).

### ⬜ Day 32 — Uncertainty calibration — **Effort:** M
- Calibration sets for identity/gesture/VLM-confidence-proxy; ECE + Brier
  measured (§27); answer/reobserve/abstain thresholds set FROM the measured
  curves (R13), with evidence comments.
- **Freeze:** ECE/Brier per head (calibration-set version attached).

### ⬜ Day 33 — Active perception v1 — **Effort:** L
- UNCERTAIN → candidate viewpoints → move head → reobserve → answer with
  confidence + evidence trace (§26, §33); hero-C-style "check the couch"
  query works locally.
- **Acceptance:** on a staged uncertain-object protocol (written first, per
  pin #3): accuracy single-view vs re-observe, measured.
- **Freeze:** task accuracy ± active perception; motions/task; time/task.

### ⬜ Day 34 — Edge inference scheduler — **Effort:** M
- §28 job classes (REALTIME/INTERACTIVE/BACKGROUND); policies react to
  GPU/RAM/temp/power/queues; under contention: delay, shrink, retrieve-only,
  or skip.
- **Freeze:** scheduler-on vs scheduler-off under induced load (FPS, reflex
  p95, temp trajectory).

### ⬜ Day 35 — Graceful degradation — **Effort:** M
- §30 matrix wired: VLM/ASR process death, network loss, iOS close, camera
  fail, GPU OOM, thermal rise — each with detection + fallback + recovery.
- **Week 7 gate / Acceptance:** §45 wk7 artifact — uncertain query triggers
  visible re-observation (recorded); kill -9 on the VLM mid-demo leaves
  reflexes alive.

---

## Week 8 — Systems polish (blueprint §45 wk8, §31–41) → **senior stop point**

Goal of the week: the evidence products — replay, failure injection,
benchmarks, the two-hour run, and a report where every number is frozen.

### ⬜ Day 36 — Deterministic replay — **Effort:** L
- Record structured state (§31: timestamps, selected frames, audio-event
  stamps, detections/tracks/events, memory ops, model I/O, actions, robot
  state, metrics, versions); `embodiedlens replay <session>` reproduces
  decisions without the robot.
- **Acceptance:** a recorded session replays to identical decision outputs
  (diff = empty), demonstrated on a real capture.

### ⬜ Day 37 — Failure-injection suite — **Effort:** M
- §41 tests scripted against the Day-35 matrix; per test record detection
  time, capability lost/preserved, recovery time.
- **Freeze:** detection/recovery times per injected failure (per-run).

### ⬜ Day 38 — Shadow mode — **Effort:** M
- §34 shadow harness; one model pair compared on agreement/latency/power/RAM
  as the template for all future model swaps.
- **Freeze:** shadow comparison rows for the chosen pair.

### ⬜ Day 39 — Benchmark matrix + two-hour run — **Effort:** L
- §39 matrix (reactive behavior, VLM, event routing, active perception,
  memory) at senior depth; then the §40 two-hour sustained session.
- **Acceptance:** §47.16 gate — two-hour run completes with no uncontrolled
  resource growth (or the growth is frozen and diagnosed).
- **Freeze:** the matrix rows; two-hour temp/power/RAM/FPS/backlog trajectory.

### ⬜ Day 40 — iOS replay UI + evidence trace — **Effort:** M
- §32 time-scrubbing timeline on the phone; §33 "why did Reachy look down?"
  evidence panel (deterministic decision evidence, not chain-of-thought).
- **Acceptance:** scrub a real session on the phone; every event shows its
  evidence.

### ⬜ Day 41 — Report, README, demo video — **Effort:** L
- README per §48; final charts per §49 (claim-first titles, one hero per
  chart); failure-case section per §50; two-minute demo per §51 including
  hero C end-to-end; ledger entry per editing pass; every number from a
  frozen row.
- **Week 8 gate / Acceptance:** spec §9 exit criterion, checked item by item.
  **Senior stop point.**

---

## After Week 8 — research extensions (NOT in this plan)

Conditional per spec §2: calibrated-uncertainty/active-perception research
(§42–44) gets its own dated spec + plan only after the senior system is
stable (§46).

## Backlog / parking lot

- Items discovered mid-build land here dated, never silently dropped.
- Known deferred decisions live in spec §8 with their decision points.
- (2026-08-23, Day 2) `reachy-mini-daemon` as a systemd user service on the
  Jetson (currently launched manually via nohup) — do at latest when the
  two-hour run (Day 39) needs unattended stability.
- (2026-08-23, Day 2) GStreamer webrtc rust plugin build on the Jetson —
  required for the daemon's media server (SDK camera/audio path) and for
  Week 6 WebRTC; build it in the Week 6 overlay/WebRTC tasks (Days 27–29).
- (2026-08-23, Day 4 addendum) Camera auto-exposure crushes near-field
  subjects to black against the bright background, and neutral head pose
  faces the hallway — Day 9 (detector) must verify detection across
  realistic distances/lighting and evaluate manual exposure control.
- (2026-08-23, Day 5 addendum 2) Day 13 (arbitration/safety): inherit and
  own `embodiedlens/reachy/envelope.py` (documented limits incl. the 65°
  head-body yaw delta; added after real head-body contact); evaluate
  enabling the daemon's `check_collision` option as defense-in-depth.
- (2026-08-25, Day 11) ~~**Head-body gaze coordination — a designed task,
  not a tuning knob.** Six live iterations proved: naive body-follow either
  gates unnaturally, limit-cycles (run_0030), never rests, or lurches
  opposite (absolute retargeting from stale pixels in a moving frame).
  Proper design needs pose-timestamped frame↔pose alignment feeding the
  vendor gaze geometry (`reachy/gaze.py`, verified working).~~
  **SUPERSEDED same day** (worklog day 11 addendum 2): the diagnosis was
  wrong — the commanded head pose is WORLD-frame (daemon `ik(pose,
  body_yaw)` source + physical sweep verification), so body follow needs
  no frame alignment at all; v3/v6 failed on a frame-convention bug, not
  stale pixels. Shipped as engine v7 inside the reopened Day 11.
  Pose-timestamped alignment stays relevant ONLY if absolute pixel→pose
  retargeting (`reachy/gaze.py` in the control loop) is revived.
  Evidence file: worklog day 11's iteration table + addendum 2.
- (2026-08-26, per Pranav — spec Addendum C, approved; now slice B of
  `docs/plans/2026-08-26-correlation-instrument.md`) **Correlation
  instrument, phase 2:** episode extraction (enter/enter_raw, movement
  onset/offset via the engine's own target-x signal with hysteresis,
  exit) + continuous cross-correlation (lag at peak = end-to-end tracking
  latency, peak coefficient = signal quality) from run artifacts alone,
  run in every session. Quotable only after Day 12's truth calibration
  validates it. Slot: immediately after Day 12. Optical flow stays a
  declared non-goal unless the frozen coefficient row is weak.
- (2026-08-28, per Pranav — "jetson and robot are switched off now, I
  cannot control remotely, plan to add this") **Remote power-on for the
  rig.** Proposal: Wi-Fi smart plug on the rig outlet (Orin devkit
  auto-boots on power; WoL from full-off is unreliable on Jetsons);
  everything-up-on-boot via systemd (daemon already is; arbiter +
  observability server join it); graceful off = head_down.py → poweroff
  → plug off. Pinned-decision-to-gate when spec'd: flip the daemon to
  boot LIMP (wake_up_on_start=false) so a remote power-on never moves
  the robot with nobody home — wake stays a deliberate act. Hardware
  (plug) is Pranav's purchase; lands with the observability spec or as
  its own mini-pair.
- (2026-08-26, per Pranav) **Idle sleep / VAD wake — a final-product
  behavior.** "When no activity detected, head will be down and a
  low-power VAD for activity around robot; wake with the same sound the
  Reachy Mini control app uses, same for going to sleep." Verified
  foundations already in place: controller `wake_up()`/`goto_sleep()` wrap
  the daemon's own choreographed plays, which play the app's exact sounds
  (`wake_up.wav`/`go_sleep.wav`, daemon source 2026-08-25, heard live) and
  end sleep with motors LIMP (real servo-side power saving);
  `RobotState.doa.speech_detected` is a ready-made daemon-side VAD signal
  readable at 3–7 ms via REST. Design sketch to spec later: an idle timer
  in the social/arbitration layer (Day 13/14 territory) drops perception
  to a low-power watch loop (camera + detector OFF, poll doa at ~1–2 Hz)
  and plays goto_sleep; speech_detected wakes via wake_up() and restarts
  perception. Measure before building (R13): sleep-state power draw vs
  the ~9.4 W of run_0037, and whether the daemon's audio pipeline stays
  cheap with everything else off — those rows decide if "low-power" is
  real. Natural home: the blueprint's power/thermal-aware scheduler week,
  or paired with Day 14's SocialState.
- (2026-08-23/25, Days 10–11; +2026-08-26) Wave-gesture + person
  discrimination: 4 photo-
  confirmed FP modes — thumbs-up, dab (row #24), phone-in-raised-hand
  (Day-11 addendum), and **jacket-draped-on-chair confirmed as person
  0.54 and ORIENTED AT for a whole session** (2026-08-26, run_0041 +
  `captures/debug/20260826-195311/`) — it beat the keypoint gate while
  never once producing a nose, churning 18 track IDs in 24 s.
  Evidence-backed lever: tracks that never produce a nose are dubious
  gaze targets. (This entry's opening line was accidentally deleted by a
  2026-08-26 edit and restored the same day.)
  Levers to evaluate WITH instruments (add trailing
  x-trajectory to WAVE_DETECTED payloads first): sustained periodicity,
  min oscillation duration, gesture classifier when THUMBS_UP_DETECTED
  becomes its own event, AND cooldown made churn-aware (per-track cooldown
  resets on every ID switch — dark-scene churn multiplied false fires).
  Not a blind tune.
- (2026-08-23, Day 5 addendum 2) Day 15 (ExpressionEngine): Pollen's
  emotion apps play 81 curated recorded trajectories
  (`reachy-mini-emotions-library`, 50 Hz JSON + audio) via the daemon's
  recorded-move endpoints — evaluate building expressions on that pattern
  (curated/validated trajectories) instead of naive parametric pose
  composition, per Pranav's pointer.
