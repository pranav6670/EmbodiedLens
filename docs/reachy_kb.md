# Reachy Mini knowledgebase (living document)

Maintained reference for everything Reachy — the vendor stack as
documented AND as verified on our rig. **Provenance discipline:** every
fact is tagged `[VERIFIED — date, ref]` (tested on our rig; worklog/row
cited), `[DOC — source, retrieved date]` (vendor claim, untested by us),
or `[COMMUNITY]` (third-party claim). Doc claims graduate to VERIFIED
when tested; the tags never mix within one claim. Update log at bottom.

Sources: pollen-robotics/reachy_mini repo + AGENTS.md; HF docs
(SDK readme, python-sdk, integration); Seeed wiki reachymini_agents;
lobehub skill page (all retrieved 2026-08-28); the installed SDK source
(`~/reachy_mini_env/.../reachy_mini/`, v1.9.0); our worklogs/rows.

## 1. Hardware (our unit: Reachy Mini Lite)

- Lite: USB to host computer, wall-powered; host = full compute (ours:
  Jetson Orin Nano Super 8 GB). Wireless variant: onboard CM4 + battery
  + IMU (IMU is wireless-ONLY — not on our Lite). `[DOC — HF readme]`
- 9 motors: `body_rotation`, `stewart_1..6` (head = 6-DOF Stewart
  platform), `right_antenna`, `left_antenna`. `[DOC — AGENTS.md]`;
  motor bring-up (PID set per motor, 5 V rail check) watched in daemon
  logs `[VERIFIED — 2026-08-26, worklog day 12a]`.
- USB enumeration on our rig: serial `/dev/ttyACM0` (motors), camera
  "SunplusIT Reachy Mini Camera", audio "Pollen Robotics Reachy Mini
  Audio". `[VERIFIED — 2026-08-26 lsusb, worklog day 12a]`
- Joint limits: head pitch/roll ±40°, head yaw ±180°, body yaw ±160°,
  |head−body yaw| ≤ 65°. `[DOC — core-concept/AGENTS.md]` — mirrored in
  our `envelope.py` because the REST path bypasses SDK client clamping
  `[VERIFIED — Day 5 head-body contact; envelope.py]`. AGENTS.md claims
  "SDK enforces limits; gentle body collisions are safe" — treat as the
  SDK-client path only; our contact happened via REST. `[DOC, disputed
  by our incident]`
- Antennas double as buttons: read positions from state, threshold ~45°
  + hysteresis. `[DOC — AGENTS.md interaction-patterns]`
