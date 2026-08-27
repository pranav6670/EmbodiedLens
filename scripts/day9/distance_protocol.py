"""Day 9, protocol P1 v2 (docs/12_benchmark_methodology.md): detection by
distance + ID stability, robot-cued AND robot-guided.

v1 failed for a protocol-design reason: the subject cannot know where the
camera looks (they stood outside the FOV for every phase; all zeros). v2
adds a live visibility indicator: ANTENNAS HELD HALF-RAISED while a person
is currently tracked, dropped when not — the subject self-positions into
view. Double antenna blink still marks each phase transition.

Requires capture + detector running. Writes
results-out/day9_distance_protocol.json (in a finally block — v1 lost its
partial data when interrupted).
"""

import json
import time

from embodiedlens.events.bus import EventSubscriber
from embodiedlens.reachy import RealReachyController

PHASES = [("find_view", 25), ("2m", 20), ("1m", 20), ("3-4m", 20),
          ("near", 20), ("walk", 20)]
VISIBLE_HOLD_S = 0.7  # tracked within this window => "visible"


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def blink_twice(c: RealReachyController) -> None:
    for _ in range(2):
        c.set_antennas(1.2, -1.2, duration=0.15)
        time.sleep(0.25)
        c.set_antennas(0.0, 0.0, duration=0.15)
        time.sleep(0.25)


def main() -> None:
    c = RealReachyController()
    sub = EventSubscriber(["perception"], types=["PERSON_TRACK_UPDATED"])
    time.sleep(0.5)
    results = []
    indicator_up = False
    last_seen = 0.0
    try:
        for name, secs in PHASES:
            log(f"phase {name}: cueing (double blink)")
            blink_twice(c)
            indicator_up = False
            t_end = time.time() + secs
            frames = frames_with = 0
            ids: set[int] = set()
            confs: list[float] = []
            while time.time() < t_end:
                e = sub.recv(timeout_ms=200)
                now = time.time()
                if e is not None:
                    frames += 1
                    tracks = e.payload["tracks"]
                    if tracks:
                        frames_with += 1
                        last_seen = now
                        for t in tracks:
                            ids.add(t["id"])
                            confs.append(t["conf"])
                visible = (now - last_seen) <= VISIBLE_HOLD_S
                if visible != indicator_up:  # posture change only on edge
                    c.set_antennas(0.6 if visible else 0.0,
                                   0.6 if visible else 0.0, duration=0.25)
                    indicator_up = visible
            results.append({
                "phase": name, "seconds": secs,
                "frames_processed": frames,
                "frames_with_track": frames_with,
                "detection_rate": round(frames_with / frames, 3) if frames else None,
                "track_ids": sorted(ids),
                "mean_conf": round(sum(confs) / len(confs), 3) if confs else None,
            })
            log(f"phase {name} done: rate={results[-1]['detection_rate']} "
                f"ids={sorted(ids)} conf={results[-1]['mean_conf']}")
    finally:
        out = {"protocol": "P1 v2 (docs/12_benchmark_methodology.md, "
                           "2026-08-23; visibility-indicator-guided)",
               "phases": results}
        with open("results-out/day9_distance_protocol.json", "w") as f:
            json.dump(out, f, indent=2)
        log("results written")
        blink_twice(c)
        c.neutral_pose()
        sub.close()


if __name__ == "__main__":
    main()
