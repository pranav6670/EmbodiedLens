# Worklog — Day 3 (2026-08-23) — measurement harness core

**Status:** shipped · **Tests:** 0 → 8 (green on Mac AND Jetson)

## Goal

The harness before any feature: per-stage timers, system telemetry, and the
`run_NNNN` artifact pipeline — Week 0, Day 3.

## What was built

- The project's first package: `embodiedlens/tracing/` — `percentiles.py`
  (exact nearest-rank, chosen because it always names a sample that actually
  occurred), `tegrastats.py` (tolerant pure parser + sampler thread, graceful
  when the binary is absent), `runstore.py` (run_NNNN store), `bench.py`
  (`Bench` façade: `stage()` / `count()` / `event()` context manager) +
  `__main__` selftest. Stdlib only; `pyproject.toml`; editable-installed into
  the Jetson venv.
- `tests/test_tracing.py` — 8 tests (percentile vectors, parser on a
  representative Orin line, run numbering, end-to-end artifact completeness).
- `scripts/jetson.sh push` now stamps `.sync_meta.json` (git commit + dirty +
  time) into the synced tree, since `.git` never syncs — run artifacts read
  provenance from it.
- Schema decision recorded in `docs/results/README.md`: §38 amended —
  power.csv/memory.csv folded into system.csv (one instrument, one file).

## What was measured

Selftest artifacts only (run_0001–0003); nothing frozen — row #1 remains
reserved for Day 4. run_0003 (canonical): sleep_10ms p50 10.06 ms /
p99 10.09 ms over n = 1804 (sane sleep overhead), busy_1ms p50 1.002 ms;
tegrastats parsed real L4T R39 lines (idle-ish: RAM ~1.0/7.5 GB, VDD_IN
~5.6 W, temps ~50 °C at MAXN_SUPER).

## Decisions

- Package layout: single root package `embodiedlens/` (blueprint §7's
  `runtime/tracing` becomes `embodiedlens/tracing` — a generic top-level
  `runtime` import name was rejected).
- Harness core takes zero dependencies (no numpy) so pure logic tests run
  anywhere; workloads bring their own imports.
- Percentiles: nearest-rank, no interpolation — documented in the module.

## Dead ends and gotchas

- A test asserting `tegrastats_available is False` passed on the Mac and
  failed on the Jetson — environment-dependent assertion. Caught only
  because the suite runs on BOTH platforms; fixed to assert per-environment
  truth (and to demand real samples when tegrastats exists).
- `git rev-parse HEAD` in a zero-commit repo prints the literal string
  "HEAD" to stdout before failing → newline inside the JSON stamp →
  `git: null` in run_0002's config. Fix: `--verify --quiet`. Caught by
  opening the artifact (R11), not by any exit code.
- `python -m embodiedlens.tracing.bench` triggers a runpy double-import
  warning when the package `__init__` imports the module; CLI moved to
  `__main__.py`.

## Artifacts

- `docs/results/run_0003/` — canonical Day-3 selftest (complete schema,
  valid provenance stamp); run_0001–0002 kept with their flaws documented.
- `embodiedlens/tracing/`, `tests/test_tracing.py` — the harness and its
  tests.
