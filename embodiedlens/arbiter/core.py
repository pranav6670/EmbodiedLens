"""Arbiter core (spec 2026-08-27, blueprint §13): deterministic action
arbitration + time-bounded resource leases. Pure logic — injectable clock,
state-reader, and event sink; no bus, no robot, fully testable on the Mac.

The runner (slice B) is the sole owner of RealReachyController and maps
this core's decisions onto it. The core NEVER originates motion; the
freeze pose returned by stop() is the single exception, and even that is
executed by the runner, not here.

Determinism contract: single-threaded, decisions are pure functions of
(event arrival order, injected clock). The five-way conflict test runs
the same sequence twice and asserts bit-identical transcripts.
"""

import time
from dataclasses import dataclass

# Blueprint §13, verbatim.
PRIORITY = {"EMERGENCY_STOP": 100, "SAFETY": 90, "REMOTE_MANUAL": 80,
            "DIRECT_USER_COMMAND": 70, "CONVERSATION": 60,
            "SOCIAL_REFLEX": 50, "AUTONOMOUS_PERCEPTION": 40, "IDLE": 20}
RESOURCES = ("HEAD", "BODY", "ANTENNA_LEFT", "ANTENNA_RIGHT",
             "SPEAKER", "CAMERA")
LEASE_TTL_S = 0.6   # auto-renewed on use; quiet holders expire silently


@dataclass
class Lease:
    owner: str
    resource: str
    priority: int
    granted_at: float
    expires_at: float


class Arbiter:
    def __init__(self, state_reader=None, on_event=None, now=time.monotonic):
        self._read = state_reader or (lambda: {})
        self._emit = on_event or (lambda t, p: None)
        self._now = now
        self.leases: dict[str, Lease] = {}
        self.stop_latched = False
        self.stop_reason: str | None = None
        self.stop_since: float | None = None

    # -- intents ---------------------------------------------------------

    def request(self, owner: str, priority: int, resources: list[str]):
        """Atomic lease request: all resources or none. Returns
        (outcome, info) where outcome is granted|rejected|stopped-blocked
        ('rejected' with reason 'stop_latched')."""
        now = self._now()
        self._expire(now)
        if self.stop_latched:
            return ("rejected", {"reason": "stop_latched"})
        bad = [r for r in resources if r not in RESOURCES]
        if bad:
            return ("rejected", {"reason": f"unknown resources {bad}"})
        # feasibility pass (atomicity: touch nothing unless all grantable)
        to_preempt = []
        for r in resources:
            lease = self.leases.get(r)
            if lease is None or lease.owner == owner:
                continue
            if lease.priority < priority:
                to_preempt.append(lease)
            else:  # higher OR EQUAL holds: equals never preempt
                return ("rejected", {"reason": "held", "resource": r,
                                     "held_by": lease.owner,
                                     "priority": lease.priority})
        # pure renewal (owner already holds everything requested): extend
        # quietly — no event, no pose read. LEASE_GRANTED therefore means
        # ACQUISITION, which is exactly when holders must re-seed (spec
        # decision 8) and keeps 20 Hz streams from emitting per-frame grants.
        renewal = all((l := self.leases.get(r)) is not None and l.owner == owner
                      for r in resources)
        for lease in to_preempt:
            del self.leases[lease.resource]
            self._emit("LEASE_REVOKED", {"owner": lease.owner,
                                         "resource": lease.resource,
                                         "by": owner})
        for r in resources:
            self.leases[r] = Lease(owner, r, priority, now, now + LEASE_TTL_S)
        if renewal:
            return ("granted", {"renewed": True})
        pose = self._read()
        self._emit("LEASE_GRANTED", {"owner": owner, "resources": list(resources),
                                     "priority": priority, "pose": pose})
        return ("granted", {"pose": pose,
                            "preempted": [l.owner for l in to_preempt]})

    # -- safety ------------------------------------------------------------

    def stop(self, source: str, reason: str):
        """Latch the stop (idempotent), revoke every lease, and return the
        measured pose the runner must freeze-and-hold at."""
        now = self._now()
        for lease in list(self.leases.values()):
            self._emit("LEASE_REVOKED", {"owner": lease.owner,
                                         "resource": lease.resource,
                                         "by": "stop"})
        self.leases = {}
        if not self.stop_latched:
            self.stop_latched = True
            self.stop_reason = reason
            self.stop_since = now
        pose = self._read()
        self._emit("STOP_ACTIVE", {"source": source, "reason": self.stop_reason,
                                   "since": self.stop_since})
        return ("stopped", {"freeze_pose": pose})

    def release(self, source: str):
        if not self.stop_latched:
            return ("noop", {})
        self.stop_latched = False
        self.stop_reason = None
        self.stop_since = None
        self._emit("STOP_RELEASED", {"source": source})
        return ("released", {})

    # -- housekeeping --------------------------------------------------------

    def tick(self):
        """Expire quiet leases (silent free: no motion ever originates
        here). Call periodically from the runner loop."""
        self._expire(self._now())

    def _expire(self, now: float) -> None:
        for r, lease in list(self.leases.items()):
            if now > lease.expires_at:
                del self.leases[r]
                self._emit("LEASE_REVOKED", {"owner": lease.owner,
                                             "resource": r, "by": "ttl"})
