"""Day 5: command→ack latency — the first frozen motor-path number.

100 tiny alternating antenna gotos (±0.03 rad, 0.2 s moves, 0.4 s apart)
through RealReachyController; goto_ack = REST round-trip until the daemon
returns the move uuid. state_read interleaved for the same session.
"""

import time

from embodiedlens.reachy import RealReachyController
from embodiedlens.tracing import Bench


def main() -> None:
    c = RealReachyController()
    cfg = {"workload": "day5-goto-ack",
           "n": 100,
           "move": "antennas ±0.03 rad, 0.2 s duration, 0.4 s spacing",
           "controller": "RealReachyController (REST, localhost)"}
    with Bench(config=cfg) as b:
        for i in range(100):
            a = 0.03 if i % 2 == 0 else -0.03
            with b.stage("goto_ack"):
                c.goto(antennas=(a, -a), duration=0.2)
            with b.stage("state_read"):
                c.get_state()
            b.count("gotos")
            time.sleep(0.4)
        for i in range(100):  # set_target streaming-path latency (50 Hz pace)
            a = 0.02 if i % 2 == 0 else -0.02
            with b.stage("set_target"):
                c.set_target(antennas=(a, -a))
            b.count("set_targets")
            time.sleep(0.02)
        c.neutral_pose(duration=0.5)
        time.sleep(0.6)


if __name__ == "__main__":
    main()
