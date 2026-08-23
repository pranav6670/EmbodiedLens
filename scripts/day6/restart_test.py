"""Day 6 acceptance: the bus survives a restart of either side (runs on the
Jetson).

A child process publishes numbered events at 20 Hz. Phases:
  A) subscriber receives normally;
  B) subscriber closed + recreated -> receives again (the gap while away is
     expected: at-most-once, slow-joiner semantics);
  C) publisher killed -9, a NEW publisher process rebinds the same ipc
     endpoint -> the SAME subscriber receives from it with zero reconnect
     code (zmq auto-reconnect — the reason this transport won).
"""

import multiprocessing as mp
import os
import signal
import time

from embodiedlens.events import Event
from embodiedlens.events.bus import EventPublisher, EventSubscriber


def publisher_proc(start_seq: int) -> None:
    try:
        pub = EventPublisher("restart_test")
        i = start_seq
        while True:
            pub.publish(Event(type="PERSON_TRACK_UPDATED",
                              source=f"pub-{os.getpid()}", payload={"seq": i}))
            i += 1
            time.sleep(0.05)
    except Exception as e:  # noqa: BLE001 — a silent dead child hid phase C's bug
        print(f"PUBLISHER CHILD DIED: {type(e).__name__}: {e}", flush=True)
        raise


def drain(sub: EventSubscriber, n: int, timeout_ms: int = 3000) -> list[int]:
    out: list[int] = []
    for _ in range(n):
        e = sub.recv(timeout_ms=timeout_ms)
        if e is None:
            break
        out.append(e.payload["seq"])
    return out


def main() -> None:
    p1 = mp.Process(target=publisher_proc, args=(0,), daemon=True)
    p1.start()
    sub = EventSubscriber(["restart_test"])
    time.sleep(0.3)

    a = drain(sub, 20)
    assert len(a) == 20, f"phase A: got {len(a)} events"
    print(f"A: subscriber receiving seq {a[0]}..{a[-1]}")

    sub.close()
    time.sleep(0.5)  # away: events published now are missed (at-most-once)
    sub2 = EventSubscriber(["restart_test"])
    time.sleep(0.3)
    b = drain(sub2, 10)
    assert len(b) == 10, f"phase B: got {len(b)} events"
    print(f"B: subscriber RESTART ok; resumed at seq {b[0]} "
          f"(gap of {b[0] - a[-1] - 1} while away — expected, at-most-once)")

    os.kill(p1.pid, signal.SIGKILL)
    p1.join(timeout=3)
    time.sleep(0.3)
    p2 = mp.Process(target=publisher_proc, args=(1000,), daemon=True)
    p2.start()
    c = drain(sub2, 10, timeout_ms=5000)
    assert len(c) == 10 and c[0] >= 1000, f"phase C: got {c[:3]}"
    print(f"C: publisher KILLED, new publisher rebound; same subscriber "
          f"resumed at seq {c[0]} with zero reconnect code")
    p2.kill()
    print("RESTART_TEST_PASS")


if __name__ == "__main__":
    main()
