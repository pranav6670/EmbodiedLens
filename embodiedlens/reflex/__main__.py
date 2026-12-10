"""Reflex process runner.

    python -m embodiedlens.reflex --seconds N [--bench]

Subscribes to "perception", drives the robot through RealReachyController
(envelope enforced), publishes its own telemetry on channel "reflex".
Track events are drained-to-latest each cycle so orienting never chases a
stale backlog (latest-wins, same doctrine as frames).
"""

import argparse
import json
import time
import urllib.request

from embodiedlens.arbiter.core import PRIORITY
from embodiedlens.arbiter.intents import (CH_ARBITER, CH_INTENTS_REFLEX,
                                          IntentController)
from embodiedlens.events.bus import EventPublisher, EventSubscriber
from embodiedlens.reachy import RealReachyController
from embodiedlens.reflex.engine import ReflexEngine
from embodiedlens.reflex.settle import AntennaSettle
from embodiedlens.telemetry import TelemetryEmitter
from embodiedlens.tracing import Bench
from embodiedlens.tracing.poller import StatePoller


def run(seconds: float, bench: Bench | None = None) -> None:
    sub = EventSubscriber(["perception"],
                          types=["WAVE_DETECTED", "PERSON_TRACK_UPDATED",
                                 "PERSON_ENTERED", "PERSON_EXITED"])
    pub = EventPublisher("reflex")
    tel = TelemetryEmitter(pub, "reflex")

    def on_latency(ms: float) -> None:
        tel.emit("wave_reflex_dispatch", ms=ms)
        if bench:
            bench.record("wave_reflex_dispatch", ms)
            bench.count("wave_backs")

    _await_daemon()
    # From Day 13 the arbiter is the sole motion owner (spec 2026-08-27):
    # the engine drives an IntentController; this process keeps a REST
    # client for READS ONLY (bench STATE sampling + poller) — its motion
    # methods are never called here.
    state_client = RealReachyController()
    intent_pub = EventPublisher(CH_INTENTS_REFLEX)
    controller = IntentController(intent_pub, owner="reflex",
                                  priority=PRIORITY["SOCIAL_REFLEX"])
    arb_sub = EventSubscriber([CH_ARBITER],
                              types=["LEASE_GRANTED", "LEASE_REVOKED",
                                     "LEASE_REJECTED", "STOP_ACTIVE",
                                     "STOP_RELEASED"])
    # Day 11's known-pose lesson stands: announce neutral (as an intent)
    controller.neutral_pose(duration=1.0)
    def on_orient(angles: dict) -> None:
        if bench:
            bench.event("ORIENT", angles)

    engine = ReflexEngine(controller, on_latency=on_latency,
                          on_orient=on_orient)
    # F5b (amendment, approved 2026-08-28): every antenna gesture rolls the
    # hunting lottery — watch afterwards, re-roll rest if a servo hunts
    settle = AntennaSettle(
        controller, state_client.get_state,
        on_event=(lambda d: bench.event("SETTLE", d)) if bench else None)
    poller = None
    if bench:
        # motor-side timeline (spec Addendum C): fast measured-state stream
        # into the same run artifact the vision events land in
        poller = StatePoller(state_client, bench.run_dir)
        poller.start()
        time.sleep(1.2)  # let neutral finish so the flick is the first motion
        _sync_flick(controller, bench)
        settle.gesture_done()  # the flick is an antenna gesture too
    t_end = time.time() + seconds if seconds > 0 else float("inf")
    try:
        _loop(engine, sub, tel, bench, t_end, state_client, arb_sub, settle)
    except KeyboardInterrupt:
        pass  # clean stop: fall through to neutral + close
    finally:
        controller.neutral_pose(duration=0.8)
        arb_sub.close()
        intent_pub.close()
        if poller is not None:
            time.sleep(1.0)  # capture the final neutral in the state stream
            poller.stop()
            bench.event("POLLER", {
                "samples": poller.samples, "errors": poller.errors,
                "achieved_hz": round(poller.achieved_hz() or 0.0, 1)})
        sub.close()
        pub.close()


def _sync_flick(controller, bench: Bench) -> None:
    """Session-start antenna double-flick (spec Addendum C): the phone<->host
    clock anchor — visible in the iPhone frame AND in state_fast.csv. Must be
    the FIRST antenna motion of the session."""
    bench.event("SYNC_FLICK", {"t_unix": time.time(),
                               "t_mono": time.monotonic()})
    from embodiedlens.reachy.interface import ANTENNA_REST
    for pos in ((1.0, 1.0), (0.0, 0.0), (1.0, 1.0), ANTENNA_REST):
        controller.set_antennas(pos[0], pos[1], duration=0.15)
        controller._sleep(0.22)


