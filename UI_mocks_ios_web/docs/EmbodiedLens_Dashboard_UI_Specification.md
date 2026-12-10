# EmbodiedLens Dashboard UI Specification

Reachy Mini + Jetson Orin Nano Super  
Local-first observability, telepresence, memory, safety, and benchmarking  
Design direction: graph paper, handwritten annotations, exact data geometry

## 1. Executive summary

EmbodiedLens is not a generic "VLM on a robot" interface. The dashboard is the visible control and observability plane for an event-driven embodied system whose fast reactions remain independent of expensive multimodal reasoning.

The experience must answer five questions immediately:

1. Is Reachy safe, connected, and responsive?
2. Is the Jetson healthy and within compute, memory, thermal, and power budgets?
3. What is Reachy doing, why is it doing it, and who owns control?
4. What event path, evidence, and latency produced the current behavior?
5. Can the operator inspect history, memory, benchmarks, and privacy state without exposing private data?

The iOS application is optimized for quick observation, telepresence, alerts, and safe remote interaction. The web dashboard is optimized for dense telemetry, subsystem diagnosis, plots, benchmark comparison, and development operations.

## 2. Product and architecture principles

### 2.1 Local first

- Camera, audio, perception, memory, and telemetry remain on the Jetson/local network by default.
- Remote access is explicit, authenticated, encrypted, and visible in the UI.
- The UI always shows whether a value is live, cached, replayed, simulated, degraded, or unavailable.

### 2.2 Two latency classes

- Fast plane: detection, tracking, gesture, gaze, safety, motor commands, and deterministic expressions. It must never wait for a VLM.
- Cognitive plane: retrieval, scene reasoning, complex visual queries, summarization, and VLM inference. It is asynchronous and independently observable.

### 2.3 Evidence before explanation

- An event detail view shows timestamp, source, confidence, trace stages, selected evidence, action, and result.
- Visual-query answers include confidence, observation time, and evidence frames.
- Memory writes remain explicit, consent-aware, and auditable.

### 2.4 One motion authority

- One controller owns motion at a time.
- Autonomy, local operator, and remote operator are mutually exclusive control owners.
- A remote control lease expires automatically and returns Reachy to a safe neutral or autonomous state.

### 2.5 Bounded observability

- Every queue is bounded and reports depth, capacity, age of oldest item, drops, and backpressure state.
- Every important operation reports start, finish, duration, queue wait, status, and trace ID.
- Missing telemetry is a first-class state, not silently displayed as zero.

## 3. Information architecture

### 3.1 iOS primary navigation

Recommended bottom navigation:

1. Home - overall state, active behavior, latest event, and important alerts.
2. Live - video, telepresence, visual queries, and safe head control.
3. Timeline - events, filters, event details, evidence, and replay.
4. People - consented identities, episodic memory, correction, and deletion.
5. More - telemetry, robot health, Jetson health, benchmarks, privacy, connections, and settings.

### 3.2 Web primary navigation

Implemented routes:

| Route | Purpose | Primary decision |
| --- | --- | --- |
| `/` | System overview | Is the whole system healthy and what is it doing now? |
| `/reachy` | Reachy pose, motors, I/O, behavior, and safety | Is the robot following commands safely and accurately? |
| `/jetson` | Compute, thermal, power, storage, and services | Is edge compute healthy and which service is limiting it? |
| `/telemetry` | Synchronized time-series explorer | What changed together around an event? |
| `/latency` | Stage latency and SLOs | Which stage is causing slow behavior? |
| `/network` | WebRTC and API transport | Is remote observation/control degraded by the network? |
| `/benchmarks` | Reproducible architecture comparison | Does EmbodiedLens outperform simpler routing strategies? |

Recommended later routes:

- `/events` - searchable event timeline.
- `/events/:id` - trace, evidence, action, and replay detail.
- `/people` - consented identity list and memory state.
- `/people/:id` - episodes, corrections, retention, and delete controls.
- `/alerts` - active, acknowledged, and resolved alerts.
- `/privacy` - sensors, retention, remote sessions, and audit trail.
- `/logs` - structured component logs linked to trace IDs.
- `/control` - local-network operator console with explicit lease controls.

## 4. Complete iOS screen catalog

### 4.1 Discovery and onboarding

Content:

