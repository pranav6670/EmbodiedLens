"""Arbiter process runner (spec 2026-08-27, slice B).

    python -m embodiedlens.arbiter [--seconds N] [--bench]

Sole owner of RealReachyController. Subscribes behavior intent channels +
the safety channel; publishes lease/stop events on "arbiter". SIGINT ends
in freeze-and-hold, never neutral (the arbiter originates no motion).
"""

import argparse
import json
import time
import urllib.request

from embodiedlens.arbiter.intents import CH_ARBITER, CH_INTENTS_REFLEX, CH_SAFETY
from embodiedlens.arbiter.runner import ArbiterRunner
from embodiedlens.events import Event
from embodiedlens.events.bus import EventPublisher, EventSubscriber
from embodiedlens.reachy import RealReachyController
from embodiedlens.tracing import Bench


def _await_daemon(timeout_s: float = 25.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(
                    "http://localhost:8000/api/daemon/status", timeout=3) as r:
                if json.load(r).get("state") == "running":
                    return
        except Exception:  # noqa: BLE001 — starting up
            pass
        time.sleep(1)
    raise SystemExit("robot daemon not ready — check power/USB, then "
                     "sudo systemctl restart reachy-mini-daemon")


def run(seconds: float, bench: Bench | None = None) -> None:
    _await_daemon()
    sub = EventSubscriber([CH_INTENTS_REFLEX, CH_SAFETY],
                          types=["INTENT", "SAFETY_STOP", "SAFETY_RELEASE"])
    pub = EventPublisher(CH_ARBITER)
    runner = ArbiterRunner(RealReachyController(), pub, bench=bench)
    pub.publish(Event(type="ARBITER_READY", source="arbiter",
                      payload={"t_mono": time.monotonic()}))
    t_end = time.time() + seconds if seconds > 0 else float("inf")
    try:
        while time.time() < t_end:
            e = sub.recv(timeout_ms=10)
            while e is not None:
                action = runner.handle(e)
                if bench and action:
                    bench.count(action)
                e = sub.recv(timeout_ms=0)
            runner.tick()
    except KeyboardInterrupt:
        pass
    finally:
        runner.freeze_and_hold()
        sub.close()
        pub.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=0, help="0 = forever")
    ap.add_argument("--bench", action="store_true")
    args = ap.parse_args()
    if args.bench:
        with Bench(config={"workload": "arbiter",
                           "spec": "2026-08-27-arbitration-design",
                           "seconds": args.seconds}) as b:
            run(args.seconds, bench=b)
    else:
        run(args.seconds)


if __name__ == "__main__":
    main()
