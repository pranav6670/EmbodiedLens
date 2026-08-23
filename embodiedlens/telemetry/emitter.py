"""TelemetryEmitter: §10 records as TELEMETRY events on the component's own
bus channel.

Topology note: each process owns ONE publisher/channel (bus contract), so
telemetry shares the channel with the process's domain events and consumers
filter by type. trace_id ties one interaction together across components
(perception → cognition → action); pass it explicitly — no ambient magic.
"""

import time
import uuid
from contextlib import contextmanager

from embodiedlens.events import Event


def new_trace() -> str:
    return uuid.uuid4().hex[:16]


class TelemetryEmitter:
    def __init__(self, publisher, component: str):
        self._pub = publisher
        self.component = component

    def emit(self, operation: str, ms: float | None = None,
             queue_ms: float | None = None, status: str = "ok",
             trace_id: str | None = None, **extra) -> None:
        self._pub.publish(Event(
            type="TELEMETRY", source=self.component,
            payload={"operation": operation, "ms": ms, "queue_ms": queue_ms,
                     "status": status, "trace_id": trace_id, **extra}))

    @contextmanager
    def op(self, operation: str, trace_id: str | None = None, **extra):
        """Time a block; emits status="error" (and re-raises) on exception."""
        t0 = time.perf_counter()
        try:
            yield
        except Exception:
            self.emit(operation, ms=(time.perf_counter() - t0) * 1e3,
                      status="error", trace_id=trace_id, **extra)
            raise
        self.emit(operation, ms=(time.perf_counter() - t0) * 1e3,
                  trace_id=trace_id, **extra)
