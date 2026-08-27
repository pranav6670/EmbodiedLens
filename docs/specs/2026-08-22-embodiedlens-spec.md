# EmbodiedLens — Spec (2026-08-22)

**Status: v1 — APPROVED (Pranav, 2026-08-23).** Drafted from a question-by-question
interrogation of `EmbodiedLens_Execution_Blueprint.pdf` (2026-08-22).
Supersedes: nothing (first spec). If later replaced, this file is marked
superseded — never deleted. Section references (§) point into the blueprint
PDF, which remains the source of intent; where this spec and the blueprint
disagree, this spec wins.

## 1. What we're building

A fully local, event-driven embodied-AI runtime for a Reachy Mini Lite driven
by a Jetson Orin Nano Super (8 GB): a bounded-latency real-time plane
(detection, tracking, gesture, safety, motor) and an asynchronous cognitive
plane (local VLM, memory, routing) joined by a typed event bus, with
deterministic action arbitration, consent-gated person/episodic memory, a
power/thermal-aware inference scheduler, an iOS app for local observability
and secure remote telepresence, deterministic replay, and failure injection —
evaluated by a measurement harness that predates every optimization. The bar
(§59): it reads as "I designed and evaluated an edge embodied-AI runtime,"
not "I made Reachy talk."

## 2. Committed scope — senior systems build (§55)

**Must ship:** blueprint core scope (§2 "must ship") **plus** action
arbitration (§13), the SLOs of §4.2 below, edge inference scheduler (§28),
graceful degradation (§30), deterministic replay (§31–33), remote telepresence
with WebRTC (§23–24) under the remote privacy model (§25), failure injection
(§41), and the sustained two-hour evaluation (§40).

**Guaranteed intermediate milestone:** the §54 portfolio MVP (Reachy control,
person detection/tracking, wave reflex, social state, ASR/TTS, consensual
identity, episodic memory, local VLM, iOS local dashboard) — demoable on its
own before senior-tier work begins.

**Conditional, not requirements:** research extensions (§42–44, §56). No
research work starts until the senior system is stable (§46); if unlocked,
they get their own dated spec.

**Non-goals:** blueprint §3 verbatim; additionally — no calendar commitments
(the plan is task-ordered, dateless), and no cloud dependency anywhere in the
runtime path.

## 3. Pinned decisions (provenance — asked and answered 2026-08-22)

1. **Hardware topology:** Reachy Mini **Lite** (tethered variant — no onboard
   computer) + Jetson Orin Nano Super 8 GB. Reachy connects to the Jetson via
   USB; the Jetson is the robot's host computer and the sole compute.
   Consequence: camera/mic frames are born on the Jetson's USB bus — no
   network hop inside the perception path. To verify at bring-up, never
   assume: JetPack version, Reachy Mini SDK installs/runs on ARM64/JetPack,
   the Lite's power and cabling requirements.

2. **Runtime shape:** Python-first, multi-process. Each plane is its own OS
   process communicating over an IPC event bus. Process isolation sidesteps
   the GIL, TensorRT/CUDA carries the compute, the Reachy SDK boundary is
   Python anyway, and graceful degradation (VLM process dies → tracking
   lives) falls out of the process boundary for free. Escalation rule: a
   component is rewritten in C++/Rust only when a frozen numbers.md row shows
   Python missing its SLO — the baseline is the evidence, never a hunch.

3. **SLO measurement discipline:** two instruments, both permanent.
   - *Proxy — continuous, automatic:* harness timestamps
     (first-detector-fire → SDK motor-command dispatch) recorded for every
     reflex event.
   - *Truth — periodic, external:* iPhone 17 Pro slo-mo at 240 fps
     (~4.2 ms/frame) filming the hand and the antennas in one frame. Wave
     onset = first frame of deliberate lateral hand motion; antenna onset =
     first frame of antenna deflection. Sessions of n = 20–30 trials.
   - SLOs are DEFINED against the external-reference instrument. The proxy's
     offset from truth is frozen as its own numbers.md row and re-calibrated
     whenever the environment shifts.
   - Standing rule: no accuracy claim without a written protocol — labeled
     set, n, conditions — landed in `docs/12_benchmark_methodology.md`
     BEFORE the subsystem it grades is built.
   - The iPhone 17 Pro is also the target device for the iOS app.

4. **Committed stop point:** senior systems build (§55) — see §2 above.

