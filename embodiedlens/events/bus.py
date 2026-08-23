"""Event bus v1: ZeroMQ PUB/SUB over ipc://.

Transport chosen by measurement (numbers.md #13–#15, run_0011–0013): every
candidate sat ≤0.9 ms worst-case publish→deliver — noise against the 150 ms
reflex budget — so the decision fell to operational qualities. ZeroMQ gives
fan-out to N subscribers and automatic reconnection when either side
restarts (Day 6's acceptance, and the seed of Phase-21 graceful
degradation) built-in; the alternatives hand-roll both. The shm ring was
fastest (p50 0.17 ms) but single-consumer and prototype-grade — re-evaluate
only if a frozen row ever shows bus latency material in a budget.

Topology v1: each publishing process binds its own channel endpoint
(ipc:///tmp/embodiedlens/<channel>.ipc); subscribers connect to the
channels they need and can filter by event type (zmq prefix subscription on
a type topic frame).

Delivery semantics: fire-and-forget, at-most-once. A subscriber that starts
(or restarts) late misses earlier events — consumers recover state by
querying, never by assuming replay (PUB/SUB slow-joiner is inherent).
"""

import os

import zmq

from embodiedlens.events.schema import Event

IPC_DIR = "/tmp/embodiedlens"
_ctx: zmq.Context | None = None
_ctx_pid: int | None = None


def _context() -> zmq.Context:
    """Per-process context. zmq contexts are NOT fork-safe: a child forked
    after this module created a context inherits a broken copy and its
    sockets silently go nowhere (found by the Day-6 restart test, phase C —
    the replacement publisher 'worked' and published into the void). The
    PID guard gives every process its own context."""
    global _ctx, _ctx_pid
    if _ctx is None or _ctx_pid != os.getpid():
        _ctx = zmq.Context()
        _ctx_pid = os.getpid()
    return _ctx


def _endpoint(channel: str) -> str:
    os.makedirs(IPC_DIR, exist_ok=True)
    return f"ipc://{IPC_DIR}/{channel}.ipc"


class EventPublisher:
    """One publisher per channel (topology contract). Binding unlinks a
    stale socket file first: a SIGKILLed publisher leaves its ipc file
    behind and zmq's bind does NOT unlink it — the replacement process
    would die on EADDRINUSE (found by the Day-6 restart test, phase C).
    Under the one-publisher contract a pre-existing file is always a
    corpse."""

    def __init__(self, channel: str):
        self.channel = channel
        endpoint = _endpoint(channel)
        path = endpoint[len("ipc://"):]
        if os.path.exists(path):
            os.unlink(path)
        self._sock = _context().socket(zmq.PUB)
        self._sock.bind(endpoint)

    def publish(self, event: Event) -> None:
        self._sock.send_multipart([event.type.encode(), event.to_json()])

    def close(self) -> None:
        self._sock.close(linger=0)


class EventSubscriber:
    def __init__(self, channels: list[str], types: list[str] | None = None):
        """Subscribe to channels; types=None means all events."""
        self._sock = _context().socket(zmq.SUB)
        for ch in channels:
            self._sock.connect(_endpoint(ch))
        for t in (types if types is not None else [""]):
            self._sock.setsockopt(zmq.SUBSCRIBE, t.encode())

    def recv(self, timeout_ms: int | None = None) -> Event | None:
        """Next event, or None on timeout (timeout_ms=None blocks)."""
        if timeout_ms is not None and not self._sock.poll(timeout_ms):
            return None
        _topic, payload = self._sock.recv_multipart()
        return Event.from_json(payload)

    def __iter__(self):
        while True:
            yield self.recv()

    def close(self) -> None:
        self._sock.close(linger=0)