- Reachy/Jetson local discovery status.
- Device name, local address, software version, and certificate fingerprint.
- Pairing code or QR flow.
- Requested permissions: notifications, local network, microphone only when needed, and camera only for optional iPhone sensor mode.
- Clear local-only and remote-access explanations.

States:

- Searching.
- Found but unpaired.
- Pairing.
- Paired and healthy.
- Version incompatible.
- Certificate changed.
- Jetson unavailable.

### 4.2 Home / system overview

Top status:

- Reachy online/offline/degraded.
- Jetson online/offline/degraded.
- Local or remote connection.
- Live/cached/simulated data badge.
- Last sample age.

Hero card:

- Social state: CURIOUS, FRIENDLY, HAPPY, LISTENING, THINKING, CAUTIOUS, SLEEPY, or ERROR.
- Current behavior: tracking person, listening, greeting, answering, looking for object, replaying, or idle.
- Focus entity and confidence.
- Control owner and lease time remaining.
- Compact Reachy pose illustration.

Quick metrics:

- Camera FPS.
- GPU utilization.
- Peak temperature.
- Board power.
- Reflex p95 latency.
- Active alerts count.

Latest event path:

- Example: PERSON ENTERED -> WAVE -> ANTENNA WAVE.
- End-to-end latency.
- Fast-plane or cognitive-plane badge.
- Tap to open event detail.

### 4.3 Live telepresence

Content:

- Live video with stream status, resolution, rendered FPS, bitrate, RTT, and packet loss.
- Reachy social state and active track overlay.
- Pan/tilt control only after an explicit control lease is granted.
- Gesture-based head control or virtual joystick with a dead-man interaction.
- Center/neutral action.
- Microphone/speaker controls and visible audio-state indicators.
- Visual query input with evidence result cards.

Safety:

- Lease owner and expiration remain visible.
- Commands stop on app background, network loss, stale keep-alive, or finger release.
- No arbitrary motor values are sent from language output.
- Typed actions pass through Jetson arbitration and safety limits.

### 4.4 Visual query and active perception

Content:

- Natural-language query.
- Query state: queued, observing, moving, reobserving, reasoning, complete, or failed.
- Current compute budget.
- Evidence frames with timestamps and camera pose.
- Answer, confidence, and abstention reason.
- Motion count and VLM invocation count.

Example:

`Check whether I left my laptop on the couch.`

Result:

- Laptop found.
- Living-room couch.
- Confidence 94%.
- Observed at 3:24 PM.
- Two observations, one head move, one VLM call.

### 4.5 Reachy health

Content:

- Daemon/SDK connection and heartbeat age.
- Motor mode and control owner.
- Full-state stream rate.
- Motor loop rate and command age.
- Head yaw, pitch, roll actual/target/error.
- Body yaw actual/target/error.
- Left/right antenna actual/target/error.
- Joint-limit proximity and rejected command count.
- Camera, microphone, sound direction, and speaker status.

### 4.6 Jetson health

Content:

- CPU aggregate and per-core utilization/frequency.
- GPU/GR3D utilization and frequency.
- Unified RAM, swap, and EMC utilization.
- Thermal zones and peak temperature.
- Board power and configured power mode.
- Fan, storage, uptime, load average, disk I/O, and throttling state.
- Service matrix for camera, detector, tracker, gesture, VLM, VAD, ASR, TTS, Reachy adapter, WebRTC, telemetry API, event store, and memory.

### 4.7 Telemetry explorer

Content:

- Range tabs: LIVE, 1m, 5m, 30m, 2h.
- Extended retained ranges when persistence exists: 24h, 7d, 30d.
- Shared time cursor across synchronized small multiples.
- Event markers: WAVE, VLM START, TRACK LOST, THERMAL WARNING, REMOTE SESSION, and service restart.
- Drag to inspect, long-press to pin, pinch to zoom, and tap event marker for detail.
- Export visible range and trace-linked samples.

Default lanes:

- Camera FPS.
- GPU utilization.
- Peak temperature.
- Board power.
- Queue depth.
- Optional latency p95, RAM, RTT, and packet loss.

### 4.8 Timeline

Content:

- Chronological event cards grouped by session/day.
- Filters for people, perception, audio, cognition, action, memory, system, network, and alert events.
- Search by event type, person, object, trace ID, or component.
- Local/remote and retained/deleted state.
- Event confidence, duration, and result.