5. **Plan shape and time model:** task-ordered with phase gates, no calendar
   dates. The blueprint's "weeks" become ordered milestones; its ordering
   rule (§57 — the VLM never moves first) is preserved. Real availability is
   1–2 h weekday evenings plus longer weekend blocks, so plan tasks are cut
   to those two sizes. Velocity is measured from the worklog, never promised;
   any projection quotes the record.

## 4. Requirements

### 4.1 Acceptance scenarios (final artifacts)

The three hero demos (§1) are the acceptance scenarios, judged on the real
robot as unedited recorded takes — never on logs or exit codes:

- **A — First encounter:** stranger detected → tracked → reflex antenna-wave
  with the VLM provably not in the path (overlay shows it) → consent question
  → identity persisted only on explicit yes.
- **B — Returning person:** recognition → familiarity policy → greeting
  grounded in a stored episode (evidence retrievable on the iOS timeline).
- **C — Remote:** from an external network — live video, head-control lease,
  a visual query answered with active reobservation, confidence, and evidence.

### 4.2 SLOs — single numbers, instruments named

Quoted per-run from `docs/numbers.md` with conditions (power mode, start
temperature, models loaded). "Range targets" from §29 are collapsed; the
requirement column is the requirement.

| Pipeline | Requirement | Stretch | Proxy instrument | Truth instrument |
|---|---|---|---|---|
| Wave reflex: wave onset → antenna motion onset | p95 ≤ 150 ms | ≤ 100 ms | detector-fire → dispatch timestamps | iPhone 240 fps, n = 20–30/session |
| Tracker update | p95 ≤ 20 ms | — | in-process timer (pure software: proxy = truth) | — |
| Safety stop: stop decision → halt dispatched + SDK ack | p99 ≤ 50 ms | — | in-process timer | physical stop time measured once by external video, recorded, not an SLO |
| ASR final result after speech end | ≤ 500 ms | — | VAD-end → ASR-final timestamps | — |
| Simple command: speech end → action start | ≤ 500 ms | — | VAD-end → dispatch | periodic external video |
| VLM response (event → answer) | ≤ 2 s | — | request → response timestamps, per model+quant | — |
| Camera loop | ≥ 25 FPS sustained | 30 nominal | harness FPS + dropped-frame counters over full sessions | — |
| Local UI telemetry | ≥ 5 Hz | 10 Hz | WS message-rate counter | — |

### 4.3 Robustness

- The §30 degradation matrix is a requirements table: each row becomes a §41
  failure-injection test with recorded detection time, capability lost,
  capability preserved, and recovery time.
- Two-hour sustained run (§40) with no uncontrolled resource growth (gate
  §47.16); artifact = full telemetry capture, frozen.

### 4.4 Privacy and consent (formalizing §16, §25)

- Pre-consent: people are anonymous temporary tracks, in memory only. Face
  embeddings may be computed for live matching against the consented store,
  but nothing derived from an unconsented person is written to disk.
- Consent = an explicit verbal affirmative to the robot's remember-question,
  ASR-transcribed; the transcript and timestamp are stored with the
  PersonMemory record as the consent evidence.
- Forget: "forget X" / "forget all people" (voice or iOS) hard-deletes
  embeddings and PersonMemory; episodes referencing that person are
  anonymized (reference replaced with an anonymous marker), not silently
  deleted.
- Remote sessions emit REMOTE_SESSION_STARTED/ENDED and a visible robot
  indication while active; continuous remote video is never persisted by
  default (§25).
- Raw captures, embeddings, and PersonMemory contents are never committed
  (enforced per CLAUDE.md).

### 4.5 Memory evaluation

Versioned repeatable query set, **n ≥ 50** (§18's "50–100" pinned at the
conservative edge), stored in the repo; Recall@1, Recall@5, MRR, answer
accuracy, and false-memory rate reported per query-set version.

## 5. Architecture commitments

- **Two latency classes (§5):** the real-time plane never blocks on the
  cognitive plane. This is the leading candidate for CLAUDE.md's first hard
  invariant — it graduates there when the event bus and both planes exist in
  code.
