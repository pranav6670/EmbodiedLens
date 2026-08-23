"""Exact nearest-rank percentiles. No interpolation, no numpy.

Nearest-rank was chosen because it always returns a value that actually
occurred — a latency percentile that names a real sample is defensible in a
way an interpolated one is not. Method: value at index ceil(p/100 * n) in
the sorted list (1-based).
"""

import math


def percentile(values, p: float):
    """Nearest-rank percentile. Raises on empty input — a missing
    measurement must never silently read as 0."""
    if not values:
        raise ValueError("percentile of empty list")
    s = sorted(values)
    k = max(1, math.ceil(p / 100.0 * len(s)))
    return s[k - 1]


def summarize(values) -> dict:
    """count/p50/p95/p99/mean/min/max for one stage's samples."""
    if not values:
        raise ValueError("summarize of empty list")
    return {
        "count": len(values),
        "p50": percentile(values, 50),
        "p95": percentile(values, 95),
        "p99": percentile(values, 99),
        "mean": sum(values) / len(values),
        "min": min(values),
        "max": max(values),
    }
