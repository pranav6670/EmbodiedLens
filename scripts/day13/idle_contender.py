"""Adversarial-11 LIVE check (spec 2026-08-27, amended 2026-08-28): an
IDLE-priority contender hammers HEAD intents while the reflex engine holds
a locked stare. Run DURING a live reflex session, second terminal:

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python \
        ~/embodiedlens/scripts/day13/idle_contender.py 30'

Stand still in the deadband (locked stare) for the whole run.
  PASS — the stare holds: the engine's 0.3 s keepalive renews its lease,
         so every contender request is rejected and this script prints
         nothing but the heartbeat.
  FAIL — a LEASE_GRANTED for this owner prints (the TTL lapsed) and the
         head visibly snaps toward neutral.

Publishes on the safety-cli channel (ephemeral publisher — the estop.py
pattern; the arbiter routes by event TYPE, so INTENTs here reach it).
Don't run estop.py in the same instant.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.arbiter.core import PRIORITY  # noqa: E402
from embodiedlens.arbiter.intents import CH_ARBITER, CH_SAFETY  # noqa: E402
from embodiedlens.events import Event  # noqa: E402
from embodiedlens.events.bus import EventPublisher, EventSubscriber  # noqa: E402

OWNER = "idle-contender"
SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
# neutral head target: envelope-safe, and visibly WRONG vs a held stare —
# a stolen lease can't hide
NEUTRAL = {"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0}


def main() -> None:
    pub = EventPublisher(CH_SAFETY)
    sub = EventSubscriber([CH_ARBITER], types=["LEASE_GRANTED"])
    time.sleep(0.3)  # zmq slow-joiner
    stolen = 0
    sent = 0
    t_end = time.time() + SECONDS
    print(f"contending for HEAD at IDLE({PRIORITY['IDLE']}) for "
          f"{SECONDS:.0f}s — hold the stare...", flush=True)
    while time.time() < t_end:
        pub.publish(Event(type="INTENT", source=OWNER, payload={
            "owner": OWNER, "priority": PRIORITY["IDLE"],
            "resources": ["HEAD"], "action": "set_target",
            "params": {"head_pose": NEUTRAL}, "t_mono": time.monotonic()}))
        sent += 1
        t_wait = time.time() + 0.5
        while time.time() < t_wait:
            e = sub.recv(timeout_ms=100)
            if e is not None and e.payload.get("owner") == OWNER:
                stolen += 1
                print(f"*** LEASE STOLEN ({e.payload}) — adversarial-11 "
                      f"FAIL ***", flush=True)
        if sent % 10 == 0:
            print(f"  {sent} intents sent, {stolen} grants", flush=True)
    sub.close()
    pub.close()
    verdict = "FAIL" if stolen else "PASS"
    print(f"adversarial-11: {verdict} — {sent} intents, {stolen} grants "
          f"to {OWNER}", flush=True)
    raise SystemExit(1 if stolen else 0)


if __name__ == "__main__":
    main()
