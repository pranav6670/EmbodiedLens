"""tegrastats sampling: a tolerant line parser (pure, Mac-testable) and a
background sampler thread wrapping the tegrastats subprocess.

Variable fields (temps, power rails) are kept as JSON blobs in system.csv so
the schema survives L4T format drift; derived scalars (temp_max_c,
power_in_mw) exist for easy plotting.
"""

import re
import subprocess
import threading
import time

_RAM = re.compile(r"RAM (\d+)/(\d+)MB")
_SWAP = re.compile(r"SWAP (\d+)/(\d+)MB")
_CPU = re.compile(r"CPU \[([^\]]*)\]")
_CORE = re.compile(r"(\d+)%@\d+")
_GPU = re.compile(r"GR3D_FREQ (\d+)%")
_TEMP = re.compile(r"(\w+)@([\d.]+)C\b")
_POWER = re.compile(r"(\w+) (\d+)mW(?:/(\d+)mW)?")


def parse_line(line: str):
    """Parse one tegrastats line into a dict, or None if it isn't one."""
    ram = _RAM.search(line)
    if not ram:
        return None
    d = {"ram_used_mb": int(ram.group(1)), "ram_total_mb": int(ram.group(2))}
    if m := _SWAP.search(line):
        d["swap_used_mb"] = int(m.group(1))
    if m := _CPU.search(line):
        cores = [int(c) for c in _CORE.findall(m.group(1))]
        d["cpu_pct_mean"] = sum(cores) / len(cores) if cores else None
    if m := _GPU.search(line):
        d["gpu_pct"] = int(m.group(1))
    temps = {name: float(v) for name, v in _TEMP.findall(line)}
    if temps:
        d["temps"] = temps
        d["temp_max_c"] = max(temps.values())
    power = {name: int(inst) for name, inst, _avg in _POWER.findall(line)}
    if power:
        d["power_mw"] = power
        d["power_in_mw"] = power.get("VDD_IN")
    return d


class TegrastatsSampler:
    """Samples tegrastats at interval_ms in a daemon thread.

    Degrades gracefully when the binary is missing (Mac, CI): available is
    False and rows stay empty — recorded in config.json, never silent.
    """

    def __init__(self, interval_ms: int = 1000):
        self.interval_ms = interval_ms
        self.rows: list[tuple[float, dict]] = []
        self.available = False
        self._proc = None
        self._thread = None

    def start(self) -> None:
        try:
            self._proc = subprocess.Popen(
                ["tegrastats", "--interval", str(self.interval_ms)],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
            )
        except FileNotFoundError:
            self.available = False
            return
        self.available = True
        self._thread = threading.Thread(target=self._pump, daemon=True)
        self._thread.start()

    def _pump(self) -> None:
        assert self._proc is not None and self._proc.stdout is not None
        for line in self._proc.stdout:
            parsed = parse_line(line)
            if parsed is not None:
                self.rows.append((time.time(), parsed))
            if self._proc.poll() is not None:
                break

    def stop(self) -> None:
        if self._proc is not None:
            self._proc.terminate()
            try:
                self._proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._proc.kill()
        if self._thread is not None:
            self._thread.join(timeout=3)
