"""F5 probe 3: does a GENTLER wave-back ending (0.45 s final goto to rest
vs the current 0.2 s) leave the servos settled instead of hunting?

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day13/flutter_probe3.py'
"""

import os
import statistics as st
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.reachy import RealReachyController  # noqa: E402
from embodiedlens.reachy.interface import ANTENNA_REST  # noqa: E402
from embodiedlens.tracing import Bench  # noqa: E402
from embodiedlens.tracing.poller import StatePoller  # noqa: E402


def wave(c, end_duration):
    c.set_antennas(1.0, 1.0, duration=0.15); time.sleep(0.22)
    c.set_antennas(-0.4, -0.4, duration=0.15); time.sleep(0.22)
    c.set_antennas(1.0, 1.0, duration=0.15); time.sleep(0.22)
    c.set_antennas(*ANTENNA_REST, duration=end_duration)
    time.sleep(end_duration + 0.3)


def watch(c, run_dir, name, seconds=20):
    p = StatePoller(c, run_dir, hz=50.0, filename=f"state_{name}.csv")
    p.start(); time.sleep(seconds); p.stop()
    import csv as _csv
    rows = list(_csv.DictReader(open(os.path.join(run_dir,
                                                  f"state_{name}.csv"))))
    line = f"{name:14s}"
    hunts = {}
    for k in ("ant_l", "ant_r"):
        v = [float(r[k]) for r in rows]
        mean = st.mean(v); d = [x - mean for x in v]
        zc = sum(1 for a, b in zip(d, d[1:]) if a * b < 0)
        dur = float(rows[-1]["t_mono"]) - float(rows[0]["t_mono"])
        hunts[k] = zc / dur
        line += (f"  {k} sd={st.pstdev(v):.5f} zc/s={zc / dur:5.1f}")
    print(line, flush=True)
    return hunts


def main() -> None:
    c = RealReachyController()
    assert c.get_state().control_mode == "enabled", "run head_up.py first"
    with Bench(config={"workload": "day13-flutter-probe3",
                       "theory": "gentle gesture ending leaves no hunt"}) as b:
        for trial in range(1, 4):
            wave(c, end_duration=0.2)     # CURRENT ending
            watch(c, b.run_dir, f"fast{trial}")
            wave(c, end_duration=0.45)    # GENTLE ending
            watch(c, b.run_dir, f"gentle{trial}")


if __name__ == "__main__":
    main()
