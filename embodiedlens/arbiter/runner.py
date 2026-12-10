"""Arbiter runner logic (spec 2026-08-27 + Amendment 2026-08-28) — the
ONLY holder of a motion-capable controller from Day 13 on.

Separated from __main__ so the event→action glue is testable against
MockReachyController: intent execution, the freeze-and-hold stop path,
latch enforcement, TTL ticking, STOP_ACTIVE republish. The core stays
pure; this class owns the side effects.

Amendment 2026-08-28 (live-session findings F1–F5):
  * per-command slew clamp on set_target (A1) — the anchor is the last
    DISPATCHED pose, re-set to the MEASURED pose on every acquisition
    and every stop, so any handover's first command steps gently from
    reality instead of jumping (the "snap was not gentle" fixes);
  * `hold` intents renew leases and execute nothing (A2);
  * goto duration floor (item 15);
  * 1 Hz ARBITER_ALIVE heartbeat (A4).
"""

import time

from embodiedlens.arbiter.core import Arbiter
from embodiedlens.events import Event

STOP_REPUBLISH_S = 1.0
ALIVE_PERIOD_S = 1.0
# Slew ceilings per DISPATCHED command (spec A1): 2.4× a well-behaved
# stream's 0.05 rad steps — never engages in normal tracking, only on
# misbehavior and handovers. Head translation (x,y,z) passes through:
# the envelope owns its range and its extents are centimeters.
SLEW_HEAD = 0.12     # rad, each of roll/pitch/yaw
SLEW_BODY = 0.12     # rad
SLEW_ANTENNA = 0.35  # rad, each antenna
GOTO_MIN_DURATION = 0.1  # s — an instantaneous goto is a set_target in
                         # disguise (item 15); the daemon interpolates
                         # any honest duration


def _step(current: float | None, target: float, limit: float) -> float:
    if current is None:
        return target
    delta = target - current
    if delta > limit:
        return current + limit
    if delta < -limit:
        return current - limit
    return target


