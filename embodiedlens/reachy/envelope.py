"""Workspace envelope: clamp commanded poses into Reachy Mini's documented
safe limits.

Source of the constants: Pollen's core-concept.md ("Safety Limits",
retrieved 2026-08-23) — head pitch/roll ±40°, head yaw ±180°, body yaw
±160°, and max 65° difference between head yaw and body yaw. The official
SDK clamps client-side; our REST path bypasses the SDK, so we mirror the
clamping here (motivated by a real head-body contact during the Day-5
teleop run at a large head-body yaw delta). Invalidated by: Pollen revising
the limits, or observed contact within them — either updates this file and
its evidence note.

Policy: the COMMANDED axis is clamped to the closest valid value (matching
the documented SDK behavior); for the yaw-delta rule, whichever yaw is being
commanded gets pulled toward the other. This is interim safety — Day 13's
arbitration/safety layer owns policy on top of it.
"""

import math

HEAD_PITCH_ROLL_LIMIT = math.radians(40.0)
HEAD_YAW_LIMIT = math.radians(180.0)
BODY_YAW_LIMIT = math.radians(160.0)
YAW_DELTA_LIMIT = math.radians(65.0)


def _clamp(v: float, lim: float) -> float:
    return max(-lim, min(lim, v))


def clamp_command(head_pose: dict | None, body_yaw: float | None, *,
                  fallback_head_yaw: float, fallback_body_yaw: float):
    """Clamp a motion command into the documented envelope.

    fallback_*_yaw supply the axis NOT being commanded (last known value)
    so the yaw-delta rule can be evaluated. Returns
    (head_pose, body_yaw, reasons) — clamped copies and a list of
    human-readable clamp reasons (empty when nothing was clamped).
    """
    reasons: list[str] = []
    out_pose = None
    if head_pose is not None:
        out_pose = dict(head_pose)
        for axis in ("pitch", "roll"):
            if axis in out_pose:
                c = _clamp(float(out_pose[axis]), HEAD_PITCH_ROLL_LIMIT)
                if c != float(out_pose[axis]):
                    reasons.append(f"head {axis} {out_pose[axis]:+.3f} -> {c:+.3f}")
                out_pose[axis] = c
        if "yaw" in out_pose:
            c = _clamp(float(out_pose["yaw"]), HEAD_YAW_LIMIT)
            if c != float(out_pose["yaw"]):
                reasons.append(f"head yaw {out_pose['yaw']:+.3f} -> {c:+.3f}")
            out_pose["yaw"] = c

    out_body = None
    if body_yaw is not None:
        out_body = _clamp(float(body_yaw), BODY_YAW_LIMIT)
        if out_body != float(body_yaw):
            reasons.append(f"body yaw {body_yaw:+.3f} -> {out_body:+.3f}")

    # Yaw-delta rule: |head_yaw - body_yaw| <= 65° at all times.
    head_yaw = out_pose["yaw"] if (out_pose and "yaw" in out_pose) else fallback_head_yaw
    body = out_body if out_body is not None else fallback_body_yaw
    delta = head_yaw - body
    if abs(delta) > YAW_DELTA_LIMIT:
        excess = delta - math.copysign(YAW_DELTA_LIMIT, delta)
        if out_pose is not None and "yaw" in out_pose:
            out_pose["yaw"] = head_yaw - excess
            reasons.append(f"yaw delta {math.degrees(abs(delta)):.0f}deg > 65deg: "
                           f"head yaw -> {out_pose['yaw']:+.3f}")
        elif out_body is not None:
            out_body = out_body + excess
            reasons.append(f"yaw delta {math.degrees(abs(delta)):.0f}deg > 65deg: "
                           f"body yaw -> {out_body:+.3f}")
        # neither yaw commanded: nothing to clamp in THIS command
    return out_pose, out_body, reasons
