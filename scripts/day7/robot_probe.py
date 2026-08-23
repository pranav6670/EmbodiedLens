"""Robot telemetry probe (Jetson): 2 Hz state heartbeats on channel "robot",
plus a periodic demonstration action (antenna blink) whose trace_id spans
ACTION_STARTED → ACTION_COMPLETED. Interim §10 source — the real action path
arrives with the reflex engine (Day 11)."""

import argparse
import time

from embodiedlens.events import Event
from embodiedlens.events.bus import EventPublisher
from embodiedlens.reachy import RealReachyController
from embodiedlens.telemetry import TelemetryEmitter, new_trace


def main(seconds: float, blink_every_s: float) -> None:
    pub = EventPublisher("robot")
    tel = TelemetryEmitter(pub, "robot")
    c = RealReachyController()
    t_end = time.time() + seconds if seconds > 0 else float("inf")
    next_blink = time.time() + 2.0  # first blink early so short demos see one
    while time.time() < t_end:
        with tel.op("get_state"):
            s = c.get_state()
        tel.emit("robot_state",
                 head_yaw=round(s.head_pose.get("yaw", 0.0), 3),
                 head_pitch=round(s.head_pose.get("pitch", 0.0), 3),
                 body_yaw=round(s.body_yaw, 3),
                 mode=s.control_mode)
        if time.time() >= next_blink:
            trace = new_trace()
            pub.publish(Event(type="ACTION_STARTED", source="robot",
                              payload={"action": "antenna_blink",
                                       "trace_id": trace}))
            with tel.op("antenna_blink", trace_id=trace):
                c.set_antennas(0.25, -0.25, duration=0.3)
                time.sleep(0.35)
                c.set_antennas(0.0, 0.0, duration=0.3)
                time.sleep(0.35)
            pub.publish(Event(type="ACTION_COMPLETED", source="robot",
                              payload={"action": "antenna_blink",
                                       "trace_id": trace}))
            next_blink = time.time() + blink_every_s
        time.sleep(0.5)
    pub.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    ap.add_argument("--blink-every", type=float, default=20.0)
    args = ap.parse_args()
    main(args.seconds, args.blink_every)
