"""F5b rig verify (plan slice C): N synthetic waves through the FULL
arbiter+reflex stack; the AntennaSettle watch windows judge each gesture
and re-roll hunters. PASS = no residual hunt survives a settle cycle.

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day13/settle_verify.py'

Robot AWAKE (head_up.py). No camera/detector: this script owns the
"perception" channel and publishes synthetic WAVE_DETECTED events (the
day-12 smoke pattern) — the antennas physically flutter, the settle
logic runs against real servo behavior.
"""

import json
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.events import Event  # noqa: E402
from embodiedlens.events.bus import EventPublisher  # noqa: E402

N_WAVES = 8
SPACING_S = 14.0  # wave (~1.1 s) + watch (1.8 s) + room for a FULL 4-retry
                  # chain (~12 s worst case) so chains complete uninterrupted


def main() -> None:
    py = sys.executable
    arb = subprocess.Popen([py, "-m", "embodiedlens.arbiter",
                            "--seconds", "300", "--bench"],
                           stdout=subprocess.DEVNULL,
                           stderr=open("/tmp/arb_settle_stderr.log", "w"))
    reflex = subprocess.Popen([py, "-m", "embodiedlens.reflex",
                               "--seconds", "300", "--bench"],
                              stderr=open("/tmp/reflex_settle_stderr.log",
                                          "w"))
    pub = EventPublisher("perception")
    try:
        time.sleep(8)  # daemon-await + neutral + sync flick settle
        for i in range(N_WAVES):
            pub.publish(Event(type="WAVE_DETECTED", source="synthetic",
                              payload={"track_id": 1, "side": "right",
                                       "t_frame": time.monotonic()}))
            print(f"wave {i + 1}/{N_WAVES}", flush=True)
            time.sleep(SPACING_S)
        time.sleep(4)  # let the last watch window close
    finally:
        pub.close()
        reflex.send_signal(signal.SIGINT)
        try:
            reflex.wait(timeout=15)
        except subprocess.TimeoutExpired:
            reflex.kill()
        arb.terminate()
    # newest reflex run dir carries the SETTLE events
    runs = sorted(os.listdir("results-out"))
    for run in reversed(runs):
        p = os.path.join("results-out", run, "events.jsonl")
        cfg = os.path.join("results-out", run, "config.json")
        if not os.path.exists(p):
            continue
        if "reflex" not in open(cfg).read():
            continue
        settles = [json.loads(l)["payload"] for l in open(p)
                   if '"SETTLE"' in l]
        actions = [s["action"] for s in settles]
        print(f"\nrun {run}: {len(settles)} settle windows -> {actions}")
        rerolls = actions.count("reroll")
        gave_up = actions.count("gave_up")
        print(f"rerolls: {rerolls}, gave_up: {gave_up}, "
              f"clear: {actions.count('clear')}, "
              f"insufficient: {actions.count('insufficient')}")
        print("VERDICT:", "PASS — every hunt was settled" if gave_up == 0
              else f"ATTENTION — {gave_up} gesture(s) still hunting after "
                   f"max retries (tune thresholds/retries)", flush=True)
        return
    print("no reflex run found in results-out", flush=True)


if __name__ == "__main__":
    main()
