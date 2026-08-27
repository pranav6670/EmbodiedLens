"""Day 10, protocol P2: wave hit-rate session — SELF-SERVE (run it whenever
you want, from any terminal):

    ssh -t embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/day10/wave_session.py'

Starts capture + pose detector itself. Robot language during the session:
  antennas HALF-RAISED = you are in view (position until they rise)
  single FLICK        = a wave was just registered (your live hit counter)
Do 20 deliberate waves (~2 s each, ≥4 s apart; 10 right hand then 10 left),
with natural distractor motions between. Afterwards tell Claude: waves
performed / flicks during waves / flicks while NOT waving.
Results: results-out/day10_wave_session.json (written even on Ctrl-C).
"""

import json
import os
import subprocess
import sys
import time

from embodiedlens.events.bus import EventSubscriber
from embodiedlens.reachy import RealReachyController

# run from anywhere: artifacts always land in the repo's results-out
# (first session wrote to ~/results-out because CWD was the home dir)
os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

SESSION_S = 180.0


def main() -> None:
    cap = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.camera",
         "--seconds", str(SESSION_S + 30)],
        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    det = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.detector",
         "--seconds", str(SESSION_S + 20), "--model", "pose", "--bench",
         "--save-frames"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    c = RealReachyController()
    sub = EventSubscriber(["perception"],
                          types=["WAVE_DETECTED", "PERSON_TRACK_UPDATED"])
    print(__doc__, flush=True)
    print("warming up (~12 s)...", flush=True)
    time.sleep(12)
    print(f"[{time.strftime('%H:%M:%S')}] SESSION LIVE for "
          f"{SESSION_S:.0f}s — position until antennas rise, then wave",
          flush=True)
    events = []
    indicator = False
    last_seen = 0.0
    t_end = time.time() + SESSION_S
    try:
        while time.time() < t_end:
            e = sub.recv(timeout_ms=200)
            now = time.time()
            if e is not None and e.type == "PERSON_TRACK_UPDATED":
                if e.payload["tracks"]:
                    last_seen = now
            elif e is not None and e.type == "WAVE_DETECTED":
                events.append({"t": round(e.t_unix, 2),
                               "track": e.payload["track_id"],
                               "side": e.payload["side"],
                               "conf": e.confidence})
                print(f"[{time.strftime('%H:%M:%S')}] WAVE #{len(events)} "
                      f"side={e.payload['side']} conf={e.confidence}",
                      flush=True)
                c.set_antennas(1.2, 1.2, duration=0.15)  # the hit flick
                time.sleep(0.3)
                indicator = False  # fall through to indicator restore
            visible = (now - last_seen) <= 0.7
            if visible != indicator:
                c.set_antennas(0.6 if visible else 0.0,
                               0.6 if visible else 0.0, duration=0.25)
                indicator = visible
    finally:
        with open("results-out/day10_wave_session.json", "w") as f:
            json.dump({"protocol": "P2 (docs/12_benchmark_methodology.md)",
                       "session_s": SESSION_S,
                       "wave_events": events,
                       "event_count": len(events)}, f, indent=2)
        print(f"[{time.strftime('%H:%M:%S')}] session over — "
              f"{len(events)} WAVE_DETECTED events logged", flush=True)
        out, _ = det.communicate(timeout=120)
        cap.wait(timeout=90)
        for line in out.splitlines():
            if "bench artifact" in line:
                print(line, flush=True)
        c.neutral_pose()
        sub.close()


if __name__ == "__main__":
    main()
