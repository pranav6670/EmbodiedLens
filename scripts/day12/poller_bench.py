"""Day 12a gate: measure the StatePoller before the truth session trusts it.

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day12/poller_bench.py'

Robot must be AWAKE (scripts/head_up.py). Four phases, one Bench artifact:
  A  per-read cost: 200 timed get_state calls          -> stage state_read
  B  sustained poller, 30 s at target 50 Hz            -> POLLER event
  C  set_target latency alone, 20 Hz for 20 s          -> stage set_target_alone
  D  set_target latency WITH poller running (the
     disturbance check: same FastAPI server serves both) -> stage set_target_with_poller
Head wiggle in C/D is +/-0.02 rad yaw around neutral — envelope on.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.reachy import RealReachyController  # noqa: E402
from embodiedlens.tracing import Bench  # noqa: E402
from embodiedlens.tracing.poller import StatePoller  # noqa: E402


def set_target_phase(c: RealReachyController, b: Bench, stage: str,
                     seconds: float = 20.0, hz: float = 20.0) -> None:
    period, phase, t_end = 1.0 / hz, 1, time.time() + seconds
    while time.time() < t_end:
        t0 = time.perf_counter()
        c.set_target(head_pose={"x": 0, "y": 0, "z": 0, "roll": 0,
                                "pitch": 0, "yaw": 0.02 * phase})
        b.record(stage, (time.perf_counter() - t0) * 1e3)
        phase = -phase
        time.sleep(period)


def main() -> None:
    c = RealReachyController()
    s = c.get_state()
    assert s.control_mode == "enabled", (
        f"robot not awake (control_mode={s.control_mode}) — run head_up.py")
    c.neutral_pose(duration=1.0)
    time.sleep(1.3)
    with Bench(config={"workload": "day12a-poller-bench",
                       "phases": "read-cost, sustained-50hz, set_target "
                                 "alone vs with-poller"}) as b:
        # A — per-read cost
        for _ in range(200):
            t0 = time.perf_counter()
            c.get_state()
            b.record("state_read", (time.perf_counter() - t0) * 1e3)
        # B — sustained poller
        p = StatePoller(c, b.run_dir, hz=50.0)
        p.start()
        time.sleep(30.0)
        p.stop()
        b.event("POLLER", {"target_hz": 50.0, "samples": p.samples,
                           "errors": p.errors,
                           "achieved_hz": round(p.achieved_hz() or 0.0, 2)})
        print(f"sustained: {p.samples} samples, "
              f"{p.achieved_hz():.1f} Hz achieved, {p.errors} errors",
              flush=True)
        # C — set_target alone
        set_target_phase(c, b, "set_target_alone")
        # D — set_target with poller (fresh CSV name to keep B's data)
        p2 = StatePoller(c, b.run_dir, hz=50.0,
                         filename="state_fast_phase_d.csv")
        p2.start()
        set_target_phase(c, b, "set_target_with_poller")
        p2.stop()
        b.event("POLLER_D", {"achieved_hz": round(p2.achieved_hz() or 0.0, 2),
                             "errors": p2.errors})
    c.neutral_pose()
    time.sleep(1.2)


if __name__ == "__main__":
    main()
