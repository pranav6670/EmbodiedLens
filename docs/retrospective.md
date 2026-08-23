# EmbodiedLens — Retrospective

<!-- The record's skeptic. One entry per unit of work, updated with the worklog.
     The standing critique at the bottom is the part reviewers trust most. -->

## Unit entries

### Unit 0 (2026-08-22) — day-zero scaffold

**Got right:** The record and contract predate the first spec, plan, and line
of code — the freeze table, worklog, and rules exist before there is anything
to misreport. The blueprint was read in full (all 20 pages) before being
summarized or questioned.

**Thin:** The build/verify loop in CLAUDE.md is Pranav's statement, not a
verified pipeline — no command has yet crossed from this repo to the Jetson,
so "full rig reachable over SSH" is reported, not demonstrated. The blueprint's
feasibility on 8 GB shared RAM (detector + tracker + ASR + TTS + VLM
concurrently) is untested and currently taken on faith.

**Would redo:** Nothing yet — first unit.

### Unit 1 (2026-08-22) — blueprint interrogation → spec v1

**Got right:** Every SLO row names its measuring instrument before any code
exists, so no metric can be invented at measurement time to flatter the
system. Decisions carry provenance (who decided, when, and why).

**Thin:** The external-reference workflow (iPhone 17 Pro, 240 fps, manual
onset-frame annotation) is designed but has never been trialed — per-trial
annotation cost and inter-annotator consistency are unknown. The
multi-process Python shape was chosen with zero RAM measurements on the 8 GB
target; feasibility of the full concurrent stack is still on faith. The
Reachy SDK on ARM64/JetPack remains unverified.

**Would redo:** Nothing yet.

### Unit 2 (2026-08-23) — implementation plan v1

