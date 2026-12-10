# Observability server + dashboard — design (2026-08-28)

**Status:** Approved (Pranav: "approve, write the spec and plan, use and
invoke all data story, data vizualization and dashboard making as well
as frontend design skills and use superpowers for brainstorming and
writing, make this default to scan skills before any actions").
Brainstorm decisions pinned this session: slice-1 scope "Swimlanes +
transcript + health strip"; smart plug "Manual for now".
**Paired plan:** `docs/plans/2026-08-28-observability.md`
**Source:** PLAN.md Day 13a (stack pinned 2026-08-28 brainstorm:
FastAPI+SSE resident, JSONL+ring, hand-rolled canvas — Redis/Timescale/
React REJECTED there with reopen conditions); Pranav 2026-08-26/28: "at
any time the Jetson has a server with a dashboard".
**Skills applied at design time:** kpi-dashboard-design,
data-viz-design, data-storytelling (their fingerprints are §Dashboard);
web-design-guidelines + anti-ui-slop/ui-radar are named BUILD/REVIEW
steps in the plan.

## Purpose

A resident, read-only observer on the Jetson: every bus event lands in
one place (ring + JSONL), and a browser anywhere on the LAN shows what
the robot is doing and why — lease swimlanes, safety state, health —
live, at any time, with zero setup. It is also the structural home for
the thermal watchdog and the boot-LIMP power contract.

## Pinned decisions (with rejected alternatives)

1. **One resident process** (`embodiedlens-observer`, systemd): bus
   subscriber + jtop sampler + ring + JSONL writer + FastAPI/SSE server.
   REJECTED: split collector/server processes — an extra hop and a
   second unit file for zero isolation benefit at our scale (row #28:
   one FastAPI server co-hosting a 50 Hz workload cost +3 ms p95).
2. **Observer is READ-ONLY on the robot.** No controller, no intents,
   no motion path. It may poll `GET /api/daemon/status` at 0.5 Hz for
   daemon health (read-only REST, KB §2). Nothing to arbitrate; it can
   never violate invariant #1 because it holds no motion surface.
3. **Lease spans are derived SERVER-SIDE** by a tested Python span
   builder; the dashboard draws rectangles it is given. REJECTED:
   client-side span assembly in canvas JS — puts the only stateful
   logic exactly where the test suite can't reach it.
4. **Sampling gate at ingest:** 100 % of arbitration/safety/stop/wave/
   lease events; TRACKS and pose/telemetry streams downsampled to 5 Hz.
   The gate is the disturbance lever for the freeze row.
5. **Storage:** in-memory ring (last 10 000 gated events, catch-up on
   connect) + rotating JSONL, one file per observer boot, 14-day AND
   2 GB cap (oldest-file deletion, never the active file). Format =
   the `events.jsonl` shape docs/results already uses — `correlate.py`
   and the future replay harness read it natively. REJECTED: SQLite —
   nothing queries by index yet; a schema is a tax with no customer
   (reopen when replay lands).
6. **Timeline truth is t_mono** (CLOCK_MONOTONIC is host-wide, all our
   processes stamp it already); wall time is display-only. Every SSE
   event carries a collector sequence number; clients dedupe catch-up
   vs live on seq.
7. **Thermal watchdog lives in the collector:** soft threshold →
   THERMAL_ALERT bus event + JSONL + dashboard banner; hard threshold →
   SIGTERM of an ALLOWLISTED process only (config, default EMPTY —
   armed no earlier than Week 4 when a model process exists to name;
   it can never target the daemon or arbiter). Thresholds 70 °C soft /
   80 °C hard initial — evidence: hottest measured to date 53.9 °C
   (row #6-era), Orin hardware-throttles above both; re-pinned from
   Day 13b/VLM measured curves.
8. **Boot-LIMP is a 13a deliverable:** daemon launch flag
   `wake_up_on_start=false` (verified present in installed 1.9.0
   daemon.py:230 grep, 2026-08-28) so a remote power-on NEVER moves the
   robot with nobody home. Verified by a live power-cycle test at the
   gate (motors stay disabled — artifact). Graceful-off sequence
   documented in the runbook section of the worklog. Smart plug stays
   MANUAL (Pranav's pinned answer); dashboard power control is a named
   later slice, blocked on the plug existing.
9. **Port 8100, LAN-bind, no auth, view-only.** Nothing on the page can
   command the robot in slice 1 — that is what makes no-auth
   acceptable. Any future control surface (plug, estop button) reopens
   the auth question by name.

## Event contract

Consumes everything; emits exactly two things:
- `THERMAL_ALERT` {temp_c, threshold, level: soft|hard, action} on a
  new "observer" channel (one-publisher-per-channel kept).
- SSE frames to browsers: `{seq, t_mono, t_unix, channel, type,
  payload}` plus derived frames `SPAN` {resource, owner, priority,
  t_start, t_end, end_reason: revoked|ttl|stop|assumed} and `HEALTH`
  {temps, ram, gpu, procs, arbiter_alive_age_s, latched}.

## Dashboard (slice 1 layout — the pinned mockup, skill-informed)

Single page, hand-rolled canvas + vanilla JS, no frameworks (pinned).

- **Health strip (top, always visible)** — the "so what" first
  (data-storytelling): one status headline (OK / STOP LATCHED /
  THERMAL / OBSERVER RESTARTED) + 5-6 tiles max
  (kpi-dashboard-design's limit): temp, RAM, GPU %, arbiter-alive age,
  daemon state, event rate. Tile methodology on hover (documented
  calculations, per the skill's don't-hide-methodology rule).
- **Swimlanes (center):** one lane per resource (HEAD, BODY, ANT_L,
  ANT_R, SPEAKER, CAMERA), spans colored by PRIORITY on a
  colorblind-safe blue→orange ramp; **red is reserved for safety**
  (stop-latch full-width span, hatched so it never relies on color
  alone — data-viz-design accessibility rule). Owner name labeled
  DIRECTLY on the span (no legend); rejection ticks under the lane;
  hover = span details (grant pose, end reason). Pause + scrub over
  the ring window; live edge auto-follows.
- **Transcript (bottom, synced):** time-ordered gated events, colored
  with the SAME priority encoding as the lanes (consistent color
  across views); click a row ↔ highlight on the timeline. Virtualized
  list (hours-long sessions must not grow the DOM unbounded).
- Data-ink discipline: no chrome, no 3D, no decoration; the timeline
  IS the product.

## Adversarial checklist (design time)

1. **Slow browser vs 50-event/s burst:** per-client SSE queue with
   drop-oldest + a visible dropped-frames counter; the collector NEVER
   blocks on a client.
2. **Catch-up race** (events between ring snapshot and live attach):
   seq numbers; client dedupes; named test.
3. **Observer crash:** systemd restarts it; JSONL is append-only and
   survives; ring restarts empty; the dashboard draws an OBSERVER
   RESTARTED marker on the timeline rather than pretending continuity.
4. **Lost REVOKED on the at-most-once bus:** a span that sees no event
   for its resource for > 2×TTL AND an ARBITER_ALIVE lease_count that
   contradicts it auto-closes with end_reason "assumed" — visibly
   dashed, never silently wrong.
5. **Disturbance freeze row:** daemon-path set_target p95 with the
   observer running vs without — budget: within +3 ms of the row #28
   precedent, else the sampling gate tightens until it is.
6. **Disk cap:** rotation test proves oldest-file deletion and that the
   active file is never touched; cap arithmetic unit-tested.
7. **Left-open-for-hours browser:** canvas draws only the visible
   window; transcript virtualized; heap growth bounded (manual check
   at the gate, budget stated on the page footer).
8. **THERMAL_ALERT with nobody watching:** it is in JSONL + bus, not
   just the banner; unattended-run visibility is Day 13b/Week 4's
   pickup.
9. **Watchdog kill safety:** allowlist-only, default empty, daemon and
   arbiter structurally excluded; named test proves a non-allowlisted
   name is never signalled.
10. **jtop sampler failure** (library flaked twice in test noise):
    health tiles show STALE with age rather than last-good-forever;
    collector survives (degradation doctrine).
11. **Mixed-process t_mono assumption:** one startup assertion — the
    observer compares its t_mono against an ARBITER_ALIVE t_mono and
    refuses timeline mode (falls back to arrival-time ordering, banner
    shown) if the delta is implausible (> 60 s), so a container/boot
    skew never draws a silently wrong timeline.

## Vendor alignment (standing rule, docs/reachy_kb.md)

- Observer polls only documented read endpoints (`/api/daemon/status`,
  KB §2) at 0.5 Hz — far under the daemon's 100 Hz loop; no divergence.
- Boot-LIMP uses the vendor's own `wake_up_on_start` flag (1.9.0
  verified) — aligned with the 1.10 lifecycle contract's direction
  ("the platform wakes the robot, not apps"); our flip just makes the
  platform's default safe for remote power-on.
- The daemon's own WS state stream (`/api/state/ws/full`, KB §2) is the
  documented alternative to REST polling — reopen condition if the
  poller's freeze row shows unacceptable disturbance.
- No motion surface → invariants #1–#3 structurally untouched.

## Out of scope

Smart-plug API integration and any dashboard control surface (estop
button included — it reopens auth). Camera/video panes (Week 6 WebRTC).
Live SLO percentile panel (later slice; the data lands in JSONL now).
Replay UI (Day 27 reads the same JSONL). Auth. Non-LAN access. Push
notifications.

---

## Amendment — 2026-08-29: visual identity + robot vitals (Pranav)

**Status:** Approved (Pranav: "Make the dashboard background a beige
graphpaper(like the game doodle jump has) with this coloras my blog
has… aslo make plots xkcd style… Use font same as handwriting font in
doodle jump, use /frontend-design for this and /anti-ui-slop. Look at
@UI_mocks_ios_web/ I created using AI for your reference." — "only take
inspirition and adopt as per your wish").

Pinned identity (tokens from pranav6670.github.io/css/site.css, read
2026-08-29): paper #F5F4EF, ink #26241F, muted #8B887C / #686868,
card #FFFFFF, accent-gold #E0BC4E (+ink #7a6010), accent-blue #C8DEDF
(doubles as the graph-paper grid ink), warm borders rgba(64,62,55).
Chart traces use PEN colors legible on paper (blue ballpoint #2B57A8,
teal #46686A, orange #E0842E, purple #7B4B94, pencil-gray #8B887C);
**red marker #C23B2B stays reserved for safety** and stays hatched.
Handwriting face: Patrick Hand (OFL, BUNDLED in static/fonts — the
dashboard is LAN-served, no CDN) for headings/labels/annotations;
numerals stay tabular monospace (a deliberate restraint: dense live
numbers in a handwriting face are unreadable). Hand-drawn (xkcd-style)
rendering: canvas wobble with amplitude ≤1.5 px, SEEDED per element so
periodic redraws don't shimmer — the wobble is identity, never data
distortion; matplotlib `plt.xkcd()` is adopted separately for the
Python results plots (saeedesmaili.com technique, Pranav's link).

New panels (mock "Graph-paper iPhone telemetry" board is the
inspiration; adopted, not copied): a **robot vitals strip** — xkcd-style
sparklines for head yaw/pitch, body yaw, both antenna positions (the
hunt becomes VISIBLE as a fuzzy band) + motor-mode tile — fed by a new
observer 2 Hz read-only poll of `/api/state/full` emitted as
ROBOT_STATE frames; and **system sparklines** (temp, RAM from
/proc/meminfo, events/s) off the HEALTH stream.

**Metrics timeline (Pranav's "when" question, answered):** robot vitals
+ system sparklines ride THIS amendment (slice A6, rig-verified in
slice B). Latency/SLO distribution panels (the mock's third screen)
remain the named later slice — they become cheap once Day 13b rows and
the SLO data land in JSONL, and they reuse this amendment's chart
renderer. GPU % tile is a Jetson-side TO-VERIFY (jtop cost) in slice B.

Adversarial additions: 12. the 2 Hz state poll rides the SAME
disturbance freeze row as the rest of the observer (budget unchanged);
13. seeded wobble must be deterministic across redraws (a named visual
check at the gate: paused view is pixel-stable).

**Addendum 2 (2026-08-29, Pranav's engineering design review:
"Readability still zero… Remove the sketchy font… Straighten the
borders… axes… hovering should reveal numbers"):** the visual contract
is now the MOCK'S OWN spec (`UI_mocks_ios_web/docs/
EmbodiedLens_Dashboard_UI_Specification.md` §6, adopted): its design
tokens (#FBFAF4 paper, #1E2522 ink, lime/blue/coral/yellow/violet),
its hard rule "never jitter, warp, or roughen DATA points — only
borders and annotations may look hand drawn" (v3's wobble violated it;
v4 data is crisp, Patrick Hand survives only in section titles), and
its §10.2 radar policy (health radar REMOVED — radars return only for
normalized benchmark comparisons). v4 adds: anchored sparklines
(baseline + capacity line, fixed 0..max scale), threshold coloring
(temp 65/75 °C, power 12/15 W, loop 48/45 Hz, bus-read 5 ms), tall
pose small-multiples with y-axes/zero-line/wall-clock axis/envelope
limit lines, shared hover crosshair with exact values, the event log
as a filtered 5-column table with color badges + click-to-jump + CSV
export, live latch-duration counter, replay transport controls.
DEFERRED pending decisions: header E-STOP button (reopens the pinned
view-only/no-auth decision — Pranav rules); per-process CPU topology
(new sampling); drag-select Δt measure (rides the SLO-panel slice).

**Addendum 1 (same night, Pranav: "Readability 0, mostly has arbitrator
data, where are system health numbers?… like [the iOS telemetry mock]…
Jetson stats (pull from jtop or tegrastats), pull reachy stats, use
radar plots or anything you want… xkcd style plotting only"):** the
page restructured into two views (tab bar, URL-reflected): **SYSTEM
(default)** — Jetson stat cards mock-style (big number + sparkline:
temp/RAM/GPU/CPU/power/fan/events/arbiter-age), a six-axis hand-drawn
HEADROOM radar (thermal, RAM, GPU, CPU, loop, arbiter — live polygon
over ring grid, NO synthetic baseline polygon: rings only, honest),
and a REACHY panel (daemon control-loop stats: mean Hz, motor-bus
read/write dt, error count, motor mode, daemon state + the pose
sparklines); **TIMELINE** — the arbitration lanes + transcript.
Data: the observer hosts the tracing `JtopSampler` (jtop stats: GPU,
per-CPU mean, RAM fraction, Power TOT, fan, Temp tj; rows trimmed —
resident process) with the /sys + /proc fallbacks; Reachy loop stats
parsed from `/api/daemon/status` `control_loop_stats` (already
polled). Fixture carries the REAL jtop.csv stream from the replayed
run. Rejected: tegrastats subprocess as primary here (jtop's Python
API is the richer instrument and bench precedent; tegrastats stays
bench-primary) — and a fabricated "baseline" radar polygon (the mock
shows one, but inventing a comparison series is dishonest until a
frozen baseline row exists to draw).

## Phasing

- **Slice A (Mac, robot-free):** collector core (gate, ring, JSONL
  rotation, seq), span builder, THERMAL watchdog logic, FastAPI+SSE,
  dashboard page — ALL testable against recorded real sessions
  (docs/results/run_0045 etc. replayed through the ingest path); the
  dashboard is developed against replayed reality, not synthetic toys.
- **Slice B (rig):** systemd unit, live session, freeze rows (observer
  overhead + SSE fan-out latency), boot-LIMP flag flip + power-cycle
  verification (motor state transition — Pranav present, announce-and-
  batch rule applies).
- **HUMAN GATE (Pranav):** watches a live session from a browser —
  swimlanes match what the robot actually did; power-cycle test
  verdict; boot-limp row frozen.