class ArbiterRunner:
    def __init__(self, controller, publisher, bench=None, now=time.monotonic):
        self._c = controller
        self._pub = publisher
        self._bench = bench
        self._now = now
        self._last_stop_pub = 0.0
        self._last_alive_pub: float | None = None
        # slew anchors: the last dispatched target per axis (None = unknown,
        # re-read measured before clamping)
        self._anchor_head: dict | None = None
        self._anchor_body: float | None = None
        self._anchor_ant: list | None = None
        self.arbiter = Arbiter(state_reader=self._read_pose,
                               on_event=self._emit, now=now)

    # -- plumbing ----------------------------------------------------------

    def _read_pose(self) -> dict:
        s = self._c.get_state()
        return {"head_pose": dict(s.head_pose), "body_yaw": s.body_yaw,
                "antennas": list(s.antennas)}

    def _emit(self, type_: str, payload: dict) -> None:
        self._pub.publish(Event(type=type_, source="arbiter", payload=payload))
        if self._bench:
            self._bench.event(type_, payload)

    def _reanchor(self, pose: dict) -> None:
        """Anchor := measured reality (on acquisition and stop, spec A1)."""
        if pose.get("head_pose") is not None:
            self._anchor_head = dict(pose["head_pose"])
        if pose.get("body_yaw") is not None:
            self._anchor_body = float(pose["body_yaw"])
        if pose.get("antennas") is not None:
            self._anchor_ant = list(pose["antennas"])

    # -- event handling ------------------------------------------------------

    def handle(self, e) -> str | None:
        if e.type == "INTENT":
            return self._intent(e)
        if e.type == "SAFETY_STOP":
            return self._stop(e)
        if e.type == "SAFETY_RELEASE":
            out, _ = self.arbiter.release(e.payload.get("source", e.source))
            return out
        return None

    def _intent(self, e) -> str:
        p = e.payload
        action = p.get("action")
        if action in ("wake_up", "goto_sleep", "set_motor_mode"):
            # invariants #2/#3: torque transitions are not intents, ever
            self._emit("LEASE_REJECTED", {"owner": p.get("owner"),
                                          "reason": "torque_not_an_intent"})
            return "refused"
        if action == "stop":
            if not self.arbiter.stop_latched:
                self._c.stop()
            return "own_stop"
        outcome, info = self.arbiter.request(
            p.get("owner", e.source), int(p.get("priority", 0)),
            list(p.get("resources", [])))
        if outcome != "granted":
            self._emit("LEASE_REJECTED", {"owner": p.get("owner"), **info})
            return "rejected"
        if not info.get("renewed"):
            self._reanchor(info.get("pose") or {})
        if action == "hold":
            # A2: renew-without-motion — the liveness lane for blocking
            # gestures and deadband stares; executes NOTHING
            return "held"
        params = p.get("params", {})
        t0 = time.perf_counter()
        if action == "goto":
            self._c.goto(head_pose=params.get("head_pose"),
                         antennas=params.get("antennas"),
                         body_yaw=params.get("body_yaw"),
                         duration=max(GOTO_MIN_DURATION,
                                      float(params.get("duration", 1.0))))
            # the daemon interpolates the goto to its target — anchor lands
            # there for the axes it names
            if params.get("head_pose") is not None:
                self._anchor_head = {**(self._anchor_head or {}),
                                     **params["head_pose"]}
            if params.get("body_yaw") is not None:
                self._anchor_body = float(params["body_yaw"])
            if params.get("antennas") is not None:
                self._anchor_ant = list(params["antennas"])
        else:  # set_target — clamped stepwise from the anchor (A1)
            self._c.set_target(**self._clamped(params))
        if self._bench:
            self._bench.record("intent_execute",
                               (time.perf_counter() - t0) * 1e3)
            if p.get("t_mono") is not None:
                self._bench.record("intent_hop",
                                   (time.monotonic() - p["t_mono"]) * 1e3)
        return "executed"

    def _clamped(self, params: dict) -> dict:
        out: dict = {}
        head = params.get("head_pose")
        if head is not None:
            if self._anchor_head is None:
                self._anchor_head = dict(
                    self._read_pose().get("head_pose") or {})
            new = dict(head)
            for axis in ("roll", "pitch", "yaw"):
                if axis in new:
                    new[axis] = _step(self._anchor_head.get(axis),
                                      float(new[axis]), SLEW_HEAD)
            self._anchor_head = {**self._anchor_head, **new}
            out["head_pose"] = new
        body = params.get("body_yaw")
        if body is not None:
            if self._anchor_body is None:
                self._anchor_body = self._read_pose().get("body_yaw")
            clamped = _step(self._anchor_body, float(body), SLEW_BODY)
            self._anchor_body = clamped
            out["body_yaw"] = clamped
        ant = params.get("antennas")
        if ant is not None:
            if self._anchor_ant is None:
                self._anchor_ant = list(
                    self._read_pose().get("antennas") or [0.0, 0.0])
            clamped_ant = [_step(self._anchor_ant[i], float(ant[i]),
                                 SLEW_ANTENNA) for i in range(2)]
            self._anchor_ant = clamped_ant
            out["antennas"] = clamped_ant
        return out

    def _stop(self, e) -> str:
        """Freeze-and-hold (spec decision 3): cancel in-flight moves, then
        stream the measured pose as the target. Torque never drops. The
        freeze target IS the measured pose, so it needs no clamp (item 13
        proves the stop is never softened). The stop-latency stage times
        decision→dispatch+ack."""
        t0 = time.perf_counter()
        _, info = self.arbiter.stop(e.payload.get("source", e.source),
                                    e.payload.get("reason", ""))
        self._c.stop()
        pose = info["freeze_pose"]
        self._reanchor(pose)
        if pose.get("head_pose") is not None:
            self._c.set_target(head_pose=pose["head_pose"],
                               body_yaw=pose.get("body_yaw"))
        if self._bench:
            self._bench.record("safety_stop", (time.perf_counter() - t0) * 1e3)
        self._last_stop_pub = self._now()
        return "stopped"

    # -- periodic ------------------------------------------------------------

    def tick(self) -> None:
        self.arbiter.tick()
        now = self._now()
        if (self.arbiter.stop_latched
                and now - self._last_stop_pub >= STOP_REPUBLISH_S):
            self._last_stop_pub = now
            self._emit("STOP_ACTIVE", {"source": "republish",
                                       "reason": self.arbiter.stop_reason,
                                       "since": self.arbiter.stop_since})
        if (self._last_alive_pub is None
                or now - self._last_alive_pub >= ALIVE_PERIOD_S):
            # A4: the liveness heartbeat one-shot READY couldn't provide
            # (zmq slow-joiners missed it — 3 × 40 s dead waits, 2026-08-28).
            # Carries the live lease table (observability addendum
            # 2026-08-29): renewals are silent on the bus, so this is the
            # ONLY truthful source for who-owns-what-right-now + TTL.
            self._last_alive_pub = now
            self._emit("ARBITER_ALIVE",
                       {"t_mono": now,
                        "latched": self.arbiter.stop_latched,
                        "lease_count": len(self.arbiter.leases),
                        "leases": [
                            {"resource": lease.resource,
                             "owner": lease.owner,
                             "priority": lease.priority,
                             "expires_in_s": round(
                                 max(0.0, lease.expires_at - now), 2)}
                            for lease in self.arbiter.leases.values()]})

    def freeze_and_hold(self) -> None:
        """SIGINT path: the arbiter never originates motion, so shutdown
        holds position rather than moving to neutral."""
        self._c.stop()
        pose = self._read_pose()
        self._c.set_target(head_pose=pose["head_pose"],
                           body_yaw=pose["body_yaw"])
