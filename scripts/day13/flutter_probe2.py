"""F5 follow-up probe (the A/B falsified the IK-re-arm theory): does
ANTENNA MOTION itself leave a servo hunting afterward?

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day13/flutter_probe2.py'

Robot AWAKE. Phases, poller at 50 Hz throughout each:
  Q1  quiet 15 s                                (post-boot baseline)
  W   one wave-back flutter (the session's exact antenna gotos), ~1.1 s
  Q2  quiet 25 s                                (hunt persists?)
  L   OUR-left antenna only, +0.3 rad excursion and back (goto)
  Q3  quiet 20 s — ALSO: which PARSED channel moved during L is the
      software loopback half of the channel-order question (physical
      identity still needs eyes at the robot)
"""

import json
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


def quiet(c, run_dir, name, seconds):
    p = StatePoller(c, run_dir, hz=50.0, filename=f"state_{name}.csv")
    p.start()
    time.sleep(seconds)
    p.stop()
    import csv as _csv
    rows = list(_csv.DictReader(open(os.path.join(run_dir,
                                                  f"state_{name}.csv"))))
    out = {"phase": name, "samples": len(rows)}
    for k in ("ant_l", "ant_r"):
        v = [float(r[k]) for r in rows]
        mean = st.mean(v)
        d = [x - mean for x in v]
        zc = sum(1 for a, b in zip(d, d[1:]) if a * b < 0)
        dur = float(rows[-1]["t_mono"]) - float(rows[0]["t_mono"])
        out[k] = {"mean": round(mean, 4), "sd": round(st.pstdev(v), 5),
                  "zc_per_s": round(zc / dur, 1)}
    print(f"{name:3s} ant_l mean={out['ant_l']['mean']:+.4f} "
          f"sd={out['ant_l']['sd']:.5f} zc/s={out['ant_l']['zc_per_s']:5.1f}"
          f"   ant_r mean={out['ant_r']['mean']:+.4f} "
          f"sd={out['ant_r']['sd']:.5f} zc/s={out['ant_r']['zc_per_s']:5.1f}",
          flush=True)
    return out


def main() -> None:
    c = RealReachyController()
    s = c.get_state()
    assert s.control_mode == "enabled", "run head_up.py first"
    results = []
    with Bench(config={"workload": "day13-flutter-probe2",
                       "theory": "antenna motion leaves a servo hunting"}) as b:
        results.append(quiet(c, b.run_dir, "Q1", 15))
        # W — the session's exact wave-back antenna sequence
        c.set_antennas(1.0, 1.0, duration=0.15); time.sleep(0.22)
        c.set_antennas(-0.4, -0.4, duration=0.15); time.sleep(0.22)
        c.set_antennas(1.0, 1.0, duration=0.15); time.sleep(0.22)
        c.set_antennas(*ANTENNA_REST, duration=0.2); time.sleep(0.5)
        results.append(quiet(c, b.run_dir, "Q2", 25))
        # L — one-sided move, OUR left index, for the loopback half
        c.set_antennas(ANTENNA_REST[0] + 0.3, ANTENNA_REST[1], duration=0.4)
        time.sleep(0.8)
        p = StatePoller(c, b.run_dir, hz=50.0, filename="state_L.csv")
        p.start()
        c.set_antennas(*ANTENNA_REST, duration=0.4)
        time.sleep(1.0)
        p.stop()
        import csv as _csv
        rows = list(_csv.DictReader(open(os.path.join(b.run_dir,
                                                      "state_L.csv"))))
        span = {k: round(max(float(r[k]) for r in rows)
                         - min(float(r[k]) for r in rows), 4)
                for k in ("ant_l", "ant_r")}
        print(f"L   one-sided move on OUR-left index -> parsed spans: "
              f"ant_l {span['ant_l']} rad, ant_r {span['ant_r']} rad "
              f"(the moving parsed channel is the one we call LEFT)",
              flush=True)
        results.append({"phase": "L", "spans": span})
        results.append(quiet(c, b.run_dir, "Q3", 20))
        b.event("FLUTTER_PROBE2", {"phases": results})
        with open(os.path.join(b.run_dir, "flutter_probe2.json"), "w") as f:
            json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
