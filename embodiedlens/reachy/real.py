"""RealReachyController — drives the robot through the reachy-mini-daemon
REST API on localhost.

Chosen over the vendor SDK client deliberately (Day 5, evidence from Day 2):
REST goto returns immediately with a move uuid (the SDK client blocks for
the whole motion), stop-by-uuid verified to halt motion mid-flight (~7 ms),
state reads 3–7 ms — and stdlib urllib keeps the motor process free of the
SDK's import tax (onnxruntime, GStreamer). Revisit only if a frozen row
shows REST overhead breaking an SLO.

The transport is injectable so all bookkeeping logic is testable off-target.
"""

import json
import urllib.error
import urllib.request

from embodiedlens.reachy.envelope import clamp_command
from embodiedlens.reachy.interface import ReachyController, RobotState


def _urllib_transport(base_url: str):
    def transport(path: str, payload: dict | None = None):
        req = urllib.request.Request(
            base_url + path,
            data=None if payload is None else json.dumps(payload).encode(),
            method="GET" if payload is None else "POST",
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read() or b"null")
    return transport


class RealReachyController(ReachyController):
    """Every motion command is clamped into the documented workspace
    envelope (see envelope.py — SDK-parity clamping our REST path would
    otherwise bypass; added after a real head-body contact on Day 5).
    Clamp events are counted in .clamp_count and kept in .last_clamp."""

    def __init__(self, transport=None, base_url: str = "http://localhost:8000"):
        self._t = transport or _urllib_transport(base_url)
        self._last_head_yaw: float | None = None
        self._last_body_yaw: float | None = None
        self.clamp_count = 0
        self.last_clamp: list[str] = []

    def _enveloped(self, head_pose, body_yaw):
        if self._last_head_yaw is None or self._last_body_yaw is None:
            s = self.get_state()
            self._last_head_yaw = s.head_pose.get("yaw", 0.0)
            self._last_body_yaw = s.body_yaw
        head_pose, body_yaw, reasons = clamp_command(
            head_pose, body_yaw,
            fallback_head_yaw=self._last_head_yaw,
            fallback_body_yaw=self._last_body_yaw)
        if reasons:
            self.clamp_count += 1
            self.last_clamp = reasons
        if head_pose is not None and "yaw" in head_pose:
            self._last_head_yaw = head_pose["yaw"]
        if body_yaw is not None:
            self._last_body_yaw = body_yaw
        return head_pose, body_yaw

    def goto(self, head_pose=None, antennas=None, body_yaw=None,
             duration: float = 1.0) -> str:
        head_pose, body_yaw = self._enveloped(head_pose, body_yaw)
        body: dict = {"duration": duration}
        if head_pose is not None:
            body["head_pose"] = {k: float(v) for k, v in head_pose.items()}
        if antennas is not None:
            body["antennas"] = [float(antennas[0]), float(antennas[1])]
        if body_yaw is not None:
            body["body_yaw"] = float(body_yaw)
        return self._t("/api/move/goto", body)["uuid"]

    def set_target(self, head_pose=None, antennas=None, body_yaw=None) -> None:
        head_pose, body_yaw = self._enveloped(head_pose, body_yaw)
        body: dict = {}
        if head_pose is not None:
            body["target_head_pose"] = {k: float(v) for k, v in head_pose.items()}
        if antennas is not None:
            body["target_antennas"] = [float(antennas[0]), float(antennas[1])]
        if body_yaw is not None:
            body["target_body_yaw"] = float(body_yaw)
        self._t("/api/move/set_target", body)

    def wake_up(self) -> str:
        uuid = self._t("/api/move/play/wake_up", {})["uuid"]
        # the play moves the head outside our bookkeeping — force a fresh
        # state read before the next envelope evaluation
        self._last_head_yaw = self._last_body_yaw = None
        return uuid

    def goto_sleep(self) -> str:
        uuid = self._t("/api/move/play/goto_sleep", {})["uuid"]
        self._last_head_yaw = self._last_body_yaw = None
        return uuid

    def set_motor_mode(self, mode: str) -> None:
        if mode not in ("enabled", "disabled", "gravity_compensation"):
            raise ValueError(f"unknown motor mode {mode!r}")
        self._t(f"/api/motors/set_mode/{mode}", {})
        self._last_head_yaw = self._last_body_yaw = None

    def stop(self) -> int:
        running = self._t("/api/move/running") or []
        cancelled = 0
        for move in running:
            try:
                self._t("/api/move/stop", {"uuid": move["uuid"]})
                cancelled += 1
            except urllib.error.HTTPError:
                # The daemon returns 500 when the move finished between
                # listing and stopping (verified Day 5) — best-effort
                # semantics: an already-finished move is not a failure.
                pass
        return cancelled

    def get_state(self) -> RobotState:
        s = self._t("/api/state/full")
        return RobotState(
            timestamp=s.get("timestamp", 0.0),
            head_pose=s.get("head_pose") or {},
            antennas=s.get("antennas_position") or [],
            body_yaw=s.get("body_yaw", 0.0),
            control_mode=s.get("control_mode", "unknown"),
            # daemon returns doa: null in some audio states (observed Day 5)
            doa=s.get("doa") or {},
        )
