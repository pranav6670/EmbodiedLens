"""Detector process (plan Day 9, pose+gesture Day 10): frames from the shm
store → YOLO pose (person boxes + keypoints in ONE inference) → IoU tracker
→ wave detection → PERSON_* / WAVE_DETECTED events on channel "perception".

Day 10 switched the default model from yolo11n to yolo11n-pose: one model
feeds both the tracker (boxes) and the wave detector (wrist/elbow
keypoints). `--model detect` keeps the Day-9 boxes-only stack for
comparison. Latest-wins: skipped capture frames are designed behavior,
counted.

Run:  python -m embodiedlens.perception.detector --seconds N [--bench]
                                                 [--model pose|detect]
"""

import argparse
import time

import numpy as np

from embodiedlens.events import Event
from embodiedlens.events.bus import EventPublisher
from embodiedlens.perception.framestore import FrameView
from embodiedlens.perception.gesture import WaveDetector
from embodiedlens.perception.tracker import IouTracker
from embodiedlens.telemetry import TelemetryEmitter
from embodiedlens.tracing import Bench
from embodiedlens.tracing.percentiles import summarize

from embodiedlens.perception.personhood import KP_CONF_MIN, plausible_person

FRAME_BYTES = 1920 * 1080 * 3
PERSON_CLASS = 0
# COCO-pose keypoint indices: (wrist, elbow) per side
KP = {"left": (9, 7), "right": (10, 8)}


WEIGHTS = {"pose": "yolo26n-pose.pt",
           "detect": "yolo26n.pt"}
# YOLO26 family per Pranav 2026-08-25. Frozen rows keep their recorded
# conditions (baseline #1–#9 and #18 were yolo11n; #22/#24 yolo11n-pose);
# new measurements say yolo26.


