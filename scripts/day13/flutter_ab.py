"""Amendment 2026-08-28, adversarial item 16 — flutter mechanism A/B.

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day13/flutter_ab.py'

Robot must be AWAKE (scripts/head_up.py). Theory under test (F5): every
head set_target — even a byte-identical re-send — re-arms daemon IK (head
pose has no dedupe; body_yaw does) and the solver jitter rings the loose
right antenna gearbox. Direct-controller script (no arbiter needed): the
A arm reproduces the OLD keepalive's traffic; the B arm is the amended
keepalive's motor silence (a `hold` produces zero motor traffic by
construction).

Phases (one Bench artifact; 50 Hz poller throughout each):
  Q1  quiet 20 s                      — baseline: expect antenna still
  A1  IDENTICAL head pose @ 3.3 Hz, 20 s (old keepalive cadence)
  A2  IDENTICAL head pose @ 20 Hz, 20 s  (tracking-stream cadence)
  Q2  quiet 20 s                      — recovery: expect still again
Prediction: flutter (ant_r zc-rate + sd up) in A1/A2 ONLY. If Q phases
flutter or A phases don't, the mechanism theory is FALSIFIED — either
way the result is recorded (spec: evidence, not vibes).

Verdict math matches the session analysis: per-phase sd + zero-crossing
rate of ant_l/ant_r around their phase mean.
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
from embodiedlens.tracing import Bench  # noqa: E402
from embodiedlens.tracing.poller import StatePoller  # noqa: E402

PHASE_S = 20.0
FLUTTER_ZC_PER_S = 5.0   # session-measured flutter was ~27 zc/s; quiet ~0


def measure_phase(c, run_dir, name: str, hz: float | None,
                  pose: dict | None, body: float | None) -> dict:
    poller = StatePoller(c, run_dir, hz=50.0,
                         filename=f"state_{name}.csv")
    poller.start()
    t_end = time.time() + PHASE_S
    sends = 0
    if hz is None:
        time.sleep(PHASE_S)
    else:
        period = 1.0 / hz
        while time.time() < t_end:
            c.set_target(head_pose=pose, body_yaw=body)  # IDENTICAL each call
            sends += 1
            time.sleep(period)
    poller.stop()
    # analyze this phase's csv
    import csv as _csv
    rows = list(_csv.DictReader(open(os.path.join(run_dir,
                                                  f"state_{name}.csv"))))
    out = {"phase": name, "hz": hz, "sends": sends, "samples": len(rows)}
    for k in ("ant_l", "ant_r"):
        v = [float(r[k]) for r in rows]
        mean = st.mean(v)
        d = [x - mean for x in v]
        zc = sum(1 for a, b in zip(d, d[1:]) if a * b < 0)
        dur = float(rows[-1]["t_mono"]) - float(rows[0]["t_mono"])
        out[k] = {"sd": round(st.pstdev(v), 5),
                  "zc_per_s": round(zc / dur, 1),
                  "range": [round(min(v), 4), round(max(v), 4)]}
    print(f"{name:3s} hz={hz or 0:5.1f} sends={sends:4d}  "
          f"ant_r sd={out['ant_r']['sd']:.5f} zc/s={out['ant_r']['zc_per_s']:5.1f}  "
          f"ant_l sd={out['ant_l']['sd']:.5f} zc/s={out['ant_l']['zc_per_s']:5.1f}",
          flush=True)
    return out


def main() -> None:
    c = RealReachyController()
    s = c.get_state()
    assert s.control_mode == "enabled", (
        f"robot not awake (control_mode={s.control_mode}) — run head_up.py")
    # park at neutral so the "identical pose" is a known, envelope-safe one
    c.neutral_pose(duration=1.0)
    time.sleep(1.5)
    s = c.get_state()
    pose = {k: float(v) for k, v in s.head_pose.items()}
    body = float(s.body_yaw)
    print(f"frozen test pose: yaw={pose.get('yaw'):.4f} "
          f"pitch={pose.get('pitch'):.4f} body={body:.4f}", flush=True)
    results = []
    with Bench(config={"workload": "day13-flutter-ab",
                       "spec": "2026-08-27 amendment item 16",
                       "phase_s": PHASE_S}) as b:
        results.append(measure_phase(c, b.run_dir, "Q1", None, None, None))
        results.append(measure_phase(c, b.run_dir, "A1", 3.3, pose, body))
        results.append(measure_phase(c, b.run_dir, "A2", 20.0, pose, body))
        results.append(measure_phase(c, b.run_dir, "Q2", None, None, None))
        b.event("FLUTTER_AB", {"phases": results})
        with open(os.path.join(b.run_dir, "flutter_ab.json"), "w") as f:
            json.dump(results, f, indent=1)
    quiet_ok = all(r["ant_r"]["zc_per_s"] < FLUTTER_ZC_PER_S
                   for r in results if r["phase"].startswith("Q"))
    stream_flutters = all(r["ant_r"]["zc_per_s"] >= FLUTTER_ZC_PER_S
                          for r in results if r["phase"].startswith("A"))
    if quiet_ok and stream_flutters:
        print("VERDICT: mechanism CONFIRMED — identical-pose streaming "
              "flutters, silence does not (hold-based keepalive fixes F5)",
              flush=True)
    elif quiet_ok and not stream_flutters:
        print("VERDICT: theory FALSIFIED — streaming did NOT reproduce the "
              "flutter; F5 reopens with this artifact as evidence", flush=True)
    else:
        print("VERDICT: INCONCLUSIVE — quiet phases not still (external "
              "disturbance? robot bumped?); re-run", flush=True)


if __name__ == "__main__":
    main()
