"""Reflex engine (blueprint §12, plan Day 11): deterministic event→action.

No model in this path — the two-plane rule's first testable embodiment. All
motion goes through ReachyController (hard invariant #1: the envelope
applies to every command this engine emits).

Mappings (iteration 7):
  WAVE_DETECTED        → antenna wave-back (scripted flutter, blocks ~0.9 s)
  PERSON_TRACK_UPDATED → gaze: per-event proportional nudges toward the
                         face (v1 semantics, live-judged good), streamed as
                         a WORLD-frame head pose; the body lazily slews
                         toward the gaze yaw as a decoupled slow channel —
                         the daemon's IK keeps the gaze glued while the
                         body squares up (frame fact in the header)
  (all tracks gone)    → neutral after GRACE_S

The proxy half of the reflex-latency SLO (spec Addendum B): for every
WAVE_DETECTED, latency = first motor dispatch wall-time − event.t_unix
(same host, same wall clock). Truth half is Day 12's external instrument.
"""

import time

from embodiedlens.reachy.interface import ANTENNA_REST

# Day-11 design v7 = iteration 1 (live-judged "works good") + lazy body
# follow. The iteration history, each closed by a live verdict (worklog):
#   v1 proportional set_target, head-only, deadband  → "works good"
#   v2 threshold body-follow                          → "not fluid"
#   v3 gaze redistribution (event-ratcheted)          → limit cycle (run_0030)
#   v4 vendor geometry via throttled goto arcs        → "much worse" (saccade gaps)
#   v5 vendor targets + 50 Hz stream + body follow    → "moves a lot" (never rests)
#   v6 v5 + lock-state machine                        → "opposite direction"
#   v7 v1 + decoupled lazy body follow                → (awaiting live verdict)
#
# FRAME FACT (read from the installed daemon source, 2026-08-25 —
# reachy_mini/kinematics/analytical_kinematics.py: ik(pose, body_yaw)
# solves the NECK joints given the body yaw; fk returns T_world_platform):
# the commanded head pose is WORLD-frame. Body yaw only changes how the
# neck reaches it — moving the body NEVER moves the gaze; the daemon's IK
# re-solves the neck under it. Consequences:
#   * v3/v6 failed because they redistributed yaw as if head pose were
#     body-relative — in world frames that physically swings the gaze by
#     the transferred amount (the recorded limit cycle / opposite lurch).
#   * v1's body never moved because our yaw commands stayed inside the
#     neck's 65° relative reach, so the solver never needed the body.
#   * body follow needs NO vision and NO frame-alignment: cmd_yaw IS the
#     gaze; the body slews toward it as a slow, decoupled channel.
FACE_FALLBACK_FRAC = 0.15   # face ≈ this fraction down the bbox (no nose)
NOSE_TARGET_CY = 0.45       # keep the face slightly above frame center
YAW_SIGN = +1               # verified live (v1 tracked correctly)
K_YAW = 0.30
K_PITCH = 0.20
MAX_HEAD_STEP = 0.05        # keeps per-event nudges smooth
ORIENT_YAW_LIMIT = 1.2      # WORLD gaze yaw — past neck-only reach (65°)
                            # now that the body extends it; the envelope
                            # owns the neck-delta safety during the lag
ORIENT_PITCH_LIMIT = 0.30
DEADBAND = 0.04             # inside this: no head commands — the "lock"
KEEPALIVE_S = 0.3           # while locked, send a HOLD this often: renews
                            # the arbiter lease with ZERO motor traffic.
                            # (Amendment 2026-08-28 A2 — the original
                            # same-pose set_target re-send was NOT harmless:
                            # head pose has no daemon-side dedupe, every
                            # re-send re-armed IK and rang the loose right
                            # antenna gearbox at ~13 Hz, finding F5.)
GRACE_S = 2.0
BODY_FOLLOW_DEADBAND = 0.08  # body ignores gaze offsets smaller than this
BODY_MAX_STEP = 0.02        # per event ≈ 0.3 rad/s at tracker rate — a
                            # relaxed swivel; the head leads at 2.5× this


def _clamp(v: float, lim: float) -> float:
    return max(-lim, min(lim, v))