def _await_daemon(timeout_s: float = 25.0) -> None:
    """Readable failure instead of a 503 traceback (Day 11: a transient
    motor-serial dropout wedged the backend — 'Motor communication error').
    Tries one backend restart if the daemon reports an error state."""
    deadline = time.time() + timeout_s
    restarted = False
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                    "http://localhost:8000/api/daemon/status", timeout=3) as r:
                d = json.load(r)
            if d.get("state") == "running":
                return
            if d.get("state") == "error" and not restarted:
                print(f"daemon backend error: {d.get('error')} — "
                      "attempting one restart", flush=True)
                restarted = True
                try:
                    urllib.request.urlopen(urllib.request.Request(
                        "http://localhost:8000/api/daemon/restart",
                        method="POST", data=b""), timeout=5)
                except Exception:  # noqa: BLE001 — verified via status loop
                    pass
                time.sleep(8)
        except Exception:  # noqa: BLE001 — daemon may be starting up
            pass
        time.sleep(1)
    raise SystemExit(
        "robot daemon not ready — check the robot's power supply and USB, "
        "then: sudo systemctl restart reachy-mini-daemon")


def _handle(engine, e, bench):
    """Engine dispatch that DEGRADES instead of dying: a transient REST
    failure (daemon hiccup under full pipeline load) is counted and
    survived — two live sessions died at 34.8 s / 23.9 s to single
    uncaught request errors. Errors are visible in the run summary."""
    try:
        return engine.handle(e)
    except Exception:  # noqa: BLE001 — counted, stderr-logged, never silent
        if bench:
            bench.count("engine_errors")
        import traceback
        traceback.print_exc()
        return None


def _drain_arbiter(engine, arb_sub, bench, held: list) -> None:
    """Re-seed on ACQUISITION grants (spec decision 8): grant events fire
    only when the lease was newly acquired, so a grant after a gap means
    the robot may have moved under someone else — resume from its pose."""
    e = arb_sub.recv(timeout_ms=0)
    while e is not None:
        if bench:
            bench.event(e.type, e.payload)
        if e.type == "LEASE_GRANTED" and e.payload.get("owner") == "reflex":
            if not held[0] and e.payload.get("pose"):
                engine.reseed(e.payload["pose"])
            held[0] = True
        elif (e.type in ("LEASE_REVOKED", "LEASE_REJECTED")
              and e.payload.get("owner") == "reflex"):
            held[0] = False
        elif e.type == "STOP_ACTIVE":
            held[0] = False
        e = arb_sub.recv(timeout_ms=0)


def _loop(engine, sub, tel, bench, t_end, state_client, arb_sub,
          settle) -> None:
    next_state_sample = 0.0
    held = [False]
    while time.time() < t_end:
        _drain_arbiter(engine, arb_sub, bench, held)
        sa = settle.tick()  # F5b: non-blocking hunt watch/re-roll
        if bench and sa is not None:
            bench.count(f"settle_{sa}")
        if bench and time.time() >= next_state_sample:
            next_state_sample = time.time() + 0.5
            try:
                s = state_client.get_state()
                bench.event("STATE",
                            {"yaw": round(s.head_pose.get("yaw", 0), 4),
                             "pitch": round(s.head_pose.get("pitch", 0), 4),
                             "body": round(s.body_yaw, 4)})
            except Exception:  # noqa: BLE001 — same degradation doctrine
                bench.count("state_read_errors")
        # drain: handle every wave, but only the NEWEST track update
        latest_track = None
        e = sub.recv(timeout_ms=15)
        while e is not None:
            if e.type == "WAVE_DETECTED":
                if latest_track is not None:  # keep ordering: orient then wave
                    _handle(engine, latest_track, bench)
                    latest_track = None
                if bench:  # correlation anchors (Addendum C): frame capture
                    # time (mono) + publish time (wall) for this wave
                    bench.event("WAVE", {
                        "t_frame": e.payload.get("t_frame"),
                        "t_pub_unix": e.t_unix,
                        "track_id": e.payload.get("track_id"),
                        "side": e.payload.get("side")})
                action = _handle(engine, e, bench)
                if action == "wave_back":
                    settle.gesture_done()
                if bench and action:
                    bench.count(action)
            elif e.type == "PERSON_ENTERED":
                if bench:  # vision timeline archival (Addendum C comp. 1):
                    bench.event("ENTER", e.payload)  # slice B's episodes
            elif e.type == "PERSON_EXITED":
                if bench:
                    bench.event("EXIT", e.payload)
            else:
                if bench:  # full track series, capture-timestamped — the
                    # vision side of the cross-correlation (slice B)
                    bench.event("TRACKS", e.payload)
                latest_track = e
            e = sub.recv(timeout_ms=0)
        if latest_track is not None:
            action = _handle(engine, latest_track, bench)
            if bench and action:
                bench.count(action)
        if engine.tick() == "neutral":
            tel.emit("return_to_neutral")
            settle.gesture_done(delay=1.5)  # neutral's goto flies ~1.0 s
            if bench:
                bench.count("neutrals")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    ap.add_argument("--bench", action="store_true")
    args = ap.parse_args()
    if args.bench:
        with Bench(config={"workload": "reflex-engine",
                           "mappings": "wave->wave_back, track->orient, "
                                       "gone->neutral",
                           "seconds": args.seconds}) as b:
            run(args.seconds, bench=b)
    else:
        run(args.seconds)


if __name__ == "__main__":
    main()
