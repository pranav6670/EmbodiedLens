# Worklog — Day 12a (2026-08-26) — correlation instrument phase 1 + process adoption

**Status:** slice A COMPLETE except the human gate ("go ahead, we can" →
executed same day: 93 tests green on target, rows #28/#29 frozen, both
adversarial items closed, robot returned to sleep) · **Tests:** 84 → 93
(synthetic-lag suite + poller + contamination flag)

## The process correction that shaped the day

I slid from Pranav's "yes, build the poller" straight into implementation.
He stopped it: "why are we not making spec and plan first before making
any designs?" — and then raised the bar further: replicate ../ondevice's
discipline. A survey of that repo (36 per-decision design specs paired 1:1
with 38 plans) produced a CLAUDE.md Process amendment, approved verbatim
("approve the amendment, restructure addendum c"): per-decision spec+plan
pairs, verbatim approval quotes in Status lines, design-time adversarial
checklists, a named human gate ending every plan, an explicit
threshold for what needs the full cycle. Spec Addendum C was restructured
into the first pair under the convention:
`docs/specs/2026-08-26-correlation-instrument-design.md` +
`docs/plans/2026-08-26-correlation-instrument.md`.

## What was built (slice A)

- Frame-time provenance: `t_frame` on all perception events; exits carry
  `t_last_seen` (detector keeps a per-track last-matched-frame map).
- `tracing/poller.py` — StatePoller: 50 Hz-target measured-state stream to
  `state_fast.csv`, crash-proof flushes, error-counting (a daemon hiccup
  must not kill a session), achieved-rate accounting.
- Runner wiring: poller lifecycle around the session; session-start
  antenna double-flick (the phone↔host sync anchor — first antenna motion
  by construction); WAVE bench events carrying both anchors (t_frame mono
  + publish wall).
- `tracing/correlate.py` — pure-function analysis: pre-event-baseline
  median, first-deviation onset (either antenna), per-wave deltas from
  both anchors, sync-flick onset. `scripts/day12/wave_delta.py` reports a
  run dir. `scripts/day12/poller_bench.py` measures the gates (read cost,
  sustained rate, set_target disturbance with/without poller).
- Acceptance held: synthetic 130 ms injected lag recovered within one
  20 ms sample; baseline-not-zero and either-antenna cases covered.

## Gotchas / open

- The Jetson push was interrupted mid-rsync when Pranav paused — the
  sync may be partial; ALWAYS re-run `scripts/jetson.sh push` before the
  next Jetson command.
- Adversarial checklist items 1 (cross-process monotonic sanity) and 2
  (baseline contamination when a wave fires inside a prior flutter —
  analysis must FLAG, not silently report) are open in the paired plan.
- Also this morning (before the pause): head_up/head_down utility scripts
  ran their first real cycle — head_down verified live (pitch +0.516,
  z −0.046 m, control disabled).

## Execution addendum (same day, on Pranav's go)

- Cross-process monotonic: SHARED on the Jetson (child inside the
  parent's 32 ms bracket) — the correlation clock assumption holds.
- Contamination flag: a wave within 2.0 s of the prior one OR with the
  antenna baseline off rest gets `baseline_contaminated: true`; the
  report shows it but excludes it from summaries.
- Row #28 (run_0038): poller 50.0 Hz sustained / 0 errors; state_read
  p50 3.53 ms; disturbance on set_target +1.2 ms p50 / +3.2 ms p95 —
  50 Hz passes.
- Row #29 (run_0039): first instrument output — 2 synthetic waves at
  90.7 / 110.9 ms frame→antenna (daemon-reported, NOT truth), sync flick
  cmd→onset 108.8 ms, poller ~50 Hz inside the live session (1406
  samples). Whole chain (bus → runner → flutter → poller → analysis)
  worked first try on target.
- Robot cycle: head_up (pitch +0.021, enabled) → measurements → head_down
  (pitch +0.518, limp) — the day's scripts already earning their keep.

## Incident — the jerk (evening; full account in the retrospective)

Wake-from-sleep failed (motors limp, wake play silently ignored while
disabled; daemon state "running" but backend ready:false). My recovery —
raw torque-enable against an unknown control target, then two restarts —
JERKED the robot with Pranav standing at it. Robot fine on inspection.
Consequences, all landed tonight: hard invariants #2 (torque transitions
are motion; hold-in-place enable against the MEASURED pose) and #3
(human-proximity — no torque/bring-up/recovery while Pranav is at the
robot without his go) in CLAUDE.md; `set_motor_mode` behind the
controller; head_up.py rewritten (align target → enable → verify → wake)
— pushed, 94 tests green, NOT yet live-verified: its first wake runs
with Pranav present, per the rule it exists to embody.

## Evening sessions — crashes, the jacket, and the first real numbers

