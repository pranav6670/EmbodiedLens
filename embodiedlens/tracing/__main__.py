"""CLI entry: python -m embodiedlens.tracing --selftest [--seconds N]."""

import argparse

from embodiedlens.tracing.bench import _selftest

ap = argparse.ArgumentParser()
ap.add_argument("--selftest", action="store_true")
ap.add_argument("--seconds", type=float, default=20.0)
args = ap.parse_args()
if args.selftest:
    _selftest(args.seconds)
else:
    ap.error("only --selftest is implemented; real workloads import Bench")
