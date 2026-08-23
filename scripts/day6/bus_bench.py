"""Day 6: event-bus transport shootout (runs on the Jetson).

Candidates (spec §8): Unix domain socket (stream, length-prefixed JSON),
ZeroMQ PUB/SUB over ipc://, and a prototype single-producer/single-consumer
shared-memory ring (50 µs poll — prototype-grade, stated in its config).

Method: 1 publisher (this process) → 1 subscriber (child process), realistic
PERSON_TRACK_UPDATED events (~300 B JSON). Steady phase: 3000 events at
200 Hz (first 100 excluded as warm-up); burst phase: 20000 events at max
rate for throughput. Latency = subscriber monotonic receive time minus
publisher monotonic send stamp (CLOCK_MONOTONIC is system-wide on Linux).
One Bench artifact per transport -> one frozen row each.
"""

import multiprocessing as mp
import os
import socket
import struct
import time
from multiprocessing import shared_memory

from embodiedlens.events import Event
from embodiedlens.tracing import Bench

STEADY_N, STEADY_HZ, WARMUP = 3000, 200, 100
BURST_N = 20000
UDS_PATH = "/tmp/el_bus_bench.sock"
ZMQ_ADDR = "ipc:///tmp/el_bus_bench_zmq"
RING_SLOTS, SLOT_SIZE, RING_HDR = 512, 1024, 16


def make_event(i: int) -> Event:
    return Event(type="PERSON_TRACK_UPDATED", source="bench",
                 confidence=0.87, priority=40,
                 payload={"i": i, "track": 7,
                          "bbox": [0.11, 0.22, 0.33, 0.44],
                          "vel": [0.01, -0.02],
                          "t_mono": time.monotonic()})


def stamp(e: Event) -> bytes:
    e.payload["t_mono"] = time.monotonic()
    return e.to_json()


def paced_publish(send, results_q):
    """Common steady + burst schedule; send(bytes) is transport-specific."""
    next_t = time.monotonic()
    for i in range(STEADY_N):
        send(stamp(make_event(i)))
        next_t += 1.0 / STEADY_HZ
        time.sleep(max(0.0, next_t - time.monotonic()))
    t0 = time.monotonic()
    for i in range(BURST_N):
        send(stamp(make_event(i)))
    burst_send_s = time.monotonic() - t0
    send(Event(type="BENCH_END", source="bench").to_json())
    lats, burst_recv_s, received = results_q.get(timeout=30)
    return lats, burst_send_s, burst_recv_s, received


def sub_collect(recv_iter, results_q):
    """Common subscriber: collect steady latencies, time the burst."""
    lats, received, burst_t0, burst_end = [], 0, None, None
    for frame, t_recv in recv_iter:
        e = Event.from_json(frame)
        if e.type == "BENCH_END":
            burst_end = t_recv
            break
        received += 1
        if received <= STEADY_N:
            if received > WARMUP:
                lats.append((t_recv - e.payload["t_mono"]) * 1e3)
        elif burst_t0 is None:
            burst_t0 = t_recv
    burst_s = (burst_end - burst_t0) if burst_t0 and burst_end else None
    results_q.put((lats, burst_s, received))


# --- Unix domain socket (stream, 4-byte length prefix) ---------------------

def uds_subscriber(results_q):
    if os.path.exists(UDS_PATH):
        os.unlink(UDS_PATH)
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(UDS_PATH)
    srv.listen(1)
    conn, _ = srv.accept()
    buf = b""

    def frames():
        nonlocal buf
        while True:
            while len(buf) < 4:
                buf += conn.recv(65536)
            (n,) = struct.unpack("!I", buf[:4])
            while len(buf) < 4 + n:
                buf += conn.recv(65536)
            frame, buf = buf[4:4 + n], buf[4 + n:]
            yield frame, time.monotonic()

    sub_collect(frames(), results_q)
    conn.close()
    srv.close()


def bench_uds(results_q):
    p = mp.Process(target=uds_subscriber, args=(results_q,), daemon=True)
    p.start()
    time.sleep(0.3)
    c = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    c.connect(UDS_PATH)
    out = paced_publish(lambda b: c.sendall(struct.pack("!I", len(b)) + b),
                        results_q)
    c.close()
    p.join(timeout=5)
    return out


# --- ZeroMQ PUB/SUB over ipc ------------------------------------------------

