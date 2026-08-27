"""Bench: the harness façade every measured workload runs under.

    from embodiedlens.tracing import Bench

    with Bench(config={"workload": "baseline"}) as b:
        with b.stage("capture"):
            ...
        b.count("frames_dropped")
        b.event("PERSON_DETECTED", {"track": 3})
    # -> results-out/run_NNNN/{config.json, latency.csv, system.csv,
    #    events.jsonl, summary.json}

Clock discipline (spec §6): durations come from time.perf_counter()
(monotonic); the wall-clock t_unix column exists only to correlate rows
across files. Stage exceptions propagate — the harness never swallows
workload errors.

Selftest (proves the artifact pipeline, no robot/camera):
    python -m embodiedlens.tracing --selftest --seconds 20
"""

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager

from embodiedlens.tracing.jtopstats import JtopSampler
from embodiedlens.tracing.percentiles import summarize
from embodiedlens.tracing.runstore import next_run_dir, write_csv, write_json, write_jsonl
from embodiedlens.tracing.tegrastats import TegrastatsSampler


def _power_mode() -> str | None:
    try:
        out = subprocess.run(["nvpmodel", "-q"], capture_output=True, text=True,
                             timeout=5).stdout
        for line in out.splitlines():
            if "NV Power Mode" in line:
                return line.split(":", 1)[1].strip()
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return None


def _l4t() -> str | None:
    try:
        with open("/etc/nv_tegra_release") as f:
            return f.readline().strip()
    except OSError:
        return None


def _sync_meta() -> dict | None:
    try:
        with open(".sync_meta.json") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