- **Process layout (from pinned #2):** separate OS processes for real-time
  perception (capture → detect → track → gesture → events), cognition
  (router/VLM/memory), audio (VAD/ASR/TTS — owns the mic/speaker devices),
  safety + motor dispatch (exclusively owns the Reachy SDK handle), and the
  server (iOS API/WebSocket/WebRTC). Each restartable independently — the
  §30 degradation behavior falls out of this boundary.
- **Event bus:** typed events per §6. IPC transport is chosen in the plan's
  event-bus task by measurement (candidates: Unix domain sockets, ZeroMQ,
  shared-memory ring); its latency budget is derived from the reflex SLO
  decomposition once the harness measures the other stages — not invented
  now.
- **Arbitration (§13):** priority ladder and time-bounded resource leases as
  written; deterministic outcomes (same input sequence → same safe outcome).
- **VLM boundary (§19–20):** the VLM owns scene description, visual QA, and
  memory-grounded responses; it never owns tracking, gesture, safety, motor
  angles, arbitration, or identity persistence. Models output semantic
  actions only; ActionCompiler + safety validator produce motor commands.
- **Scheduler (§28):** job classes REALTIME / INTERACTIVE / BACKGROUND with
  thermal/power/RAM-aware policies.

## 6. Measurement methodology commitments

- Harness before features: Task 1 of the plan is the measurement harness plus
  its test target. numbers.md row #1 is the untouched baseline of the first
  runnable capture → detect → dispatch pipeline, captured before any tuning.
- Bench artifact format: §38's `run_NNNN/` layout is the starting shape,
  confirmed or amended when the harness lands (recorded in
  `docs/results/README.md`).
- Every threshold or constant ships with an evidence comment: what
  measurement set it, what evidence would invalidate it.
- Model selection is by measurement, not by name (§0's stance, made
  operational): candidates must hold their SLOs on the 8 GB Jetson
  concurrently with the rest of the loaded stack; VLM/ASR/TTS chosen via
  shadow-mode benchmarks (§34) within measured — not assumed — RAM headroom.
  Candidate pools live in the plan.
- Clock discipline: all Jetson-side timestamps come from one monotonic clock;
  cross-device timing never mixes clocks — the external-reference video
  measures both endpoints inside its own frames.

## 7. Resolved ambiguities and flags (the interrogation record)

1. SLO endpoints were undefined → two-instrument scheme (pinned #3).
2. "Gesture response p95 < 100–150 ms" was a range → requirement p95 ≤ 150 ms,
   stretch ≤ 100 ms.
3. Camera "30 FPS" (§11) vs "≥ 25 FPS" (§29) → requirement is ≥ 25 sustained;
   30 is nominal.
4. Local UI "5–10 Hz" → requirement ≥ 5 Hz.
5. Memory eval "50–100 queries" → versioned set, n ≥ 50.
6. Day-1 "Jetson ↔ Reachy reliable" (§58) was undefined → gate: one
   10-minute continuous session exercising every §9 ReachyController API with
   camera at nominal FPS, zero disconnects or resets (gate value chosen
   conservatively, revisable with evidence).
7. Implementation language unstated → pinned #2.
8. Stop point uncommitted → pinned #4 (senior).
9. Model names absent by design (§0) → selection criteria + shadow-bench
   process (§6 above).
10. Remote network mechanism unnamed → a private overlay network; default
    candidate Tailscale, decided at the telepresence task by a one-session
    trial. The requirement stands regardless of mechanism: neither the Reachy
    daemon nor the EmbodiedLens API is ever internet-exposed (§23).
11. Blueprint's `docs/00–15` product docs (§7) vs this record → product docs
    are created lazily, each when its subsystem starts; no empty shells.
    `12_benchmark_methodology.md` is mandatory before any accuracy claim
    (pinned #3); `14_results.md` is derived and quotes only frozen
    numbers.md rows.
12. Blueprint's code layout (§7) → adopted incrementally as modules land in
    the plan; not scaffolded empty.

## 8. Deferred decisions — each names its decision point

- IPC transport → event-bus task, by measurement.
- Specific models per role → shadow benchmarks at their respective phases.
- Tailscale vs alternative overlay → telepresence task.
- iOS minimum OS / Swift toolchain versions → iOS task start (target device:
  iPhone 17 Pro).
- `run_NNNN` artifact schema confirmation → Task 1.

## 9. Exit criterion for the committed scope

The senior stop point is DONE when: the three hero scenarios exist as
unedited recorded takes; every §4.2 SLO row is frozen in numbers.md with its
named instrument; the degradation matrix is demonstrated by failure injection
with recorded recovery; the two-hour-run artifact is frozen; deterministic
replay reproduces a recorded session's decisions; and every number in any
derived document traces to a frozen row.

---

## Addendum A (2026-08-23) — bring-up-verified topology facts

Appended per plan Day 2 (additive; nothing above is superseded). Every fact
below was read off the running system, worklog days 1–2 hold the raw outputs.

- **SDK on ARM64: verified.** `reachy-mini 1.9.0` from PyPI installs and runs
  on L4T R39.2.1 / Python 3.12 (venv `~/reachy_mini_env`, via uv).
- **Control architecture:** the SDK is a client of `reachy-mini-daemon`
  (ships in the same package), which exclusively owns the robot serial link
  and exposes REST + SDK transport on `localhost:8000`. EmbodiedLens's
  safety+motor process wraps the SDK/REST client; the daemon is a
  Pollen-owned layer beneath us. Daemon must be running for anything to work
  (currently launched manually; systemd unit → plan backlog).
- **Motors:** 8 serial-bus motors — `body_rotation` (ID 10), `stewart_1–6`
  (IDs 11–16: the head is a 6-motor Stewart platform), `right/left_antenna`
  (17, 18). Daemon motor control loop self-reports ~50 Hz (period ~20 ms,
  serial read ~1.9 ms, write ~0.2 ms, 0 errors at idle) → motor command
  quantum is ~20 ms; the reflex-budget decomposition must include it.
- **Head pose interface:** full 6-DOF (`create_head_pose(x,y,z,roll,pitch,yaw)`);
  `goto_target` (interpolated: linear/minjerk/ease_in_out/cartoon) and
  `set_target` (instant, 100 Hz-capable) on head/antennas/body_yaw.
- **State surface:** `/api/state/full` = antennas_position, body_yaw,
  control_mode, doa, head_joints, head_pose, passive_joints, timestamp;
  plus `/api/move/{goto,set_target,stop}`, `/api/motors/{status,set_mode}`,
  wake/sleep moves — maps 1:1 onto blueprint §9's ReachyController.
- **No IMU on the Lite** (wireless-only feature). Anything IMU-adjacent in
  the blueprint is out of scope for this hardware.
- **Camera:** Lite head camera on the robot's internal USB-2 hub;
  daemon-advertised modes 1920×1080@60 (crop 1.115), 3840×2592@30,
  3840×2160@30, 3264×2448@30. Actual delivered FPS is measured, not assumed
  (Day 2 gate onward).
- **Media stack:** the daemon's media server requires the GStreamer webrtc
  rust plugin, which is NOT built yet (build deferred to the Week 6
  telepresence task). Until then: SDK `media.get_frame()`/audio unavailable;
  direct V4L2 (`/dev/video0`) and ALSA access work; `/api/state/doa` and
  volume endpoints work regardless (DoA measured working, radians, 0=left).
- **Serial/permissions:** robot serial is `/dev/ttyACM0` (CH34x, 1a86:55d3);
  udev rules `99-reachy-mini.rules` (per official docs) + `dialout`
  membership installed on the Jetson.

---

## Addendum B (2026-08-23, approved by Pranav) — wave-reflex SLO split

Found by building the wave detector (Day 10): a wave IS a temporal pattern —
any oscillation-based recognizer needs ~one wave period (0.5–1 s) after wave
ONSET before it can fire, so §4.2's "wave onset → antenna motion onset
p95 ≤ 150 ms" is unreachable as written. That row's definition is
**superseded** (the row itself stays, per the never-delete rule) by this
split:

- **Wave recognition lag** — wave onset (truth instrument: iPhone 240 fps,
  first frame of deliberate lateral hand motion) → `WAVE_DETECTED` event
  (proxy timestamp). Algorithm-defined (~1 wave period by construction);
  CHARACTERIZED and frozen, with a sanity bound of p95 ≤ 2.0 s.
- **Wave reflex latency** — `WAVE_DETECTED` event → antenna motion onset
  (truth: external video; proxy: event → motor dispatch). This is where the
  original budget applies: **requirement p95 ≤ 150 ms, stretch ≤ 100 ms.**
- **End-to-end** (wave onset → antenna motion) is still measured by the
  external instrument and reported as the sum; it carries no SLO of its own.

Instruments and the two-instrument discipline of pinned decision #3 apply
unchanged to both halves.

## Addendum C (2026-08-26, approved by Pranav) — vision↔motor
correlation instrument

> **RESTRUCTURED same day** (Pranav: "approve the amendment, restructure
> addendum c") into the per-decision convention adopted from ../ondevice:
> the authoritative version — expanded with pinned-decision rationale and
> the design-time adversarial checklist — is
> `docs/specs/2026-08-26-correlation-instrument-design.md`, paired with
> `docs/plans/2026-08-26-correlation-instrument.md`. This addendum is
> frozen as written below and no longer updated.

Origin: Pranav, 2026-08-26 — "we should be able to find enter time,
movement time, exit time, etc. For movement or motion, use optical flow or
any kind of tracking of bboxes of a person, we need maximum correlation."
Spec'd in full per his direction; planned in two phases (plan Day 12a +
backlog phase 2).

**Purpose.** A continuous, annotation-free internal instrument for the
vision→motor chain: correlate the perception timeline against the measured
motor timeline, calibrated ONCE per configuration against the external
truth instrument (iPhone 240 fps, Addendum B). After calibration the
internal number is quotable as truth ± frozen offset. It never replaces
the external instrument (self-grading blind spots: photon→read latency is
a declared unknown; daemon-reported angles lag physical motion by up to a
control quantum) — it extends one truth session across all future runs.

**Components.**

1. **Frame-time provenance:** every perception event (`PERSON_TRACK_UPDATED`,
   `WAVE_DETECTED`, `PERSON_ENTERED`, `PERSON_EXITED`) carries `t_frame` —
   the CAPTURE monotonic timestamp of the frame that produced it (from
   FrameStore), alongside the existing publish-time stamp. One host, one
   monotonic clock (§6).
2. **StatePoller:** dedicated thread sampling `get_state()` at a target
   50 Hz, streaming `(t_unix, t_mono, head yaw/pitch, body_yaw, antennas
   L/R)` to `state_fast.csv` in the run dir (crash-proof appends). The
   actual rate is GATED BY MEASUREMENT before use: sustained cost, achieved
   Hz, and disturbance (set_target p95 with/without poller — same FastAPI
   server serves both).
3. **Episode extraction (offline, from run artifacts alone):**
   - *enter(t)* = `t_frame` of the frame where a track is CONFIRMED (the
     stimulus the robot actually responds to); first raw detection is
     recorded alongside as `enter_raw`.
   - *exit(t)* = `t_frame` of the last-seen frame (coast expiry publishes it).
   - *movement episodes* = onset/offset where the target-x velocity crosses
     a threshold with hysteresis. The vision signal IS the reflex engine's
     own gaze target (nose-x, upper-bbox fallback — same definition as
     `engine._orient`), so correlation against the motor response is
     maximal by construction. Thresholds are declared calibration
     candidates, frozen only from real session data — never invented.
4. **Correlation:** resample the target-x series and the measured head
   world-yaw series onto a common clock; the lag at the cross-correlation
   peak (on detrended/derivative signals) IS the end-to-end tracking
   latency; the peak coefficient is reported as signal quality. Discrete
   deltas per episode: enter → first orient motion; `WAVE_DETECTED`
   (t_frame AND publish time) → first antenna deviation.
5. **Truth alignment (Day 12):** session starts with a commanded antenna
   double-flick — visible in the iPhone frame AND present in
   `state_fast.csv` — aligning the phone timeline to the host monotonic
   clock without clock games. Per-wave offset (truth − internal) becomes
   the frozen calibration row.

**Non-goals (declared, with reopen conditions).** Optical flow: the
tracker/keypoint signal already exists at detector rate; flow is added
only if a frozen row shows the correlation peak is weak (coefficient
below the acceptance bar) on real sessions. Automated iPhone-video
analysis: manual frame scrubbing at n = 20–30 (annotation cost recorded,
per Day 12's acceptance).

**Acceptance.**
- Synthetic: the correlator recovers a known injected lag to within one
  resample interval (unit test, no robot).
- Live: from run artifacts alone, the instrument reports lag + peak
  coefficient + an episode table (enter/movement/exit with timestamps);
  the peak is unimodal.
- Day 12: an internal per-wave delta exists for every phone-annotated
  wave; the offset row freezes with n and conditions.

**Phases (plan):** Phase 1 = components 1 + 2 + 5 and the discrete wave
delta — the smallest set that makes the truth session calibrable (plan
Day 12a, before the slo-mo session). Phase 2 = components 3 + 4, the
continuous instrument, run in every session thereafter — its numbers are
quotable only after Day 12's calibration validates it.