- **Camera (media-stack blog, retrieved 2026-08-28):** Raspberry Pi
  Camera 3 Wide (Sony IMX708, 12 MP, AUTOFOCUS, calibrated with
  multical). Lite exposes it through a custom UVC board as MJPEG up to
  3840×2592@30 or 1920×1080@60. `[DOC]` — matches our verified capture
  (1080p60 MJPG, row #16) and explains gaze.py's 3840×2592 calibration
  reference resolution `[VERIFIED]`. Autofocus exists — relevant to the
  AE/exposure backlog item.
- **Audio (same source):** Seeed reSpeaker XVF3800 (XMOS), 4 PDM MEMS
  mics, 16 kHz max, **hardware Acoustic Echo Cancellation** (the robot
  can speak while listening — Day 16/17 enabler), DoA over **180° only**
  (explains the SDK's front/back ambiguity at π/2), 5 W/4 Ω speaker.
  Mics "can be opened by multiple ALSA clients simultaneously" — audio
  contention is a non-issue. `[DOC]`
- **XVF3800 depth (XMOS datasheet + Seeed + issues, 2026-08-28):**
  pipeline = per-mic AEC → beamformer (3 adaptive beams) →
  post-processing (dereverb, noise suppression ≤25 dB, EQ, AGC). AEC
  tail 192 ms, needs FAR-END CONTENT to converge, reference must be the
  LEFT channel (anything played outside that path is not cancelled).
  Beamformer update 16 ms; band 80 Hz–8 kHz; internal rate 16 kHz.
  **DoA is beam-derived and speech-gated (NaN without speech), azimuth
  only**; our unit's firmware IDs as "ua-io16-lin" — LINEAR mic
  geometry ⇒ the 180° limit. XVF3800 input path alone ≈58 ms before
  host buffering (Day 16 latency budget line-item). `xvf_host` control
  CLI has a prebuilt JETSON binary (LED ring incl. DoA effect, tuning
  params, SAVE_CONFIGURATION to flash). `[DOC — XMOS via Wayback,
  Seeed wiki, respeaker repo]`

## 2. Daemon (reachy-mini-daemon, FastAPI on :8000)

- Our topology: daemon on the Jetson (localhost), systemd service, ~50 Hz
  control loop. `[VERIFIED — spec Addendum A; run rows]`
- Interactive API docs at `http://<host>:8000/docs`. `[DOC]`
- Routes we use, with measured latencies: `/api/move/goto` → uuid (p50
  5.5 ms, row #10) · `/api/move/set_target` (p50 4.2 ms, row #12) ·
  `/api/move/stop` per-uuid (500s if the move already finished —
  best-effort semantics required) · `/api/state/full` (p50 8.7 ms,
  row #11) · `/api/move/play/wake_up`, `/play/goto_sleep` ·
  `/api/motors/set_mode/{enabled|disabled|gravity_compensation}` ·
  `/api/daemon/status|restart`. `[VERIFIED — Days 5–13 worklogs]`
- State also streams over WebSocket: `ws://<host>:8000/api/state/ws/full`
  `[DOC — integration page]` — candidate replacement for our 50 Hz REST
  poller if a row ever shows REST polling costing too much.
- `set_target` semantics `[VERIFIED — installed 1.9.0 daemon source read
  2026-08-28: backend/abstract.py set_target/set_target_*,
  backend/robot/backend.py _update]`:
  - **Omitted axes are HELD, not zeroed** (unlike goto, which zeroes
    omitted axes — Day 5): `antennas=None` / `head=None` leave that
    target untouched. Our head+body tracking stream never moves the
    antennas' target.
  - **body_yaw dedupes identical values (±1e-9); head pose does NOT** —
    every head set_target, even a byte-identical re-send, sets
    `ik_required` and re-runs iterative IK (20 iterations), rewriting
    head joints with solver jitter. Suspected driver of the
    right-antenna flutter observed 2026-08-28 (see gotcha index):
    mechanical excitation rings the looser right antenna gearbox
    (~13 Hz, sd 0.0036 rad in state_fast) ONLY while head commands
    stream; dead-still when the target is frozen. Rig experiment owed:
    identical-pose stream A/B. Mitigation candidate: same-value
    body_yaw-only set_target as the lease keepalive (dedupe makes it a
    motor no-op).
  - The motor tick (`_update`, every control period) rewrites ALL
    existing targets to the bus each cycle (head joints, body, antennas)
    while torque is enabled — a constant same-value rewrite is normal
    and does NOT itself cause motion.
  - Daemon-side antenna array order is `[right, left]`
    (abstract.py:562 comment) — ours assumed (left, right) end-to-end;
    software loopback VERIFIED consistent 2026-08-28 (`run_0049`: a
    write on our-left index reads back on parsed ant_l; write and read
    use the same slot). Physical left/right identity still needs eyes at
    the robot — one one-sided wave in the next live session.
- **Antenna servo hunting is a bistable stiction/backlash limit cycle**
  `[VERIFIED — runs 0048–0050, 2026-08-28]`: after an antenna move, each
  servo independently either settles or enters a persistent ~13 Hz hunt
  (encoder sd 0.002–0.004 rad — visibly fluttering tips); onset is a
  per-move LOTTERY (ending speed does not decide it), the hunt persists
  for minutes, and only another move re-rolls it. Identical-head-pose
  set_target streaming does NOT excite it (IK-re-arm theory falsified,
  run_0048). Vendor's INIT ±10° offset avoids the worst point (exactly
  0) but does not prevent hunting at ±10°. Mitigation direction:
  detect-and-settle (state feed + zc-rate check + bounded rest re-goto).
  Upstream-report candidate once quantified.
- Further routes from skills/rest-api.md `[DOC — retrieved 2026-08-28]`:
  `GET /api/state/present_head_pose | present_body_yaw |
  present_antenna_joint_positions | doa` (lighter than /state/full when
  one field is needed); **`POST /api/move/play/recorded-move-dataset/
  {dataset}/{move}`** — plays emotions-library moves straight over REST
  (Day 15: our controller can trigger the 81 curated moves without the
  SDK); `ws://.../api/move/ws/updates` (move lifecycle notifications —
  candidate feed for the Day-13a timeline); `ws://.../api/move/ws/
  set_target` (bidirectional streaming set_target — candidate to replace
  per-command REST POSTs at 50 Hz; row-driven decision).
- **Daemon simulation (deep, 2026-08-28):** `--sim` = MujocoBackend
  (physics 500 Hz, decimated to the SAME 50 Hz control loop as real;
  IK/FK pre-warmed at start), `--mockup-sim` = physics-free stub
  (targets become positions instantly; kinematics still computed).
  `pip install "reachy-mini[mujoco]"` (pins mujoco==3.3.0). **macOS
  Apple Silicon works today** (issues #663/#878 closed): GUI needs
  `mjpython -m reachy_mini.daemon.app.main --sim`; use pip not uv;
  known libgstpython.dylib segfault fixed by renaming the plugin; UDP
  frame-size fix landed (PR #879). **Camera IS simulated** (head
  eye_camera 1280×720 offscreen-rendered at 25 Hz → same GStreamer tee
  as real hardware, so SDK camera code runs unmodified) — but NOT in
  `--headless` (render thread skipped). **Audio is NOT simulated**
  (host mic/speakers + software webrtcdsp AEC). **Torque semantics are
  NOT simulated** — motor mode is hard-Enabled, set_motor_mode is a
  no-op in both sim backends: invariant #2 behavior is UNTESTABLE in
  sim, honestly recorded. Sim daemon binds 127.0.0.1 and behaves like a
  Lite; `simulation_enabled`/`mockup_sim_enabled` visible in status.
  Convention traps: MuJoCo antenna order [left,right] vs real
  [right,left], antenna signs negated both ways, head site z-offset
  0.177 m. MJCF + URDF descriptions ship inside the pip package.
  `[DOC — daemon/backend sources + platform docs + issues]`
  **Implication for us: arbiter/reflex slice-B INTEGRATION tests can run
  robot-free on the Mac (motion semantics only — stop/latch/lease flows
  yes; torque flows no).**
- **Daemon gotchas, all learned the hard way `[VERIFIED]`:**
  - goto/set_target ZERO any omitted head-pose axis — always send full
    poses (Day 5).
  - Commanded head pose is WORLD-frame; `ik(pose, body_yaw)` solves the
    neck; body motion never moves the gaze; `automatic_body_yaw`
    (default ON) treats commanded body yaw as a suggestion near limits
    (Day 11 addendum 2 + physical sweep). AGENTS.md agrees: "head
    motion: world frame... to make head follow body, add body delta to
    head yaw in same atomic call."
  - `goto_sleep` ends with motors LIMP (mode `disabled`), "like a fresh
    boot"; plays ship the control-app sounds (`wake_up.wav`,
    `go_sleep.wav`) (Day 12a).
  - The wake PLAY is silently ignored while motors are disabled; daemon
    service start auto-wakes the robot (torque + motion on boot!) —
    Day 13a flips `wake_up_on_start=false`. Wedge signature seen twice:
    daemon state "running" but backend `ready: false`, `last_alive:
    null` → plays no-op; recovery was systemd restart (2026-08-26).
    **REINTERPRETED 2026-08-28:** upstream issue #1278 (closed
    2026-07-20, PR #1280) — `ready`/`last_alive` were NEVER refreshed
    from live state and could read false forever on a healthy daemon;
    our 1.9.0 (2026-07-09) predates the fix. So `ready:false` on our
    daemon is NOISE, not a health signal; the real 2026-08-26 failure
    was motors-disabled + wake-play-no-op (open issue #1306 confirms:
    motion commands are silently accepted while torque is disabled, and
    wake_up() does NOT enable torque — troubleshooting doc verbatim).
  - Enabling torque against a stale control target JERKS the robot —
    hold-in-place enable (align target to measured pose first) is
    mandatory; codified as hard invariants #2/#3 and `head_up.py`.
    Pollen's own JS SDK has the same medicine: `safelyReturnToPose()`
    "enables torque safely without jerks" `[DOC — AGENTS.md]` —
    independent confirmation of the pattern.
- **Media stack (media-stack blog + media-architecture doc, 2026-08-28):**
  GStreamer end to end. Daemon-side pipeline: camera src → tee →
  (H.264 `webrtcsink` for remote │ `unixfdsink` IPC socket at
  `/tmp/reachymini_camera_socket` for local clients) — the tee exists so
  multiple consumers share frames WITHOUT locking the camera. Local SDK
  clients auto-prefer the IPC path (raw frames, no encode); remote gets
  WebRTC (H.264 + 16 kHz Opus). Signaling: embedded signaller at
  `ws://<robot>:8443`, matchmade via the HF-hosted
  `pollen-robotics/reachy_mini_central` Space; TURN relay via fastrtc
  when peers can't go direct. **Their remote path depends on HF cloud
  signaling — NOT fully local**; datum for our Week 6 overlay decision.
  Vendor glass-to-glass claim: ~100 ms (Wireless, Chrome, 5 GHz WiFi,
  LED/photoresistor instrument — their version of our truth-instrument
  philosophy). GStreamer pip wheels exist (Centricular) — but
  **Windows/macOS ONLY; Linux is documented as manual install**
  (gstreamer-installation.md), so our Jetson plugin-build backlog item
  STANDS (see also issue #1062's working build script). `[DOC —
  corrected 2026-08-28 vs the blog's impression]`
- **Camera contention, refined:** the platform table lists Lite local
  access as "Direct USB read" — but the daemon's media manager, when
  active, runs its own pipeline off the same UVC device;
  `media_backend="no_media"` tells the daemon to RELEASE camera+audio
  (auto re-acquired on client exit). Our V4L2-direct capture on the
  Jetson coexists with a daemon whose status shows `no_media: false,
  media_released: false`. TO VERIFY on the rig: does our daemon build
  hold `/dev/video0` (fuser/lsof), is that state-dependent (wedges?),
  and should we pin the daemon media-released for our custom pipeline
  (run_0040 zero-frames suspect). `[DOC + our observations]`
- **Daemon has a built-in face tracker** (`start_head_tracking()`,
  `get_tracked_face()` → detected, x, y ∈ [−1,1], roll; weight param
  blends tracking with app motion, 0.0 pauses detection cheaply; aims at
  the NOSE). `[DOC — python-sdk]` We built our own pipeline (detector →
  engine v7) as the project's point — but theirs independently validates
  nose-targeting, and a comparison row (theirs vs ours: latency, feel)
  is a legitimate future experiment.

## 3. Python SDK surface (v1.9.0 installed)

- `ReachyMini(connection_mode="auto"|"localhost_only"|"network",
  media_backend=..., automatic_body_yaw=True)` context manager;
  auto-detects USB/localhost vs network. `[DOC + source]`
- Motion: `goto_target(head=..., antennas=..., body_yaw=..., duration,
  method)` — SDK call BLOCKS until motion completes (why we chose REST:
  uuid returns immediately, row-verified) `[VERIFIED — Day 5]`;
  interpolations `linear | minjerk (default) | ease_in_out | cartoon`
  `[DOC]`; `set_target(...)` instant, for ≥10 Hz loops `[DOC + our 50 Hz
  usage VERIFIED]`; `create_head_pose(z=10, roll=15, degrees=True,
  mm=True)` helper `[DOC]`.
- Vendor control-loop doctrine `[DOC — AGENTS.md]`: goto for gestures
  ≥0.5 s; set_target for real-time; "use your own last-commanded buffer
  as baseline, not telemetry (adds one RTT lag)" — independently matches
  our v1/v7 integrator design and the v6 stale-telemetry failure.
- Recorded moves: `RecordedMoves("pollen-robotics/reachy-mini-emotions-
  library")` (81 curated 50 Hz trajectories) + `mini.play_move(
  moves.get("happy"), initial_goto_duration=1.0)`; record your own via
  `start_recording()/stop_recording()` (compliant-mode puppeteering).
  `[DOC]` — Day 15's DECIDED expression path.
- Media: `mini.media.get_frame()` (H,W,3 uint8); audio
  `start_recording/playing`, `get_audio_sample()` (N,2) float32 @16 kHz,
  `push_audio_sample()` non-blocking, samplerate/channel getters;
  **`get_DoA()` → (doa, is_speech_detected)** — 0 rad=left, π/2=front/
  back(ambiguous), π=right. `[DOC — python-sdk]` Day 16 shortcut: VAD +
  DoA may come free from the daemon (we already read
  `doa.speech_detected` in RobotState `[VERIFIED]`).
- Kinematics internals (from installed source `[VERIFIED — read
  2026-08-25]`): `AnalyticalKinematics.ik(pose, body_yaw)` /
  `inverse_kinematics_safe(max_relative_yaw=65°, max_body_yaw=160°)`;
  fk → `T_world_platform`; look-at geometry
  `reachy_mini.vision.look_at.look_at_image_pose` + calibrated
  K/D (`ReachyMiniLiteCamSpecs`) — numerically verified in our
  `reachy/gaze.py`.

## 4. JavaScript SDK / app ecosystem (context; not our runtime)

- JS SDK drives the robot over WebRTC; host shell (`mountHost`/
  `connectToHost`) gives OAuth + robot picker; apps deploy as static HF
  Spaces; reference apps locked to SDK 1.8.0 (minimal-conversation /
  emotions / telepresence). `[DOC — AGENTS.md]`
- JS motion API mirrors ours: `setHeadRpyDeg`, `setBodyYawDeg`,
  `setTarget({head: 16-float matrix, antennas, body_yaw})`,
  `playMove(motion, {audioBlob, audioLeadMs})` with daemon-side A/V
  sync, `wakeUp/gotoSleep/isAwake`, `setMotorMode`. REST and JS/WebRTC
  are "sibling transports into the daemon's process_command()" — same
  handler our REST path hits. `[DOC]`
- **Week 6 relevance:** the daemon's WebRTC video path (H.264 + Opus)
  exists and is what the JS SDK uses; remote clients need GStreamer,
  "only Linux fully supported as remote client" for now — our backlogged
  GStreamer plugin build is this. Their telepresence reference app is a
  candidate baseline before we build ours.
- `reachy-mini-app-assistant create <name> <path> --publish` scaffolds
  Python apps (conversation template exists); discoverability currently
  Python-only. `[DOC — Seeed/AGENTS.md]`

## 5. Agents ecosystem

- Pollen's AGENTS.md is an agent-facing dev guide (skills/: control-
  loops, safe-torque, motion-philosophy, ai-integration, symbolic-motion,
  interaction-patterns, debugging, testing-apps, rest-api). Behavioral
  contract: agents.local.md session context, plan.md before code, JS
  default for shareable apps / Python for on-robot compute. `[DOC]`
- Reference AI implementation: `reachy_mini_conversation_demo` (VAD +
  LLM + TTS loop) — Day 16/17 comparison reference. `[DOC — integration]`
- Seeed wiki page mirrors AGENTS.md content (10 Hz+ loops, ≥0.5 s
  gestures, REST for LLM integration); no perf numbers. `[DOC — Seeed,
  retrieved 2026-08-28]`
- lobehub "reachy-mini" skill: marketing-level description (SDK wrapper
  for head/antenna/body + camera/mic for LLM workflows); no concrete
  API detail on the public page. `[COMMUNITY — low signal]`

## 5b. Vendor safety & control doctrine — gap analysis (skills/*.md read
in full, retrieved 2026-08-28; integration status per item)

| Vendor practice | Ours | Status |
|---|---|---|
| Safe enable: sync targets to present pose, then FULL disable, then enable (mixed-motor-state edge case) | head_up.py aligned targets but lacked the disable-before-enable step | **ADOPTED** 2026-08-28 (head_up.py; live-verify at next wake, Pranav present) |
| Safe disable: goto sleep pose first, then torque off | head_down.py uses the vendor's own goto_sleep play | already ours ✓ |
| `enable_motors()` "anchors targets to present configuration" (SDK-side) | our REST `/motors/set_mode` showed NO such anchoring (the 2026-08-26 jerk) | **DISPUTED for the REST path** — never rely on it; hold-in-place enable stays mandatory (invariant #2) |
| gravity_compensation mode requires the Placo kinematics engine | our daemon runs AnalyticalKinematics | assume UNAVAILABLE on our rig until tested |
| One place calls set_target, single control loop, worker thread owns output | the arbiter process is the single writer (Day 13) | ours is stricter ✓ |
| "Continue sending targets even during idle" | engine v7 went SILENT in the deadband lock — under the arbiter this lapses the 600 ms lease TTL mid-stare | **BUG CAUGHT + FIXED** 2026-08-28: locked-state keepalive re-sends the held pose every 0.3 s (renews lease, no visible motion; tested) |
| ≥30 Hz for visually smooth set_target motion; 50–100 Hz loops | our orient streams at detector rate ~15–20 Hz — below their smooth threshold, yet live-judged "feels natural" (run_0037/0042) | DIVERGED knowingly; lever if feel ever regresses: decouple command rate from detector rate (50 Hz engine tick interpolating toward the vision target) |
| Baseline = last-commanded buffer, never telemetry (one-RTT lag) | v1/v7 integrator does exactly this; v6 died violating it | ours, independently learned ✓ |
| goto commits — cannot react mid-motion | v4's recorded failure | ours ✓ |
| Pose fusion: primary moves (emotions) + additive secondary (tracking); breathing idle 0.2 Hz / 2° for aliveness | not built yet | **BANKED for Days 14–15** (SocialState/Expression specs; reference: reachy_mini_conversation_app moves.py) |
| time.monotonic for all loop timing | spec §6 clock discipline | ours ✓ |

### Skills coverage (all 13, per Pranav 2026-08-28)

Deep-read: safe-torque, motion-philosophy, control-loops (first pass);
ai-integration, rest-api, interaction-patterns, symbolic-motion,
testing-apps (second pass). Skipped with reason: setup-environment,
create-app, create-js-app, debugging, deep-dive-docs — agent-workflow
and scaffolding guides for THEIR app ecosystem, not robot knowledge.

Second-pass extractions `[DOC — retrieved 2026-08-28]`:
- **ai-integration.md:** LLM → tool call → QUEUE → control loop; "direct
  motor calls cause blocking" — their queue is our intents, converged
  independently. Local VLM option named: **SmolVLM2** (Day 21 candidate).
  Speech: OpenAI Realtime API pattern (bidirectional, interruptions).
  Tool feedback must be terse (verbose degrades the LLM).
- **interaction-patterns.md:** antennas run LOW PID — semi-passive,
  safe to push (why wave-backs are contact-safe). Press threshold
  ~0.3 rad + debounce/cooldown. Head-as-joystick normalization ±45°yaw/
  ±30°pitch. **Antenna state language:** gentle twitch = ready · slow
  wave = processing · quick double bounce = success · rapid shake =
  error — a ready-made non-verbal status vocabulary for Days 14–15.
- **symbolic-motion.md:** motion as additive `MoveOffsets` functions of
  beat-time (`t_beats = s·bpm/60`); oscillator recipes with vetted
  amplitudes (0.15–0.3 rad orientation, 8–10 mm position); compose by
  summing; 10 ms apply loop. The dances library and Day-15 modulation
  layer both live on this pattern.
- **testing-apps.md:** sim-vs-physical split + pre-delivery checklist;
  the `--sim` daemon fact above.
- **safety-limits (#anchor, full-page re-read):** the four angle limits
  only — NO translation (x/y/z) limits documented anywhere; envelope.py
  matches the documented safety surface 1:1. Translation reachability is
  daemon-IK territory (recorded non-coverage). Also `scaledDuration`
  "mirrors the daemon" ⇒ the daemon appears to have internal duration/
  velocity scaling — TO VERIFY cheaply (command an absurdly fast goto,
  observe whether it is stretched); our envelope does NOT limit velocity.

## 5c. Reference apps — patterns for OUR apps (added 2026-08-28)

Access status (final): the three JS reference Spaces
(`minimal_conversation`, `emotions`, `telepresence`) are **ORG-PRIVATE**
— with Pranav's authenticated HF account they still return "not found"
and are absent from pollen-robotics' public Space listing. No login
short of org membership reaches them; AGENTS.md links to them anyway.
`[VERIFIED — authenticated attempt, 2026-08-28]` Substitute JS/app
references mined instead (below). Re-check if Pollen publishes them.
`github.com/pollen-robotics/reachy_mini_conversation_app` is PUBLIC and
was cloned + mined in depth (the richest reference anyway — Pollen's own
take on our Week 3–4 scope, minus arbitration/measurement).

**Patterns extracted from reachy_mini_conversation_app** `[DOC — source
read 2026-08-28; src/reachy_mini_conversation_app/]`, mapped to our days:

| Their pattern (file) | What it is | Ours |
|---|---|---|
| `moves.py` MovementManager | 60 Hz worker thread owns ALL set_target calls; command queue from other threads; primary moves sequential (emotions/dances/goto/breathing) + blending; loop-frequency stats; set_target errors rate-limited in logs | Day 15 spec reference; our arbiter already IS the single writer; loop-freq stats = a bench stage we can copy |
| `BreathingMove` | after idle delay, interpolate to neutral then continuous 5 mm z-breathing; antennas at ±10° "to reduce shaking" | Day 14 IDLE/SLEEPY states; the ±10° antenna rest fact explains the vendor INIT pose |
| Listening behavior | listening FREEZES antennas, 0.4 s blend back on unfreeze; "speaking pauses tracking; the captured look-at pose anchors queued moves" | Day 14 LISTENING state + Day 17 TTS interplay — pausing tracking while speaking is a lease handoff in our world |
| `tools/` — the LLM action vocabulary | camera (capture for vision), move_head, play_emotion, dance, stop_emotion/stop_dance, sweep_look, head_tracking toggle, go_to_sleep, remember, forget, task_status, task_cancel, idle_do_nothing | Day 21's §19–20 semantic-action set has a vendor reference; NOTE their LLM gets a go_to_sleep tool — in OUR system torque stays non-intent (invariant #2): our VLM's sleep tool would route to SocialState SLEEPY, never to torque |
| `background_tool_manager.py` | async LLM tools with progress models, notifications, timeouts, cancel, periodic cleanup | Day 21/31 cognitive-router background-action pattern |
| `idle_policy.py` | WEIGHTED-RANDOM idle behavior (do-nothing 60 %, dance 16 %, emotion 16 %, move-head 8 %), renormalized when tools disabled | contrast with ours: our idle is DETERMINISTIC SocialState at priority 20 through the arbiter — their randomness would break our replay/determinism gates; record as rejected-for-us |
| `memory.py` + remember/forget tools | their conversational memory implementation | Week 4 spec-time reference (skim then, not now) |
| Uses daemon head tracking (`set_head_tracking` via queue) | they delegate face tracking to the daemon | we own our pipeline (the project's point); theirs is the comparison baseline |

Local clone (transient, scratchpad): re-clone from GitHub when needed;
7.5 k lines src + a real test suite (tests/test_moves.py etc.).

**Full AGENTS.md example-apps index** `[DOC — AGENTS.md #example-apps,
retrieved 2026-08-28]` — mined status + when we'd want each:

| App | Pattern | Source | Status / future use |
|---|---|---|---|
| reachy_mini_conversation_app | AI integration, control loops, LLM tools | github.com/pollen-robotics/reachy_mini_conversation_app | MINED (above) |
| hand_tracker_v2 | camera-based control loop | hf.co/spaces/pollen-robotics/hand_tracker_v2 | MINED (below) |
| marionette | recording motion, safe torque, HF datasets | hf.co/spaces/RemiFabre/marionette | clone when Day 15 records custom moves |
| fire_nation_attacked | head-as-controller, leaderboards | hf.co/spaces/RemiFabre/fire_nation_attacked | games/telepresence input math, Week 6 |
| spaceship_game | head-as-joystick, antenna buttons | hf.co/spaces/apirrone/spaceship_game | Day 14 antenna-button reference |
| reachy_mini_radio | antenna interaction | hf.co/spaces/pollen-robotics/reachy_mini_radio | Day 14, lighter variant |
| reachy_mini_simon | no-GUI pattern (antenna start) | hf.co/spaces/apirrone/reachy_mini_simon | headless-app pattern |
| reachy_mini_dances_library | symbolic motion definition | github.com/pollen-robotics/reachy_mini_dances_library | Day 15 with symbolic-motion.md |

All public (author accounts RemiFabre/apirrone/pollen-robotics) — one
`git clone` away; no auth needed unlike the three org-private JS
reference apps.

**Public substitute references mined 2026-08-28** `[DOC — source read]`:
- **marionette-js** (public Space): a REAL single-file JS app on the
  host shell — mountHost standalone vs connectToHost embed dual-boot,
  `handle.onLeave` + `safelyReturnToPose` in practice, SDK pinned via
  jsDelivr CDN (`@1.8.0-rc1-...`). Our Week 5/6 web-app reference until
  the official three go public.
- **hand_tracker_v2** (public Space): Pollen's camera-tracking loop —
  `ReachyMiniApp` base class + `custom_app_url` (apps serve their own
  web UI — their mini version of our Day 13a dashboard idea!), 50 Hz
  loop, previous-pose buffer as baseline, 1.0 s idle timeout,
  per-emotion sound cooldowns, hand-count debounce buffer. The natural
  theirs-vs-ours tracking comparison target.
- **reachy_mini_remote_control_app** (public Space): Week 6 reference —
  profile-based config, monitoring/, websocket_clients/, templates/;
  notably NO lease/arbitration concept anywhere in it (session-exclusive
  model) — our REMOTE_MANUAL-priority lease design remains our own.

## 5d. Jetson + community ecosystem (mined 2026-08-28)

- **NVIDIA-AI-IOT/reachy-mini-jetson-assistant** — NVIDIA's official
  reference on OUR EXACT BOARD (Orin Nano 8 GB): Cosmos-Reason2-2B +
  Gemma-3-1B (llama.cpp), faster-whisper small.en ~0.7 s, Kokoro TTS
  ~0.3 s first chunk, Silero VAD, YuNet face tracking @15 Hz,
  single-writer 100 Hz motion controller, ~7.5 GB peak RAM. CAVEAT:
  pinned to JetPack 6.x / Python 3.10 — our rig (L4T R39, Py 3.12) is a
  generation ahead; patterns transfer, wheels may not. Day 16/17/21
  model-candidate + latency comparators. `[COMMUNITY/NVIDIA]`
- **suharvest/reachy-claw** — sherpa-onnx voice stack on Jetson:
  Silero ~10 ms, Paraformer ASR ~50 ms TTFT, Matcha-TTS ~60 ms TTFT,
  voice-to-voice <1 s with a 2B LLM. Strong Day 16/17 candidate stack.
- **reachy_mini_dances_library** (official): 20 atomic moves + JSON
  choreography with BPM sync — Day 15 composition reference.
  **reachy-mini-text-to-motion** (official Space): LLM two-stage motion
  generation compiling to standard RecordedMove JSON + a Three.js
  no-robot previewer. **reachy_mini_testbench** (official): motor-bus
  scan/EEPROM/rotation-accuracy diagnostics — the wedge-day tool.
  **reachy-mini-motor-controller** (official): Rust+Python direct
  Dynamixel layer under the daemon; BOM = 6×XL330 Stewart + XC330 body
  + XL330 antennas.
- Three community MCP servers exist (daemon-REST based, sim-compatible);
  **8bitkick/reachy_mini_3d_web_viz** — live Three.js twin fed by the
  state WebSocket (Day 13a prior art); teleop-over-daemon spaces exist
  for keyboard/SpaceNavigator/phone/IMU. One community app
  (Boopster/danceml) exposes wake/sleep/torque as LLM tools — the exact
  thing our invariant #2 forbids; recorded as a contrast, not a pattern.
- **reachy-mini-os exists ONLY for Wireless** — confirms Lite's
  host-compute model: our Jetson-as-host topology is the intended Lite
  architecture. `[DOC]`
- App framework contract: apps subclass `ReachyMiniApp`, implement
  `run(reachy_mini, stop_event)`; dashboard-run apps take EXCLUSIVE
  robot control (SDK scripts blocked while an app runs). 1.9.0
  auto-starts a default app on boot + antenna-touch app launch — check
  our Jetson daemon config for surprise auto-apps. `[DOC]`

## 5e. Wake & Sleep Lifecycle Contract (SDK/lifecycle-contract.md,
read in full 2026-08-28 — the vendor's complete answer to our
invariant-#2 problem space; behavior is 1.10-era, NOT in our 1.9.0)

- One line: **"Apps never wake or sleep the robot. The platform does."**
  Apps' only lifecycle duty is cleaning their own resources in onLeave.
- `ensureAwake()` is idempotent and never rejects; **"the daemon pins
  targets to the measured pose on the way in, so nothing snaps"** on
  enabling from gravity-comp — the daemon-side hold-in-place enable
  EXISTS in 1.10 code. Our REST-path jerk happened on 1.9.0; our
  script-side hold-in-place stays mandatory until we run a daemon
  proven to pin. Also: gravity_compensation LOOKS awake but ignores
  position targets — the state a naive isAwake() gets wrong.
- `wake_up()` stand-down: silently skips the emote if already awake AT
  the init pose (`is_awake_at_init_pose()`); `force=True` replays.
- Crash backstop: when the app slot frees, `request_idle_reset()` —
  1.5 s grace (15 s for deliberate handoffs), cancelled by any new
  command; then `reset_to_sleep()` parks from ANY state: quiesce aim
  sources → mode Enabled (covers gravity-comp, global AND per-motor
  torque cuts via `_partial_torque_override`) → lift to init if far →
  goto_sleep → end limp. Idle predicate: `Disabled AND at sleep pose`
  (radius `SLEEP_POSE_MAGIC_ATOL = 10` magic-units) — limp anywhere
  else is the crash signature.
- Budgets worth borrowing: wake trajectory 5 s; sleep on leave 6.5 s
  hard cap; wait-for-`motor_mode:disabled` echo 1 s (proof the disable
  left the send queue — a discipline our estop confirm-loop shares).
- Terminology note (core-concept.md read in full): their "Head Frame"
  (goto/set_target target space, 'located at the base of the head') is
  what our record calls the WORLD-frame commanded head pose — same
  behavior we physically verified (body motion never moves the gaze);
  their "World Frame" is the separate `look_at_world` API's space.
  Watch the naming when reading vendor docs.

## 5f. Documentation coverage map (AGENTS.md #documentation + full
docs/source tree, enumerated from a repo clone 2026-08-28)

| Doc | Status |
|---|---|
| AGENTS.md | read RAW in full (3rd pass) |
| skills/*.md (13) | 8 deep-read, 5 skipped-with-reason (§5b) |
| SDK: readme, python-sdk, integration | read (2nd pass) |
| SDK: core-concept, lifecycle-contract, quickstart | read in full (this pass) |
| SDK: media-architecture, javascript-sdk, troubleshooting.md | deep-read via sweep (§2, §6c) |
| SDK: apps.md | covered via app-publishing blog + AGENTS.md (contract: ReachyMiniApp.run(reachy, stop_event)) |
| SDK: installation, gstreamer-installation | skimmed — wheels Win/mac only, Linux manual |
| SDK: cloud-backend-consumer | skimmed — ReachyCentralConsumer; central relay allows ONE consumer per robot (2nd → sessionRejected) |
| troubleshooting/: motors_diagnosis, change_mic_fpc_cable, spherical_joints_maintenance, roadmap | read — testbench needs daemon OFF for bus scans; mic FPC spec (12-pin 0.5 mm 150 mm type A) for the #845 check; squeaky head = regrease Stewart ball joints (NSK LR3); roadmap: Lite/Wireless parity + daemon hardening focus |
| platforms/reachy_mini_lite/* (5) | usage + media_advanced_controls deep-read (sweep); get_started/hardware/wizard skimmed (assembly/setup content) |
| platforms/reachy_mini/* (wireless, 8) | SKIPPED with reason — not our hardware; consult if a Wireless unit ever appears |
| platforms/simulation/get_started | deep-read (sweep + §2 sim block) |
| integrations/home_assistant.md | read — official HA integration (HACS) auto-discovers via mDNS `_reachy-mini._tcp.local.` (TXT: model=ReachyMini, unit_id = SHA-256 of audio serial); polls the same REST routes we use; six automation blueprints. Prior art for external monitoring; mDNS TXT contract useful to our Day 13a discovery story |
| examples/*.md + examples/*.py (17) | enumerated; notable for us: rerun_viewer (LIVE state visualization via rerun + Placo + gravity-comp — observability prior art), look_at, head_tracking, sound_doa, sound_tts, recorded_moves, sequence, goto_interpolation_playground, custom_media_manager. Read individually when their day arrives |
| ts/APP_CREATION_GUIDE.md | key contracts extracted (sweep finding: 3-file contract, teardown budget, Web-Worker clocking, INIT_POSE constants); full read deferred until we build a JS app — reasoned partial |
| vibe-code-with-your-agent.md, sdk-tutorials.md | skimmed, agent-onboarding content |
| RELEASE.md | read (release process; no changelog) |

## 6. Versions / compatibility (our rig)

- reachy-mini 1.9.0 in `~/reachy_mini_env` (uv venv), ARM64/Jetson,
  Python 3.12.3, L4T R39.2.1, CUDA 13.2. `[VERIFIED — CLAUDE.md,
  2026-08-23]` JS reference apps pin SDK 1.8.0 `[DOC]` — watch for
  drift when consulting JS examples.
- License: Apache 2.0 (software), CC BY-SA-NC (hardware). `[DOC]`

## 6b. Version intelligence (releases + issue tracker, mined 2026-08-28)

- Ladder: apps pin 1.8.0 (empty notes) · **ours = 1.9.0** (2026-07-09:
  daemon face tracking, `get_frame_jpeg()`, auto-start default app on
  boot + antenna-touch app start, robot kept asleep-limp after an app
  stops, web dashboard deprecated) · latest 1.10.0 (2026-08-13). No
  CHANGELOG file exists; GitHub releases are the only per-version truth.
- **1.10.0 highlights relevant to us:** ~30 Hz pose push over a
  dedicated unreliable WebRTC channel with monotonic seq (their version
  of our StatePoller); DoA folded into robot state via ~10 Hz poller;
  IMU over data channel; JSON-RPC app-control protocol; hardware-free
  `ReachyCentralConsumer` client; 10-band speaker EQ (configurable via
  `speaker_eq_gains`); adaptive EMA face-track filter with dead zone;
  **"Wake & Sleep Lifecycle Contract": apps never wake or sleep the
  robot — the platform does** — the vendor independently arrives at our
  invariant #2/#3 position; robot resets to sleep-limp whenever the app
  slot frees.
- **Upgrade caution:** #1376 (open) — SDK 1.10rc against daemon 1.9.0
  hard-fails ("Lost connection"); vendor says match versions both
  sides. Any upgrade = SDK + daemon together, its own gated decision.
- v1.8.4 fixed goto interpolating yaw THROUGH 180° (#1225) — in our
  1.9.0. #733: daemon memory leak was numpy 2.4.0 (fixed by 2.4.1) —
  CHECK our Jetson venv's numpy before the two-hour run.
- #478/#480 (closed 2025-12): body-yaw jump during wake_up /
  automatic_body_yaw path detouring through 0; workaround
  `automatic_body_yaw=False`. We RELY on automatic body yaw (v7) — no
  symptom seen live, but this is the recorded upstream history of that
  solver.

## 6c. Known issues matching OUR rig (Lite-on-Jetson; mined 2026-08-28)

- **#845 (OPEN): mic returns ALL-ZERO audio on Jetson Lite** — exact rig
  match. Checks before blaming firmware: XVF3800 firmware version
  (update.sh in assets/), mic ribbon CABLE ORIENTATION (upside-down
  cable = identical signature: control plane healthy, DoA frozen 0.0,
  −350 dB capture). Sibling quirk (community, rvsh2): capture-only
  streaming structurally corrupts (every 3rd frame zero) unless a
  playback stream is simultaneously open — fix: permanent silent
  keepalive playback via dmix. Day 16 pre-flight checklist material.
- **#1334: the robot's OWN MOTION corrupts mic capture device-wide** —
  wobble/antenna motion (even with no playback) makes capture
  unintelligible to STT; ~1–2 min re-convergence after motion stops.
  A/B-verified upstream. **Hard Day 16/17 design constraint: audio
  sensing must be motion-aware (gate ASR during motion, or hold still
  to listen — conveniently, our LISTENING state already freezes).**
- **#1322 (OPEN): audio device de-enumerates after days of uptime**,
  only physical replug recovers; suggested mitigation usbcore
  autosuspend=-1 — already in our Day 13b perf script (independent
  validation). Two-hour-run risk noted.
- **#936: headless hosts may capture the PulseAudio MONITOR (loopback)
  instead of the mic** (fixed ~1.5.x) — headless-Jetson relevant class
  of bug to re-check whenever audio capture is silent.
- **#1248: daemon "No camera found" on plain-v4l2 (no PipeWire)
  systems** — find_video_device matched only PipeWire property names;
  fixed by PR #1101 — verify our 1.9.0 includes it (Jetson = plain
  v4l2). Feeds the camera-contention TO-VERIFY.
- **#1241 (OPEN): Lite camera is LOCKED to 1080p60** (+4K modes); the
  daemon's IPC branch serving full rate ate ~180 % CPU on a Pi —
  independent validation of our V4L2-direct capture choice. (Docs
  separately say the IPC feed is capped at 10 fps — version-dependent;
  both recorded.)
- **#1234 (OPEN): set_resolution()+open() kills the camera pipeline on
  daemon ≥1.8** — never change camera resolution at runtime.
- **#1344: daemon does NOT rate-limit set_target server-side** (a
  sleepless demo loop sent ~13 000/s; vendor throttled their own demo
  to 100 Hz) — vendor-sanctioned ceiling 100 Hz; our 20 Hz orient +
  50 Hz poller are comfortably inside.
- **#1136: enable_motors() brutal-motion bug** — upstream fix (goal :=
  present position on enable) closed 2026-05-26, nominally in our
  1.9.0 — yet our REST-path jerk happened 2026-08-26. Recorded
  honestly: hold-in-place enable stays MANDATORY regardless of upstream
  claims. #735 (wontfix): enable after SELECTIVE disable silently fails
  — matches Pollen's own full-disable-then-enable recipe we adopted.
- **#1062: Jetson GStreamer too old for webrtcbin** (needs ≥1.24;
  JetPack 6.2 ships 1.20) — working from-source build script attached
  in the issue; our L4T R39 may ship newer — verify before Week 6.
  Only matters for the WebRTC leg; REST/IPC unaffected.
- **#589/#591: motors read ~7.2 V on the 6.3 V PSU — intentional**
  (vendor + motor maker confirmed); "Input Voltage Error" in Dynamixel
  fault lists is expected on this robot. Motor triage tool: motor_dump
  (reachy-mini-motor-controller, branch 589-debug); full testbench app
  exists (`reachy_mini_testbench`: motor-bus scan, EEPROM verify,
  rotation-accuracy tests — the wedge-day diagnosis tool we lacked).

## 7. Gotcha index (pointers into our record)

| Gotcha | Where recorded |
|---|---|
| Omitted head-pose axes zeroed | worklog day 5; interface.py docstring |
| stop() 500 on finished move | worklog day 5; real.py |
| World-frame head pose / body never moves gaze | worklog day 11 addendum 2 |
| Sleep ends limp; wake play no-ops while disabled | worklog day 12a |
| Torque-enable jerk; hold-in-place enable | retro "the jerk"; head_up.py |
| Daemon auto-wake on service start | worklog day 12a; Day 13a flips it |
| ready:false wedge signature | worklog day 12a incident |
| Daemon media manager may hold camera | §2 above — TO VERIFY |
| zmq fork-unsafety; ipc unlink-on-bind | worklog day 6 area; bus.py |

## Update log

- 2026-08-28 — created (Pranav: "Read these all in deep and maintain a
  MD file"). Sources fetched this date; installed-source facts carried
  from Days 5–13 worklogs.
- 2026-08-28 (later) — §5b vendor doctrine gap analysis (skills/*.md
  deep-read; one bug caught + fixed, one practice adopted, one vendor
  claim disputed on our evidence). §5c reference apps (conversation_app
  mined from GitHub; the two JS Spaces are HF-auth-gated — need Pranav's
  HF login to study). Next maintenance triggers: SDK version bump; any
  §2 TO-VERIFY item tested; unlock + mine the gated JS Spaces before
  Week 5; Week 4 memory.py skim; Week 5/6 JS/WebRTC work.
- 2026-08-28 (seventh pass, Pranav: "go through all links and MD files
  mentioned in agents.md") — full docs/source tree enumerated from a
  repo clone; every file now read/skimmed/skipped-with-reason (§5f
  coverage map). New: lifecycle-contract digest (§5e — incl. "daemon
  pins targets to measured pose" being 1.10-era, keeping our
  hold-in-place mandatory on 1.9), core-concept frame-naming trap,
  GStreamer-wheels claim CORRECTED (Linux manual — Jetson build item
  stands), HA integration mDNS contract, rerun_viewer observability
  prior art, mic FPC cable spec, joints maintenance.
- 2026-08-28 (sixth pass — 6-agent research sweep, Pranav: "do deep
  research, fan out subagents"; 6/6 angles returned, dead ends recorded
  in the run artifact): ready:false REINTERPRETED as upstream status bug
  #1278 (predates-fix daemon) — not a health signal; motion-corrupts-mic
  #1334 = new hard Day-16 constraint; Jetson-rig-matching open issues
  (#845 mic all-zero, #1322 USB de-enum, #1241 camera CPU) recorded;
  version ladder + 1.10.0 intel (incl. the vendor's own Wake & Sleep
  Contract matching invariant #2/#3); sim deep-dive (macOS ARM works,
  camera simulated, torque NOT simulated); XVF3800 audio depth (AEC
  far-end requirement, 180°=linear geometry, ~58 ms input path);
  Jetson community stacks (NVIDIA reference, sherpa-onnx latencies).
  Raw sweep results: scratchpad research_results.txt (transient).
- 2026-08-28 (fifth pass, Pranav) — media-stack blog folded in: exact
  camera/audio hardware (IMX708 wide + XVF3800 w/ hardware AEC, 180°
  DoA), GStreamer tee architecture + IPC socket path, HF-cloud signaling
  dependency for remote (Week 6 datum), vendor ~100 ms glass-to-glass
  claim (Week 6 comparator row target), GStreamer pip wheels (may moot
  the plugin-build backlog item), camera-contention picture refined.
- 2026-08-28 (fourth pass) — HF login attempt with Pranav's account:
  the three JS reference Spaces confirmed ORG-PRIVATE; public
  substitutes mined instead (marionette-js, hand_tracker_v2,
  remote_control_app → §5c). Token used was pasted in-chat: REVOKE.
- 2026-08-28 (third pass, Pranav: "scan this whole page in detail") —
  AGENTS.md re-read RAW end-to-end; all 13 skills accounted for (8 deep,
  5 skipped-with-reason); new REST/WS routes + daemon --sim + antenna
  state language + SmolVLM2 + symbolic-motion recipes banked; envelope
  confirmed 1:1 with documented safety surface; two new TO-VERIFYs
  (--sim on Mac; daemon velocity scaling).