Three live attempts. #1 (run_0040): camera/framestore produced ZERO
frames while the demo announced "LIVE" (cause unproven — same stack
worked minutes later; demo owes a pre-flight check), runner died at
34.8 s. #2 (run_0041): tracking worked but the robot spent the session
orienting at a JACKET on a chair (FP mode #4, photo-confirmed, no nose
ever, 18 churned IDs); runner died again at 23.9 s. Both tracebacks lost
to the terminal. Hardening shipped: runner degrades-not-dies (errors
counted in the summary), demo captures stderr and prints it on abnormal
exit. #3 (run_0042, jacket moved): **93 s clean, 16 wave-backs, zero
errors — row #30: publish→antenna p50 99.9 / p95 108.0 ms internal**,
and the contamination flag auto-excluded a mid-flutter wave in its first
real outing.

**Truth video verdict (IMG_2986 → captures/day12/truth_session.mov):**
7759 frames, entirely 240 fps (32.3 s real). It is a handheld walking
shot — antennas beautifully visible, but the waving hand NEVER in frame,
so wave-onset annotation is impossible. Day 12's truth half still owed:
a 1-minute PROPPED-phone take, subject standing in frame with the robot.
The clip may still yield the motor-side offset (physical vs
daemon-reported antenna onset) — candidate follow-up, not attempted
tonight.

## Slice B first light (same night, on Pranav's ask)

Built the continuous vision↔motor correlation (spec decision 6): gaze
ERROR (0.5 − target-x, the engine's own signal) cross-correlated against
measured head-yaw RATE — in the closed loop the rate chases the error, so
the peak lag IS the end-to-end latency. Synthetic contract holds (140 ms
injected closed-loop lag recovered within one 20 ms step; 96 tests).
First real output, run_0042 (87.4 s, 4369 grid points):

    peak lag 220–240 ms · coefficient 0.703 · unimodal, broad peak

PROVISIONAL — not quotable until the truth calibration (plan gate).
Plausibility: the wave chain's frame→antenna was ~148 ms; tracking adds
the engine's per-event step-cap smoothing, which both delays and broadens
the rate response — a wide flat peak at 220–240 ms is exactly that
signature. Movement-episode thresholds are loose (91 episodes — every
small shift of a live human) — calibration candidates as declared.
Enter/exit episodes archived (11/9) with capture timestamps.

## Week 2 closed (Pranav, end of session)

Robot down for the night (pitch +0.469, limp, verified). Week 2 closed
by Pranav with Day 12's truth half explicitly carried forward; the
week-gate commit made at this close. The week's full observation ledger
is the retrospective's Week 2 closing entry.

## Post-close: diagrams convention (Pranav's ask, same night)

Adopted ../ondevice's diagram convention (`spec/scenes/*.json` +
rendered PNGs): ours lives at `docs/diagrams/scenes/` + `docs/diagrams/`
(README there states the rules — diagram numbers quote frozen rows, row #
cited; provisional marked). Drew and saved scenes 01 (system HLD after
Week 2), 02 (Week 1 LLD: controller/envelope/REST/bus), 03 (Week 2 LLD:
pipeline + correlation instrument + clock discipline).

Gotchas worth keeping (three, in discovery order):
1. The Excalidraw MCP's `label` sugar is NOT real Excalidraw format —
   excalidraw.com silently DROPS every label on import (first export:
   text-less boxes). Scenes converted to real format.
2. A first attempt at a PIL-based local renderer was REJECTED by Pranav
   ("need the same font as excalidraw") — the actual ondevice
   instructions are `spec/render.html`: a local page driving the REAL
   Excalidraw library's exportToSvg (genuine Virgil font), loaded per
   scene and full-page-screenshotted (the page tight-fits to the SVG).
   Copied to `docs/diagrams/render.html`.
3. ondevice's render.html imports `@excalidraw/utils@0.1.2` FIRST, which
   draws every `\n` line of a multiline label at the same y — invisible
   with their single-line labels, garbage with ours. Our copy prefers
   `@excalidraw/excalidraw@0.18.0`. Bound multiline text ALSO overprints
   through that old path — labels are standalone text elements now.
All three PNGs rendered in genuine Virgil and eyeballed; pipeline
documented in `docs/diagrams/README.md`.

4. First Virgil render had layout debt Pranav rejected ("text leaking
   out of boxes, arrows overlapping text... no planning"): box sizes had
   been estimated for Helvetica, Virgil is ~wider; floating note texts
   collided with arrows; diagonal cross-canvas arrows cut through
   labels. Fix was structural, not nudging: `scenes/generate.py` — a
   layout planner that auto-sizes every box from its text with Virgil
   metrics, enforces row gaps, computes zones as bounding boxes, routes
   long arrows as elbows through reserved corridors, and moved the row
   references INSIDE the boxes (the floating notes were half the
   collisions). Scenes are now generated artifacts; two polish
   iterations against rendered output closed the remaining collisions.

## Artifacts

- `docs/specs/2026-08-26-correlation-instrument-design.md` (+ frozen
  Addendum C stub), `docs/plans/2026-08-26-correlation-instrument.md`
- `embodiedlens/tracing/{poller,correlate}.py`, `scripts/day12/`,
  `tests/test_correlate.py`
- CLAUDE.md Process amendment; memory note `ondevice-process-mechanics`
