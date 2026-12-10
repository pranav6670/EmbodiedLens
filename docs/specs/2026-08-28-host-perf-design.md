# Host performance configuration — design (2026-08-28)

**Status:** Approved (Pranav: "lgtm", after "we should take care of all the
managements in Jetson orin nano super for best perf").
**Paired plan:** `docs/plans/2026-08-28-host-perf.md`

## Purpose

Put the Jetson into its best sustained real-time posture — deliberately,
reproducibly (one idempotent script, systemd-persisted), and measured:
this changes the CONDITIONS every future numbers.md row inherits, so it
lands as a dated host-state baseline ("host-perf-0828") with before/after
rows, never as ad-hoc tweaks.

## Pinned decisions (slice A — with rejected alternatives)

1. **`jetson_clocks` at boot** (systemd oneshot) — locks CPU/GPU/EMC at
   the MAXN_SUPER ceiling; kills DVFS ramp jitter. REJECTED: bashrc
   (interactive shells only — services never see it).
2. **WiFi power-save off** via `/etc/NetworkManager/conf.d/`
   (`wifi.powersave = 2`) — the prime suspect for the recorded 300–570 ms
   LAN RTT (Day-1 worklog, n = 2). REJECTED: `iw ... set power_save off`
   at boot (races NetworkManager, silently reverts).
3. **USB autosuspend off** (udev rule, `power/control = on`) — the robot
   is USB serial + USB camera, and we have a real motor-serial dropout +
   `ready:false` wedge in the record matching autosuspend's signature.
4. **Headless boot** (`systemctl set-default multi-user.target`) — we are
   fully headless (dashboard is served); returns ~0.5–1 GB RAM on the
   8 GB board before the Week-4 VLM arrives, and removes the GNOME
   compositor from the GPU. Reversible with one command (documented).
5. **No surprise updates:** apt timers + unattended-upgrades disabled;
   `nvidia-l4t-*` held. Updates become deliberate acts (unhold procedure
   documented in the script header).
6. **Fan profile `cool`** — thermal headroom for VLM benching; noise
   accepted by Pranav ("lgtm"). Bluetooth disabled (unused; shares the
   antenna path with WiFi).

## Queued experiments (slice B — adopted only on a winning row, R13)

- `vm.swappiness=10` + swap strategy review — before Day 21 (VLM).
- CPU pinning (detector on 3–5, arbiter+daemon on 1–2) and `chrt` RT
  scheduling for the motor path — measured against the correlation
  instrument (intent-hop jitter, stop p99) before becoming standing
  config. Misjudged RT scheduling starves the system; faith is not a
  justification here.

## Adversarial checklist (design time)

1. `jetson_clocks` locks to the CURRENT nvpmodel — unit must order after
   nvpmodel; verify MAXN_SUPER still reports after reboot.
2. Headless boot: nothing we run needs X (no cv2.imshow anywhere —
   verified by grep before apply); recovery command in the script header.
3. USB rule: verify `power/control == on` for the robot's actual devices
   after reboot, not just that the rule file exists.
4. WiFi conf: verify with `iw dev wlan0 get power_save` after reboot AND
   an RTT row (n ≥ 100) — the Week-5 network gate's measurement lands
   early here.
5. Boot-order race: perf unit `After=multi-user.target`; verification
   subcommand re-checks everything and prints PASS/FAIL per item.
6. Old rows keep their conditions — numbers.md gets a dated conditions
   note ("host-perf-0828"); nothing is retro-invalidated.
7. Idle power/temp WILL rise with locked clocks — measured before/after;
   the smart plug + thermal watchdog (Day 13a) are the containment.
8. Script idempotent + re-runnable after a reflash (the disaster-recovery
   path is the same script).

## Out of scope

Overclocking beyond MAXN_SUPER; kernel builds/RT_PREEMPT; isolcpus at the
kernel cmdline (heavier variant of the pinning experiment — only if
pinning wins but not enough); Ethernet cabling (Pranav's physical call,
recorded as the best fix for Week 6 if WiFi rows stay ugly).

## Phasing

- **Slice A:** author `scripts/jetson_perf_setup.sh` (apply + verify
  subcommands) — Mac-authored now; APPLY on the Jetson with before/after
  measurement protocol around a reboot. Human gate: Pranav accepts the
  noise/idle-power tradeoffs on the measured rows.
- **Slice B:** the queued experiments, each its own before/after row.

## Verification record

- 2026-08-28: script + units authored (Mac). Nothing applied — rig off.
