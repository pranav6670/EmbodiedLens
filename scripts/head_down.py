"""End-of-day: put Reachy to sleep — SELF-SERVE, run when done for the day:

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/head_down.py'

Plays the vendor go-to-sleep choreography: routes through the init pose if
the head is far from it, folds the head down (pitch ~+24 deg, lowered
~44 mm), tucks the antennas, then the motors go LIMP — like a fresh boot,
safe to leave or power off. Cancels any leftover moves first (a running
reflex session would fight the sleep pose — stop those sessions before
running this). Done is judged on the measured pose printed at the end.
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
    c.goto_sleep()
    time.sleep(8.0)  # choreography worst case ~5.2 s + limp settle
    s = c.get_state()
    pitch = s.head_pose.get("pitch", 0.0)
    z = s.head_pose.get("z", 0.0)
    # vendor SLEEP_HEAD_POSE: pitch +0.43 rad, z -0.044 m (abstract.py)
    down = pitch > 0.25 and z < -0.02
    print(f"measured: pitch {pitch:+.3f} rad, z {z:+.4f} m, "
          f"control_mode {s.control_mode}")
    print("head is DOWN, motors limp — good night" if down else
          "WARNING: head does not read as down — check the robot")


if __name__ == "__main__":
    main()
