"""Capture process — the real-time plane's first resident (plan Day 8).

V4L2 1080p60 MJPG → decode → latest-frame shm store (framestore.py) + 1 Hz
§10 telemetry on channel "camera" (supersedes scripts/day7/camera_probe.py).

Metrics: per-frame read latency and shm-write latency; dropped frames
inferred from inter-frame gaps > 1.5× the nominal period (the camera
delivers on a fixed clock; a missed slot is a drop). Frame age for
consumers = their monotonic now minus the t_mono stamped at read() return.
Sensor-to-read latency is NOT measurable without hardware timestamps —
declared unknown in numbers.md, not silently included.

Run:  python -m embodiedlens.perception.camera --seconds N [--bench]
"""

import argparse
import time

import cv2

from embodiedlens.events.bus import EventPublisher
from embodiedlens.perception.framestore import FrameStore
from embodiedlens.telemetry import TelemetryEmitter
from embodiedlens.tracing import Bench
from embodiedlens.tracing.percentiles import summarize

FRAME_BYTES = 1920 * 1080 * 3


def run(seconds: float, bench: Bench | None = None) -> None:
    pub = EventPublisher("camera")
    tel = TelemetryEmitter(pub, "camera")
    store = FrameStore(max_bytes=FRAME_BYTES)
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)
    cap.read()  # negotiation warm-up (~1.2 s measured on Day 4)
    nominal = cap.get(cv2.CAP_PROP_FPS) or 60.0
    gap_limit = 1.5 / nominal

    t_end = time.time() + seconds if seconds > 0 else float("inf")
    last_t = None
    win_read, win_frames, win_dropped, win_t0 = [], 0, 0, time.time()
    try:
        while time.time() < t_end:
            r0 = time.perf_counter()
            ok, frame = cap.read()
            t_mono = time.monotonic()
            read_ms = (time.perf_counter() - r0) * 1e3
            if not ok:
                tel.emit("capture", status="error")
                if bench:
                    bench.count("capture_failures")
                time.sleep(0.05)
                continue
            w0 = time.perf_counter()
            store.write(frame.tobytes(), frame.shape[1], frame.shape[0], t_mono)
            write_ms = (time.perf_counter() - w0) * 1e3
            if last_t is not None and (t_mono - last_t) > gap_limit:
                win_dropped += round((t_mono - last_t) * nominal) - 1
            last_t = t_mono
            win_frames += 1
            win_read.append(read_ms)
            if bench:
                bench.record("read", read_ms)
                bench.record("shm_write", write_ms)
                bench.count("frames")
            now = time.time()
            if now - win_t0 >= 1.0:
                fps = win_frames / (now - win_t0)
                s = summarize(win_read)
                tel.emit("capture", fps=round(fps, 1), frames=win_frames,
                         dropped=win_dropped,
                         read_p95_ms=round(s["p95"], 2))
                if bench:
                    bench.count("dropped", win_dropped)
                    bench.event("CAPTURE_WINDOW",
                                {"fps": round(fps, 2), "frames": win_frames,
                                 "dropped": win_dropped,
                                 "read_p50_ms": round(s["p50"], 2),
                                 "read_p95_ms": round(s["p95"], 2)})
                win_read, win_frames, win_dropped, win_t0 = [], 0, 0, now
    finally:
        cap.release()
        store.close(unlink=True)
        pub.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    ap.add_argument("--bench", action="store_true")
    args = ap.parse_args()
    if args.bench:
        with Bench(config={"workload": "day8-capture",
                           "camera": "1920x1080 MJPG @60 requested, V4L2",
                           "seconds": args.seconds,
                           "note": "sensor-to-read latency unmeasured "
                                   "(no hardware timestamps); ages start "
                                   "at cap.read() return"}) as b:
            run(args.seconds, bench=b)
    else:
        run(args.seconds)


if __name__ == "__main__":
    main()
