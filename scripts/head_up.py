"""Start-of-day: wake Reachy up — SELF-SERVE, run any time:

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/head_up.py'

Plays the vendor wake-up choreography (head rises to the init pose, a
sound, a little roll flourish). Cancels any leftover moves first. Done is
judged on the measured pose printed at the end, not on the request
succeeding.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from embodiedlens.reachy import RealReachyController  # noqa: E402


def await_daemon(c: RealReachyController, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    while True:
        try:
            c.get_state()
            return
        except Exception as e:
            if time.monotonic() > deadline:
                raise SystemExit(f"daemon not ready after {timeout_s}s: {e}")
            time.sleep(1.0)


def main() -> None:
    c = RealReachyController()
    await_daemon(c)
    cancelled = c.stop()
    if cancelled:
        print(f"cancelled {cancelled} leftover move(s)")
    s = c.get_state()
    if s.control_mode != "enabled":
        # HOLD-IN-PLACE ENABLE (hard invariant #2, earned 2026-08-26 by a
        # live jerk): sleep leaves motors limp with a possibly-stale
        # control target — enabling torque against it snaps the head.
        # Align the target to the MEASURED pose first, so torque-on holds
        # position; only then play the interpolated wake. (The wake play
        # is also silently ignored while motors are disabled — the same
        # incident's second finding.)
        hp = s.head_pose
        c.set_target(head_pose={k: hp.get(k, 0.0) for k in
                                ("x", "y", "z", "roll", "pitch", "yaw")},
                     body_yaw=s.body_yaw)
        # Pollen's canonical safe-enable (skills/safe-torque.md, in the KB):
        # a FULL disable before enable resolves the mixed-motor-state edge
        # case (some motors on, some off after a wedge). No-op when
        # already fully disabled.
        c.set_motor_mode("disabled")
        time.sleep(0.2)
        c.set_motor_mode("enabled")
        time.sleep(0.5)
        mode = c.get_state().control_mode
        if mode != "enabled":
            raise SystemExit(f"motors did not enable (mode={mode}) — "
                             "check robot power/USB, then "
                             "sudo systemctl restart reachy-mini-daemon")
    c.wake_up()
    time.sleep(5.0)  # choreography: goto init (+ flourish), ~2-4 s
    s = c.get_state()
    pitch = s.head_pose.get("pitch", 0.0)
    z = s.head_pose.get("z", 0.0)
    up = abs(pitch) < 0.15 and abs(z) < 0.02
    print(f"measured: pitch {pitch:+.3f} rad, z {z:+.4f} m, "
          f"control_mode {s.control_mode}")
    print("head is UP — good morning" if up else
          "WARNING: head does not read as up — check the robot")


if __name__ == "__main__":
    main()
