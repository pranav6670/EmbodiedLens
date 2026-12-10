"""Observer process (spec 2026-08-28): READ-ONLY resident —

    python -m embodiedlens.observer [--port 8100] [--jsonl-dir DIR]

Subscribes every bus channel, gates into ring + JSONL, derives spans,
serves the dashboard over FastAPI+SSE on :8100, samples jtop + daemon
status for the health strip, and runs the thermal watchdog. Holds NO
motion surface (pinned decision 2) — it can never violate invariant #1
because there is nothing here that can move the robot.
"""

import argparse
import json
import re
import threading
import time
import urllib.request

from embodiedlens.events import Event
from embodiedlens.events.bus import EventPublisher, EventSubscriber
from embodiedlens.observer.hub import SseHub
from embodiedlens.observer.spans import SpanBuilder
from embodiedlens.observer.store import EventStore
from embodiedlens.observer.thermal import ThermalWatchdog
from embodiedlens.tracing.jtopstats import JtopSampler

CHANNELS = ["perception", "intents-reflex", "safety-cli", "arbiter",
            "reflex"]
HEALTH_PERIOD_S = 1.0
DAEMON_POLL_S = 2.0     # read-only /api/daemon/status (KB §2), gentle


def _ram_mb() -> float | None:
    """Used RAM in MB from /proc/meminfo (Linux; None elsewhere)."""
    try:
        info = {}
        with open("/proc/meminfo") as f:
            for line in f:
                k, v = line.split(":", 1)
                info[k] = int(v.strip().split()[0])
        return round((info["MemTotal"] - info["MemAvailable"]) / 1024, 0)
    except Exception:  # noqa: BLE001
        return None


class ProcSampler:
    """htop-lite for OUR processes: /proc scan for `-m embodiedlens.*`
    cmdlines; CPU % from utime+stime deltas between calls; RSS from
    statm. Linux-only; returns [] elsewhere (degradation doctrine)."""

    def __init__(self):
        self._prev: dict[int, tuple[float, float]] = {}  # pid -> (cpu_s, t)
        self._page_kb = 4  # standard on L4T

    def sample(self) -> list[dict]:
        out = []
        try:
            import os
            hz = os.sysconf("SC_CLK_TCK")
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    with open(f"/proc/{pid}/cmdline", "rb") as f:
                        cmd = f.read().decode(errors="ignore")
                    if "-m\x00embodiedlens." not in cmd and \
                       "reachy-mini-daemon" not in cmd:
                        continue
                    if "-m\x00embodiedlens." in cmd:
                        name = cmd.split("-m\x00embodiedlens.")[1] \
                            .split("\x00")[0]
                    else:
                        name = "daemon"
                    with open(f"/proc/{pid}/stat") as f:
                        parts = f.read().rsplit(")", 1)[1].split()
                    cpu_s = (int(parts[11]) + int(parts[12])) / hz
                    with open(f"/proc/{pid}/statm") as f:
                        rss_mb = int(f.read().split()[1]) * self._page_kb / 1024
                    now = time.monotonic()
                    prev = self._prev.get(int(pid))
                    cpu_pct = (round((cpu_s - prev[0]) / (now - prev[1])
                                     * 100, 1)
                               if prev and now > prev[1] else None)
                    self._prev[int(pid)] = (cpu_s, now)
                    out.append({"name": name, "pid": int(pid),
                                "cpu_pct": cpu_pct,
                                "rss_mb": round(rss_mb, 0)})
                except (FileNotFoundError, ProcessLookupError, IndexError,
                        ValueError):
                    continue
        except (AttributeError, OSError, ValueError):
            return []
        return sorted(out, key=lambda p: p["name"])


def _jtop_temp() -> float | None:
    """Best-effort CPU/SOC temp; None = STALE (adversarial 10)."""
    try:
        # thermal zones are cheaper and dependency-free vs a jtop session;
        # zone names verified on L4T R39 (worklog day 1 rig notes)
        best = None
        for zone in range(8):
            try:
                with open(f"/sys/class/thermal/thermal_zone{zone}/temp") as f:
                    t = int(f.read().strip()) / 1000.0
                best = max(best, t) if best is not None else t
            except FileNotFoundError:
                break
        return best
    except Exception:  # noqa: BLE001 — degradation doctrine
        return None


