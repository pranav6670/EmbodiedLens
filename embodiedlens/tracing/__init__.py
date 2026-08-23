"""Measurement harness: per-stage timers, system telemetry, run artifacts.

The harness predates every optimization (plan Week 0, Day 3); all quotable
numbers trace back through the run_NNNN artifacts it writes.
"""

from embodiedlens.tracing.bench import Bench

__all__ = ["Bench"]
