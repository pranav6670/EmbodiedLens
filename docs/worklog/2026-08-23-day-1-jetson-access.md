# Worklog — Day 1 (2026-08-23) — Jetson access + environment record

**Status:** shipped · **Tests:** 0 → 0

## Goal

Prove the Mac → Jetson loop and record the target environment verbatim —
Week 0, Day 1 of `docs/plans/2026-08-23-embodiedlens-plan-v1.md`.

## What was built

- SSH alias `embodiedlens-jetson` in `~/.ssh/config` (real address/user live
  only there — never in the repo) + ed25519 key auth (password used exactly
  once via sshpass to install the key, stored nowhere).
- `scripts/jetson.sh` — `push` (rsync, one-way, excludes `docs/results/`),
  `run <cmd>`, `pull-results` (drains Jetson-side `~/embodiedlens/results-out/`
  into `docs/results/`). Round trip demonstrated: push → remote `ls` +
  `python3` on aarch64.

## Environment record (read off the machine 2026-08-23, not from docs)

| Fact | Value |
|---|---|
| L4T | R39.2.1 (GCID 46758480, 2026-08-07); `nvidia-jetpack` meta-pkg absent — L4T is the version fact |
| OS / kernel | Ubuntu 24.04.4 LTS · 6.8.12-1021-tegra · aarch64 |
| CUDA / TensorRT | cuda-toolkit-13-2 (13.2.2) · tensorrt 10.16.2.10+cuda13.2 |
| Python / pip | 3.12.3 · pip 24.0 |
| Power | nvpmodel mode: MAXN_SUPER (id 2); `nvpmodel -q` works unprivileged; `tegrastats` present; no jtop |
| Resources | 7.4 GiB RAM (6.4 GiB available at idle, ~1 GiB used) · 915 GB NVMe (54 GB used) · 6 cores |
| USB (robot already attached) | Terminus hub → Reachy Mini Camera `38fb:1002` (SunplusIT) · Reachy Mini Audio `38fb:1001` (Pollen) · CH34x USB serial `1a86:55d3` (presumed motor link — to confirm Day 2) |

## Decisions

- Network details stay out of the repo structurally: all scripts use the SSH
  alias only; the alias resolves in `~/.ssh/config`.
- Artifacts flow one way: Jetson runs write `~/embodiedlens/results-out/`,
  pulled into `docs/results/`; `push --delete` excludes both ends so a sync
  can never clobber run artifacts.
- Recorded L4T verbatim instead of guessing a JetPack marketing number.

## Dead ends and gotchas

- Pipeline gotchas (per the contract's pipeline rule): `push` uses
  `--delete` — anything the Jetson writes inside the synced tree dies on next
  push; ONLY `results-out/` is safe. sshpass was needed exactly once
  (ssh-copy-id); everything after is key-auth `BatchMode`.
- Open observation: LAN ping RTT to the Jetson is 300–570 ms (n = 2 pings —
  a sample, not a claim). Wi-Fi power-save is the usual suspect; query
  failed unprivileged. Irrelevant to the USB robot path; revisit when
  telemetry/iOS latency matters (Week 5 at the latest).
- Password was shared in chat plaintext; key auth now installed — recommended
  Pranav rotate it.

## Artifacts

- `scripts/jetson.sh` — the loop itself (its output above is reproducible by
  running it).
