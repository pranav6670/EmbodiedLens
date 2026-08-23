"""Day 2 smoke test: small first motions + state reads (runs on the Jetson).

Small amplitudes on purpose — first commanded motion of this robot.
Media disabled (media_backend="no_media"): the daemon's media server needs
the GStreamer webrtc rust plugin, deferred to Week 6; camera is measured
directly from /dev/video0 in gate.py.
"""

import json
import time
import urllib.request

import numpy as np
from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose


def rest(path: str):
    t0 = time.perf_counter()
    with urllib.request.urlopen("http://localhost:8000" + path, timeout=5) as r:
        body = r.read()
    return (time.perf_counter() - t0) * 1e3, body


def main() -> None:
    lat = {}
    with ReachyMini(media_backend="no_media") as mini:
        print("connected")
        ms, body = rest("/api/state/full")
        lat["state/full"] = ms
        state = json.loads(body)
        print("state/full keys:", sorted(state.keys()))

        t0 = time.perf_counter()
        mini.goto_target(head=create_head_pose(), antennas=[0.0, 0.0], duration=1.0)
        lat["goto neutral"] = (time.perf_counter() - t0) * 1e3

        t0 = time.perf_counter()
        mini.goto_target(antennas=np.deg2rad([25, -25]), duration=0.8)
        mini.goto_target(antennas=np.deg2rad([-25, 25]), duration=0.8)
        mini.goto_target(antennas=[0.0, 0.0], duration=0.8)
        lat["antenna wiggle x3"] = (time.perf_counter() - t0) * 1e3

        t0 = time.perf_counter()
        mini.goto_target(head=create_head_pose(pitch=8, degrees=True), duration=1.0)
        mini.goto_target(head=create_head_pose(), duration=1.0)
        lat["head pitch +8deg & back"] = (time.perf_counter() - t0) * 1e3

        t0 = time.perf_counter()
        mini.goto_target(body_yaw=np.deg2rad(10), duration=1.0)
        mini.goto_target(body_yaw=0.0, duration=1.0)
        lat["body yaw +10deg & back"] = (time.perf_counter() - t0) * 1e3

        for p in (
            "/api/state/present_head_pose",
            "/api/state/present_antenna_joint_positions",
            "/api/state/present_body_yaw",
            "/api/state/doa",
            "/api/motors/status",
            "/api/volume/current",
        ):
            try:
                ms, body = rest(p)
                lat[p] = ms
                print(f"{p} -> {body[:120]!r}")
            except Exception as e:  # noqa: BLE001 - smoke test records, never hides
                print(f"{p} -> FAILED: {e}")

    print("\nlatencies (ms, includes motion duration for gotos):")
    for k, v in lat.items():
        print(f"  {k}: {v:.1f}")
    print("SMOKE_OK")


if __name__ == "__main__":
    main()
