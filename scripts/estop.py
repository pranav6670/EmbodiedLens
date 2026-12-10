"""Emergency stop / release / status from any terminal (spec 2026-08-27).

    ssh embodiedlens-jetson '~/reachy_mini_env/bin/python ~/embodiedlens/scripts/estop.py stop'
    ...                                                    scripts/estop.py release
    ...                                                    scripts/estop.py status

The bus is at-most-once (adversarial item 7): `stop` REPEATS the event
until it observes STOP_ACTIVE from the arbiter, and exits nonzero if it
never does — silence is never treated as success. `release` likewise
waits for STOP_RELEASED.
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from embodiedlens.arbiter.intents import CH_ARBITER, CH_SAFETY  # noqa: E402
from embodiedlens.events import Event  # noqa: E402
from embodiedlens.events.bus import EventPublisher, EventSubscriber  # noqa: E402

TIMEOUT_S = 10.0


def _confirm_loop(pub, event_type, payload, want_type) -> bool:
    sub = EventSubscriber([CH_ARBITER], types=[want_type])
    time.sleep(0.3)  # zmq slow-joiner
    deadline = time.time() + TIMEOUT_S
    while time.time() < deadline:
        pub.publish(Event(type=event_type, source="estop", payload=payload))
        t_wait = time.time() + 0.4
        while time.time() < t_wait:
            e = sub.recv(timeout_ms=100)
            if e is not None and e.type == want_type:
                print(f"{want_type}: {e.payload}")
                sub.close()
                return True
    sub.close()
    return False


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "stop":
        pub = EventPublisher(CH_SAFETY)
        ok = _confirm_loop(pub, "SAFETY_STOP",
                           {"source": "estop", "reason": "manual"},
                           "STOP_ACTIVE")
        pub.close()
        if not ok:
            raise SystemExit("NO STOP CONFIRMATION after 10 s — arbiter down? "
                             "Robot may NOT be stopped. Physical action: "
                             "cut power at the plug.")
        print("STOPPED (latched). Release with: estop.py release")
    elif cmd == "release":
        pub = EventPublisher(CH_SAFETY)
        ok = _confirm_loop(pub, "SAFETY_RELEASE", {"source": "estop"},
                           "STOP_RELEASED")
        pub.close()
        print("released" if ok else
              "no release confirmation (arbiter down, or nothing was latched)")
    elif cmd == "status":
        sub = EventSubscriber([CH_ARBITER], types=["STOP_ACTIVE"])
        e = sub.recv(timeout_ms=2500)  # STOP_ACTIVE republishes at 1 Hz
        sub.close()
        print(f"latched: {e.payload}" if e is not None else
              "no STOP_ACTIVE seen in 2.5 s — not latched (or arbiter down)")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
