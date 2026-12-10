"""Intent layer (spec 2026-08-27, slice B): behaviors publish motion
INTENTs; only the arbiter runner touches the robot.

Channels (one-publisher-per-channel doctrine):
  intents-reflex  — the reflex runner's IntentController
  safety-cli      — scripts/estop.py (ephemeral publisher, unlink-on-bind)
  arbiter         — the arbiter's own events (LEASE_*, STOP_*, ARBITER_READY)

IntentController is a drop-in ReachyController whose motion methods
publish INTENT events instead of REST calls — the engine's code stays
byte-identical. Torque transitions and state reads are NOT intents:
wake_up/goto_sleep/set_motor_mode raise (invariants #2/#3 — humans-only
scripts), get_state raises (reads go through a read-only REST client).
"""

import time

from embodiedlens.events import Event
from embodiedlens.reachy.interface import ReachyController

CH_INTENTS_REFLEX = "intents-reflex"
CH_SAFETY = "safety-cli"
CH_ARBITER = "arbiter"


def _resources(head_pose, antennas, body_yaw) -> list[str]:
    r = []
    if head_pose is not None:
        r.append("HEAD")
    if body_yaw is not None:
        r.append("BODY")
    if antennas is not None:
        r += ["ANTENNA_LEFT", "ANTENNA_RIGHT"]
    return r


class IntentController(ReachyController):
    """Publishes INTENTs on the given publisher as `owner` at `priority`."""

    def __init__(self, publisher, owner: str, priority: int):
        self._pub = publisher
        self.owner = owner
        self.priority = priority

    def _intent(self, action: str, head_pose=None, antennas=None,
                body_yaw=None, duration=None) -> None:
        params: dict = {}
        if head_pose is not None:
            params["head_pose"] = {k: float(v) for k, v in head_pose.items()}
        if antennas is not None:
            params["antennas"] = [float(antennas[0]), float(antennas[1])]
        if body_yaw is not None:
            params["body_yaw"] = float(body_yaw)
        if duration is not None:
            params["duration"] = float(duration)
        self._pub.publish(Event(
            type="INTENT", source=self.owner,
            payload={"owner": self.owner, "priority": self.priority,
                     "resources": _resources(head_pose, antennas, body_yaw),
                     "action": action, "params": params,
                     "t_mono": time.monotonic()}))

    def goto(self, head_pose=None, antennas=None, body_yaw=None,
             duration: float = 1.0) -> str:
        self._intent("goto", head_pose, antennas, body_yaw, duration)
        return "intent"  # no move uuid: execution is the arbiter's

    def set_target(self, head_pose=None, antennas=None, body_yaw=None) -> None:
        self._intent("set_target", head_pose, antennas, body_yaw)

    def stop(self) -> int:
        # cancel-own-motion intent; the arbiter maps it to controller.stop()
        # (which cancels all running moves — single-writer semantics, noted)
        self._pub.publish(Event(
            type="INTENT", source=self.owner,
            payload={"owner": self.owner, "priority": self.priority,
                     "resources": [], "action": "stop", "params": {},
                     "t_mono": time.monotonic()}))
        return 0

    def hold(self, resources: list[str]) -> None:
        # Amendment 2026-08-28 A2: renew-without-motion — the arbiter
        # acquires-or-renews the named leases and executes NOTHING
        self._pub.publish(Event(
            type="INTENT", source=self.owner,
            payload={"owner": self.owner, "priority": self.priority,
                     "resources": list(resources), "action": "hold",
                     "params": {}, "t_mono": time.monotonic()}))

    def get_state(self):
        raise NotImplementedError(
            "state reads are not intents — use a read-only REST client")

    def wake_up(self) -> str:
        raise NotImplementedError(
            "torque transitions are not intents (invariants #2/#3)")

    def goto_sleep(self) -> str:
        raise NotImplementedError(
            "torque transitions are not intents (invariants #2/#3)")

    def set_motor_mode(self, mode: str) -> None:
        raise NotImplementedError(
            "torque transitions are not intents (invariants #2/#3)")