def run(seconds: float, bench: Bench | None = None,
        model_name: str = "pose", save_frames: bool = False) -> None:
    from ultralytics import YOLO  # heavy import, detector process only
    model = YOLO(WEIGHTS[model_name])
    wave = WaveDetector()
    frames_dir = None
    last_periodic_save = 0.0
    if save_frames:
        # OUTSIDE the synced repo tree (push --delete) and OUTSIDE
        # results-out (which flows into docs/results and git — raw captures
        # of people must never be committed). Pull via `jetson.sh
        # pull-frames` into the git-ignored captures/ locally.
        import os
        frames_dir = os.path.expanduser(
            time.strftime("~/el_debug_frames/%Y%m%d-%H%M%S"))
        os.makedirs(frames_dir, exist_ok=True)
        print(f"debug frames -> {frames_dir}", flush=True)

    def save(frame, raw_boxes, tracks, wrists, tag: str) -> None:
        """Render the PIPELINE'S VERDICT, not the model's raw output
        (raw plot() showed gated phantoms as 'person' and confused
        debugging — Day 10, 'the door is a person?'). Green = accepted,
        red = GATED, thick green + id = confirmed track, dots = wrists."""
        if frames_dir is None:
            return
        import cv2
        s0 = time.perf_counter()
        img = frame.copy()
        h, w = img.shape[:2]
        for (x1, y1, x2, y2), conf, ok in raw_boxes:
            color = (0, 200, 0) if ok else (0, 0, 255)
            cv2.rectangle(img, (int(x1 * w), int(y1 * h)),
                          (int(x2 * w), int(y2 * h)), color, 1)
            cv2.putText(img, f"{'person' if ok else 'GATED'} {conf:.2f}",
                        (int(x1 * w), max(20, int(y1 * h) - 6)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
        for t in tracks:
            x1, y1, x2, y2 = t.bbox
            cv2.rectangle(img, (int(x1 * w), int(y1 * h)),
                          (int(x2 * w), int(y2 * h)), (0, 255, 0), 3)
            cv2.putText(img, f"id {t.id}", (int(x1 * w), int(y2 * h) + 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 0), 2)
        for (wx, wy) in wrists:
            cv2.circle(img, (int(wx * w), int(wy * h)), 7, (255, 200, 0), -1)
        cv2.imwrite(f"{frames_dir}/{time.strftime('%H%M%S')}_{tag}.jpg", img)
        if bench:
            bench.record("frame_save", (time.perf_counter() - s0) * 1e3)
    pub = EventPublisher("perception")
    tel = TelemetryEmitter(pub, "perception")
    tracker = IouTracker()
    view = None
    for _ in range(40):  # capture process may still be warming up
        try:
            view = FrameView(max_bytes=FRAME_BYTES)
            break
        except FileNotFoundError:
            time.sleep(0.5)
    assert view is not None, "frame store never appeared — is capture running?"

    t_end = time.time() + seconds if seconds > 0 else float("inf")
    last_seq = 0
    first = True
    last_seen_t = {}  # tid -> t_mono of last matched frame (Addendum C exits)
    win_detect, win_tracker, win_frames, win_t0 = [], [], 0, time.time()
    while time.time() < t_end:
        got = view.latest()
        if got is None or got[3] == last_seq:
            time.sleep(0.002)
            continue
        data, w, h, seq, t_mono = got
        if bench:
            bench.record("frame_age_at_detect",
                         (time.monotonic() - t_mono) * 1e3)
            if last_seq and seq > last_seq + 2:
                bench.count("frames_skipped", (seq - last_seq) // 2 - 1)
        last_seq = seq
        frame = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)

        d0 = time.perf_counter()
        res = model.predict(frame, verbose=False)
        detect_ms = (time.perf_counter() - d0) * 1e3
        boxes = res[0].boxes
        kps_all = res[0].keypoints if model_name == "pose" else None
        kconf_all = (kps_all.conf.tolist()
                     if kps_all is not None and kps_all.conf is not None
                     else None)
        dets = []
        det_indices = []  # result index per det (keypoint lookup)
        raw_boxes = []    # (bbox, conf, accepted) — for verdict rendering
        if boxes is not None and len(boxes):
            for ri, (xyxyn, cls, conf) in enumerate(zip(
                    boxes.xyxyn.tolist(), boxes.cls.tolist(),
                    boxes.conf.tolist())):
                if int(cls) != PERSON_CLASS:
                    continue
                if kconf_all is not None and not plausible_person(kconf_all[ri]):
                    raw_boxes.append((tuple(xyxyn), float(conf), False))
                    if bench:
                        bench.count("phantom_persons_gated")
                    continue
                raw_boxes.append((tuple(xyxyn), float(conf), True))
                dets.append((tuple(xyxyn), float(conf)))
                det_indices.append(ri)

        k0 = time.perf_counter()
        upd = tracker.update(dets)
        tracker_ms = (time.perf_counter() - k0) * 1e3

        g0 = time.perf_counter()
        wrists = []
        nose_by_tid = {}  # nose keypoint (kp 0) per track — the reflex's
        # gaze target (Day-11 live feedback: centering the bbox stares at
        # the torso, head pitched down)
        if kps_all is not None and kconf_all is not None:
            xyn = kps_all.xyn.tolist()
            kconf = kconf_all
            for ri in det_indices:
                for side, (wi, _ei) in KP.items():
                    if kconf[ri][wi] >= KP_CONF_MIN:
                        wrists.append((xyn[ri][wi][0], xyn[ri][wi][1]))
            for di, tid in upd.matches.items():
                ri = det_indices[di]
                if kconf[ri][0] >= KP_CONF_MIN:  # 0 = nose
                    nose_by_tid[tid] = [round(xyn[ri][0][0], 4),
                                        round(xyn[ri][0][1], 4)]
            for di, tid in upd.matches.items():
                ri = det_indices[di]
                for side, (wi, ei) in KP.items():
                    if kconf[ri][wi] < KP_CONF_MIN or kconf[ri][ei] < KP_CONF_MIN:
                        continue
                    c = wave.observe(tid, side, t_mono,
                                     xyn[ri][wi][0], xyn[ri][wi][1],
                                     xyn[ri][ei][1], kconf[ri][wi])
                    if c is not None:
                        pub.publish(Event(type="WAVE_DETECTED",
                                          source="perception", confidence=c,
                                          payload={"track_id": tid,
                                                   "side": side,
                                                   "t_frame": t_mono}))
                        save(frame, raw_boxes, upd.tracks, wrists,
                             f"WAVE_t{tid}_{side}_c{c:.2f}")
                        if bench:
                            bench.count("waves_detected")
        for tid in upd.exited:
            wave.forget(tid)
        gesture_ms = (time.perf_counter() - g0) * 1e3
        if bench:
            bench.record("gesture", gesture_ms)

        stage = "detect_first" if first else "detect"
        first = False
        if bench:
            bench.record(stage, detect_ms)
            bench.record("tracker", tracker_ms)
            bench.count("frames_processed")
        win_detect.append(detect_ms)
        win_tracker.append(tracker_ms)
        win_frames += 1

        # frame-time provenance (spec Addendum C): every event names the
        # CAPTURE time of the frame that produced it, one monotonic clock
        for tid in upd.matches.values():
            last_seen_t[tid] = t_mono
        for tid in upd.entered:
            pub.publish(Event(type="PERSON_ENTERED", source="perception",
                              payload={"track_id": tid, "t_frame": t_mono}))
            save(frame, raw_boxes, upd.tracks, wrists, f"ENTER_t{tid}")
        if frames_dir is not None and time.monotonic() - last_periodic_save >= 0.5:
            last_periodic_save = time.monotonic()
            save(frame, raw_boxes, upd.tracks, wrists,
                 f"seq{seq}_n{len(upd.tracks)}")
        for tid in upd.exited:
            pub.publish(Event(type="PERSON_EXITED", source="perception",
                              payload={"track_id": tid, "t_frame": t_mono,
                                       "t_last_seen": last_seen_t.pop(tid, None)}))
        pub.publish(Event(
            type="PERSON_TRACK_UPDATED", source="perception",
            payload={"seq": seq, "t_frame": t_mono,
                     "tracks": [{"id": t.id,
                                 "bbox": [round(v, 4) for v in t.bbox],
                                 "conf": round(t.conf, 3),
                                 "nose": nose_by_tid.get(t.id)}
                                for t in upd.tracks]}))

        now = time.time()
        if now - win_t0 >= 1.0 and win_detect:
            tel.emit("detect_window",
                     fps=round(win_frames / (now - win_t0), 1),
                     detect_p95_ms=round(summarize(win_detect)["p95"], 1),
                     tracker_p95_ms=round(summarize(win_tracker)["p95"], 3),
                     live_tracks=len(upd.tracks))
            win_detect, win_tracker, win_frames, win_t0 = [], [], 0, now
    view.close()
    pub.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    ap.add_argument("--bench", action="store_true")
    ap.add_argument("--model", choices=["pose", "detect"], default="pose")
    ap.add_argument("--save-frames", action="store_true",
                    help="save annotated debug frames (waves, entries, 2/s)")
    args = ap.parse_args()
    if args.bench:
        with Bench(config={"workload": "perception-detector",
                           "detector": f"{WEIGHTS[args.model]} defaults",
                           "consumes": "shm framestore, latest-wins",
                           "save_frames": args.save_frames,
                           "seconds": args.seconds}) as b:
            run(args.seconds, bench=b, model_name=args.model,
                save_frames=args.save_frames)
    else:
        run(args.seconds, model_name=args.model,
            save_frames=args.save_frames)


if __name__ == "__main__":
    main()
