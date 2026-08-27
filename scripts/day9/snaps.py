"""Annotated-detection snapshots for human eyes (Day 9 tooling).

Reads frames from the running FrameStore when present (no camera conflict
with the pipeline), else opens the camera directly. Saves N annotated JPEGs
to ~/diag/snaps/ with a per-snap detection summary on stdout.

PRIVACY: these are raw captures of people — they get pulled to a git-ignored
local folder (captures/), never committed (CLAUDE.md never-commit list).
"""

import argparse
import os
import time

import cv2
import numpy as np


def get_frames(count: int, interval_s: float):
    from embodiedlens.perception.framestore import FrameView
    try:
        view = FrameView(max_bytes=1920 * 1080 * 3)
        print("source: framestore (pipeline running)", flush=True)
        last_seq = 0
        for _ in range(count):
            deadline = time.time() + 5
            while time.time() < deadline:
                got = view.latest()
                if got is not None and got[3] != last_seq:
                    data, w, h, seq, _ = got
                    last_seq = seq
                    yield np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
                    break
                time.sleep(0.05)
            time.sleep(interval_s)
        view.close()
        return
    except FileNotFoundError:
        pass
    print("source: camera direct (pipeline not running)", flush=True)
    cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1920)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
    cap.set(cv2.CAP_PROP_FPS, 60)
    for _ in range(15):
        cap.read()  # AE settle
    for _ in range(count):
        ok, frame = cap.read()
        if ok:
            yield frame
        time.sleep(interval_s)
    cap.release()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=8)
    ap.add_argument("--interval", type=float, default=1.5)
    args = ap.parse_args()
    from ultralytics import YOLO
    model = YOLO("yolo11n.pt")
    outdir = os.path.expanduser("~/diag/snaps")
    os.makedirs(outdir, exist_ok=True)
    for f in os.listdir(outdir):
        os.unlink(os.path.join(outdir, f))
    for i, frame in enumerate(get_frames(args.count, args.interval)):
        res = model.predict(frame, verbose=False)
        b = res[0].boxes
        names = res[0].names
        dets = ([(names[int(c)], round(float(cf), 2))
                 for c, cf in zip(b.cls.tolist(), b.conf.tolist())]
                if b is not None and len(b) else [])
        path = f"{outdir}/snap_{i:02d}.jpg"
        cv2.imwrite(path, res[0].plot())
        print(f"{path}: brightness={frame.mean():.0f} dets={dets}", flush=True)


if __name__ == "__main__":
    main()
