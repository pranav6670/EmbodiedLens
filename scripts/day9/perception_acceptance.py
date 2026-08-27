"""Day 9 acceptance (Jetson): capture + detector running CONCURRENTLY —
tracker p95 vs the ≤20 ms SLO, detector latency in-pipeline, and system
load with both residents up. Prints the detector run dir + headline stats.

Usage: perception_acceptance.py [seconds]
"""

import json
import re
import subprocess
import sys
import time

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 120.0


def main() -> None:
    cap = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.camera",
         "--seconds", str(SECONDS + 15)],
        stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    time.sleep(4)
    det = subprocess.Popen(
        [sys.executable, "-m", "embodiedlens.perception.detector",
         "--seconds", str(SECONDS), "--bench"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    out, _ = det.communicate(timeout=SECONDS + 120)
    cap.wait(timeout=60)
    m = re.search(r"bench artifact: (\S+)", out)
    assert m, f"no artifact line:\n{out[-2000:]}"
    run_dir = m.group(1)
    with open(f"{run_dir}/summary.json") as f:
        s = json.load(f)
    print(json.dumps({
        "run_dir": run_dir,
        "frames_processed": s["counters"].get("frames_processed"),
        "frames_skipped": s["counters"].get("frames_skipped"),
        "detect_ms": s["stages"].get("detect"),
        "detect_first_ms": s["stages"].get("detect_first"),
        "tracker_ms": s["stages"].get("tracker"),
        "frame_age_at_detect_ms": s["stages"].get("frame_age_at_detect"),
        "system": s["system"],
        "tracker_slo_20ms_p95": (s["stages"].get("tracker", {}).get("p95", 1e9) <= 20.0),
    }, indent=2))


if __name__ == "__main__":
    main()
