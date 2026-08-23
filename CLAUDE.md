# EmbodiedLens — contract file

Fully local, event-driven embodied-AI runtime on Reachy Mini + Jetson Orin Nano
Super: a bounded-latency real-time plane (perception, reflexes, safety, motor)
and an asynchronous cognitive plane (local VLM, memory), joined by an event
bus, with consent-gated person/episodic memory, a power/thermal-aware inference
scheduler, and an iOS observability + telepresence app.

Source of intent: `EmbodiedLens_Execution_Blueprint.pdf` (repo root). It is an
input to interrogate, not a spec: dated specs in `docs/specs/` progressively
supersede it as requirements get pinned down.

## Ground rules (measured-engineering contract)

- **Identity:** git commits authored as `pranav6670 <pranavnat24@gmail.com>`
  only (personal GitHub identity, per Pranav 2026-08-22, sourced from
  `../ondevice`). Standing cadence: one commit at each completed plan-week
  gate — never earlier, never mid-week, no exceptions for "natural
  boundaries" (per Pranav, 2026-08-23, reaffirmed after a proposed early
  commit was declined); push only when Pranav asks.
- **Build/verify loop:** code is edited on the Mac; the build/run target is
  the Jetson Orin Nano Super (8 GB), reached ONLY via the SSH alias
  `embodiedlens-jetson` (real address/user in Pranav's `~/.ssh/config`, never
  in the repo). Loop: `scripts/jetson.sh push` → `scripts/jetson.sh run <cmd>`
  → `scripts/jetson.sh pull-results` (Jetson runs write to
  `~/embodiedlens/results-out/`, drained into `docs/results/`; push `--delete`
  clobbers anything else Jetson-side — see worklog day 1 gotchas). Verified
  2026-08-23: L4T R39.2.1, Ubuntu 24.04.4, kernel 6.8-tegra, CUDA 13.2,
  TensorRT 10.16.2, Python 3.12.3, nvpmodel MAXN_SUPER, tegrastats present.
  Reachy Mini **Lite** on USB (camera/audio/serial enumerate); the Jetson is
  the robot's host and sole compute. Reachy-SDK-on-ARM64: **verified
  2026-08-23** — `reachy-mini 1.9.0` in `~/reachy_mini_env` (uv venv), robot
  driven via `reachy-mini-daemon` on `localhost:8000` (must be running; see
  spec Addendum A for the verified topology).
- **The record lives at:** `docs/worklog/` + `docs/retrospective.md` (one entry
  each per unit of work, written the same day), `docs/numbers.md` (freeze
  table), `docs/results/` (raw artifacts), `docs/ledger.md` (revision ledger
  per derived artifact), `docs/specs/` + `docs/plans/` (dated documents).
- **Numbers:** quoted ONLY from frozen rows in `docs/numbers.md`, per-run, with
  conditions attached — never pooled across differing conditions. Every figure
  in the blueprint (SLO table, 150 ms reflex, ≥25 FPS, demo confidences) is a
  TARGET, never quotable as a result. Row #1 is reserved for the untouched
  baseline, captured by the measurement harness (Task 1 of the first plan)
  before any optimization exists.
- **Dated documents (specs, plans, numbers rows) are never deleted** —
  superseded is a state: mark the old one, add the new one, keep both.
- **Done** is judged on the final artifact — behavior on the real robot, the
  rendered screen, the opened file — never on exit code 0, a source diff, or a
  log line that says it worked.
- **Hard invariants:**
  1. **All motion goes through the envelope** (earned 2026-08-23 by real
     head-body contact during teleop): new code commands motion ONLY via
     `ReachyController`; `RealReachyController` clamps every command into
     the documented workspace envelope (`embodiedlens/reachy/envelope.py` —
     head pitch/roll ±40°, body yaw ±160°, max 65° head-body yaw delta).
     Bypassing it straight to the daemon's REST API is a bug even if
     nothing visibly breaks. (Pre-envelope scripts `scripts/day2/`,
     `scripts/day4/` are frozen reproduction paths for numbers.md rows —
     historical artifacts, not precedent.)

  Remaining blueprint candidates (the real-time plane never waits on the
  VLM; models never output joint angles; nothing bypasses safety
  arbitration; identity persists only with explicit consent) graduate here
  only once the code they constrain exists.
- **Never commit/publish:** secrets or keys; raw camera/audio captures of
  people; face embeddings or any PersonMemory contents; home network details
  (hostnames/IPs beyond a placeholder). Enforced by `.gitignore` plus reading
  the diff before any push.
- **Process:** brainstorm → dated spec → dated plan → execute, with Pranav
  gating spec and plan. Reversible steps inside an approved direction: act,
  then report faithfully. Irreversible or outward-facing actions: propose
  first. Plans are task-ordered with phase gates — no calendar dates; tasks
  are cut to real session sizes (1–2 h weekday evenings, longer weekend
  blocks).
- **Pipelines:** any multi-step pipeline that took iteration to get right
  (deploy-to-Jetson, bench capture, replay) is written down with its gotchas in
  the worklog the moment it first works.
