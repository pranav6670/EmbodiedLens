"""A4 — FastAPI wiring (thin by design: all testable logic lives in
store/spans/thermal/hub; this file only routes). Jetson-side imports
(fastapi) — integration is exercised on target, per the same doctrine as
the zmq bus tests."""

import json
import os

from fastapi import FastAPI
from fastapi.responses import (FileResponse, Response,
                                StreamingResponse)

STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "static")
SSE_POLL_S = 0.25


def build_app(store, builder, hub, health: dict) -> FastAPI:
    app = FastAPI(title="embodiedlens-observer")

    @app.get("/")
    def index():
        return FileResponse(os.path.join(STATIC_DIR, "index.html"))

    @app.get("/health")
    def get_health():
        return health

    frame_view = {"v": None}

    @app.get("/frame.jpg")
    def frame_jpg():
        """Perception viewfinder: latest shm frame, downscaled JPEG.
        READ-ONLY on the framestore (the capture process owns it).
        404s honestly when no capture is running or cv2 is absent."""
        try:
            import cv2
            import numpy as np
            if frame_view["v"] is None:
                from embodiedlens.perception.camera import FRAME_BYTES
                from embodiedlens.perception.framestore import FrameView
                frame_view["v"] = FrameView(max_bytes=FRAME_BYTES)
            got = frame_view["v"].latest()
            if got is None:
                return Response(status_code=404)
            data, w, h, _seq, t_mono = got
            img = np.frombuffer(data, dtype=np.uint8).reshape(h, w, 3)
            scale = 480 / w
            img = cv2.resize(img, (480, int(h * scale)))
            ok, jpg = cv2.imencode(".jpg", img,
                                   [cv2.IMWRITE_JPEG_QUALITY, 70])
            if not ok:
                return Response(status_code=500)
            return Response(content=jpg.tobytes(), media_type="image/jpeg",
                            headers={"X-Frame-T-Mono": str(t_mono),
                                     "Cache-Control": "no-store"})
        except Exception:  # noqa: BLE001 — no capture / no cv2 / stale shm
            frame_view["v"] = None
            return Response(status_code=404)

    @app.get("/events")
    def events():
        # catch-up = ring snapshot + currently-open spans (a fresh browser
        # must see a stare that started before the ring window)
        prologue = [s.to_frame() | {"seq": -1} for s in builder.open_spans()]
        client = hub.attach(store.ring())

        def stream():
            reported_drops = 0
            try:
                for f in prologue:
                    yield f"data: {json.dumps(f)}\n\n"
                while True:
                    client.wait(SSE_POLL_S)
                    for f in client.drain():
                        yield f"data: {json.dumps(f)}\n\n"
                    if client.dropped != reported_drops:
                        # adversarial 1: dropped frames are VISIBLE, and an
                        # SSE comment is invisible to EventSource — so a
                        # real frame it is
                        reported_drops = client.dropped
                        yield ("data: " + json.dumps(
                            {"seq": -1, "type": "META",
                             "payload": {"dropped": reported_drops}})
                            + "\n\n")
                    yield ": ka\n\n"
            finally:
                hub.detach(client)

        return StreamingResponse(stream(), media_type="text/event-stream")

    return app
