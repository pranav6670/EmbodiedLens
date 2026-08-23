"""Optional richer sampler via jetson-stats (jtop): per-engine utilization
(EMC, NVDEC/NVENC, NVJPG, DLA, PVA), fan, per-sensor temps, power rails.

Additive evidence only — tegrastats remains the primary instrument
(zero-dep, tested first). Degrades gracefully when jetson-stats is absent
(Mac/CI) or its service errors; either way config.json says so, never
silently (installed on the Jetson 2026-08-23 at Pranav's request).
"""

import threading
import time


class JtopSampler:
    def __init__(self, interval_s: float = 1.0):
        self.interval_s = interval_s
        self.rows: list[tuple[float, dict]] = []
        self.available = False
        self.error: str | None = None
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        try:
            import jtop  # noqa: F401 — availability probe only
        except ImportError:
            self.error = "jetson-stats not installed"
            return
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self) -> None:
        from jtop import jtop
        try:
            with jtop(interval=self.interval_s) as j:
                self.available = True
                while j.ok() and not self._stop.is_set():
                    # j.ok() paces the loop at the service interval; keep only
                    # JSON-safe scalars (drops datetime 'time'/'uptime' — we
                    # stamp our own t_unix).
                    s = {k: v for k, v in j.stats.items()
                         if isinstance(v, (int, float, str))}
                    self.rows.append((time.time(), s))
        except Exception as e:  # noqa: BLE001 — recorded in config, not raised
            self.available = False
            self.error = f"{type(e).__name__}: {e}"

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)
