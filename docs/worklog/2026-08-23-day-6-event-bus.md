# Worklog — Day 6 (2026-08-23) — event bus v1 + the transport decision

**Status:** shipped — restart acceptance PASS · **Tests:** 27 → 36
(32 on Mac, 4 zmq tests skip there; 36 on Jetson)

## Goal

Typed events across OS processes, with the IPC transport chosen by
measurement (spec §8's deferred decision, resolved here).

## What was built

- `embodiedlens/events/schema.py` — versioned `Event` (blueprint §6
  vocabulary), JSON wire format, unknown-field tolerance (forward compat),
  ~300 B typical.
- `scripts/day6/bus_bench.py` — three transports under identical protocol
  (1 pub → 1 sub child process, monotonic cross-process stamps, 200 Hz
  steady + max-rate burst): UDS stream, ZeroMQ PUB/SUB ipc, prototype SPSC
  shared-memory ring.
- `embodiedlens/events/bus.py` — bus v1 on **ZeroMQ PUB/SUB over ipc**:
  per-channel publisher endpoints, type-filtered subscribers, at-most-once
  semantics stated in the module doc.
- `Bench.record()` — the harness can now ingest externally measured
  durations (cross-process deltas).
- `scripts/day6/restart_test.py` — the acceptance: subscriber restart AND
  publisher SIGKILL + replacement, same subscriber keeps receiving.
- pyzmq added as the project's first runtime dependency (pyproject, with
  the evidence pointer).

## What was measured

Rows #13–#15 (run_0011–0013): UDS p50 0.13 ms / ZMQ p50 0.27 ms / shm-ring
p50 0.17 ms; worst case anywhere 0.87 ms; 23000/23000 delivered each;
bursts 20–24 k events/s.

## Decisions

- **Transport = ZeroMQ, and the reasoning is the point:** latency did NOT
  discriminate (all candidates ≤0.9 ms max — noise against the 150 ms
  reflex budget), so the decision fell to operational qualities: built-in
  N-subscriber fan-out and automatic reconnection on either side's restart
  — which the acceptance test then exercised for real. The fastest option
  (shm ring) lost on being single-consumer and prototype-grade. Re-open
  only if a frozen row shows bus latency material in a budget decomposition.
- Delivery semantics pinned: fire-and-forget, at-most-once; late/restarted
  subscribers recover state by querying, never by assuming replay.

## Dead ends and gotchas

- **zmq contexts are not fork-safe** — a child forked after the parent
  created a context inherits a broken copy and publishes into the void,
  silently (restart-test phase C failed twice before this was found; the
  first fix attempt — stale-file unlink — was necessary but not the cause).
  Fixed with a per-PID context guard in `_context()`.
- A SIGKILLed publisher leaves its ipc socket file behind and zmq bind does
  NOT unlink it; the replacement dies on bind. Under the one-publisher-per-
  channel contract a pre-existing file is always a corpse → unlink-on-bind.
- Daemonized child processes swallow their tracebacks — phase C's child
  "worked" while broken. Children now print-and-reraise.

## Artifacts

- `docs/results/run_0011..0013/` — the shootout (one artifact per
  transport).
- `embodiedlens/events/`, `scripts/day6/`, `tests/test_{events,bus}.py`.