def zmq_subscriber(results_q, ready_q):
    import zmq
    ctx = zmq.Context()
    s = ctx.socket(zmq.SUB)
    s.connect(ZMQ_ADDR)
    s.setsockopt(zmq.SUBSCRIBE, b"")
    time.sleep(0.3)  # slow-joiner settle
    ready_q.put("ready")

    def frames():
        while True:
            frame = s.recv()
            yield frame, time.monotonic()

    sub_collect(frames(), results_q)
    s.close()
    ctx.term()


def bench_zmq(results_q):
    import zmq
    ctx = zmq.Context()
    pub = ctx.socket(zmq.PUB)
    pub.bind(ZMQ_ADDR)
    ready_q = mp.Queue()
    p = mp.Process(target=zmq_subscriber, args=(results_q, ready_q), daemon=True)
    p.start()
    ready_q.get(timeout=10)
    time.sleep(0.2)
    out = paced_publish(pub.send, results_q)
    pub.close()
    ctx.term()
    p.join(timeout=5)
    return out


# --- Shared-memory SPSC ring (prototype: 50 µs reader poll) -----------------
# Layout: header [0:8] write_seq, [8:16] read_seq; then RING_SLOTS slots of
# SLOT_SIZE: [0:8] slot_seq, [8:12] len, [12:] payload.

def ring_subscriber(results_q, shm_name):
    shm = shared_memory.SharedMemory(name=shm_name)
    buf = shm.buf
    next_seq = 1

    def frames():
        nonlocal next_seq
        while True:
            slot = RING_HDR + ((next_seq - 1) % RING_SLOTS) * SLOT_SIZE
            while struct.unpack_from("<Q", buf, slot)[0] != next_seq:
                time.sleep(0.00005)
            (n,) = struct.unpack_from("<I", buf, slot + 8)
            frame = bytes(buf[slot + 12:slot + 12 + n])
            t = time.monotonic()
            struct.pack_into("<Q", buf, 8, next_seq)  # read_seq ack
            next_seq += 1
            yield frame, t

    sub_collect(frames(), results_q)
    shm.close()


def bench_ring(results_q):
    shm = shared_memory.SharedMemory(create=True,
                                     size=RING_HDR + RING_SLOTS * SLOT_SIZE)
    buf = shm.buf
    buf[:RING_HDR] = b"\x00" * RING_HDR
    p = mp.Process(target=ring_subscriber, args=(results_q, shm.name), daemon=True)
    p.start()
    time.sleep(0.3)
    seq = 0

    def send(frame: bytes):
        nonlocal seq
        seq += 1
        while seq - struct.unpack_from("<Q", buf, 8)[0] > RING_SLOTS - 2:
            time.sleep(0.00005)  # backpressure: wait for reader
        slot = RING_HDR + ((seq - 1) % RING_SLOTS) * SLOT_SIZE
        struct.pack_into("<I", buf, slot + 8, len(frame))
        buf[slot + 12:slot + 12 + len(frame)] = frame
        struct.pack_into("<Q", buf, slot, seq)  # publish slot last

    out = paced_publish(send, results_q)
    p.join(timeout=5)
    shm.close()
    shm.unlink()
    return out


TRANSPORTS = {
    "unix-domain-socket": (bench_uds, "SOCK_STREAM, 4B length prefix, stdlib"),
    "zeromq-ipc": (bench_zmq, "PUB/SUB over ipc://, pyzmq"),
    "shm-ring": (bench_ring, "prototype SPSC ring, 512x1KB slots, 50us poll"),
}


def main() -> None:
    for name, (fn, desc) in TRANSPORTS.items():
        results_q = mp.Queue()
        cfg = {"workload": "day6-bus-transport-bench", "transport": name,
               "detail": desc, "event": "PERSON_TRACK_UPDATED ~300B JSON",
               "steady": f"{STEADY_N} events @ {STEADY_HZ} Hz, first {WARMUP} excluded",
               "burst": f"{BURST_N} events max-rate"}
        try:
            with Bench(config=cfg) as b:
                lats, burst_send_s, burst_recv_s, received = fn(results_q)
                for ms in lats:
                    b.record("publish_deliver", ms)
                b.count("steady_events", STEADY_N)
                b.count("burst_events", BURST_N)
                b.count("received_total", received)
                b.event("BURST_RESULT", {
                    "send_s": round(burst_send_s, 4),
                    "recv_s": round(burst_recv_s, 4) if burst_recv_s else None,
                    "events_per_s_recv": round(BURST_N / burst_recv_s)
                    if burst_recv_s else None})
            print(f"{name}: OK")
        except Exception as e:  # noqa: BLE001 — a transport failing is a result
            print(f"{name}: FAILED — {type(e).__name__}: {e}")


if __name__ == "__main__":
    main()