def run(port: int, jsonl_dir: str) -> None:
    store = EventStore(jsonl_dir)
    builder = SpanBuilder()
    hub = SseHub()
    watchdog = ThermalWatchdog()
    alert_pub = EventPublisher("observer")
    health: dict = {"status": "OK", "timeline_mode": "mono"}
    state = {"last_alive_mono": None, "latched": False, "rate_window": [],
             "mono_checked": False}

    def ingest(channel: str, event) -> None:
        frame = store.ingest(channel, event)
        if frame is None:
            return
        state["rate_window"].append(time.monotonic())
        if event.type == "ARBITER_ALIVE":
            state["last_alive_mono"] = time.monotonic()
            if not state["mono_checked"]:
                state["mono_checked"] = True
                skew = abs(frame["t_mono"] - time.monotonic())
                if skew > 60:  # adversarial 11: refuse a silently wrong axis
                    health["timeline_mode"] = "arrival"
        elif event.type == "STOP_ACTIVE":
            state["latched"] = True
        elif event.type == "STOP_RELEASED":
            state["latched"] = False
        hub.broadcast(frame)
        for span in builder.feed(frame):
            hub.broadcast(span.to_frame() | {"seq": frame["seq"]})

    def collector() -> None:
        sub = EventSubscriber(CHANNELS)
        while True:
            e = sub.recv(timeout_ms=100)
            while e is not None:
                try:
                    # channel isn't carried by the subscriber; source is the
                    # honest available label for the transcript
                    ingest(e.source, e)
                except Exception:  # noqa: BLE001 — degradation doctrine
                    import traceback
                    traceback.print_exc()
                e = sub.recv(timeout_ms=0)

    def vitals_loop() -> None:
        """2 Hz read-only /api/state/full → ROBOT_STATE frames (visual-
        identity amendment): head/body/antenna traces + motor mode for
        the vitals strip. Rides the same disturbance freeze row."""
        while True:
            try:
                with urllib.request.urlopen(
                        "http://localhost:8000/api/state/full",
                        timeout=2) as r:
                    s = json.load(r)
                hp = s.get("head_pose") or {}
                ingest("observer", Event(
                    type="ROBOT_STATE", source="observer",
                    payload={"t_mono": time.monotonic(),
                             "yaw": hp.get("yaw"), "pitch": hp.get("pitch"),
                             "body_yaw": s.get("body_yaw"),
                             "antennas": s.get("antennas_position"),
                             "mode": s.get("control_mode")}))
            except Exception:  # noqa: BLE001 — robot off = no vitals, fine
                pass
            time.sleep(0.5)

    jtop_sampler = JtopSampler(interval_s=1.0)
    jtop_sampler.start()   # degrades to None-stats off-Jetson, recorded
    proc_sampler = ProcSampler()

    def _jetson_stats() -> dict:
        """Latest jtop snapshot (gpu/cpu/ram/power/fan/temp), else
        procfs/sysfs fallbacks. Rows trimmed — resident process."""
        if jtop_sampler.rows:
            del jtop_sampler.rows[:-5]
            _, s = jtop_sampler.rows[-1]
            cpus = [v for k, v in s.items()
                    if k.startswith("CPU") and isinstance(v, (int, float))]
            return {"temp_c": s.get("Temp tj"),
                    "gpu_pct": s.get("GPU"),
                    "cpu_pct": round(sum(cpus) / len(cpus), 1) if cpus else None,
                    "ram_frac": s.get("RAM"),
                    "swap_frac": s.get("SWAP"),
                    "nvp": s.get("nvp model"),
                    "power_w": round(s.get("Power TOT", 0) / 1000, 2)
                    if s.get("Power TOT") is not None else None,
                    "fan_pct": round(s.get("Fan pwmfan0", 0), 0)
                    if s.get("Fan pwmfan0") is not None else None}
        return {"temp_c": _jtop_temp(), "gpu_pct": None, "cpu_pct": None,
                "ram_frac": None, "swap_frac": None, "nvp": None,
                "power_w": None, "fan_pct": None}

    _LOOP_RE = re.compile(
        r"period=~([\d.]+)ms.*?read_dt=~([\d.]+)\s*ms.*?write_dt=~([\d.]+)")

    def health_loop() -> None:
        daemon_state = {"state": "unknown"}
        reachy = {}
        next_daemon = 0.0
        while True:
            now = time.monotonic()
            js = _jetson_stats()
            temp = js["temp_c"]
            alert = watchdog.sample(temp)
            if alert is not None:
                ev = Event(type="THERMAL_ALERT", source="observer",
                           payload=alert | {"t_mono": now})
                alert_pub.publish(ev)
                ingest("observer", ev)
            if now >= next_daemon:
                next_daemon = now + DAEMON_POLL_S
                try:
                    with urllib.request.urlopen(
                            "http://localhost:8000/api/daemon/status",
                            timeout=2) as r:
                        d = json.load(r)
                    bs = d.get("backend_status") or {}
                    ls = bs.get("control_loop_stats") or {}
                    m = _LOOP_RE.search(str(ls.get("motor_controller", "")))
                    reachy = {
                        "loop_hz": round(
                            ls.get("mean_control_loop_frequency") or 0, 1),
                        "loop_err": ls.get("nb_error"),
                        "loop_period_ms": float(m.group(1)) if m else None,
                        "loop_read_ms": float(m.group(2)) if m else None,
                        "loop_write_ms": float(m.group(3)) if m else None}
                    daemon_state = {"state": d.get("state"),
                                    "motors": bs.get("motor_control_mode")}
                except Exception:  # noqa: BLE001
                    daemon_state = {"state": "unreachable"}
                    reachy = {}
            cutoff = now - 10
            state["rate_window"] = [t for t in state["rate_window"]
                                    if t > cutoff]
            alive_age = (None if state["last_alive_mono"] is None
                         else round(now - state["last_alive_mono"], 1))
            health.update({
                "temp_c": temp, "temp_stale": watchdog.stale,
                "ram_mb": _ram_mb(),
                "procs": proc_sampler.sample(),
                **js, **reachy,
                "daemon": daemon_state,
                "arbiter_alive_age_s": alive_age,
                "latched": state["latched"],
                "events_per_s": round(len(state["rate_window"]) / 10, 1),
                "status": ("STOP LATCHED" if state["latched"] else
                           "THERMAL" if alert else
                           "OK" if alive_age is not None and alive_age < 5
                           else "ARBITER DOWN"),
            })
            hub.broadcast({"seq": -1, "t_mono": now, "type": "HEALTH",
                           "payload": dict(health)})
            time.sleep(HEALTH_PERIOD_S)

    threading.Thread(target=collector, daemon=True).start()
    threading.Thread(target=vitals_loop, daemon=True).start()
    threading.Thread(target=health_loop, daemon=True).start()

    from embodiedlens.observer.server import build_app
    import uvicorn
    uvicorn.run(build_app(store, builder, hub, health),
                host="0.0.0.0", port=port, log_level="warning")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8100)
    ap.add_argument("--jsonl-dir", default="results-out/observer")
    args = ap.parse_args()
    run(args.port, args.jsonl_dir)


if __name__ == "__main__":
    main()
