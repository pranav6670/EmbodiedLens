"""Safety-stop p99 session (spec 2026-08-27 freeze target: decision →
dispatch+ack p99 vs ≤50 ms). Drives N stop/release cycles against a
RUNNING arbiter; the latency itself is measured arbiter-side (bench stage
"safety_stop" inside ArbiterRunner._stop) — this script only triggers and
verifies each cycle's confirmations.

Terminal 1:  ~/reachy_mini_env/bin/python -m embodiedlens.arbiter --bench
Terminal 2:  ~/reachy_mini_env/bin/python \
                 ~/embodiedlens/scripts/day13/stop_latency_session.py 100

Then Ctrl-C the arbiter; its results-out/run_NNNN/latency.csv carries the
safety_stop rows the freeze row is computed from. Robot may be asleep OR
awake-and-idle: a stop with nothing running still exercises the full
decision→dispatch+ack path (stop() cancels zero moves, set_target holds).
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from embodiedlens.arbiter.intents import CH_ARBITER, CH_SAFETY  # noqa: E402
from embodiedlens.events import Event  # noqa: E402
from embodiedlens.events.bus import EventPublisher, EventSubscriber  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 100
CYCLE_TIMEOUT_S = 5.0


def _await(sub, want_type: str, deadline: float):
    while time.time() < deadline:
        e = sub.recv(timeout_ms=100)
        if e is not None and e.type == want_type:
            return e
    return None


def main() -> None:
    pub = EventPublisher(CH_SAFETY)
    sub = EventSubscriber([CH_ARBITER], types=["STOP_ACTIVE", "STOP_RELEASED"])
    time.sleep(0.3)  # zmq slow-joiner
    ok = 0
    for i in range(N):
        deadline = time.time() + CYCLE_TIMEOUT_S
        pub.publish(Event(type="SAFETY_STOP", source="stop-session",
                          payload={"source": "stop-session",
                                   "reason": f"p99-cycle-{i}"}))
        if _await(sub, "STOP_ACTIVE", deadline) is None:
            print(f"cycle {i}: NO STOP_ACTIVE in {CYCLE_TIMEOUT_S}s — "
                  f"aborting (arbiter down?)", flush=True)
            break
        pub.publish(Event(type="SAFETY_RELEASE", source="stop-session",
                          payload={"source": "stop-session"}))
        if _await(sub, "STOP_RELEASED", deadline) is None:
            print(f"cycle {i}: stop latched but NO STOP_RELEASED — robot "
                  f"is in freeze-and-hold; release manually via estop.py",
                  flush=True)
            break
        ok += 1
        if (i + 1) % 10 == 0:
            print(f"  {i + 1}/{N} cycles", flush=True)
        time.sleep(0.2)  # let the 1 Hz republish window clear between cycles
    sub.close()
    pub.close()
    print(f"{ok}/{N} stop/release cycles confirmed — now Ctrl-C the "
          f"arbiter and read its run_NNNN/latency.csv (stage safety_stop)",
          flush=True)
    raise SystemExit(0 if ok == N else 1)


if __name__ == "__main__":
    main()
