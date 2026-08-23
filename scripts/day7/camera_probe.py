"""Camera FPS probe (Jetson): direct V4L2 read loop, 1 Hz TELEMETRY with
measured FPS on channel "camera". Interim §10 source — Day 8's real capture
process replaces it."""

import argparse
import time

import cv2

from embodiedlens.events.bus import EventPublisher
from embodiedlens.telemetry import TelemetryEmitter


def main(seconds: float) -> None:
    pub = EventPublisher("camera")
    tel = TelemetryEmitter(pub, "camera")
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)
    cap.read()  # negotiation warm-up (measured ~1.2 s on Day 4)
    t_end = time.time() + seconds if seconds > 0 else float("inf")
    n, t0 = 0, time.time()
    while time.time() < t_end:
        ok, _ = cap.read()
        if not ok:
            tel.emit("capture", status="error")
            time.sleep(0.2)
            continue
        n += 1
        now = time.time()
        if now - t0 >= 1.0:
            tel.emit("capture", fps=round(n / (now - t0), 1), frames=n)
            n, t0 = 0, now
    cap.release()
    pub.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    main(ap.parse_args().seconds)
