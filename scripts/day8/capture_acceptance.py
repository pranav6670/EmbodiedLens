"""Day 8 acceptance (Jetson): 10-minute sustained capture, cross-process.

Spawns the capture process (with its Bench), attaches to the frame store
FROM THIS PROCESS (validating the seqlock across process boundaries — the
Day-9 detector's exact read path), samples the latest frame at 5 Hz, and
computes consumer-side frame age = monotonic now − the frame's t_mono.
Writes reader_ages.json INTO the capture run's artifact dir.

Acceptance (spec §4.2): ≥25 FPS sustained across every window, or the miss
is frozen and diagnosed.
"""

import json
import re
import subprocess
import sys
import time

from embodiedlens.perception.framestore import FrameView
from embodiedlens.tracing.percentiles import summarize

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 600.0
FRAME_BYTES = 1920 * 1080 * 3


def main() -> None:
    proc = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.camera",
         "--seconds", str(SECONDS), "--bench"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    time.sleep(5)  # camera negotiation + first frames
    view = None
    for _ in range(20):
        try:
            view = FrameView(max_bytes=FRAME_BYTES)
            break
        except FileNotFoundError:
            time.sleep(0.5)
    assert view is not None, "frame store never appeared"

    ages, last_seq, seq_stuck = [], 0, 0
    t_end = time.time() + SECONDS - 6
    while time.time() < t_end:
        got = view.latest()
        if got is not None:
            _, w, h, seq, t_mono = got
            ages.append((time.monotonic() - t_mono) * 1e3)
            if seq == last_seq:
                seq_stuck += 1
            last_seq = seq
        time.sleep(0.2)
    view.close()

    out, _ = proc.communicate(timeout=60)
    m = re.search(r"bench artifact: (\S+)", out)
    assert m, f"no artifact line in capture output:\n{out[-2000:]}"
    run_dir = m.group(1)
    reader = {"cross_process": True, "samples": len(ages),
              "seq_stuck_samples": seq_stuck,
              "age_ms": {k: round(v, 2) for k, v in summarize(ages).items()},
              "frame_dims_seen": [w, h]}
    with open(f"{run_dir}/reader_ages.json", "w") as f:
        json.dump(reader, f, indent=2)
    with open(f"{run_dir}/summary.json") as f:
        s = json.load(f)
    windows = []
    with open(f"{run_dir}/events.jsonl") as f:
        for line in f:
            e = json.loads(line)
            if e["type"] == "CAPTURE_WINDOW":
                windows.append(e["payload"]["fps"])
    print(json.dumps({
        "run_dir": run_dir,
        "windows": len(windows),
        "fps_mean": round(sum(windows) / len(windows), 2) if windows else None,
        "fps_min_window": min(windows) if windows else None,
        "dropped_total": s["counters"].get("dropped", 0),
        "frames_total": s["counters"].get("frames", 0),
        "read_ms": s["stages"].get("read"),
        "shm_write_ms": s["stages"].get("shm_write"),
        "reader": reader,
        "acceptance_25fps": bool(windows) and min(windows) >= 25.0,
    }, indent=2))


if __name__ == "__main__":
    main()
