"""Day 2 reliability gate — spec 2026-08-22 §7.6 (runs on the Jetson).

One 10-minute continuous session: the full controller API surface exercised
every cycle, camera FPS measured continuously, zero disconnects/resets to
pass. Camera is read directly from /dev/video0 (V4L2): the SDK media path
needs the GStreamer webrtc rust plugin (deferred to Week 6), and the runtime
architecture reads the camera directly anyway.

Writes results-out/day2_gate/{gate_summary.json, api_latency.csv,
camera_fps.csv, incidents.txt}.
"""

import csv
import json
import os
import threading
import time
import urllib.request

import cv2
import numpy as np
from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose

DURATION_S = 600
OUT = "results-out/day2_gate_run3"
# Run 1 (FAIL): harness bugs — GET on the POST-only /api/move/stop, and
# startup camera negotiation (~1.2 s, measured) counted as a frame gap.
# Run 2 (FAIL): stop is per-move — it requires a MoveUUID body; POSTing an
# empty body is 422. Correct semantic (verified standalone): goto returns a
# uuid, stop cancels that uuid, /api/move/running empties. Runs 1–2 kept in
# docs/results/.
os.makedirs(OUT, exist_ok=True)

incidents: list[tuple[float, str]] = []
api_rows: list[tuple[float, str, float, int]] = []  # t, api, ms, ok
fps_rows: list[tuple[float, int, float]] = []  # t, frames, fps
cam_meta: dict = {}


def note_incident(msg: str) -> None:
    incidents.append((time.time(), msg))


def rest(path: str, payload=None):
    req = urllib.request.Request(
        "http://localhost:8000" + path,
        data=None if payload is None else json.dumps(payload).encode(),
        method="GET" if payload is None else "POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"null")


def goto_stop_by_uuid() -> None:
    """Exercise the stop API with its real semantics: cancel a running move."""
    uid = rest("/api/move/goto", {"body_yaw": 0.12, "duration": 2.0})
    time.sleep(0.3)
    rest("/api/move/stop", uid)
    still = rest("/api/move/running")
    if still:
        raise RuntimeError(f"moves still running after stop: {still}")


def timed(name: str, fn) -> None:
    t0 = time.perf_counter()
    try:
        fn()
        api_rows.append((time.time(), name, (time.perf_counter() - t0) * 1e3, 1))
    except Exception as e:  # noqa: BLE001 - the gate records failures, never hides them
        api_rows.append((time.time(), name, (time.perf_counter() - t0) * 1e3, 0))
        note_incident(f"{name} failed: {e}")


def camera_worker(stop: threading.Event) -> None:
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)
    cam_meta.update(
        width=cap.get(cv2.CAP_PROP_FRAME_WIDTH),
        height=cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
        fps_reported=cap.get(cv2.CAP_PROP_FPS),
    )
    # Warm-up: the first read after mode negotiation took ~1.2 s in run 1;
    # excluded from gap detection. A warm-up that can't get a frame in 5 s
    # is itself an incident.
    warm_t0 = time.time()
    while time.time() - warm_t0 < 5.0:
        ok, _ = cap.read()
        if ok:
            break
    else:
        note_incident("camera warm-up produced no frame in 5s")
    cam_meta["warmup_first_frame_s"] = round(time.time() - warm_t0, 3)
    n, t0, last = 0, time.time(), time.time()
    while not stop.is_set():
        ok, _ = cap.read()
        now = time.time()
        if not ok:
            note_incident("camera read failed")
            time.sleep(0.2)
            continue
        if now - last > 1.0:
            note_incident(f"camera frame gap {now - last:.2f}s")
        last = now
        n += 1
        if now - t0 >= 10.0:
            fps_rows.append((now, n, n / (now - t0)))
            n, t0 = 0, now
    cap.release()


def main() -> None:
    stop = threading.Event()
    cam = threading.Thread(target=camera_worker, args=(stop,), daemon=True)
    cam.start()
    t_start = time.time()
    cycles = 0
    with ReachyMini(media_backend="no_media") as mini:
        while time.time() - t_start < DURATION_S:
            timed("goto_neutral", lambda: mini.goto_target(
                head=create_head_pose(), antennas=[0.0, 0.0], body_yaw=0.0, duration=1.0))
            timed("head_pitch", lambda: mini.goto_target(
                head=create_head_pose(pitch=8, degrees=True), duration=0.8))
            timed("head_yaw", lambda: mini.goto_target(
                head=create_head_pose(yaw=12, degrees=True), duration=0.8))
            timed("head_roll", lambda: mini.goto_target(
                head=create_head_pose(roll=6, degrees=True), duration=0.8))
            timed("antennas", lambda: mini.goto_target(
                antennas=np.deg2rad([30, -30]), duration=0.8))
            timed("body_yaw", lambda: mini.goto_target(
                body_yaw=np.deg2rad(12), duration=1.0))
            timed("set_target_burst", lambda: [
                mini.set_target(antennas=np.deg2rad([a, -a])) or time.sleep(0.02)
                for a in range(0, 20, 2)])
            timed("goto_stop_by_uuid", goto_stop_by_uuid)
            timed("back_to_neutral", lambda: mini.goto_target(
                head=create_head_pose(), antennas=[0.0, 0.0], body_yaw=0.0, duration=1.0))
            for p in (
                "/api/state/full",
                "/api/state/present_head_pose",
                "/api/state/present_antenna_joint_positions",
                "/api/state/present_body_yaw",
                "/api/state/doa",
                "/api/motors/status",
                "/api/daemon/status",
            ):
                timed(f"GET {p}", lambda p=p: rest(p))
            cycles += 1
            time.sleep(20)  # idle hold: continuity matters, not throughput
        timed("final_neutral", lambda: mini.goto_target(
            head=create_head_pose(), antennas=[0.0, 0.0], body_yaw=0.0, duration=1.0))
    stop.set()
    cam.join(timeout=5)

    with open(f"{OUT}/api_latency.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_unix", "api", "ms", "ok"])
        w.writerows(api_rows)
    with open(f"{OUT}/camera_fps.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["t_unix", "frames_in_window", "fps"])
        w.writerows(fps_rows)
    with open(f"{OUT}/incidents.txt", "w") as f:
        f.writelines(f"{t:.3f} {m}\n" for t, m in incidents)

    fps_vals = [r[2] for r in fps_rows]
    by_api: dict[str, list[float]] = {}
    for _, name, ms, ok in api_rows:
        if ok:
            by_api.setdefault(name, []).append(ms)
    summary = {
        "spec_gate": "2026-08-22 spec section 7.6",
        "duration_s": round(time.time() - t_start, 1),
        "cycles": cycles,
        "api_calls_total": len(api_rows),
        "api_failures": sum(1 for r in api_rows if r[3] == 0),
        "api_p50_p95_ms": {
            k: [round(float(np.percentile(v, 50)), 2), round(float(np.percentile(v, 95)), 2)]
            for k, v in sorted(by_api.items())
        },
        "camera": {**cam_meta,
                   "fps_windows": len(fps_vals),
                   "fps_mean": round(float(np.mean(fps_vals)), 2) if fps_vals else None,
                   "fps_min_window": round(min(fps_vals), 2) if fps_vals else None},
        "incidents": [m for _, m in incidents],
        "verdict": "PASS" if not incidents else "FAIL",
    }
    with open(f"{OUT}/gate_summary.json", "w") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
