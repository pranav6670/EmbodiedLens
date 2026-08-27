"""StatePoller (spec Addendum C, phase 1): the motor-side timeline.

A dedicated thread samples the controller's measured state at a target
rate and streams rows to `state_fast.csv` in the run dir — the other half
of the vision↔motor correlation instrument (the vision half is the
t_frame provenance on perception events).

Clock discipline (spec §6): t_mono is the correlation clock (same
monotonic clock that stamps frames); t_unix exists only to line rows up
with other files. The achieved rate is a MEASURED property (row frozen
before the truth session relies on it) — the daemon serves get_state and
set_target from the same server, so the disturbance check matters as much
as the rate itself.

Crash-proof: rows stream with periodic flushes (Day-11 lesson: in-memory
buffers die with the process).
"""

import os
import threading
import time

CSV_HEADER = "t_unix,t_mono,head_yaw,head_pitch,body_yaw,ant_l,ant_r\n"
FLUSH_EVERY = 50  # rows (~1 s at 50 Hz)


class StatePoller:
    def __init__(self, controller, run_dir: str, hz: float = 50.0,
                 filename: str = "state_fast.csv"):
        self._c = controller
        self._path = os.path.join(run_dir, filename)
        self._period = 1.0 / hz
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.samples = 0
        self.errors = 0
        self.started_mono: float | None = None
        self.stopped_mono: float | None = None

    # -- lifecycle -----------------------------------------------------------

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="state-poller")
        self.started_mono = time.monotonic()
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5.0)
        self.stopped_mono = time.monotonic()

    def achieved_hz(self) -> float | None:
        """Measured sampling rate over the polling window (None until
        stopped or if the window is degenerate)."""
        if self.started_mono is None:
            return None
        end = self.stopped_mono or time.monotonic()
        window = end - self.started_mono
        return self.samples / window if window > 0 else None

    # -- the sampling thread ---------------------------------------------------

    def _run(self) -> None:
        with open(self._path, "w") as f:
            f.write(CSV_HEADER)
            since_flush = 0
            next_t = time.monotonic()
            while not self._stop.is_set():
                try:
                    s = self._c.get_state()
                    t_mono = time.monotonic()
                    hp = s.head_pose
                    ant = list(s.antennas) + [0.0, 0.0]
                    f.write(f"{time.time():.4f},{t_mono:.4f},"
                            f"{hp.get('yaw', 0.0):.4f},"
                            f"{hp.get('pitch', 0.0):.4f},"
                            f"{s.body_yaw:.4f},"
                            f"{ant[0]:.4f},{ant[1]:.4f}\n")
                    self.samples += 1
                    since_flush += 1
                    if since_flush >= FLUSH_EVERY:
                        f.flush()
                        since_flush = 0
                except Exception:  # noqa: BLE001 — a daemon hiccup must not
                    self.errors += 1  # kill the session; errors are counted
                    time.sleep(0.1)
                next_t += self._period
                delay = next_t - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                else:  # fell behind (slow read): re-anchor, don't burst
                    next_t = time.monotonic()