### 4.9 Event detail and replay

Content:

- Event envelope and trace ID.
- Source confidence and evidence.
- Stage waterfall: capture, queue, detector, tracker/gesture, policy, action, and completion.
- Fast/cognitive path distinction.
- Action requested, compiled, accepted/rejected, and executed.
- Replay controls using recorded data and a mock controller, never live motor output by default.

### 4.10 People and episodic memory

People list:

- Only consented identities appear as named people.
- Anonymous tracks remain temporary and are never presented as persistent identity.
- Last seen, interaction count, memory count, and confidence.

Person detail:

- Consent status and enrollment source.
- Recent episodes with evidence and confidence.
- Semantic summaries with source episodes and last validation.
- Correct, forget, export, or delete controls.
- Contradictions shown rather than silently overwritten.

### 4.11 Alerts and incidents

Content:

- Active severity, affected capability, detected time, and current mitigation.
- Capability preserved versus capability lost.
- Acknowledge and resolve states.
- Linked metrics, logs, and trace.
- Recovery time and restart count.

### 4.12 Privacy and audit

Content:

- Camera, microphone, memory, and remote-access status.
- Local-only badge and active remote session banner.
- Retention policy and storage growth.
- Consented identity count and pending consent prompts.
- Memory creation, correction, export, and deletion audit trail.
- Clear emergency stop for remote sessions and memory writes.

### 4.13 Benchmarks

Content:

- Run configuration and reproducibility metadata.
- Progress and warm-up state.
- Architecture comparison.
- Latency percentiles, energy/task, accuracy, VLM calls/task, motions/task, thermal peak, and failures.
- Exported artifacts and run-to-run comparison.

### 4.14 Connections and settings

Content:

- Jetson connection, Reachy daemon connection, WebRTC state, and data-channel state.
- Local discovery, remote access, certificate, API version, and clock skew.
- Units, chart window defaults, notification thresholds, retention, and export settings.
- Diagnostic bundle creation with explicit privacy review.

## 5. Web page content specification

### 5.1 System overview

Purpose: one-glance operations status.

Required regions:

- Overall health banner with sample age.
- Four headline metrics: camera FPS, GPU, temperature, and power.
- Reachy current state: social state, focus, behavior, control owner, motor mode, pose.
- Jetson runtime health: perception, cognition, audio, and network planes.
- Unified-memory utilization.
- Latest event path and end-to-end latency.
- Critical alerts summary.

### 5.2 Reachy page

Required regions:

- Control owner, motor mode, command age, motor loop, pose error, and body yaw.
- Actual-versus-target plots for head and antennas.
- Joint snapshot table with actual, target, error, limit, and status.
- Robot I/O: camera, microphone level, sound direction, speaker.
- Safety envelope and rejected/expired command history.
- Test gesture button only in mock/development mode.

### 5.3 Jetson page

Required regions:

- CPU, GPU, RAM, temperature, power, and storage tiles.
- Thermal trend with threshold.
- Power trend against the configured mode.
- GPU/RAM/EMC utilization trend.
- System profile: JetPack, power mode, uptime, fan, swap, NVENC, disk I/O, and throttling.
- Service matrix with status, latency/rate, restart count, and last heartbeat.

### 5.4 Telemetry page

Required regions:

- Streaming/paused control and sample age.
- Time-window tabs.
- Shared-cursor small multiples.
- Aligned event markers.
- Current values at the cursor.
- Sampling-contract panel.
- Event overlay cards.

### 5.5 Latency page

Required regions:

- Reflex end-to-end p50/p95/p99 and SLO.
- Optional VLM path p50/p95/p99 and separate SLO.
- VLM bypass rate.
- Reflex latency trend.
- Per-stage bullet plots for p50/p95/p99.
- Trace sampling and clock-skew status.

### 5.6 Network page

Required regions:

- WebRTC connection, RTT, packet loss, bitrate, jitter, rendered FPS, dropped frames, reconnects, and keyframe age.
- RTT, packet loss, and bitrate trends.
- Camera-to-screen latency breakdown: capture, encode, network, decode, and render.
- ICE route, relay use, TLS, data channel, and API sample age.

### 5.7 Benchmarks page

Required regions:

