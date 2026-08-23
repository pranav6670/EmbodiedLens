"""§10 terminal dashboard (Jetson): FPS, GPU, RAM, events/sec, last action,
and Reachy state — live from bus channels ("robot", "camera") plus local
tegrastats. Output-only: renders in-place on a TTY, plain blocks otherwise
(so a redirected run is itself the gate artifact)."""

import argparse
import sys
import time
from collections import deque

from embodiedlens.events.bus import EventSubscriber
from embodiedlens.tracing.tegrastats import TegrastatsSampler


def main(seconds: float) -> None:
    sub = EventSubscriber(["robot", "camera"])
    sampler = TegrastatsSampler(interval_ms=1000)
    sampler.start()
    fps = None
    robot = {}
    last_action = "-"
    last_action_t = None
    seen: dict[str, float] = {}
    recent = deque(maxlen=512)  # event timestamps for events/sec
    t_end = time.time() + seconds if seconds > 0 else float("inf")
    next_render = time.time()
    is_tty = sys.stdout.isatty()

    while time.time() < t_end:
        e = sub.recv(timeout_ms=100)
        now = time.time()
        if e is not None:
            recent.append(now)
            seen[e.source] = now
            if e.type == "TELEMETRY":
                p = e.payload
                if e.source == "camera" and p.get("operation") == "capture":
                    fps = p.get("fps")
                elif e.source == "robot" and p.get("operation") == "robot_state":
                    robot = p
            elif e.type.startswith("ACTION_"):
                last_action = (f"{e.payload.get('action', '?')} "
                               f"{e.type.removeprefix('ACTION_')} "
                               f"trace {str(e.payload.get('trace_id'))[:8]}")
                last_action_t = now
        if now < next_render:
            continue
        next_render = now + 1.0
        sysrow = sampler.rows[-1][1] if sampler.rows else {}
        evps = sum(1 for t in recent if now - t <= 5.0) / 5.0
        age = f" ({now - last_action_t:.0f}s ago)" if last_action_t else ""
        comps = " ".join(f"{c}({now - t:.1f}s)" for c, t in sorted(seen.items()))
        lines = [
            f"EmbodiedLens dashboard — {time.strftime('%H:%M:%S')}",
            f"camera FPS : {fps if fps is not None else '—'}",
            f"system     : GPU {sysrow.get('gpu_pct', '—')}% | "
            f"RAM {sysrow.get('ram_used_mb', '—')}/{sysrow.get('ram_total_mb', '—')} MB | "
            f"temp {sysrow.get('temp_max_c', '—')} C | "
            f"power {sysrow.get('power_in_mw', '—')} mW",
            f"events/sec : {evps:.1f} (5 s window)",
            f"last action: {last_action}{age}",
            f"reachy     : yaw {robot.get('head_yaw', '—')} "
            f"pitch {robot.get('head_pitch', '—')} "
            f"body {robot.get('body_yaw', '—')} | mode {robot.get('mode', '—')}",
            f"components : {comps or '—'}",
        ]
        if is_tty:
            sys.stdout.write("\x1b[H\x1b[2J" + "\n".join(lines) + "\n")
        else:
            sys.stdout.write("\n".join(lines) + "\n" + "-" * 64 + "\n")
        sys.stdout.flush()
    sampler.stop()
    sub.close()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    main(ap.parse_args().seconds)
