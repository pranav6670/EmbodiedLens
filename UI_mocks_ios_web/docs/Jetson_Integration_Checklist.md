# Jetson Telemetry Integration Checklist

## Contract

- [ ] Freeze telemetry schema version 1.
- [ ] Assign a unit, source cadence, UI cadence, stale threshold, and retention policy to every field.
- [ ] Use null for unavailable values; never substitute zero.
- [ ] Add sequence numbers and monotonic timestamps.
- [ ] Produce one complete `system.snapshot` immediately after connection.

## Reachy adapters

- [ ] Wrap vendor SDK/daemon in `ReachyController` and `ReachyStateAdapter`.
- [ ] Stream daemon state, heartbeat, control owner, motor mode, and command age.
- [ ] Stream head yaw/pitch/roll actual, target, error, and limits.
- [ ] Stream body yaw and antenna actual/target/error.
- [ ] Aggregate motor-loop rate, missed deadlines, rejected commands, and safety stops.
- [ ] Stream camera state/FPS/drops/frame age.
- [ ] Stream microphone level, VAD, sound direction, speaker, ASR, and TTS states.
- [ ] Mark unsupported low-level motor telemetry unavailable.

## Jetson adapters

- [ ] Parse tegrastats into typed CPU, GPU, RAM, swap, EMC, thermal, fan, and power samples.
- [ ] Add storage, disk I/O, load average, uptime, and throttling state.
- [ ] Implement service heartbeats and restart counters.
- [ ] Emit latency histograms or mergeable sketches, not only averages.
- [ ] Emit queue depth, capacity, oldest age, drops, and backpressure.
- [ ] Emit scheduler decision, budget, model state, and VLM invocation count.

## Network and media

- [ ] Stream WebRTC connection, candidate route, relay use, bitrate, FPS, RTT, jitter, loss, drops, and reconnects.
- [ ] Instrument capture, encode, network, decode, and render timestamps.
- [ ] Stream API sample age and clock skew.
- [ ] Handle local-to-remote route changes without losing the dashboard session.

## Server

- [ ] Implement `/api/v1/health`, `/snapshot`, `/history`, `/events`, `/alerts`, and telemetry WebSocket.
- [ ] Keep a bounded raw ring buffer.
- [ ] Downsample for 2-hour, 24-hour, 7-day, and 30-day windows.
- [ ] Preserve spikes, events, alerts, and min/max during downsampling.
- [ ] Add authentication, authorization, rate limits, and audit logging.
- [ ] Add a replay/fixture mode with the same schema as live mode.

## Web client

- [ ] Replace deterministic mock generators with a typed WebSocket store.
- [ ] Implement reconnect with exponential backoff and sequence-gap reporting.
- [ ] Show live, cached, stale, offline, mock, replay, degraded, and unavailable states.
- [ ] Connect all seven routes to real fields.
- [ ] Keep exact chart geometry and event alignment.
- [ ] Add data export with timezone, filters, schema version, and units.

## iOS client

- [ ] Share field names and state enums with the web contract.
- [ ] Implement local discovery and secure pairing.
- [ ] Implement foreground/background connection state and notification policy.
- [ ] Implement safe remote control lease, renew, release, and dead-man behavior.
- [ ] Implement WebRTC media and telemetry side channel.
- [ ] Add VoiceOver summaries and Dynamic Type.

## Safety and privacy

- [ ] One motion authority at a time.
- [ ] Typed actions only; no free-form motor commands from language models.
- [ ] Auto-stop on stale lease, stale command, app background, disconnect, or safety rejection.
- [ ] Visible remote-session, camera, microphone, and memory-write state.
- [ ] Explicit consent for identity memory.
- [ ] Export, correction, deletion, and retention audit trail.
- [ ] Raw recording off by default.

## Validation

- [ ] Snapshot fixture test for every displayed field.
- [ ] Web/iOS parity test for units and state labels.
- [ ] Camera disconnect test.
- [ ] Reachy daemon restart test.
- [ ] Network disconnect/reconnect test.
- [ ] VLM death and slow-inference test.
- [ ] GPU memory-pressure test.
- [ ] Event-queue overload test.
- [ ] 30-minute, 1-hour, and 2-hour sustained runs.
- [ ] Tune thresholds from recorded hardware data.
- [ ] Remove `MOCK DATA` only after all parity and failure tests pass.