- Run/start/export controls and mock/real label.
- Headline latency, energy, accuracy, and thermal results.
- Real-scale horizontal bars for configuration comparison.
- Energy-versus-latency scatter/Pareto plot.
- Reproducibility card.
- Normalized radar summary only when every axis is 0-100 and higher is better.

## 6. Visual design system

### 6.1 Direction

The final direction combines Doodle Jump-like graph paper and hand-drawn artifacts with engineering-grade chart accuracy.

Rules:

- Use graph paper as a quiet background, not as visual noise.
- Use handwritten/xkcd-like typography for titles, labels, annotations, and empty states.
- Use tabular monospace numerals for live values, timestamps, versions, trace IDs, and axes when density demands it.
- Use irregular card corners and small offset shadows.
- Never jitter, warp, or roughen data points; only borders and annotations may look hand drawn.
- Prefer small multiples to dual-axis charts.
- Prefer direct labels and plain language over dense legends.

### 6.2 Design tokens

| Token | Value | Use |
| --- | --- | --- |
| Paper | `#FBFAF4` | Main background |
| Deep paper | `#F4F1E5` | Secondary surfaces |
| Ink | `#1E2522` | Text, borders, axes |
| Soft ink | `#65706A` | Secondary text |
| Lime | `#83C92E` | Healthy, online, actual/efficient |
| Lime soft | `#E8F6CF` | Healthy surface |
| Blue | `#287EE7` | Primary information and selection |
| Blue soft | `#E4F0FF` | Informational surface |
| Coral | `#F26C57` | Warning, critical, target/event |
| Coral soft | `#FFE7E1` | Warning surface |
| Yellow | `#F5C84C` | Power, attention, queued work |
| Violet | `#7F6EE7` | Queue, replay, cognition |

Graph grid:

- Minor grid: 24 px, 1 px line, low opacity.
- Major grid: 120 px, 2 px line, lower opacity.
- Card border: 2 px ink.
- Card radius: visually irregular 14-19 px.
- Tap targets: minimum 44 x 44 pt on iOS.

Typography:

- Prototype stack: Comic Sans MS, Comic Neue, Bradley Hand, cursive.
- Production option: a licensed hand-lettered family with full Dynamic Type support.
- Metric values: SF Mono or system monospaced design.
- No all-caps paragraph text; reserve caps for compact labels and states.

### 6.3 State language

Use text plus icon plus color:

- Healthy: green/lime, check icon, `HEALTHY`, `READY`, or `CONNECTED`.
- Degraded: yellow, warning icon, `DEGRADED` with preserved capability.
- Critical: coral, alert icon, `CRITICAL` with the required action.
- Offline: gray, disconnected icon, last-seen time.
- Unknown: outlined state, `NO DATA`, and sample age.
- Simulated: blue outlined badge, `MOCK DATA`.
- Replayed: violet badge, `REPLAY`.

## 7. Reachy metric catalog

### 7.1 Connectivity and control

| Metric | Unit/type | Default UI | Suggested cadence |
| --- | --- | --- | --- |
| Reachy daemon state | enum | Status row | Event + 1 Hz heartbeat |
| SDK/API version | string | Detail | On connection |
| Heartbeat age | ms | Status/detail | 1 Hz |
| Full-state stream rate | Hz | Metric/detail | 1 Hz aggregate |
| Last state sequence | integer | Diagnostic | 1-10 Hz |
| Control owner | enum | Hero badge | Event driven |
| Lease expiration | timestamp/countdown | Control banner | 1 Hz |
| Motor mode | enabled/relaxed/fault | Hero badge | Event driven |
| Command age | ms | Metric/alert | 10 Hz |
| Command round trip | ms | Trend/percentiles | 10 Hz |
| Rejected commands | count/rate | Alert/detail | Event driven |
| Safety stops | count/event | Alert/timeline | Event driven |

### 7.2 Head and body state

For yaw, pitch, roll, and body yaw, expose:

- Actual position in degrees.
- Target position in degrees.
- Absolute error in degrees.
- Velocity if the API exposes it.
- Configured safe limits.
- Distance to nearest limit.
- Target/setpoint age.

Default visualization:

- Actual-versus-target line plot for recent tracking.
- Table for exact snapshot values.
- Small limit bar only when approaching a boundary.

### 7.3 Antennas

For left and right antennas, expose:

- Actual angle.
- Target angle.
- Absolute error.
- Motion state.
- Limit proximity.
- Last expression/action source.

