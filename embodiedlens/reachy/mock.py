"""MockReachyController — records every call, sleeps never, robot-free.

The Mac-side stand-in the blueprint promises (§9): anything built above the
controller (reflex engine, arbitration, expressions) tests against this.
"""

from embodiedlens.reachy.interface import ReachyController, RobotState


class MockReachyController(ReachyController):
    def __init__(self, state: RobotState | None = None):
        self.calls: list[tuple] = []
        self._n = 0
        self._running: set[str] = set()
        self.state = state or RobotState(
            timestamp=0.0,
            head_pose={"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0},
            antennas=[0.0, 0.0], body_yaw=0.0,
            control_mode="enabled",
            doa={"angle": 0.0, "speech_detected": False},
        )

    def goto(self, head_pose=None, antennas=None, body_yaw=None,
             duration: float = 1.0) -> str:
        self._n += 1
        move_id = f"mock-{self._n}"
        self._running.add(move_id)
        self.calls.append(("goto", head_pose, antennas, body_yaw, duration))
        return move_id

    def set_target(self, head_pose=None, antennas=None, body_yaw=None) -> None:
        self.calls.append(("set_target", head_pose, antennas, body_yaw))

    def stop(self) -> int:
        n = len(self._running)
        self._running.clear()
        self.calls.append(("stop",))
        return n

    def set_motor_mode(self, mode: str) -> None:
        self.calls.append(("set_motor_mode", mode))

    def wake_up(self) -> str:
        self.calls.append(("wake_up",))
        return "mock-wake"

    def goto_sleep(self) -> str:
        self.calls.append(("goto_sleep",))
        return "mock-sleep"

    def hold(self, resources: list[str]) -> None:
        self.calls.append(("hold", tuple(resources)))

    def get_state(self) -> RobotState:
        self.calls.append(("get_state",))
        return self.state

    def _sleep(self, seconds: float) -> None:
        self.calls.append(("sleep", seconds))
