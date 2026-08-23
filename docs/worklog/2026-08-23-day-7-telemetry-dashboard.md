# Worklog — Day 7 (2026-08-23) — telemetry + terminal dashboard (§10 gate)

**Status:** shipped — §10 gate PASS · **Tests:** 36 → 40

## Goal

Every component emits §10 telemetry (timestamp, component, operation,
latency, queue wait, status, trace_id); a terminal dashboard shows FPS,
GPU, RAM, events/sec, last action, and Reachy state, live.

## What was built

- `embodiedlens/telemetry/` — `TelemetryEmitter` (emit + timed `op()`
  context manager with an error path that emits status="error" and
  re-raises) and `new_trace()`. Telemetry rides each process's own bus
  channel as TELEMETRY events — preserving the one-publisher-per-channel
  contract; consumers filter by type.
- `scripts/day7/robot_probe.py` — 2 Hz robot-state heartbeats + periodic
  antenna-blink demo action with a trace_id spanning
  ACTION_STARTED→COMPLETED (interim until the reflex engine, Day 11).
- `scripts/day7/camera_probe.py` — direct-V4L2 FPS probe (interim until
  Day 8's real capture process).
- `scripts/day7/dashboard.py` — subscribes ["robot","camera"] + local
  tegrastats; in-place render on a TTY, plain blocks otherwise, so a
  redirected run IS the gate artifact.

## What was measured

Nothing frozen (per plan). Gate artifact:
`docs/results/day7_dashboard.txt` — 14 s capture, final block shows all six
fields live (60.0 FPS, GPU/RAM/temp/power, 5.0 events/s, antenna_blink
COMPLETED with trace, robot pose + mode, both components fresh).

## Decisions

- Telemetry-as-Event (type TELEMETRY) rather than a second message schema:
  one bus, one wire format, consumers filter. trace_id is passed
  explicitly, never ambient.
- Both probes are labeled interim in their docstrings with their
  replacement day.

## Dead ends and gotchas

- `a && b & c` shell precedence: an `&` terminates the `&&` chain, so
  `jetson.sh run '... & ... && dashboard > results-out/...'` ran the
  dashboard outside the repo cwd (redirect failed). Multi-process
  orchestration goes in explicit heredoc scripts, not one-liners.
- BSD-vs-GNU `tail` multi-file quirk on the Jetson (cosmetic).

## Artifacts

- `docs/results/day7_dashboard.txt` — the §10 gate capture.
- `embodiedlens/telemetry/`, `scripts/day7/`, `tests/test_telemetry.py`.
