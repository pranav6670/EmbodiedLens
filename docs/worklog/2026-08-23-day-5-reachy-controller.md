# Worklog — Day 5 (2026-08-23) — ReachyController wrapper + teleop

**Status:** built and measured; §9 keyboard gate pending Pranav's hands-on
run · **Tests:** 8 → 17 (green on Mac AND Jetson)

## Goal

The §9 boundary: the only interface the rest of EmbodiedLens talks to the
robot through, with a Mac-testable mock, plus keyboard teleop for the gate.

## What was built

- `embodiedlens/reachy/` — `ReachyController` ABC with ONE core primitive
  (`goto()`, mirroring the daemon's move model 1:1) plus `stop()` and
  `get_state()`; every §9 convenience (look_at, set_head_pose, set_antennas,
  set_body_yaw, neutral_pose, nod, shake_head) composes from it.
  `RealReachyController` (REST, injectable transport) and
  `MockReachyController` (records calls, never sleeps).
- `scripts/day5/teleop.py` — raw-terminal teleop: arrows = head, a/d = body,
  q/e = antennas, n/h = nod/shake, SPACE = stop-all, 0 = neutral; robot
  state printed live at 5 Hz on the same line.
- `scripts/day5/ack_bench.py` → run_0009, rows #10–#11 frozen.
- On-robot smoke: nod → shake → neutral executed through the new controller.

## What was measured

- Row #10: goto → ack (REST round-trip to move uuid) p50 5.5 ms / p95 7.0 ms
  (n = 100; one 81.8 ms outlier, unexplained, recorded).
- Row #11: full state read → parsed RobotState p50 8.7 ms / p95 10.2 ms.
- Context for the reflex budget: ack 5.5 + the daemon's ~20 ms control-loop
  quantum ≈ ~26 ms floor from decision to motor write — leaves >120 ms of
  the 150 ms target for perception (targets, not results).

## Decisions

- REST over the vendor SDK client for the runtime path: non-blocking gotos
  with uuids, working stop semantics, 3–10 ms measured latencies, and no
  onnxruntime/GStreamer import tax in the motor process. Revisit only on a
  frozen row showing REST overhead breaking an SLO.
- `stop()` = enumerate `/api/move/running` and cancel each — no client-side
  bookkeeping, and it cancels moves other clients issued (the semantics
  teleop's SPACE and, later, safety want).
- No safety clamps in the controller — teleop clamps its own steps;
  arbitration (Day 13) owns real limits.

## Dead ends and gotchas

- Daemon's `state/full` returns `doa: null` in some audio states (observed
  live; Day-2 sessions had a dict) — would have crashed teleop's state line.
  Parsed to `{}`, regression-tested with the observed shape.
- Daemon `timestamp` is an ISO-8601 string, not epoch float — annotation
  fixed; nothing computes on it yet.
- Interactive tools cannot run through Claude Code's `!` prefix (no TTY —
  "Pseudo-terminal will not be allocated"); teleop needs a real terminal
  window. Guard added: teleop now exits with a clear message when stdin
  isn't a TTY instead of a termios traceback.

## Addendum — first hands-on gate run: three defects found, fixed, verified

Pranav's run moved everything (§9 gate mechanics demonstrated) and surfaced:

1. **"So much jerky movements"** — per-keypress 0.25 s minjerk gotos stack
   and restart interpolation. Teleop v2: keys move a target; a 50 Hz
   streamer chases it via `set_target` with exponential smoothing (~125 ms
   time constant). Verified: 4 s head sine, 0 errors. `set_target` frozen
   as row #12 (p50 4.2 ms) — this is also the pattern Week 2's smooth
   person-tracking will use.
2. **SPACE crashed teleop (HTTP 500)** — the daemon 500s when a listed move
   finishes before the stop arrives (repro'd deliberately). `stop()` is now
   best-effort per-uuid; regression-tested.
3. **Partial head poses ZERO omitted axes** (verified: yaw 0.34 → 0.06
   after a pitch-only goto) — so nod-while-looking-left snapped to center.
   nod/shake now merge with the current pose (verified on robot: yaw 0.30
   preserved through a nod); goto() docstring carries the warning.

Tests 17 → 20, green both platforms. The hands-on gate caught in two
minutes what three clean bench runs never touched — human exercise of the
artifact is not optional.

## Addendum 2 — head-body contact at extreme poses → workspace envelope

Second hands-on run (v2): "a bit smoother" — and a **physical safety
incident**: at extreme body angles, nod/shake drove the head into the body.
Root causes: (a) composed moves stacked amplitude on top of the current
pose (trace showed pitch +0.53–0.58, past even teleop's 0.35 clamp);
(b) teleop could command head yaw ±34° against body ±80° — a 114°
head-body delta; (c) the daemon runs `check_collision=False` and our REST
path bypasses the SDK's client-side clamping entirely.

Per Pranav's pointer, went to Pollen's sources. Official envelope
(core-concept.md): head pitch/roll ±40°, head yaw ±180°, body yaw ±160°,
**max 65° head-body yaw delta** — and their emotion apps don't compose
poses at all: they play 81 curated recorded trajectories
(`pollen-robotics/reachy-mini-emotions-library`, 50 Hz JSON + audio), which
our daemon already serves via `/api/move/play/recorded-move-dataset/`.

Built `embodiedlens/reachy/envelope.py` (pure, unit-tested; constants carry
their source + invalidation note) and wired it into every
RealReachyController motion command with clamp counting/reasons — interim
safety until Day 13's arbitration owns policy. **Verified on the robot:** a
commanded 115° head-body delta physically settled at exactly 65°; nod at
the pitch limit clamped. Tests 20 → 27, green both platforms.

## Artifacts

- `docs/results/run_0009/` — ack bench.
- `embodiedlens/reachy/`, `scripts/day5/{teleop,ack_bench}.py`,
  `tests/test_reachy_controller.py`.
