# Worklog — Day 10 (2026-08-23) — wave detector

**Status:** built + unit-tested + latency frozen; P2 hit-rate session
pending (self-serve, Pranav-scheduled) · **Tests:** 54 → 63

## Goal

WAVE_DETECTED on the bus from a live wave; hit-rate protocol written before
measurement; gesture pipeline latency frozen.

## What was built

- Detector switched to **YOLO11n-pose**: one inference now feeds both the
  tracker (boxes) and the wave logic (wrist/elbow keypoints);
  `--model detect` keeps the Day-9 stack for comparison.
- `embodiedlens/perception/gesture.py` — pure oscillation logic (raised
  wrist + ≥3 direction changes in 1.2 s window, amplitude/jitter floors,
  per-track cooldown); every constant carries its evidence note pointing at
  P2. 8 synthetic-trajectory tests incl. distractor rejection (drift,
  jitter, lowered-hand, static-raised).
- Tracker exposes detection→track-id matches (keypoints follow tracks from
  their first frame); tested.
- Protocol **P2** in `docs/12_benchmark_methodology.md` (written before any
  measurement), and `scripts/day10/wave_session.py` made **self-serve**:
  Pranav runs one ssh command whenever he chooses; the robot guides him
  (antennas half-raised = in view; single flick = wave registered) and
  results write themselves.

## What was measured

Row #22 (run_0017, empty scene): pose-pipeline detect p50 34.5 ms
(+3.3 ms over boxes-only — the measured price of keypoints), gesture logic
0.52 ms, tracker 0.05 ms, ~24 processed FPS, 2.46 GB / 23.6 % GPU / 54.7 °C.
Sensed-to-event compute budget ≈ 47 ms (frame age 11.8 + pose 34.5 + rest).

## Decisions

- **Spec tension found by building, flagged for Pranav:** a wave IS a
  temporal pattern — oscillation detection cannot fire within 150 ms of
  wave ONSET (needs ~1 wave period ≈ 0.5–1 s by construction). The
  blueprint's "wave onset → antenna motion p95 < 150 ms" is unreachable as
  written. Proposal awaiting his ruling: split into (i) gesture
  recognition lag (onset → WAVE_DETECTED, algorithmic, measured, target ~1
  wave period) and (ii) reflex latency (WAVE_DETECTED → antenna motion,
  where the 150 ms budget applies). Day 12's external instrument measures
  the total either way.
- Live sessions moved to self-serve after two coordination failures (see
  gotchas): the subject owns the trigger, the robot closes the loop.

## Dead ends and gotchas

- Two live attempts produced zero waves — appear-frame evidence showed the
  subject clipping the extreme FOV edge in a dim room, never properly in
  view; not a detector failure (nothing to detect). The deeper fix is
  Week 2's own roadmap: PERSON_ENTERED → orient (Day 11) makes the robot
  bring people into frame instead of people finding the camera.
- KP_CONF_MIN 0.3 gate on wrists/elbows is a borrowed prior — P2's miss
  analysis is its evidence-or-replacement.

## Addendum — the phantom person

Pranav's self-serve session ("3 waves, no response") triggered the deepest
find of the day. A recorded wrist-trace (867 frames) showed a tracked
"person" whose EVERY keypoint sat below 0.19 confidence, wrist pinned to
the frame's bottom edge — and a model shootout inverted the story: stronger
models (11s-pose, higher imgsz) saw NO person at all. Snapshot confirmed an
empty hallway: **the "person" was a dark furniture blob passing at box conf
0.39–0.52 — and the visibility indicator, built on raw person boxes, had
been telling the subject "in view" while tracking a chair.** Pranav was
never in frame for any wave attempt.

Fix: keypoint-gated personhood (`perception/personhood.py`, numpy-free,
tested): a person detection with <2 joints ≥0.3 confidence is not a person.
Verified on the empty hallway: 396/396 phantom detections gated in 549
frames, zero person events survive (run_0018). Consequence noted in the
standing critique: row #21's walk phase (conf 0.46) predates the gate and
may include phantom frames.

Physical half of the fix is Pranav's: turn the robot to face the space he
actually uses (the camera looks down a hallway); then the self-serve P2
session should finally have a subject in frame.

## Addendum 2 — live sessions 1 & 2 (rows #23–#24)

After Pranav repositioned the robot to face his living space, session 1:
**6/6 waves, conf 0.94–0.97** (row #23), the phantom gate rejecting 238
furniture detections in the same run. Session 2 (both hands + distractors,
frames auto-saved): 10 fires — 8 on real waves incl. left-hand coverage,
**2 false positives: a thumbs-up and a dab, the dab photographed by the
fire-frame capture** (conf 0.79 vs ≥0.91 for real waves). P2's
distractor-bait design worked: the FP modes are now characterized with
photo evidence, not anecdotes.

Discrimination backlog (measured change, not blind tuning): a wave's
oscillation is sustained and periodic; a dab/thumbs-up raise is a one-shot
sweep whose direction changes come from entry/exit + jitter. Candidate
levers: require ≥2 full periods with consistent amplitude; minimum
oscillation duration; and eventually a proper gesture classifier when
THUMBS_UP_DETECTED (§6) becomes its own event. The FP fire-photos +
per-fire confidence gap (0.79 vs 0.91+) are the evidence base; adding the
trailing x-trajectory to WAVE_DETECTED payloads is the missing instrument.

## Addendum 3 — debug frames now render the pipeline's verdict

Pranav, browsing the auto-saved photos: "the door is classified as a
person?" — correct observation, wrong layer: the model does intermittently
propose the dark door-edge as a 0.25–0.5 person, the pipeline gates it, but
the frames were rendered with the model's raw `plot()`, showing proposals
the system had rejected. Debug output that disagrees with the system it
debugs is worse than none. The renderer now draws the verdict: green + id =
tracked person, thin red "GATED" = proposed-and-rejected, dots = wrists.
Verified on the empty scene: the door shows as `GATED 0.25`, nothing green.

## Artifacts

- `docs/results/run_0017/` — pose-pipeline bench; `run_0018/` — phantom-gate
  verification (empty scene, 396 gated).
- `embodiedlens/perception/{gesture,personhood}.py`,
  `scripts/day10/wave_session.py`, `tests/test_gesture.py`; P2 in
  `docs/12_benchmark_methodology.md`.