### 7.4 Motor-loop health

- Controller loop frequency.
- Missed loop deadlines.
- Oldest pending command age.
- Commands accepted/rejected.
- Pose error p50/p95/p99.
- Settling time after a command.
- Safety clamp count.
- Neutral/stop completion time.

Do not display raw torque, current, voltage, temperature, or hardware fault registers unless the installed Reachy model and API actually provide them. Label unavailable values as unavailable rather than zero.

### 7.5 Camera and audio I/O

Camera:

- Capture state.
- Resolution and pixel format.
- Capture FPS and rendered FPS.
- Dropped/late frames.
- Frame age.
- Exposure/gain only in diagnostics.
- Camera reconnect count.

Audio:

- Microphone state and input level in dBFS.
- VAD state and confidence.
- Sound direction/DoA in degrees and confidence.
- ASR state, real-time factor, and latency.
- TTS state, first-audio latency, and queue depth.
- Speaker state and volume.
- Audio underruns/overruns.

### 7.6 Behavior and social state

- Current social/emotion state.
- Current behavior/action.
- Focus track/person/object.
- Focus confidence.
- Gesture classification and confidence.
- Current expression and remaining duration.
- Action queue depth.
- Last completed/rejected action.
- Fast-plane or cognitive-plane origin.
- Trace ID.

## 8. Jetson metric catalog

### 8.1 System and tegrastats

| Metric | Unit/type | Recommended plot |
| --- | --- | --- |
| CPU aggregate utilization | percent | Line + current tile |
| Per-core utilization/frequency | percent/MHz | Compact table or heatmap |
| GPU/GR3D utilization | percent | Line + current tile |
| GPU frequency | MHz | Detail/line |
| Unified RAM used/total | MB/GB | Line + progress bar |
| Swap used/total | MB/GB | Detail/alert |
| EMC utilization/frequency | percent/MHz | Line/detail |
| Thermal zones | degrees C | Small multiples; emphasize peak |
| Fan speed | percent/RPM | Line/detail |
| Board input power | W/mW | Line + current tile |
| Power rails | W/mW | Diagnostic small multiples |
| Power mode | enum | Badge/detail |
| Throttling state | enum/count | Alert/timeline |
| Storage used/total | percent/GB | Progress + trend |
| Disk I/O | MB/s, IOPS | Line/detail |
| Load average | 1/5/15 min | Detail/line |
| Uptime | duration | Detail |
| Clock skew | ms | Detail/alert |

### 8.2 Pipeline services

For each service record:

- Desired state and actual state.
- Version/model/engine.
- Heartbeat age.
- Input rate and output rate.
- Latency p50/p95/p99.
- Queue depth/capacity.
- Error count and last error.
- Restart count and last restart.
- GPU/RAM allocation when measurable.

Services:

- Camera ingest.
- Detector.
- Tracker.
- Face/identity matcher.
- Gesture recognizer.
- Event router.
- VLM worker.
- Memory retrieval/writer.
- VAD.
- ASR.
- TTS.
- Reachy adapter/controller.
- WebRTC media service.
- Telemetry/API server.
- Event store/replay service.

### 8.3 ML and scheduler

- Detector, tracker, gesture, face, ASR, TTS, retrieval, and VLM latency percentiles.
- Prefill and decode latency separately for generative models.
- Tokens/second where relevant.
- VLM calls/minute and VLM calls/task.
- Model load/unload count and warm/cold start latency.
- Queue wait versus execution time.
- Scheduler decision and reason.
- Task compute budget and budget consumed.
- Frame/evidence selection count.
- Abstention count and reason.
- Calibration error and confidence distributions.

## 9. Application, memory, and network metrics

### 9.1 Event system

- Events by type and rate.
- Event backlog/depth/capacity.
- Oldest event age.
- Dropped/coalesced events.
- Event-to-action latency.
- Trace completion rate.
- Fast versus cognitive routing ratio.
- Rejected action count and reason.

### 9.2 Memory

- Sensory, working, episodic, semantic, and identity stores separately.
- Store size and growth rate.
- Writes, corrections, deletions, and failed writes.
- Retrieval latency p50/p95/p99.
- Recall@1, Recall@5, MRR, and answer accuracy in evaluation mode.
- False-memory rate and contradiction count.
- Consent state and retention state.
- Episodes backing each semantic summary.

### 9.3 WebRTC and API