**Got right:** The plan reuses a format that already carried one project to
completion (LocalLens's PLAN.md) instead of inventing a new one; every day
states what it freezes, so measurement is scheduled work, not an
afterthought; Week 0 produces the baseline before any feature exists.

**Thin:** All 41 effort ratings are guesses until Week 0 measures real
velocity on real hardware — the first two days (Jetson + Reachy bring-up)
are the classic underestimate. Day counts for replay (D36) and the VLM day
(D21) are likely optimistic. The pace arithmetic has no measured input yet.

**Would redo:** Nothing yet.

### Day 1 (2026-08-23) — Jetson access + environment record

**Got right:** Network details are excluded from the repo structurally (SSH
alias pattern), not by per-commit vigilance. The environment was recorded
verbatim off the machine, including the absence of the JetPack meta-package,
rather than normalized to a marketing version.

**Thin:** Reachability characterization is n = 2 pings; the 300–570 ms RTT is
an open observation with an unconfirmed cause. The robot's USB enumeration
was observed but nothing was exercised — "CH34x serial = motor link" is a
presumption until Day 2. Python 3.12-vs-Reachy-SDK compatibility unknown.

**Would redo:** Nothing.

### Day 2 (2026-08-23) — Reachy bring-up + §7.6 gate

**Got right:** Failed gate runs were recorded and diagnosed rather than
rerun-until-green — runs 1–2 sit in `docs/results/` with their causes, and
both causes were harness bugs, which the record now shows explicitly. The
stop API's real semantics were verified standalone before burning a third
10-minute run.

**Thin:** The gate is one 10-minute session, robot otherwise unloaded (no
perception stack, no GPU load), at MAXN_SUPER and idle thermal. Camera FPS
was measured on the direct-V4L2 path — the SDK media path is unmeasured
(unavailable until the webrtc plugin lands in Week 6). "Motion ceased after
stop" was verified via body_yaw sampling at 2 points, not motor telemetry.

**Would redo:** Read the endpoint schema before the first call, not after
the second failure — two of three gate runs died on one endpoint I guessed
at (R17).

### Day 3 (2026-08-23) — measurement harness core

**Got right:** Running the same test suite on both Mac and Jetson caught an
environment-dependent assertion that single-platform testing would have
shipped. The git-stamp bug was caught by opening the artifact and reading
`config.json`, not by exit codes — R11 earning its keep on day one of the
harness's life.

**Thin:** The tegrastats parser is verified against exactly one machine and
one L4T version; format drift elsewhere is handled by design (JSON blobs)
but untested. The selftest workload is synthetic — the harness meets a real
pipeline for the first time on Day 4. Sampler overhead on the measured
system (one subprocess + thread) is assumed negligible, not measured.

**Would redo:** Validate generated JSON at generation time (one
`json.load` in the producing script), not at the first consumer — the
`.sync_meta.json` corruption would have been caught one run earlier.

### Day 4 (2026-08-23) — untouched baseline

**Got right:** The "CUDA works out of the box" first impression was
disproven by measurement (60 s probe) before any stack decision, and the
correction is in the record — the baseline's conditions now say exactly
what "default torch" means on this board (PTX JIT, warm cache, GPU ~22 %).
The empty-frame repeat run was converted into reproducibility evidence
(row #7) instead of being discarded.

**Thin:** The dispatch stage has zero samples — both canonical runs had an
empty scene. Baseline sessions all ran within one hour at similar ambient
temperature; no cross-day variance. `frame_total` conflates capture wait
with compute (the naive loop blocks on the 60 FPS camera), which is honest
for THIS pipeline but must not be compared against future pipelined designs
without decomposition.

**Would redo:** Human-in-frame measurements need the human scheduled, not
hoped for — two runs launched with instructions the person wasn't there to
read. Coordinate first, run second.

### Day 5 (2026-08-23) — ReachyController + teleop

**Got right:** The controller's REST-vs-SDK decision cites Day-2
measurements rather than taste, and the injectable transport made the
bookkeeping (stop-all, state parsing, null-doa) testable off-target — the
null-doa case was found live and immediately became a regression test.

**Thin:** The §9 keyboard gate has not been exercised by a human yet — nod,
shake, neutral, and the ack bench ran on-robot, but nobody has held the
arrow keys. The 81.8 ms goto-ack outlier (1/100) is unexplained. Concurrent
gotos on the same resource (teleop keys faster than 0.25 s moves) rely on
unverified daemon queueing behavior.
— Update, same day: the gate run happened and answered all of this the hard
way: concurrent gotos ARE jerky, stop() raced a finished move into a 500,
and partial poses zero omitted axes. All three fixed and regression-tested
(worklog day-5 addendum); goto-ack outlier reproduced at similar magnitude
(80.3 ms, again 1/100) — still unexplained, now twice-observed.

**Would redo:** Exercise interactive artifacts by hand BEFORE declaring the
build done — the bench runs were green three times while three user-facing
defects sat in the same code path. (Same lesson shape as Day 4's
human-in-frame gap: automation validates what it measures, not what a
person touches.)

— Second run: PHYSICAL head-body contact at extreme poses. The vendor's
safety docs (workspace limits, the 65° yaw-delta rule, safe-torque skill)
existed the whole time and were skipped during Day-2 bring-up as
seeming-optional. Reading the vendor's safety documentation is bring-up
work, full stop. Envelope now enforced in the controller (verified on
robot: commanded 115° delta settles at 65°); the daemon's
`check_collision=False` default and our REST bypass of SDK clamping are
recorded facts, not assumptions anymore.

### Day 6 (2026-08-23) — event bus + transport decision

**Got right:** The transport decision is written the way decisions should
be: the measurement showed latency was a non-factor, and the record says so
instead of pretending the winner won on speed. The restart acceptance test
caught two silent-failure bugs (fork-unsafe zmq context, stale ipc file)
that unit tests structurally could not see.

**Thin:** The shootout is single-session, quiet-system, 1-pub→1-sub only —
no contention from the perception stack, no N-subscriber fan-out
measurement. The shm-ring number is a prototype's number. Bus behavior
under GPU/CPU load lands implicitly in Week 2 when perception publishes for
real.

**Would redo:** The first phase-C diagnosis (stale file) was a plausible
guess that happened to be a real-but-secondary bug — the actual cause
(fork-unsafe context) surfaced only because the fix was re-verified instead
of assumed. Verify the fix fixed THE failure, not A failure.

### Day 7 (2026-08-23) — telemetry + dashboard

**Got right:** The gate was verified on the final artifact (the captured
dashboard text, pulled and read) rather than on the processes having
started. Interim probes are labeled interim in their own docstrings with
their replacement day, so they can't silently become load-bearing.

**Thin:** events/sec on the dashboard currently counts only what the
dashboard itself subscribes to (two channels); queue_ms is plumbed but no
component measures a real queue yet — it's null everywhere until Day 8's
capture pipeline has one. Dashboard render cost on the Jetson is unmeasured
(it polls state at 10 Hz + renders at 1 Hz; assumed negligible).

**Would redo:** Nothing yet.

## Standing critique of the evidence

<!-- Append-only. Entries stay until closed by an artifact, then get a
     "closed by <artifact>" note rather than deletion. -->

- No evidence exists. The freeze table is empty; zero measurements have been
  captured on any hardware.
- Every number in the blueprint (SLO table, 150 ms reflex target, ≥25 FPS,
  demo confidences) originates from a planning document, not an instrument.
- "Full rig reachable over SSH" has not been demonstrated by a command run
  from this repo. — closed by `scripts/jetson.sh` round trip, 2026-08-23
  (worklog day 1); robot-side control still pending Day 2.
- The spec's truth instrument (iPhone 17 Pro slo-mo) has never been trialed;
  the proxy-vs-truth offset it exists to expose is unmeasured.
- The Day-2 reliability gate is n = 1 session (10 min), MAXN_SUPER, idle
  thermal, no concurrent compute load; camera FPS is direct-V4L2 only (SDK
  media path unmeasured until the Week-6 webrtc plugin build).

## Prioritized debt

1. Untouched baseline (numbers.md row #1) does not exist — cheap the moment
   the harness runs, expensive later because every optimization claim needs it
   as its denominator. — closed by rows #1–#7 / `docs/results/run_0006`
   (2026-08-23, worklog day 4).
2. The SSH/deploy loop to the Jetson is unproven — one command to verify, and
   everything in Task 1 sits behind it. — closed by `scripts/jetson.sh`
   (2026-08-23, worklog day 1).
