# Worklog — Day 2 (2026-08-23) — Reachy Mini Lite bring-up on ARM64

**Status:** shipped — §7.6 gate PASS (run 3) · **Tests:** 0 → 0

## Goal

Install the Reachy SDK on the Jetson, exercise every controller-surface API
against the real robot, and pass the spec §7.6 reliability gate.

## What was built

- `reachy-mini 1.9.0` (PyPI) in `~/reachy_mini_env` (uv venv, Python 3.12) —
  **installs and runs on ARM64/JetPack out of the box**; official udev rules
  (`99-reachy-mini.rules`) + `dialout` membership; GStreamer 1.24.2 apt stack.
- `reachy-mini-daemon` 1.9.0 running on `localhost:8000`, driving the robot
  on `/dev/ttyACM0` (launched via nohup; systemd unit → plan backlog).
- `scripts/day2/smoke.py` — first commanded motion (head/antennas/body, small
  amplitudes, state reads). Passed first try.
- `scripts/day2/gate.py` — the 10-minute §7.6 gate: full API surface each
  cycle, continuous direct-V4L2 camera FPS, per-call latency CSVs, incident
  log, PASS/FAIL verdict.
- Spec Addendum A — verified topology facts pinned (daemon architecture,
  Stewart-platform head, ~50 Hz control loop, no IMU on Lite, media-server
  dependency on the webrtc rust plugin, deferred to Week 6).

## What was measured

Gate artifacts only — nothing frozen (row #1 stays reserved for Day 4's
untouched baseline). Headlines from `docs/results/day2_gate_run3/`:
618 s continuous session, 23 cycles, 0 API failures, 0 incidents; camera
1920×1080 MJPG direct-V4L2 60.02 FPS mean, 59.99 min window, warm-up 0.219 s;
REST state reads p50 3–7 ms, p95 ≤ 9 ms; goto overhead ~7–13 ms over
commanded duration; `set_target` ~20.4 ms/call (matches the daemon's ~50 Hz
control quantum); stop-by-uuid REST ~7 ms, motion verified ceased mid-flight.

## Decisions

- Camera measured via direct V4L2 (`/dev/video0`), not the SDK media path —
  the daemon's media server needs the GStreamer webrtc rust plugin (build
  deferred to Week 6), and the runtime architecture reads the camera
  directly anyway. Stated in the gate artifact, not hidden.
- Gate verdict comes only from a full clean 10-minute run: runs 1–2 were
  recorded as FAILs and diagnosed, not excused (all failures harness-side).

## Dead ends and gotchas

- **Run 1 FAIL (harness):** `GET` on the POST-only `/api/move/stop` (405),
  and the camera's first post-negotiation read (~1.2 s, measured) counted as
  a frame gap. **Run 2 FAIL (harness):** empty POST body → 422 —
  `/api/move/stop` is per-move: it requires a `MoveUUID`. Real semantics:
  `goto` returns a uuid; `stop` cancels it; `/api/move/running` empties.
  Lesson (R17, earned twice on one endpoint): read the endpoint schema from
  `openapi.json` BEFORE calling, not after the second failure.
- `nohup ... &` over ssh does not detach: sshd holds the session while the
  child keeps the stdout pipe. Deliberate use: `... & wait` as a
  completion-waiter; true detach needs `< /dev/null` + stream redirection.
- Robot totaled ~35 min of commanded operation today (smoke + 3 gates) with
  zero serial disconnects — but only run 3 is the gate claim.
- onnxruntime prints benign GPU-discovery warnings on every import (daemon
  bundles it, presumably for built-in face tracking).

## Artifacts

- `docs/results/day2_gate_run3/` — the PASS (summary, api_latency.csv,
  camera_fps.csv, empty incidents.txt).
- `docs/results/day2_gate_run1/`, `run2` (summaries + CSVs) — the diagnosed
  harness FAILs, kept per R6.
- `scripts/day2/{smoke,gate}.py` — the reproduction path.
