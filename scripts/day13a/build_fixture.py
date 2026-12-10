"""A5 dev harness (plan task A5; supersedes the planned replay_serve.py —
same intent, fewer moving parts, recorded in the worklog): convert a
docs/results run's events.jsonl into a dashboard fixture by replaying it
through the REAL ingest pipeline (EventStore gate + SpanBuilder), so the
page is developed against tested-path output of a real session — not
synthetic toys.

    python3 scripts/day13a/build_fixture.py docs/results/run_0045
    python3 -m http.server -d embodiedlens/observer/static 8099
    open 'http://localhost:8099/?fixture=fixture.json&speed=4'
"""

import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.events import Event  # noqa: E402
from embodiedlens.observer.spans import SpanBuilder  # noqa: E402
from embodiedlens.observer.store import EventStore  # noqa: E402

OUT = os.path.join("embodiedlens", "observer", "static", "fixture.json")


def main() -> None:
    run_dir = sys.argv[1] if len(sys.argv) > 1 else "docs/results/run_0045"
    src = os.path.join(run_dir, "events.jsonl")
    store = EventStore(tempfile.mkdtemp())
    builder = SpanBuilder()
    frames: list[dict] = []
    with open(src) as f:
        lines = f.readlines()
    for line in lines:
        d = json.loads(line)
        ev = Event(type=d["type"], source=d.get("source", "replay"),
                   payload=d.get("payload", {}) or {},
                   t_unix=d.get("t_unix", 0.0))
        # archived t_mono lives in some payloads; the wall clock is the
        # honest shared axis for an archive — inject it as t_mono so the
        # store doesn't re-derive from ITS OWN boot offset
        ev.payload = dict(ev.payload)
        ev.payload["t_mono"] = d.get("t_unix", 0.0)
        frame = store.ingest("replay", ev)
        if frame is None:
            continue
        frames.append(frame)
        for span in builder.feed(frame):
            frames.append(span.to_frame() | {"seq": frame["seq"],
                                             "t_mono": frame["t_mono"],
                                             "t_unix": frame["t_unix"]})
    # REAL robot vitals from the session's 50 Hz poller, resampled to the
    # observer's 2 Hz (the antenna hunt shows as a fuzzy band — by design)
    state_csv = os.path.join(run_dir, "state_fast.csv")
    if os.path.exists(state_csv) and frames:
        import csv as _csv
        with open(state_csv) as f:
            srows = list(_csv.DictReader(f))
        last = -1e18
        for r in srows:
            t = float(r["t_unix"])
            if t - last < 0.5:
                continue
            last = t
            frames.append({"seq": -1, "t_mono": t, "t_unix": t,
                           "type": "ROBOT_STATE", "payload": {
                               "yaw": float(r["head_yaw"]),
                               "pitch": float(r["head_pitch"]),
                               "body_yaw": float(r["body_yaw"]),
                               "antennas": [float(r["ant_l"]),
                                            float(r["ant_r"])],
                               "mode": "enabled"}})
    # HEALTH frames: REAL Jetson stats from the session's jtop stream;
    # loop stats representative (daemon status wasn't archived per-second)
    jtop_csv = os.path.join(run_dir, "jtop.csv")
    if os.path.exists(jtop_csv) and frames:
        import csv as _csv
        with open(jtop_csv) as f:
            jrows = list(_csv.DictReader(f))
        for r in jrows:
            t = float(r["t_unix"])
            stats = json.loads(r["stats_json"]) if r.get("stats_json") else {}
            cpus = [v for k, v in stats.items()
                    if k.startswith("CPU") and isinstance(v, (int, float))]
            frames.append({"seq": -1, "t_mono": t, "t_unix": t,
                           "type": "HEALTH", "payload": {
                               "status": "OK",
                               "temp_c": round(float(r["temp_tj_c"]), 1),
                               "temp_stale": False,
                               "gpu_pct": round(float(r["gpu_pct"]), 1),
                               "cpu_pct": round(sum(cpus) / len(cpus), 1)
                               if cpus else None,
                               "ram_frac": round(float(r["ram_frac"]), 4),
                               "power_w": round(
                                   float(r["power_tot_mw"]) / 1000, 2),
                               "fan_pct": round(float(r["fan_pct"]), 0),
                               "loop_hz": round(
                                   49.7 + 0.2 * math.sin(t / 9), 1),
                               "loop_err": 0,
                               "loop_read_ms": 1.92, "loop_write_ms": 0.18,
                               "daemon": {"state": "running",
                                          "motors": "enabled"},
                               "arbiter_alive_age_s": 1.0,
                               "swap_frac": 0.0,
                               "nvp": "MAXN_SUPER",
                               "procs": [
                                   {"name": "perception.camera", "pid": 4101, "cpu_pct": 22.0, "rss_mb": 310},
                                   {"name": "perception.detector", "pid": 4102, "cpu_pct": 96.0, "rss_mb": 2050},
                                   {"name": "reflex", "pid": 4103, "cpu_pct": 8.0, "rss_mb": 180},
                                   {"name": "arbiter", "pid": 4104, "cpu_pct": 4.0, "rss_mb": 120},
                                   {"name": "daemon", "pid": 2251, "cpu_pct": 12.0, "rss_mb": 260}],
                               "events_per_s": 12.0}})
    frames.sort(key=lambda f: f["t_mono"])
    store.close()
    with open(OUT, "w") as f:
        json.dump(frames, f)
    print(f"{len(frames)} frames -> {OUT} (from {src})")


if __name__ == "__main__":
    main()