- Connection/ICE state.
- Candidate/route type and relay use.
- Inbound/outbound bitrate.
- Rendered/capture FPS.
- Frames encoded, decoded, dropped, and late.
- RTT, jitter, and packet loss.
- NACK, PLI, and keyframe rate when available.
- Reconnect count and downtime.
- Camera-to-screen latency: capture, encode, network, decode, render.
- Telemetry message rate, bytes/sec, sequence gaps, and sample age.
- API request rate, errors, and latency.

## 10. Plot and visualization rules

### 10.1 Recommended chart by question

| Question | Chart |
| --- | --- |
| What is the value now? | Metric card plus state text |
| Is it changing over time? | Line chart |
| Did several signals change together? | Synchronized small multiples with shared cursor |
| Is a motor following its command? | Actual-versus-target line plot |
| Which latency percentile is bad? | Bullet/bar plot for p50/p95/p99 |
| Where is latency spent? | Stage waterfall or stacked duration bar |
| Which configuration is faster/cheaper? | Grouped or aligned horizontal bars |
| What is the energy/latency tradeoff? | Scatter/Pareto plot |
| Which service is failing over time? | State timeline |
| Which core/service is saturated? | Heatmap |
| How do normalized multi-objective scores compare? | Radar plus exact score list |

### 10.2 Radar chart policy

Use radar only for a small normalized benchmark summary when:

- Every axis is 0-100.
- Every axis is explicitly transformed so higher is better.
- There are no more than five or six axes.
- Exact scores are shown next to the radar.
- The transformation is documented.

Do not use radar for live system health, mixed physical units, raw motor state, temperatures, frequencies, power, or latency. A health radar hides thresholds and makes incomparable values look comparable.

### 10.3 Avoid

- Pie/donut charts for subsystem health.
- Gauges for every metric.
- Dual-axis charts when synchronized small multiples work.
- Decorative chart wobble that changes geometry.
- Smoothed curves that imply unmeasured intermediate values.
- Green-only success or red-only failure states.
- Averages without p95/p99 for latency.

## 11. Time windows and retention

### 11.1 Interactive windows

- LIVE: rolling 48-second or 60-second window, 10 Hz display when available.
- 1m: recent event investigation.
- 5m: behavior/session diagnosis.
- 30m: thermal, memory, and service stability.
- 2h: sustained evaluation.
- 24h: daily health when persisted.
- 7d: reliability and trend review.
- 30d: benchmark and storage-growth review, not raw high-frequency telemetry.

### 11.2 Suggested storage tiers

- In-memory raw ring buffer: source cadence, 10 minutes.
- Short history: 1 Hz aggregates, 2 hours.
- Daily history: 0.1 Hz or event-aware aggregates, 24 hours.
- Long history: 1-minute aggregates plus events, 30 days.
- Benchmark runs: immutable artifact set retained by run policy.

Store min, max, mean, count, and selected percentiles when downsampling. Preserve events and alert boundaries so spikes are not averaged away.

## 12. Alert policy

These are initial mock thresholds and must be tuned against measured hardware behavior.

| Signal | Warning | Critical/incident |
| --- | --- | --- |
| Jetson peak temperature | >= 80 C | >= 90 C or throttle |
| Board power in 25 W mode | >= 23 W sustained | power/throttle event |
| GPU utilization | >= 90% for 5 min | starvation or deadline miss |
| Unified RAM | >= 85% | allocation failure/OOM |
| Storage | >= 80% | >= 90% or write failure |
| Camera FPS target 30 | < 27 for 5 s | < 20 or disconnected |
| Dropped frames | > 1% | > 5% |
| Event queue | > 70% capacity | full/drop/backpressure |
| Reflex p95 | >= 200 ms | >= 300 ms or missed action |
| WebRTC RTT | >= 60 ms | >= 150 ms |
| Packet loss | >= 2% | >= 5% |
| Reachy command age | >= 100 ms | stale command/lease stop |
| Pose error | >= 5 degrees sustained | limit/fault/safety stop |
| Heartbeat age | >= 2 s | service offline |

Every alert includes:

- Severity.
- Start time and duration.
- Signal and threshold.
- Affected capability.
- Capability preserved.
- Automatic mitigation.
- Current owner/action.
- Related trace, logs, and metric window.
- Recovery time.

## 13. Interaction details

