"""A2 — server-side lease-span derivation (spec 2026-08-28, decision 3):
the bus speaks instants (GRANTED / REVOKED / expired); the swimlane needs
spans. Deriving them here keeps the dashboard's canvas JS a dumb renderer
and keeps the only stateful logic inside the test suite's reach.

At-most-once honesty (adversarial 4): a lost REVOKED would leave a span
open forever. When an ARBITER_ALIVE heartbeat contradicts an open span
that has been silent for > 2×TTL, the span closes with end_reason
"assumed" — drawn dashed by the dashboard, never silently wrong. A
re-grant over a stale open span closes it "assumed" the same way.
"""

from dataclasses import dataclass

from embodiedlens.arbiter.core import LEASE_TTL_S

ASSUME_AFTER_S = 2 * LEASE_TTL_S


@dataclass
class Span:
    resource: str
    owner: str
    priority: int
    t_start: float
    t_end: float | None
    end_reason: str | None   # revoked | ttl | stop | assumed | None=open
    pose: dict | None = None

    def to_frame(self) -> dict:
        return {"type": "SPAN", "resource": self.resource,
                "owner": self.owner, "priority": self.priority,
                "t_start": self.t_start, "t_end": self.t_end,
                "end_reason": self.end_reason}


class SpanBuilder:
    def __init__(self):
        self._open: dict[str, Span] = {}          # resource -> span
        self._last_activity: dict[str, float] = {}  # resource -> t_mono
        self._stop: Span | None = None

    def open_spans(self) -> list[Span]:
        out = list(self._open.values())
        if self._stop is not None:
            out.append(self._stop)
        return out

    def feed(self, frame: dict) -> list[Span]:
        """Returns spans CLOSED by this frame (possibly empty)."""
        t = frame["t_mono"]
        p = frame.get("payload") or {}
        typ = frame["type"]
        closed: list[Span] = []
        if typ == "LEASE_GRANTED":
            for r in p.get("resources", []):
                stale = self._open.pop(r, None)
                if stale is not None:   # missed its end: close honestly
                    stale.t_end, stale.end_reason = t, "assumed"
                    closed.append(stale)
                self._open[r] = Span(resource=r, owner=p.get("owner", "?"),
                                     priority=int(p.get("priority", 0)),
                                     t_start=t, t_end=None, end_reason=None,
                                     pose=p.get("pose"))
                self._last_activity[r] = t
        elif typ == "LEASE_REVOKED":
            r = p.get("resource")
            span = self._open.pop(r, None)
            if span is not None:
                by = p.get("by", "")
                span.t_end = t
                span.end_reason = by if by in ("ttl", "stop") else "revoked"
                closed.append(span)
        elif typ == "STOP_ACTIVE":
            if self._stop is None:      # 1 Hz republish never spawns spans
                self._stop = Span(resource="STOP",
                                  owner=p.get("source", "?"), priority=100,
                                  t_start=t, t_end=None, end_reason=None)
        elif typ == "STOP_RELEASED":
            if self._stop is not None:
                self._stop.t_end, self._stop.end_reason = t, "revoked"
                closed.append(self._stop)
                self._stop = None
        elif typ == "ARBITER_ALIVE":
            count = p.get("lease_count")
            if isinstance(count, int) and count < len(self._open):
                for r, span in list(self._open.items()):
                    if t - self._last_activity.get(r, t) > ASSUME_AFTER_S:
                        span.t_end, span.end_reason = t, "assumed"
                        closed.append(self._open.pop(r))
        return closed
