# Raw artifacts

Every measurement's raw capture lands here (CSV, JSONL, trace, log,
screenshot) before its number may enter `docs/numbers.md`. No artifact, no
row. Terminal output that scrolled away is not an artifact.

## run_NNNN schema (confirmed 2026-08-23, Day 3 — harness `embodiedlens.tracing`)

Amended from the blueprint's §38 proposal: `power.csv` and `memory.csv` are
folded into `system.csv` (tegrastats emits RAM/CPU/GPU/temps/power as one
line; splitting one instrument's output across three files invents structure
the data doesn't have).

- `config.json` — created_at, target descriptor (hostname withheld), L4T
  string, python, power mode (`nvpmodel -q`), temp at start, tegrastats
  availability + interval, git provenance (from `.sync_meta.json` stamped at
  push; `"none"` until the first commit exists), workload config.
- `latency.csv` — `t_unix, stage, ms` (durations from the monotonic clock;
  t_unix only correlates rows across files).
- `system.csv` — `t_unix, ram_used_mb, ram_total_mb, cpu_pct_mean, gpu_pct,
  temp_max_c, power_in_mw, temps_json, power_json` (variable fields as JSON
  blobs so the schema survives L4T format drift).
- `events.jsonl` — `{t_unix, type, payload}` per line.
- `jtop.csv` (added later on 2026-08-23 at Pranav's request) — richer
  per-engine telemetry via jetson-stats: `t_unix, gpu_pct, emc_pct, ram_frac,
  power_tot_mw, temp_tj_c, fan_pct, stats_json` (full jtop sample as JSON:
  per-core CPU, NVDEC/NVENC/NVJPG, DLA, PVA, per-sensor temps, rails).
  Additive; tegrastats stays primary. Empty rows when jtop is unavailable —
  config.json records `jtop_available`/`jtop_error`.
- `summary.json` — duration, completed_cleanly, per-stage
  count/p50/p95/p99/mean/min/max (exact nearest-rank), counters, system
  aggregates.

Early runs: `run_0001` (pre-fix selftest), `run_0002` (selftest; exposed the
broken git-provenance stamp), `run_0003` (canonical Day-3 selftest, valid
stamp).