### 13.1 Chart inspection

iOS:

- Drag across a plot for a shared crosshair and haptic ticks.
- Long-press to pin a sample.
- Tap an event marker to open event detail.
- Pinch to zoom only when it does not conflict with scrolling.
- Rotate to landscape for expanded telemetry.

Web:

- Hover for shared crosshair and exact values.
- Click to pin.
- Shift-drag to select a range.
- Keyboard arrows move the pinned cursor.
- Export respects filters, range, units, and timezone.

### 13.2 Data freshness

- `now`: sample less than one UI cadence old.
- `1s ago`: recent but not current.
- `stale`: older than the topic's stale threshold.
- `offline`: heartbeat or connection failed.
- Never animate a value while streaming is paused.

### 13.3 Empty, loading, and failure states

- Loading uses a labeled skeleton, not a permanent spinner.
- No data explains whether the source is disabled, unsupported, unpaired, or outside retention.
- Partial failure keeps preserved capabilities visible.
- Retry buttons state what they retry.
- Diagnostic details remain expandable.

## 14. Telemetry data contract

### 14.1 Envelope

Every WebSocket sample uses a versioned envelope:

```json
{
  "schema_version": 1,
  "sequence": 184203,
  "timestamp_wall": "2026-08-28T20:14:08.210-07:00",
  "timestamp_monotonic_ns": 9834201293301,
  "source": "jetson-orin-nano-super",
  "topic": "reachy.state",
  "status": "ok",
  "trace_id": "trace_7f2a",
  "sample": {}
}
```

Rules:

- `sequence` is monotonic per connection/topic and exposes gaps.
- Monotonic time measures duration; wall time is for human display.
- Every numeric field has a documented unit.
- Null means unknown/unavailable; zero is a real measured zero.
- Schema changes are additive within a version.
- Dashboard adapters reject incompatible major versions visibly.

### 14.2 Topics

- `system.snapshot`
- `reachy.connection`
- `reachy.state`
- `reachy.pose`
- `reachy.antennas`
- `reachy.io`
- `reachy.control`
- `jetson.tegrastats`
- `service.health`
- `pipeline.latency`
- `pipeline.queue`
- `network.webrtc`
- `event.created`
- `alert.changed`
- `benchmark.progress`
- `memory.changed`
- `remote_session.changed`

### 14.3 Source cadence

- Reachy full-state: target 10 Hz to UI.
- Motor control loop: 50 Hz or vendor-defined internally; aggregate for UI.
- Application pipeline: 10 Hz aggregate plus event samples.
- tegrastats: 1-2 Hz.
- Network/WebRTC quality: 1 Hz.
- Events and alerts: immediate.
- Long-window downsampling: server side.

## 15. HTTP and control API map

Read endpoints:

- `GET /api/v1/health`
- `GET /api/v1/snapshot`
- `GET /api/v1/capabilities`
- `GET /api/v1/history?topic=&from=&to=&resolution=`
- `GET /api/v1/events?type=&person=&trace_id=&from=&to=`
- `GET /api/v1/events/{event_id}`
- `GET /api/v1/alerts`
- `GET /api/v1/people`
- `GET /api/v1/people/{person_id}`
- `GET /api/v1/benchmarks`
- `GET /api/v1/benchmarks/{run_id}`
- `GET /api/v1/exports/{export_id}`

WebSocket:

- `GET /api/v1/telemetry/ws`

Controlled writes:

- `POST /api/v1/control/lease`
- `POST /api/v1/control/lease/{lease_id}/renew`
- `DELETE /api/v1/control/lease/{lease_id}`
- `POST /api/v1/control/head`
- `POST /api/v1/actions`
- `POST /api/v1/queries`
- `POST /api/v1/memory/consent`
- `POST /api/v1/memory/corrections`
- `DELETE /api/v1/memory/{memory_id}`
- `POST /api/v1/benchmarks`
- `POST /api/v1/exports`

Write rules:

- Authenticate and authorize every write.
- Require an idempotency key for retriable actions.
- Return typed rejection reasons.
- Keep the language model outside the transport and motor safety boundary.
- Log control lease and memory mutations to the audit timeline.

## 16. Security and privacy UI

