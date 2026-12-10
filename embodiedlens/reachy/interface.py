"""ReachyController: the only interface the rest of EmbodiedLens may talk
to the robot through (blueprint §9). One core primitive — goto(), matching
the daemon's move model 1:1 — plus stop() and get_state(); every §9
convenience (look_at, nod, shake_head, neutral_pose, ...) composes from it.

No safety limits live here: clamping/arbitration is Day 13's layer. Units:
radians, meters, seconds. Head pose keys: x, y, z, roll, pitch, yaw.
"""

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

# Antenna REST position: the vendor's INIT offset (~±10°), NOT 0/vertical —
# exactly vertical is the documented gearbox-backlash oscillation point
# (Pollen troubleshooting + INIT_ANTENNAS_JOINT_POSITIONS, default since
# their PR #952; see docs/reachy_kb.md). Possibly a contributor to Day 9's
# "antennas randomly moving" report. Adopted 2026-08-28, Pranav: "go ahead".
ANTENNA_REST = (-0.1745, 0.1745)


@dataclass
class RobotState:
    timestamp: float | str   # daemon sends ISO-8601 strings (observed Day 5)
    head_pose: dict          # {x, y, z, roll, pitch, yaw}
    antennas: list           # [left, right] rad
    body_yaw: float
    control_mode: str
    doa: dict                # {angle, speech_detected}


class ReachyController(ABC):
    # -- core primitives ---------------------------------------------------
    @abstractmethod
    def goto(self, head_pose: dict | None = None,
             antennas: tuple[float, float] | None = None,
             body_yaw: float | None = None,
             duration: float = 1.0) -> str:
        """Issue an interpolated move; returns a move id immediately
        (non-blocking). CAUTION (verified Day 5): the daemon ZEROES any
        head-pose axis you omit — send full poses unless zeroing is
        intended."""

    @abstractmethod
    def set_target(self, head_pose: dict | None = None,
                   antennas: tuple[float, float] | None = None,
                   body_yaw: float | None = None) -> None:
        """Instant target update, no interpolation — for high-frequency
        streaming control (~50 Hz; measured p50 4.1 ms). Same
        omitted-axis-zeroing caveat as goto()."""

    @abstractmethod
    def stop(self) -> int:
        """Best-effort cancel of every running move; returns how many were
        actually cancelled (a move finishing mid-cancel is not an error)."""

    # Vendor-choreographed plays (daemon-side trajectories, not composable
    # from goto): wake = init pose + sound + roll flourish; sleep = fold to
    # the vendor sleep pose, antennas tucked, then motors go LIMP (like a
    # fresh boot) — the end-of-day state. No per-command clamp is possible
    # or needed: the trajectory is the vendor's own, inside its documented
    # workspace (same trust basis as the daemon's IK).
    @abstractmethod
    def wake_up(self) -> str:
        """Play the vendor wake-up choreography; returns the move id."""

    @abstractmethod
    def goto_sleep(self) -> str:
        """Play the vendor go-to-sleep choreography (ends limp); returns
        the move id."""

    @abstractmethod
    def set_motor_mode(self, mode: str) -> None:
        """Torque-state transition — a MOTION command (hard invariant #2,
        earned 2026-08-26 by a live jerk): enabling torque snaps the
        motors to whatever target the control loop holds. Callers MUST
        align the target to the current measured pose first
        (hold-in-place enable — scripts/head_up.py is the reference), and
        must honor the human-proximity rule."""

    @abstractmethod
    def get_state(self) -> RobotState: ...

    def hold(self, resources: list[str]) -> None:
        """Liveness signal, not motion (spec 2026-08-27 Amendment A2): a
        behavior mid-blocking-gesture or in a deliberate stillness (the
        deadband stare) renews its arbiter leases WITHOUT any motor
        traffic — a same-pose set_target re-send is not harmless (it
        re-arms daemon IK every call; head pose has no dedupe) and was
        the measured cause of the right-antenna flutter (F5). Default is
        a no-op: a direct-driving client (scripts, teleop) holds nothing;
        IntentController publishes it as an intent."""

    def _sleep(self, seconds: float) -> None:
        """Overridable so mocks/tests never actually sleep."""
        time.sleep(seconds)

    # -- §9 surface, composed ----------------------------------------------
    def look_at(self, yaw: float, pitch: float, duration: float = 0.6) -> str:
        return self.goto(head_pose={"yaw": yaw, "pitch": pitch}, duration=duration)

    def set_head_pose(self, duration: float = 0.8, **pose) -> str:
        return self.goto(head_pose=pose, duration=duration)

    def set_antennas(self, left: float, right: float, duration: float = 0.5) -> str:
        return self.goto(antennas=(left, right), duration=duration)

    def set_body_yaw(self, yaw: float, duration: float = 1.0) -> str:
        return self.goto(body_yaw=yaw, duration=duration)

    def neutral_pose(self, duration: float = 1.0) -> str:
        return self.goto(head_pose={"x": 0, "y": 0, "z": 0,
                                    "roll": 0, "pitch": 0, "yaw": 0},
                         antennas=ANTENNA_REST, body_yaw=0.0,
                         duration=duration)

    def nod(self, amplitude: float = 0.20, period: float = 0.35, dips: int = 2) -> None:
        """Blocking convenience (teleop/demo use; reflexes get compiled
        actions later). Merges with the CURRENT pose so nodding while
        looking left stays looking left (the daemon zeroes omitted axes —
        verified Day 5)."""
        base = dict(self.get_state().head_pose)
        base_pitch = base.get("pitch", 0.0)
        for _ in range(dips):
            self.goto(head_pose={**base, "pitch": base_pitch + amplitude},
                      duration=period)
            self._sleep(period)
            self.goto(head_pose={**base, "pitch": base_pitch}, duration=period)
            self._sleep(period)

    def shake_head(self, amplitude: float = 0.30, period: float = 0.35) -> None:
        base = dict(self.get_state().head_pose)
        base_yaw = base.get("yaw", 0.0)
        for yaw in (base_yaw + amplitude, base_yaw - amplitude, base_yaw):
            self.goto(head_pose={**base, "yaw": yaw}, duration=period)
            self._sleep(period)
