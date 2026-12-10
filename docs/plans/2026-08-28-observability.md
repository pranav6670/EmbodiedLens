# Observability server + dashboard — plan (2026-08-28)

**Spec:** `docs/specs/2026-08-28-observability-design.md` (Approved —
status line quotes Pranav verbatim). Realizes PLAN.md Day 13a.
**Goal:** a resident read-only observer on the Jetson: bus → ring +
JSONL → SSE → a browser dashboard (swimlanes + transcript + health
strip), plus the thermal watchdog and the boot-LIMP power contract.
**Tech:** Python 3.12, FastAPI + sse (already on the Jetson per row
#28's server), vanilla JS + canvas (no frameworks — pinned), systemd.
**Global constraints:** observer holds NO motion surface; sampling gate
100 % safety/arbitration/wave + 5 Hz TRACKS/pose; port 8100 LAN-bind;
ring 10 000; JSONL 14 d / 2 GB; thresholds 70/80 °C (initial, evidence
comment); all timeline math on t_mono; TDD throughout (tests first,
named per spec adversarial items).

## Slice A — Mac, robot-free (evening-sized tasks)

### Task A1: ingest core — gate, seq, ring, JSONL rotation
- Files: `embodiedlens/observer/store.py`, `tests/test_observer_store.py`
- Produces: `EventStore.ingest(channel, event) -> GatedEvent|None` (adds
  seq, t_ingest), `EventStore.ring() -> list`, `EventStore.rotate()`;
  JSONL lines identical in shape to docs/results events.jsonl.
- [x] Tests first: gate passes 100 % LEASE_*/STOP_*/WAVE/INTENT,
      downsamples TRACKS to 5 Hz (synthetic 20 Hz in → ≤5.5 Hz out);
      seq strictly monotonic; ring bounded at 10 000; rotation deletes
      oldest-not-active (adversarial 6); cap arithmetic.
- [x] Implement; suite green.

### Task A2: span builder (spec decision 3)
- Files: `embodiedlens/observer/spans.py`, `tests/test_observer_spans.py`
- Consumes: gated LEASE_GRANTED/REVOKED/REJECTED, STOP_ACTIVE/RELEASED,
  ARBITER_ALIVE. Produces: `SpanBuilder.feed(ev) -> list[Span]` (closed
  spans) + `open_spans()`; Span{resource, owner, priority, t_start,
  t_end, end_reason: revoked|ttl|stop|assumed}.
- [x] Tests first: grant→revoke closes a span; ttl revoke reason; stop
      closes ALL open spans with reason stop; renewal-silent leases
      (no event) stay open; **adversarial 4:** silence > 2×TTL + a
      contradicting ARBITER_ALIVE lease_count closes with "assumed";
      rejection ticks pass through; replay of
      docs/results/run_0045/events.jsonl produces the known steal
      timeline (18:16:53 idle-contender span — REAL-DATA fixture).
- [x] Implement; suite green.

### Task A3: thermal watchdog logic
- Files: `embodiedlens/observer/thermal.py`, `tests/test_observer_thermal.py`
- Produces: `ThermalWatchdog.sample(temp_c) -> None|Alert`;
  Alert{level, temp_c, threshold, action}.
- [x] Tests first: soft crossing emits once (hysteresis — no re-alert
      until it drops 3 °C under); hard crossing with EMPTY allowlist
      signals nothing (adversarial 9 — named test proves daemon/arbiter
      can never be targeted); stale-sample handling (adversarial 10).
- [x] Implement; suite green.

### Task A4: observer process + SSE server
- Files: `embodiedlens/observer/__main__.py`, `embodiedlens/observer/server.py`,
  `tests/test_observer_server.py`
- Consumes: A1 store, A2 spans, A3 watchdog. Produces: FastAPI app —
  `GET /` (page), `GET /events` (SSE: ring catch-up then live, seq'd),
  `GET /health` (tiles JSON); jtop + daemon-status samplers (0.5 Hz);
  THERMAL_ALERT publisher on channel "observer".
- [x] Tests first (hub logic framework-free on Mac; fastapi wiring Jetson-side): catch-up seq dedupe contract
      (adversarial 2); per-client drop-oldest queue never blocks ingest
      (adversarial 1 — slow consumer test); /health STALE-with-age when
      the sampler dies (adversarial 10); t_mono sanity fallback
      (adversarial 11).
- [x] Implement; suite green on Mac (zmq available on Jetson only —
      bus-facing bits behind the same skip guard the bus tests use).

### Task A5: dashboard page (built against replayed reality)
- Files: `embodiedlens/observer/static/index.html` (+ inline JS/CSS),
  `scripts/day13a/replay_serve.py` (dev harness: replays a
  docs/results run through the ingest path at true speed)
- [x] Build swimlanes/transcript/health strip per spec §Dashboard —
      priority ramp colorblind-safe, red reserved + hatched for stop,
      direct span labels, synced transcript (virtualized), pause/scrub,
      dropped-frames counter, restart markers.
- [x] **Skill passes (named steps, per Pranav's standing default):**
      dataviz/data-viz-design principles at build; then
      web-design-guidelines review (fetch fresh rules, review
      index.html); then anti-ui-slop + ui-radar on a rendered
      screenshot of the replayed run_0045 session.
- [x] Self-check artifact (docs/results/day13a_dashboard_replay_run0045.png): screenshot of the replayed steal timeline —
      the known story must be READABLE from the page alone
      (data-storytelling: the "so what" first).

### Task A6: visual identity + robot vitals (spec amendment 2026-08-29,
approved — Pranav's graph-paper/xkcd/handwriting brief + UI mock boards)
- [x] Blog-token palette on graph-paper CSS; Patrick Hand bundled (OFL,
      14 KB woff2); pen-ink chart colors, red-marker scribble latch;
      seeded wobble renderer (pixel-stable, adversarial 13)
- [x] Robot vitals strip (head yaw/pitch, body, antennas, motor mode)
      via new 2 Hz read-only ROBOT_STATE poll; system sparklines (temp,
      RAM /proc/meminfo, events/s); fixture carries REAL pose traces
      from run_0045 state_fast.csv
- [x] Rendered + inspected (layout feedback bug found & fixed; contrast
      floor fix); artifact docs/results/day13a_dashboard_graphpaper.png
- [x] System-health restructure (spec addendum 2026-08-29, Pranav's
      readability verdict): tabbed SYSTEM/TIMELINE views; Jetson stat
      cards (JtopSampler hosted in the observer), six-axis headroom
      radar, Reachy control-loop panel; fixture replays REAL jtop.csv
- Later slice (named): latency/SLO distribution panels — after Day 13b
  rows; jtop service cost on the Jetson measured in slice B's overhead
  row (the sampler now rides the observer)

## Slice B — rig (one announced session + the gate)

### Task B1: deploy + overhead rows
- [ ] systemd unit `embodiedlens-observer.service` (Restart=always);
      push; unit enabled; `curl :8100/health` from the Mac.
- [ ] **Freeze rows:** observer CPU/RAM on the Jetson; daemon-path
      set_target p95 with/without observer (budget: within +3 ms of row
      #28 precedent — adversarial 5, gate tightens if exceeded); SSE
      fan-out latency (event ingest → browser receive, LAN).
### Task B2: boot-LIMP + power contract (motor state transitions —
Pranav present, announce-and-batch rule)
- [ ] Flip `wake_up_on_start=false` in the daemon service args; document
      graceful-off in the worklog runbook.
- [ ] Power-cycle test: robot asleep → power off → on → **motors stay
      disabled** (artifact + row); antenna-touch/default-app pre-flight
      re-checked after the flag change.
### Task B3: **HUMAN GATE (Pranav)** — Day 13a closes on his verdict
- [ ] Live session watched from a browser: swimlanes match what the
      robot actually did; health strip sane; thermal banner demo
      (threshold temporarily lowered to trip it live, then restored);
      power-cycle verdict. No task closes on self-verification.

## Self-review (writing-plans): spec §§ map to tasks — decisions 1/4/5
→A1, 3→A2, 7→A3, 2/6/9→A4, Dashboard→A5, 8→B2, freeze targets→B1,
gate→B3; adversarial 1–11 all named in a task; no placeholders; span
shape consistent A2→A4→A5.
