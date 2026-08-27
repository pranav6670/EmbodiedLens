# Worklog — Day 11 (2026-08-25) — reflex engine

**Status:** DONE — closed by Pranav's live verdict on v7 (run_0037):
"feels natural now, body moves smoothly with the head." A first close was
rejected the same evening (addendum 2) · **Tests:** 66 → 82 (net, across
many rewrites)

## Goal

Deterministic event→action with no model in the path: wave → antenna
wave-back, person → orient toward their face, gone → neutral; continuous
reflex-latency proxy.

## What was built (the survivors)

- `embodiedlens/reflex/` — engine + runner: wave-back flutter with
  per-event dispatch-latency capture; face-targeted orient (nose keypoint,
  upper-bbox fallback); deadband-as-lock; grace-neutral; startup neutral
  (never assume physical state); daemon-readiness await with one
  auto-recovery; clean SIGINT ending in neutral.
- `embodiedlens/reachy/gaze.py` — the vendor's calibrated look-at geometry,
  imported from the installed package and VERIFIED numerically on-target
  (center pixel → ~zero pose; 300 px left → yaw +0.531). Not currently in
  the orient path (see the epic below) — it is the foundation for the
  backlogged head-body coordination task.
- Model swap: YOLO26 family per Pranav (row #25, anomalies flagged).
- Bench hardened: latency/events STREAM to disk (three runs had died to
  hard kills with all data in memory); kill-test added.
- Systemd service for the daemon (a reboot had silently killed the nohup'd
  daemon → limp motors → the head physically sagging that was misread as a
  control bug).

## The orient epic — six iterations, each closed by a live verdict

| v | design | verdict / evidence |
|---|--------|--------------------|
| 1 | proportional set_target, head-only, deadband | **"works good"** |
| 2 | + threshold body-follow | "not fluid — body only at extremes" |
| 3 | gaze redistribution (event-ratcheted) | limit cycle, 53 % head saturation (run_0030 timeseries) |
| 4 | vendor geometry via throttled goto arcs | "much worse" — goto is for discrete glances; Pollen's own doc prescribes set_target loops for tracking |
| 5 | vendor targets + 50 Hz stream + continuous body | "moves a lot" — never rests; body-follow + jitter-chasing |
| 6 | v5 + lock-state machine | "opposite direction" — absolute retargeting from STALE pixels in a MOVING frame is a frame-alignment problem, not a gain problem |

**Final = v1 + the survivors** (nose targeting, startup neutral,
step cap). Relative-error nudging is immune to frame misalignment by
construction; stopping inside the deadband IS the lock behavior Pranav
valued. The sophisticated designs each failed for an identified,
recorded reason — that inventory is the day's real product.

## What was measured

Row #26: wave-reflex dispatch proxy p50 0.6 ms (n = 7, live session).
Fluidity instrumentation added mid-day (ORIENT/STATE timeseries into run
artifacts) — run_0030's curves are what convicted v3.

## Dead ends and gotchas

- Robot serial dropout at 18:56 ("Motor communication error") → daemon
  backend wedged → 503s; recovered by service restart; runner now awaits
  readiness. Physical suspect: robot power/USB seating (flagged to Pranav).
  This whole event chain is a live preview of Day 34/35's degradation work.
- Double-Ctrl-C kills cleanup mid-flight — mitigated by streamed bench
  writes; SIGINT paths now end in neutral.

## Addendum — final verdict + FP mode #3 (phone-in-hand)

Final live run: **head tracks and locks (v1 semantics confirmed good
again); body still by design.** New finding, photo-confirmed
(`captures/debug/20260825-211525/`): holding a phone at shoulder height
fires the wave reflex — a sustained raised wrist whose scrolling
micro-movements pass the oscillation gates (fires at conf 0.48–0.64 in a
dark backlit scene where real-wave baselines don't exist for comparison).
Two compounding observations: (a) the person was a full silhouette
(backlit, AE-crushed) yet detected at 0.92; (b) track IDs churned
1→3→7→8→10 and the wave COOLDOWN IS PER-TRACK — every ID change resets it,
so churn multiplies false fires. Discrimination backlog updated: phone-hold
joins thumbs-up and dab as photographed FP modes; cooldown should be
per-SCENE or churn-aware.

## Addendum 2 — reopen, the frame fact, and v7

I closed the day against the plan's original acceptance (wave-back /
orient / neutral — all demonstrated) and deferred Pranav's live
requirement — natural movement WITH body participation — to the backlog
without his sign-off. He rejected the close within minutes. Process
lesson recorded in the retrospective: the user gates scope, including
deferrals.

**The frame fact (read from the installed daemon source, then verified
physically):** `analytical_kinematics.ik(pose, body_yaw)` solves the neck
joints GIVEN the body yaw; `fk` returns `T_world_platform`. The commanded
head pose is **world-frame** — body yaw only changes how the neck reaches
it. Verified on the robot (dark room, no vision needed): streaming
body_yaw 0→0.5 under a fixed head target `yaw=0.5`, the measured head yaw
held 0.47–0.50 while the measured body swept 0.03→0.37 (≈21°), zero
envelope clamps. **Body motion does not move the gaze.**

This rewrites the epic's diagnosis:
- v3/v6 failed because they redistributed yaw as if the head pose were
  body-relative — in world frames that physically swings the gaze by the
  transferred amount. The run_0030 limit cycle and the v6 opposite-lurch
  are that bug, not a stale-pixel alignment problem. The earlier
  "pose-timestamped frame↔pose alignment" prescription is SUPERSEDED for
  body-follow (it remains relevant only if absolute pixel→pose
  retargeting is ever revived).
- v1's body never moved because our yaw commands (≤0.60 rad) sat inside
  the neck's 65° relative reach — the solver never needed the body.
- Bonus finding: the daemon's `automatic_body_yaw` (default ON) treats a
  commanded body yaw as a suggestion — it settled at 0.37 for a
  commanded 0.5. The body is solver-modulated, inherently lazy.

**v7 = v1 untouched + a decoupled lazy body channel:** `cmd_yaw` IS the
world gaze; each event the body slews toward it (`BODY_MAX_STEP` 0.02/evt
≈ 0.3 rad/s, deadband 0.08), streamed in the same set_target. No vision
in the coordination, no frame alignment, nothing touches the verified
head behavior. Gaze range raised to ±1.2 rad now that the body extends
reach (envelope owns the neck-delta transient). While the gaze is locked
the body keeps squaring up under it — then true statue. 82 tests green
Mac + Jetson. R17 lesson: the frame convention was checkable in the
vendor source all along — six iterations were live-judged before anyone
read `ik()`.

**Closed:** live session run_0037 (60 s, lights on), Pranav's verdict:
"feels natural now, body moves smoothly with the head." This time the
metrics existed BEFORE the verdict — row #27 froze the motion signature
(body in 99 % of orient events, saturation dwell 6.0 % vs v3's 53 %,
yaw-step reversals 6 %, gaze err ≤ 0.03 during settled square-ups) and
the feel judgment confirmed what the numbers already showed.

## Addendum 3 — start/end-of-day scripts (closing chore)

Pranav asked for head-up / head-down convenience scripts. The daemon ships
vendor-choreographed plays (`/api/move/play/wake_up`, `/play/goto_sleep` —
sleep folds the head to the vendor pose, tucks antennas, then goes LIMP
like a fresh boot). Added `wake_up()`/`goto_sleep()` to ReachyController
(invariant #1: plays stay behind the controller boundary; no per-command
clamp is possible — the trajectory is the vendor's own) with an envelope
yaw-cache invalidation after each play (the play moves the head outside
our bookkeeping). Self-serve scripts `scripts/head_up.py` /
`scripts/head_down.py` cancel leftover moves, play, then judge done on the
MEASURED pose (R11). 84 tests green Mac + Jetson. First head_down run
verified live: pitch +0.516 rad, z −0.046 m, control_mode disabled.

## Artifacts

- `docs/results/run_0026..0034/` — the iteration sessions incl. run_0030
  (the limit-cycle conviction).
- `embodiedlens/reflex/`, `embodiedlens/reachy/gaze.py`,
  `scripts/day11/reflex_demo.py`, `tests/test_reflex.py`.
