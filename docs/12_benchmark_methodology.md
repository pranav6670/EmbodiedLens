# Benchmark methodology (accuracy protocols)

Standing rule (spec 2026-08-22, pin #3): **no accuracy claim without a
written protocol — labeled set, n, conditions — landed here BEFORE the
subsystem it grades is built or measured.** Protocols are dated and
superseded, never deleted. Latency/SLO instruments live in the spec (§4.2);
this file holds the accuracy/ground-truth protocols.

## P1 (2026-08-23) — person detection by distance + track-ID stability

**What it measures:** detection rate of the baseline detector stack
(YOLO11n defaults, 1080p) as a function of subject distance — including the
known near-field auto-exposure failure mode (Day 4) — and track-ID
stability during lateral motion.

**Protocol:** one subject (Pranav), five sequential 20 s phases, positions
relative to the robot camera's axis. Phase transitions are cued by the
robot itself (double antenna blink), so the subject needs no screen:

1. `2m` — stand ~2 m away, on axis, normal room lighting
2. `1m` — stand ~1 m away
3. `3-4m` — stand ~3–4 m away
4. `near` — < 0.5 m (the Day-4 AE-trap position; failure expected)
5. `walk` — walk slowly across the field of view, one pass each way

**Measures per phase:** processed frames, frames with ≥1 confirmed track
(detection rate), distinct track IDs (walk phase ideal = 1), mean track
confidence.

**Ground truth & bounds:** subject presence per phase is human-timed (the
subject follows blink cues), so phase boundaries are ±2 s; n = 1 subject,
1 session, 1 room, fixed head pose, auto-exposure. Detection rate here is a
CHARACTERIZATION under these conditions, not a general accuracy claim.

**Artifacts:** `results-out/day9_distance_protocol.json` + the concurrent
detector bench run.

**v2 amendment (same day):** v1's run produced all-zero rates because the
subject cannot know where the camera looks — every position was outside the
FOV (snapshot-verified). v2 adds (a) a `find_view` preamble phase and (b) a
live visibility indicator: antennas held half-raised while a person is
currently tracked, dropped when not, so the subject self-positions into
view; positions are then taken along the camera's actual axis. Distances
remain subject-judged (±0.5 m). Room lights ON (v1 ran at frame brightness
~48/255 — dim). v1's zeros are kept as the record of the protocol flaw, not
quoted as detection performance.

## P2 (2026-08-23) — wave-gesture hit rate + false positives

**What it measures:** hit rate and false-positive count of the wave
detector (YOLO11n-pose keypoints → oscillation logic, gesture.py) under
live conditions.

**Protocol:** one subject at ~1.5–2 m (P1's reliable zone), lights on.
20 deliberate waves of ~2 s each, separated by ≥4 s: the first 10 with the
right hand, the next 10 with the left. Between waves the subject performs
natural distractor motions (reach, point, adjust hair, walk a step) —
false-positive bait. **Live feedback:** the robot flicks its antennas once
per WAVE_DETECTED event, so the subject counts hits and false alarms in
real time (Day-9 lesson: close the human's loop).

**Measures:** events logged with timestamps; subject reports (a) waves
performed (target 20), (b) flicks observed during/immediately after a wave
(hits), (c) flicks while NOT waving (false positives). Hit rate = b/20.

**Ground truth & bounds:** subject-reported and subject-paced (±1 count
honesty band); n = 1 subject, 1 session, 1 room, one distance band. A
characterization of the borrowed-prior thresholds in gesture.py, not a
general accuracy claim; the thresholds' evidence notes point here.

**Known algorithmic property (not a defect):** detection lags wave onset by
~1 wave period by construction; P2 measures recognition, not latency —
latency endpoints belong to the reflex SLO (spec pin #3, Day 12).