class ReflexEngine:
    def __init__(self, controller, on_latency=None, on_orient=None):
        self._c = controller
        self._on_latency = on_latency  # callback(ms) for bench/telemetry
        self._on_orient = on_orient    # callback(dict) — gaze timeseries
        self._last_seen = None
        self._at_neutral = True
        self.wave_latencies_ms: list[float] = []
        self.cmd_yaw = 0.0   # commanded WORLD gaze (v1 semantics; see header)
        self.cmd_pitch = 0.0
        self.cmd_body = 0.0  # body lazily follows cmd_yaw, never leads
        self._last_cmd_t = time.monotonic()  # locked-state lease keepalive

    # -- event handling ------------------------------------------------------

    def handle(self, event) -> str | None:
        """Process one event; returns an action label or None."""
        if event.type == "WAVE_DETECTED":
            return self._wave_back(event)
        if event.type == "PERSON_TRACK_UPDATED":
            return self._orient(event)
        return None

    def _wave_back(self, event) -> str:
        t_dispatch = time.time()
        # flutter: two quick both-antenna cycles, visibly different from a
        # single flick (session feedback) and from the visibility indicator.
        # The gesture blocks ~0.9 s > the 600 ms lease TTL, so each beat
        # also HOLDs HEAD/BODY — the slice-B session's lease timeline shows
        # an idle contender stealing the head mid-gesture without this
        # (Amendment 2026-08-28, finding F1).
        self._c.set_antennas(1.0, 1.0, duration=0.15)
        latency_ms = (t_dispatch - event.t_unix) * 1e3
        self.wave_latencies_ms.append(latency_ms)
        if self._on_latency:
            self._on_latency(latency_ms)
        self._c.hold(["HEAD", "BODY"])
        self._c._sleep(0.22)
        self._c.set_antennas(-0.4, -0.4, duration=0.15)
        self._c.hold(["HEAD", "BODY"])
        self._c._sleep(0.22)
        self._c.set_antennas(1.0, 1.0, duration=0.15)
        self._c.hold(["HEAD", "BODY"])
        self._c._sleep(0.22)
        self._c.set_antennas(*ANTENNA_REST, duration=0.2)  # rest, not 0:
        # vertical is the backlash-oscillation point (KB; vendor INIT ±10°)
        return "wave_back"

    def _orient(self, event) -> str | None:
        """v1 semantics: per-event proportional nudge toward the face; NO
        commands inside the deadband (that stillness is the lock)."""
        tracks = event.payload.get("tracks") or []
        if not tracks:
            return None
        self._last_seen = time.monotonic()
        self._at_neutral = False
        best = max(tracks, key=lambda t: t.get("conf", 0.0))
        nose = best.get("nose")
        if nose:
            tx, ty = nose[0], nose[1]
        else:
            x1, y1, x2, y2 = best["bbox"]
            tx = (x1 + x2) / 2.0
            ty = y1 + FACE_FALLBACK_FRAC * (y2 - y1)
        err_x = 0.5 - tx                 # + when face is image-left
        err_y = ty - NOSE_TARGET_CY      # + when face is low in frame
        locked = abs(err_x) < DEADBAND and abs(err_y) < DEADBAND
        if not locked:
            self.cmd_yaw = _clamp(
                self.cmd_yaw + _clamp(YAW_SIGN * K_YAW * err_x, MAX_HEAD_STEP),
                ORIENT_YAW_LIMIT)
            self.cmd_pitch = _clamp(
                self.cmd_pitch + _clamp(K_PITCH * err_y, MAX_HEAD_STEP),
                ORIENT_PITCH_LIMIT)
        # body follow: slew toward the world gaze. World-frame head pose
        # means this never disturbs where the head points (see header), so
        # it runs even while the gaze is locked — the visible behavior is
        # the body squaring up under a glued gaze.
        gap = self.cmd_yaw - self.cmd_body
        following = abs(gap) > BODY_FOLLOW_DEADBAND
        if following:
            self.cmd_body += _clamp(gap, BODY_MAX_STEP)
        if locked and not following:
            now = time.monotonic()
            if now - self._last_cmd_t < KEEPALIVE_S:
                return None  # settled everywhere: statue
            self._last_cmd_t = now
            self._c.hold(["HEAD", "BODY"])  # lease renewal, zero motor
            return "hold"                   # traffic (A2/F5)
        self._last_cmd_t = time.monotonic()
        self._c.set_target(head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                                      "pitch": self.cmd_pitch,
                                      "yaw": self.cmd_yaw},
                           body_yaw=self.cmd_body)
        if self._on_orient:
            self._on_orient({"yaw": round(self.cmd_yaw, 4),
                             "pitch": round(self.cmd_pitch, 4),
                             "body": round(self.cmd_body, 4),
                             "err_x": round(err_x, 4)})
        return "orient" if not locked else "follow"

    def reseed(self, pose: dict) -> None:
        """Re-seed command state from a lease grant's MEASURED pose (spec
        2026-08-27 decision 8: resume from reality, not recollection — a
        preempted-then-regranted engine holding stale integrator state
        would snap the head on its first command)."""
        head = pose.get("head_pose") or {}
        self.cmd_yaw = _clamp(float(head.get("yaw", 0.0)), ORIENT_YAW_LIMIT)
        self.cmd_pitch = _clamp(float(head.get("pitch", 0.0)),
                                ORIENT_PITCH_LIMIT)
        self.cmd_body = float(pose.get("body_yaw", 0.0))

    # -- housekeeping --------------------------------------------------------

    def tick(self, now: float | None = None) -> str | None:
        """Call periodically: returns 'neutral' when the grace expires."""
        now = time.monotonic() if now is None else now
        if (not self._at_neutral and self._last_seen is not None
                and now - self._last_seen > GRACE_S):
            self._at_neutral = True
            self.cmd_yaw = self.cmd_pitch = self.cmd_body = 0.0
            self._c.neutral_pose()
            return "neutral"
        return None
