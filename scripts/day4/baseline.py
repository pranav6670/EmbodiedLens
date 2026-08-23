"""Day 4: the untouched baseline — naive single-process capture→detect→dispatch.

Deliberately untouched (spec §6, plan Day 4): stock ultralytics YOLO at
default settings on the default pip torch (2.13.0+cu130 — CUDA-enabled out
of the box on this Jetson; recorded, not tuned), camera at the robot's
nominal 1920×1080 MJPG, one thread, no queueing, no TensorRT, no resolution
or precision changes. Every later optimization is measured against this run.

Dispatch = the same daemon path the runtime will use: on person detection
(cooldown-limited), one REST goto antenna nudge (REST returns immediately
with a move uuid — non-blocking, measured as its own stage).

The first inference is its own stage (detect_first): it contains model/CUDA
init and must never be pooled with steady-state samples.
"""

import argparse
import json
import time
import urllib.request

import cv2
from ultralytics import YOLO

from embodiedlens.tracing import Bench


def rest_post(path: str, payload: dict):
    req = urllib.request.Request(
        "http://localhost:8000" + path,
        data=json.dumps(payload).encode(),
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read() or b"null")


def main(seconds: float, cooldown_s: float) -> None:
    import torch
    import ultralytics

    model = YOLO("yolo11n.pt")  # default weights, default settings

    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)

    cfg = {
        "workload": "day4-untouched-baseline",
        "pipeline": "capture -> YOLO11n(default) -> REST dispatch, single process, no queueing",
        "detector": "ultralytics YOLO11n, default imgsz/conf, as pip-installed",
        "ultralytics": ultralytics.__version__,
        "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "camera": "requested 1920x1080 MJPG @60 (delivered values in cap meta)",
        "camera_delivered": [cap.get(cv2.CAP_PROP_FRAME_WIDTH),
                             cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
                             cap.get(cv2.CAP_PROP_FPS)],
        "seconds": seconds,
        "dispatch_cooldown_s": cooldown_s,
    }

    last_dispatch = 0.0
    first = True
    with Bench(config=cfg) as b:
        t_end = time.time() + seconds
        while time.time() < t_end:
            with b.stage("frame_total"):
                with b.stage("capture"):
                    ok, frame = cap.read()
                if not ok:
                    b.count("capture_failures")
                    continue
                b.count("frames")
                with b.stage("detect_first" if first else "detect"):
                    res = model.predict(frame, verbose=False)
                first = False
                boxes = res[0].boxes
                persons = (
                    sum(1 for c in boxes.cls.tolist() if int(c) == 0)
                    if boxes is not None else 0
                )
                if persons:
                    b.count("frames_with_person")
                    now = time.time()
                    if now - last_dispatch > cooldown_s:
                        with b.stage("dispatch"):
                            rest_post("/api/move/goto",
                                      {"antennas": [0.3, -0.3], "duration": 0.3})
                        b.event("DISPATCH", {"persons": persons})
                        b.count("dispatches")
                        last_dispatch = now
        rest_post("/api/move/goto", {"antennas": [0.0, 0.0], "duration": 0.5})
    cap.release()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=180.0)
    ap.add_argument("--cooldown", type=float, default=10.0)
    args = ap.parse_args()
    main(args.seconds, args.cooldown)