class Bench:
    def __init__(self, config: dict | None = None, run_root: str = "results-out",
                 interval_ms: int = 1000):
        self.workload_config = config or {}
        self.run_root = run_root
        self.sampler = TegrastatsSampler(interval_ms=interval_ms)
        self.jtop = JtopSampler(interval_s=interval_ms / 1000.0)
        self.run_dir: str | None = None
        self._lat: list[tuple[float, str, float]] = []
        self._events: list[dict] = []
        self._counters: dict[str, int] = {}
        self._t0 = None

    def __enter__(self) -> "Bench":
        self.run_dir = next_run_dir(self.run_root)
        # Stream rows to disk as they happen (Day 11: three runs died to
        # hard kills and lost their in-memory buffers). Summary still
        # finalizes at exit; a killed run keeps latency.csv + events.jsonl.
        self._f_lat = open(os.path.join(self.run_dir, "latency.csv"), "w")
        self._f_lat.write("t_unix,stage,ms\n")
        self._f_evt = open(os.path.join(self.run_dir, "events.jsonl"), "w")
        self._lat_since_flush = 0
        self.sampler.start()
        self.jtop.start()
        # temp at start: wait briefly for the first sample (R38 config field)
        deadline = time.time() + 2.5
        while self.sampler.available and not self.sampler.rows and time.time() < deadline:
            time.sleep(0.1)
        first = self.sampler.rows[0][1] if self.sampler.rows else {}
        write_json(os.path.join(self.run_dir, "config.json"), {
            "created_at_unix": round(time.time(), 3),
            "target": "jetson-orin-nano-super-8gb (see CLAUDE.md; hostname withheld)",
            "l4t": _l4t(),
            "python": sys.version.split()[0],
            "power_mode": _power_mode(),
            "temp_start_c": first.get("temp_max_c"),
            "tegrastats_available": self.sampler.available,
            "tegrastats_interval_ms": self.sampler.interval_ms,
            "jtop_available": self.jtop.available,
            "jtop_error": self.jtop.error,
            "git": _sync_meta(),
            "workload": self.workload_config,
        })
        self._t0 = time.perf_counter()
        return self

    def _append_lat(self, t: float, name: str, ms: float) -> None:
        self._lat.append((t, name, ms))
        self._f_lat.write(f"{t:.4f},{name},{ms:.4f}\n")
        self._lat_since_flush += 1
        if self._lat_since_flush >= 100:
            self._f_lat.flush()
            self._lat_since_flush = 0

    @contextmanager
    def stage(self, name: str):
        t0 = time.perf_counter()
        try:
            yield
        finally:
            self._append_lat(time.time(), name, (time.perf_counter() - t0) * 1e3)

    def record(self, name: str, ms: float) -> None:
        """Ingest an externally measured duration as a stage sample — e.g.
        cross-process publish→deliver deltas computed from monotonic stamps
        (one system-wide clock per spec §6)."""
        self._append_lat(time.time(), name, float(ms))

    def count(self, name: str, n: int = 1) -> None:
        self._counters[name] = self._counters.get(name, 0) + n

    def event(self, type_: str, payload: dict | None = None) -> None:
        row = {"t_unix": round(time.time(), 4), "type": type_,
               "payload": payload or {}}
        self._events.append(row)
        self._f_evt.write(json.dumps(row) + "\n")
        self._f_evt.flush()  # events are rare and precious

    def __exit__(self, exc_type, exc, tb) -> None:
        duration = time.perf_counter() - self._t0
        self.sampler.stop()
        self.jtop.stop()
        assert self.run_dir is not None
        self._f_lat.close()
        self._f_evt.close()
        write_csv(os.path.join(self.run_dir, "jtop.csv"),
                  ["t_unix", "gpu_pct", "emc_pct", "ram_frac", "power_tot_mw",
                   "temp_tj_c", "fan_pct", "stats_json"],
                  [(round(t, 3), s.get("GPU"), s.get("EMC"), s.get("RAM"),
                    s.get("Power TOT"), s.get("Temp tj"), s.get("Fan pwmfan0"),
                    json.dumps(s))
                   for t, s in self.jtop.rows])
        # latency.csv and events.jsonl were streamed during the run
        write_csv(os.path.join(self.run_dir, "system.csv"),
                  ["t_unix", "ram_used_mb", "ram_total_mb", "cpu_pct_mean",
                   "gpu_pct", "temp_max_c", "power_in_mw", "temps_json", "power_json"],
                  [(round(t, 3), d.get("ram_used_mb"), d.get("ram_total_mb"),
                    d.get("cpu_pct_mean"), d.get("gpu_pct"), d.get("temp_max_c"),
                    d.get("power_in_mw"), json.dumps(d.get("temps", {})),
                    json.dumps(d.get("power_mw", {})))
                   for t, d in self.sampler.rows])
        by_stage: dict[str, list[float]] = {}
        for _, name, ms in self._lat:
            by_stage.setdefault(name, []).append(ms)
        sys_rows = [d for _, d in self.sampler.rows]
        write_json(os.path.join(self.run_dir, "summary.json"), {
            "duration_s": round(duration, 2),
            "completed_cleanly": exc_type is None,
            "stages": {k: {kk: round(vv, 4) for kk, vv in summarize(v).items()}
                       for k, v in sorted(by_stage.items())},
            "counters": self._counters,
            "events": len(self._events),
            "system": {
                "samples": len(sys_rows),
                "ram_used_mb_max": max((d.get("ram_used_mb") or 0) for d in sys_rows) if sys_rows else None,
                "gpu_pct_mean": (sum((d.get("gpu_pct") or 0) for d in sys_rows) / len(sys_rows)) if sys_rows else None,
                "temp_max_c": max((d.get("temp_max_c") or 0) for d in sys_rows) if sys_rows else None,
                "power_in_mw_mean": (sum(p for d in sys_rows if (p := d.get("power_in_mw")) is not None)
                                     / max(1, sum(1 for d in sys_rows if d.get("power_in_mw") is not None))) if sys_rows else None,
            },
        })
        print(f"bench artifact: {self.run_dir}")


def _selftest(seconds: float) -> None:
    with Bench(config={"workload": "selftest", "seconds": seconds}) as b:
        end = time.time() + seconds
        while time.time() < end:
            with b.stage("sleep_10ms"):
                time.sleep(0.010)
            with b.stage("busy_1ms"):
                t0 = time.perf_counter()
                while time.perf_counter() - t0 < 0.001:
                    pass
            b.count("iterations")
        b.event("SELFTEST_DONE", {"seconds": seconds})
