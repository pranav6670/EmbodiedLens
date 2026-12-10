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
  per derived artifact), `docs/specs/` + `docs/plans/` (dated documents),
  and `/PLAN.md` (the LIVING master plan, rolling-wave, ondevice-style —
  adopted 2026-08-28; the dated plan files remain frozen records).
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

  2. **Torque-state transitions are motion commands** (earned 2026-08-26
     by a sudden jerk with Pranav standing at the robot — Claude enabled
     motor torque in the sleep pose via a raw REST call to a
     just-discovered route, with an unknown control target; daemon/service
     restarts drop and re-apply torque the same way). They go through
     `ReachyController` like any motion, and torque is NEVER enabled
     without first aligning the control target to the robot's CURRENT
     measured pose (hold-in-place enable — see `scripts/head_up.py`), or
     using the vendor's own boot/wake flow exclusively.
  3. **Human-proximity rule** (same incident): when Pranav is physically
     at the robot, no torque, bring-up, restart, or recovery command is
     issued without telling him first and getting his go — debugging
     happens WITH him, not AT him. Routine enveloped motion inside a
     session he started is exempt; state transitions are not.

  Remaining blueprint candidates (the real-time plane never waits on the
  VLM; models never output joint angles; nothing bypasses safety
  arbitration; identity persists only with explicit consent) graduate here
  only once the code they constrain exists.
- **Never commit/publish:** secrets or keys; raw camera/audio captures of
  people; face embeddings or any PersonMemory contents; home network details
  (hostnames/IPs beyond a placeholder). Enforced by `.gitignore` plus reading
  the diff before any push.
- **Process (adopted from ../ondevice, 2026-08-26 — Pranav: "approve the
  amendment"):** brainstorm → dated per-decision spec
  (`docs/specs/YYYY-MM-DD-<slug>-design.md`) → paired plan
  (`docs/plans/YYYY-MM-DD-<slug>.md`, same date+slug) → execute, with
  Pranav gating spec and plan. Mechanics:
  - The spec's Status line quotes Pranav's approval **verbatim**; pinned
    decisions name the rejected alternatives.
  - Every spec has `## Out of scope`, `## Phasing`, and an **adversarial
    checklist written at design time** (ondevice retro: writing it late
    cost four device round-trips).
  - Every plan's final step is a **named human gate** — Pranav runs/judges
    the artifact on the real robot; no task closes on self-verification.
  - Specs are amended in place with dated sections; wrong decisions stay
    next to their refutations. Never replaced, never deleted.
  - **Threshold (full cycle required):** new subsystem or process; new
    measurement methodology or anything producing quotable numbers;
    event/payload contract changes; behavior Pranav judges live; new
    dependency. **Direct execution + worklog entry suffices for:**
    composing already-verified behavior on direct request, fixes inside an
    approved spec's scope, record-keeping.
  - Rules ruled on once get a standing token (e.g.
    `pref_commit_week_gates_only`) cited by later specs instead of
    re-litigating.
  Reversible steps inside an approved direction: act, then report
  faithfully. Irreversible or outward-facing actions: propose first. Plans
  are task-ordered with phase gates — no calendar dates; tasks are cut to
  real session sizes (1–2 h weekday evenings, longer weekend blocks).
- **Vendor alignment (adopted 2026-08-28, Pranav: "make sure we align
  with safety and best practices as pollen's guidelines going ahead"):**
  every new robot-facing design is checked against `docs/reachy_kb.md`
  (vendor doctrine §5b, lifecycle contract §5e, rig-matching issues
  §6c) during its spec's adversarial checklist; divergences are allowed
  but must be recorded with rationale (live verdicts and frozen rows
  outrank vendor doctrine). The KB is maintained per its update-log
  triggers; vendor claims stay `[DOC]` until rig-verified.
- **Pipelines:** any multi-step pipeline that took iteration to get right
  (deploy-to-Jetson, bench capture, replay) is written down with its gotchas in
  the worklog the moment it first works.