- Bind locally by default; remote access is opt-in.
- Use encrypted transport and short-lived authenticated sessions.
- Show active camera, microphone, memory write, and remote session indicators.
- Treat visible/spoken instructions as untrusted content, not system commands.
- Use a fixed action DSL and policy layer.
- Require explicit confirmation for enrollment, export, and deletion.
- Do not present face recognition as security authentication.
- Do not position EmbodiedLens as covert monitoring.
- Keep raw recordings off by default; retain event evidence only by explicit policy.
- Provide a visible privacy/stop control on iOS and web.
- Diagnostic exports list included media before creation.

## 17. Accessibility and responsive behavior

iOS:

- Dynamic Type and VoiceOver labels for every metric and chart summary.
- 44 pt minimum targets.
- Landscape telemetry mode.
- Reduce Motion respected.
- Haptics optional.

Web:

- Collapsible sidebar becomes a sheet/icon rail on narrow screens.
- Cards reflow from four columns to two to one.
- Dense tables scroll horizontally with frozen semantic labels where practical.
- Every SVG chart has an accessible name and a textual summary.
- Keyboard navigation for tabs, switches, buttons, and pinned chart cursors.
- WCAG AA contrast and non-color state cues.

## 18. Benchmark structure

Each run emits:

```text
results/run_0042/
  config.json
  system.csv
  events.jsonl
  latency.csv
  power.csv
  memory.csv
  summary.json
```

`config.json` includes:

- Git commit.
- Model names and quantization.
- Resolution.
- Jetson power mode.
- Scheduler policy.
- Temperature at start.
- Dataset/scenes, trials, warm-up, and random seed.

Primary comparisons:

1. Periodic VLM.
2. VLM for every event.
3. Threshold-only routing.
4. EmbodiedLens event-driven routing.

Report:

- Task accuracy.
- Reflex and cognitive latency p50/p95/p99.
- VLM calls/minute and calls/task.
- Joules/task.
- Motions/task.
- Peak RAM/GPU/temperature.
- Abstention accuracy.
- Recovery timing.

## 19. Integration plan from mock data to Jetson

1. Freeze schema version 1 and units.
2. Implement a server-side telemetry registry and bounded topic buffers.
3. Add adapters for Reachy full state, tegrastats, service heartbeats, pipeline traces, and WebRTC stats.
4. Implement `/snapshot`, `/history`, `/events`, and the telemetry WebSocket.
5. Replace React deterministic generators with one typed external store.
6. Build the same typed client models in Swift.
7. Add sequence-gap, stale-data, reconnect, and incompatible-schema states.
8. Validate each UI field against a recorded fixture.
9. Run failure injection: camera disconnect, network loss, Reachy daemon restart, VLM death, queue overload, GPU memory pressure, and slow inference.
10. Record 30-minute, 1-hour, and 2-hour sessions.
11. Tune thresholds from measurements.
12. Remove the `MOCK DATA` badge only after fixture and live-stream parity tests pass.

## 20. Definition of done

The dashboard handoff is complete when:

- Every displayed value has a source, type, unit, cadence, stale threshold, and unsupported state.
- iOS and web use the same schema and state names.
- All control paths use leases, typed actions, idempotency, and safety arbitration.
- Fast reactions remain usable while cognition is slow or offline.
- Every event can be traced to evidence, stages, action, and outcome.
- Alerts describe affected and preserved capabilities.
- Telemetry plots share time and event markers.
- Radar is limited to documented normalized benchmark summaries.
- Accessibility and reduced-motion behavior are tested.
- Mock, live, replayed, cached, degraded, and unavailable data are visually distinct.
- Benchmark runs are reproducible and exportable.
- Privacy state, consent, retention, and remote access are visible and auditable.

## 21. Packaged implementation status

Included in this handoff:

- Thirteen original iOS visual concept boards.
- An editable self-contained iOS graph-paper prototype board.
- A responsive seven-route web dashboard implementation.
- Working mock interactions: stream pause/resume, time-range tabs, chart cursors, Reachy motor-mode switch, test gesture, health check, reconnect, and benchmark queue.
- Deterministic mock telemetry clearly labeled as simulated.
- Machine-readable structure and telemetry contracts.
- Original EmbodiedLens execution blueprint.

Not yet connected:

- Live Reachy/Jetson WebSocket adapter.
- Authentication and remote access.
- WebRTC media stream.
- Persistent history/event/memory database.
- Real benchmark runner and exports.
- Production notification/alert delivery.

