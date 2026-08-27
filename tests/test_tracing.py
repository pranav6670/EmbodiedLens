"""Mac-side unit tests for the pure parts of the tracing harness (R12:
mirrors prove logic; integration only counts on the Jetson)."""

import json
import os
import shutil
import tempfile
import time
import unittest

from embodiedlens.tracing.percentiles import percentile, summarize
from embodiedlens.tracing.runstore import next_run_dir
from embodiedlens.tracing.tegrastats import parse_line
from embodiedlens.tracing.bench import Bench

# Representative Orin-class line; the parser is verified against real
# L4T R39 output by the on-target selftest (Day 3 acceptance).
SAMPLE = (
    "11-30-2025 10:00:00 RAM 2549/7620MB (lfb 8x2MB) SWAP 0/3810MB "
    "CPU [1%@1510,0%@1510,2%@1510,1%@1510,5%@1510,3%@1510] "
    "EMC_FREQ 0% GR3D_FREQ 7% cpu@47.031C soc2@46.281C soc0@45.625C "
    "gpu@46.093C tj@47.031C soc1@45.875C "
    "VDD_IN 4952mW/4952mW VDD_CPU_GPU_CV 1120mW/1120mW VDD_SOC 1400mW/1400mW"
)


class TestPercentiles(unittest.TestCase):
    def test_nearest_rank_exact(self):
        vals = list(range(1, 101))  # 1..100
        self.assertEqual(percentile(vals, 50), 50)
        self.assertEqual(percentile(vals, 95), 95)
        self.assertEqual(percentile(vals, 99), 99)
        self.assertEqual(percentile(vals, 100), 100)

    def test_small_n(self):
        self.assertEqual(percentile([5.0], 50), 5.0)
        self.assertEqual(percentile([5.0], 99), 5.0)
        self.assertEqual(percentile([1.0, 2.0], 50), 1.0)
        self.assertEqual(percentile([1.0, 2.0], 99), 2.0)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            percentile([], 50)

    def test_summarize_keys(self):
        s = summarize([1.0, 2.0, 3.0])
        self.assertEqual(s["count"], 3)
        for k in ("p50", "p95", "p99", "mean", "min", "max"):
            self.assertIn(k, s)
        self.assertEqual(s["min"], 1.0)
        self.assertEqual(s["max"], 3.0)


class TestTegrastatsParse(unittest.TestCase):
    def test_sample_line(self):
        d = parse_line(SAMPLE)
        self.assertIsNotNone(d)
        self.assertEqual(d["ram_used_mb"], 2549)
        self.assertEqual(d["ram_total_mb"], 7620)
        self.assertEqual(d["gpu_pct"], 7)
        self.assertAlmostEqual(d["cpu_pct_mean"], 2.0)
        self.assertAlmostEqual(d["temps"]["cpu"], 47.031)
        self.assertAlmostEqual(d["temp_max_c"], 47.031)
        self.assertEqual(d["power_mw"]["VDD_IN"], 4952)
        self.assertEqual(d["power_in_mw"], 4952)

    def test_garbage_returns_none(self):
        self.assertIsNone(parse_line("not a tegrastats line"))
        self.assertIsNone(parse_line(""))


class TestRunStore(unittest.TestCase):
    def test_numbering(self):
        with tempfile.TemporaryDirectory() as root:
            d1 = next_run_dir(root)
            d2 = next_run_dir(root)
            self.assertTrue(d1.endswith("run_0001"))
            self.assertTrue(d2.endswith("run_0002"))
            self.assertTrue(os.path.isdir(d2))


class TestBenchEndToEnd(unittest.TestCase):
    def test_artifact_complete_and_env_recorded_truthfully(self):
        # config.json must state whether tegrastats was available: False on
        # the Mac (graceful degradation, never silent), True on the Jetson —
        # where system.csv must then contain real parsed rows.
        expect_tegrastats = shutil.which("tegrastats") is not None
        with tempfile.TemporaryDirectory() as root:
            with Bench(config={"workload": "unittest"}, run_root=root) as b:
                for _ in range(5):
                    with b.stage("sleep_2ms"):
                        time.sleep(0.002)
                    b.count("iterations")
                b.event("TEST_EVENT", {"k": 1})
            run = b.run_dir
            for f in ("config.json", "latency.csv", "system.csv",
                      "events.jsonl", "summary.json", "jtop.csv"):
                self.assertTrue(os.path.isfile(os.path.join(run, f)), f)
            with open(os.path.join(run, "config.json")) as f:
                cfg = json.load(f)
            self.assertEqual(cfg["tegrastats_available"], expect_tegrastats)
            self.assertIn("jtop_available", cfg)  # truthfully recorded either way
            with open(os.path.join(run, "summary.json")) as f:
                summary = json.load(f)
            if expect_tegrastats:
                self.assertGreater(summary["system"]["samples"], 0)
                self.assertIsNotNone(cfg["temp_start_c"])
            self.assertEqual(summary["stages"]["sleep_2ms"]["count"], 5)
            self.assertGreaterEqual(summary["stages"]["sleep_2ms"]["p50"], 2.0)
            self.assertEqual(summary["counters"]["iterations"], 5)

    def test_rows_survive_a_hard_kill(self):
        # Day 11: three runs died to hard interrupts and lost everything —
        # rows must be ON DISK mid-run, not only at clean exit.
        with tempfile.TemporaryDirectory() as root:
            b = Bench(config={"workload": "kill-test"}, run_root=root)
            b.__enter__()
            b.record("stage_a", 12.5)
            b.event("MARKER", {"i": 1})
            b._f_lat.flush()  # simulate periodic flush having happened
            # simulate a hard kill: never call __exit__; read what's on disk
            with open(os.path.join(b.run_dir, "latency.csv")) as f:
                self.assertIn("stage_a,12.5", f.read())
            with open(os.path.join(b.run_dir, "events.jsonl")) as f:
                self.assertIn("MARKER", f.read())
            b.__exit__(None, None, None)  # cleanup for the test only


if __name__ == "__main__":
    unittest.main()
