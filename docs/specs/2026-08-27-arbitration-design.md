# Action arbitration + resource leases — design (2026-08-27)

**Status:** Approved (Pranav: "approve, start slice A" — brainstorm
decisions pinned earlier: Q1 "a"; Q2 "yes" freeze-and-hold/latched/
any-trigger; Q3 "yes" to the six mechanics).
**Amendment 2026-08-28 (F1–F5, post slice-B live session):** Approved
(Pranav: "approve the amendment, write the spec").
**Paired plan:** `docs/plans/2026-08-27-arbitration.md`
**Source:** blueprint §13 (ladder, resources, lease shape, conflict gate)
+ plan-v1 Day 13 + inherited items (envelope ownership, check_collision
evaluation, a structural home for hard invariants #1–#3).

## Purpose

One deterministic choke point for all robot motion. After Day 13, exactly
one process holds `RealReachyController`; every behavior — reflex engine
today, SocialState/ExpressionEngine (Days 14–15), teleop, VLM later —
publishes INTENTs on the bus and owns nothing. "Nothing bypasses safety
arbitration" stops being a convention and becomes topology.

## Pinned decisions (with rejected alternatives)

1. **Arbiter is a resident process, sole robot owner** (Pranav: "a").
   REJECTED: in-process arbiter library hosted by the reflex runner —
   leaves the invariant as convention, and Day 14's second writer forces
   the process split anyway (twice-touched).
2. **Ladder and resources verbatim from blueprint §13:** 100
   EMERGENCY_STOP · 90 SAFETY · 80 REMOTE_MANUAL · 70 DIRECT_USER_COMMAND
   · 60 CONVERSATION · 50 SOCIAL_REFLEX · 40 AUTONOMOUS_PERCEPTION · 20
   IDLE. Resources HEAD, BODY, ANTENNA_LEFT, ANTENNA_RIGHT, SPEAKER,
   CAMERA. Lease = {owner, resource, priority, granted_at (monotonic),
   expires_at}.
3. **Safety stop = freeze-and-hold, latched** (Pranav: "yes"): revoke all
   motion leases → `stop()` (cancels in-flight moves, ~7 ms measured) →
   stream the CURRENT MEASURED pose as target. Torque never drops
   (invariant #2 untouched). Latched at priority 100 until an explicit
   RELEASE; any bus participant may trigger a stop. REJECTED: torque-off
   (gravity sag + the re-enable ritual whose violation caused the
   2026-08-26 jerk); retreat-to-neutral (moves through space during an
   emergency); auto-resume (a stop that lasts one frame — the reflex
   engine keeps publishing and would re-seize the head ~50 ms later).
4. **Preemption is immediate; equals never preempt** (Pranav: "yes").
   Higher priority revokes now (holder's in-flight moves on that resource
   cancelled first); same priority = first holder keeps while renewing.
   REJECTED: grace-period handoff — makes high-priority latency
   nondeterministic, on the plane whose phase gate IS determinism.
5. **Leases auto-renew on use; TTL 600 ms; the stop lease has no TTL.**
   Quiet behaviors lose their lease without ceremony.
6. **Reject, never queue.** A blocked intent is dropped with a
   LEASE_REJECTED reply; behaviors are streams and re-send. REJECTED:
   queueing — buffered stale motion intents are the v6 stale-data footgun
   in a new costume.
7. **The arbiter never originates motion** — the safety freeze is its
   sole exception. Return-to-neutral remains behavior policy (the reflex
   engine's 2 s grace-neutral stays where it is).
8. **A lease grant carries the current measured pose; the incoming holder
   MUST re-seed its command state from it** (the v7 lesson generalized:
   resume from reality, not recollection — a preempted-then-regranted
   reflex engine holding stale cmd_yaw would snap the head on its first
   command).
9. **Envelope ownership moves under the arbiter** — clamping happens at
   the single choke point (the controller keeps its clamp; the arbiter is
   simply the only caller). **Torque transitions are NOT an intent
   type:** the arbiter refuses motor-mode/wake/sleep intents; those stay
   exclusively in the human-run scripts (invariants #2/#3 structural).

## Event contract (new channel: "intents"; arbiter publishes on "arbiter")

- `INTENT` {source, priority, resources: [..], action: set_target | goto
  | antennas, params, t_mono} — the motion surface mirrors
  ReachyController's, minus torque/wake/sleep.
- `SAFETY_STOP` {source, reason} / `SAFETY_RELEASE` {source} — any sender;
  release only clears the latch, never grants.
- `LEASE_GRANTED` {owner, resources, pose: current measured} /
  `LEASE_REJECTED` {owner, resources, held_by, priority} /
  `LEASE_REVOKED` {owner, resources, by} / `STOP_ACTIVE` {since, reason} —
  arbiter state events; STOP_ACTIVE is re-published periodically while
  latched so stop-senders can verify (at-most-once bus: see adversarial
  item 7).

## Adversarial checklist (design time)

1. State read fails mid-freeze (daemon hiccup): `stop()` has already
   cancelled moves — the robot is static; retry the read, count the
   error, hold latch. Never proceed on a guessed pose.
2. Stop during a wave-back flutter (goto mid-flight): per-uuid stop must
   halt antennas — test on target.
3. Intent racing the stop through the queue: single-threaded arbiter
   loop; arrival order decides; latch beats everything after it. Unit
   test the exact interleaving.
4. Two stops, one release: stops are idempotent (one latch); RELEASE
   clears the latch entirely. A release with no latch is a no-op.
5. Preempt → robot moves → regrant: without re-seed the holder snaps.
   Unit test asserts the granted pose is the moved pose, and the
   converted reflex engine re-seeds from it.
6. Arbiter crash mid-motion: daemon holds last target (statue — same as
   any killed session today); systemd restarts the arbiter into a SAFE
   empty state (no leases, no motion until fresh intents). Verify by
   kill-test on target.
7. At-most-once bus vs safety events: a lost RELEASE fails safe (still
   stopped); a lost STOP fails DANGEROUS. Mitigation: stop senders repeat
   until they observe STOP_ACTIVE; the arbiter republishes STOP_ACTIVE at
   1 Hz while latched. Recorded as a known residual risk — the bus keeps
   at-most-once semantics.
8. TTLs and latency measurements use the monotonic clock only.
9. The 50 Hz tracking stream now crosses the bus + arbiter loop: measure
   the added intent→dispatch latency and its jitter (row), and re-measure
   the wave chain (row #30 successor) through the new topology — budget
   unchanged (p95 ≤ 150 ms).
10. `check_collision` (daemon option): EVALUATE only — measure what it
    does to set_target latency and whether it fights freeze-and-hold;
    enabling it is a separate decision on that evidence.
11. (Added 2026-08-28, amended in place — found via Pollen's
    control-loop doctrine, `docs/reachy_kb.md` §5b): a behavior that goes
    legitimately quiet while still "using" a resource (the reflex
    engine's deadband statue-lock) silently lapses its lease TTL —
    idle-priority contenders can then take the head mid-stare. RULE:
    holders must renew during intentional stillness. Fixed engine-side
    (0.3 s held-pose keepalive, tested); any future behavior with a
    quiet-hold state inherits this requirement.

## Out of scope

Automatic safety watchdogs (motor-error/thermal → Day 34/35 degradation
work; the event contract already admits them as stop senders). SPEAKER/
CAMERA lease contention (enforced in code; no second contender until the
speech days). The blueprint's "Compiler" stage (action compilation is
Day 15 ExpressionEngine territory). Enabling check_collision (item 10
gathers the evidence only).

## Phasing

- **Slice A (Mac, robot-free):** pure-logic `Arbiter` — ladder, leases,
  TTL, latch, re-seed contract — test-first; the blueprint's five-way
  deliberate-conflict suite (tracker LOOK_LEFT vs remote LOOK_RIGHT vs
  VLM NOD vs idle TILT vs safety STOP) asserting bit-identical outcomes
  on repeated runs; event contract types.
- **Slice B (target):** arbiter runner process owning the controller;
  `scripts/estop.py` (trigger + release); reflex runner converted to
  intent publisher with grant re-seed; Jetson deploy; freeze rows
  (safety-stop p99 vs ≤50 ms; intent-hop overhead; wave chain through
  the new topology); live five-way conflict demo.
- **Human gates:** slice A — Pranav reviews the recorded conflict-suite
  run. Slice B — live session: tracking feel unchanged through the new
  topology, and a live stop/release demo at the robot.

## Verification record

- 2026-08-27: slice A implemented test-first (tests written before
  core.py; 11 arbiter tests, full suite 107 green). Five-way conflict
  transcript generated twice, bit-identical
  (`docs/results/day13_conflict_transcript.txt`); adversarial items 3, 4,
  5 are named passing tests. Notable outcome visible in the transcript:
  the tracker keeps BODY while HEAD is preempted away by vlm then remote
  — per-resource leases behaving as designed. Human gate pending.
- 2026-08-28: slice B live session (conductor `scripts/day13/
  slice_b_session.py`). Rows #31–33 frozen (stop p99 25.79 ms — SLO MET
  2×; arbitration hop +6 ms p50; wave chain p95 129.1 ms — budget met,
  stretch lost). Feel/stop/latch/kill-statue passed live; gate NOT
  passed: handover and resume snaps + wave-back lease starvation +
  right-antenna flutter (worklog findings F1–F5) → Amendment below.

---

# Amendment — 2026-08-28: execution smoothing + lease liveness (F1–F5)

**Status:** Approved (Pranav: "approve the amendment, write the spec").
**Source:** the 2026-08-28 slice-B live session — every finding is
evidence-backed in the day-13 worklog (lease timeline from
`run_0045/events.jsonl`, antenna spectra from `state_fast.csv`, daemon
1.9.0 source reads recorded in `docs/reachy_kb.md` §2).

## Findings being fixed

- **F1** wave-back's ~0.9 s of blocking sleeps starve its own HEAD/BODY
  leases (TTL 600 ms) → idle contender steals mid-gesture.
- **F2** the arbiter executes intents verbatim: a far `set_target`
  (misbehaved client, or any handover) is an instantaneous jump — the
  "snap was not gentle."
- **F3** reseed-on-grant races the acquiring intent: the first granted
  command executes BEFORE the grant event can reseed its sender's stale
  integrator (both "resumed with a snap" verdicts).
- **F4** ARBITER_READY is a one-shot publish; zmq slow-joiners miss it
  (3 × 40 s dead waits in the conductor).
- **F5** streaming head poses — including byte-identical keepalive
  re-sends — re-arms daemon IK every time (head pose has no dedupe;
  body_yaw dedupes at ±1e-9): solver jitter shakes the head platform and
  rings the mechanically looser right antenna gearbox (~13 Hz, measured;
  dead-still whenever the target is frozen).

## Pinned decisions (with rejected alternatives)

A1. **Per-command slew clamp at the execution choke point** (fixes
    F2, bounds F3). The runner remembers the last pose it dispatched
    per axis (re-anchored to the MEASURED pose on every lease
    acquisition and after every stop); each executed `set_target` is
    clamped to a max per-axis step from that anchor: head
    pitch/roll/yaw 0.12 rad, body_yaw 0.12 rad, antennas 0.35 rad
    (initial values — 2.4× a well-behaved stream's 0.05 rad steps, so
    the clamp NEVER engages in normal tracking; tunable at the live
    gate, final values recorded here). A clamped command dispatches the
    clamped target — a persistent far target is approached over
    successive commands, never jumped to. `goto` passes through
    unclamped (the daemon interpolates it over its duration) but gets a
    duration floor of 0.1 s — an instantaneous goto is a set_target in
    disguise. The safety freeze targets the measured pose, so the clamp
    is a no-op on that path by construction.
    REJECTED: trajectory generation in the runner (a motion planner in
    the safety plane — latency + complexity); client-side-only fixes
    (unenforceable against the misbehaving clients that are the point
    of a choke point); rejecting large-delta intents outright (turns a
    glitch into a dead behavior; clamping degrades gracefully).
A2. **New intent action `hold`: renew-without-motion** (fixes F1 and
    F5 together). `{action: "hold", resources: [...], params: {}}` —
    the arbiter acquires-or-renews the named leases and executes
    NOTHING. Blocking actions interleave holds (the wave-back's sleep
    rhythm already has 0.22 s beats); the deadband stare keepalive
    becomes a hold — zero motor traffic, zero IK re-arms, lease stays
    live. Camping is not a loophole: holds obey the same ladder, an
    IDLE holder is preempted like any holder.
    REJECTED: raising the TTL past the longest blocking action (blunts
    preemption everywhere to serve one gesture); renewing via
    same-value pose re-sends (that IS the F5 flutter mechanism);
    arbiter-side auto-renew for "busy" holders (liveness must come from
    the owner — the arbiter can't distinguish deliberately-blocked from
    dead).
A3. **Reseed-on-grant stays; the acquisition transient is accepted as
    clamped** (fixes F3's harm, not its race). The stale first command
    executes clamped from the measured anchor (≤0.12 rad), the grant
    event reseeds the sender milliseconds later, subsequent commands
    are honest. REJECTED: gating first execution on grant-ack (adds a
    round-trip to every acquisition on the deterministic plane);
    client-side integration freeze on LEASE_REJECTED (workable future
    refinement, not needed once the clamp bounds the transient).
A4. **1 Hz `ARBITER_ALIVE` heartbeat** {t_mono, latched, lease_count},
    published always (fixes F4; READY remains as the boot edge).
    Doubles as a liveness lane for the Day-13a observability build.
    REJECTED: request/reply readiness probe (contortion on a pub/sub
    bus); longer one-shot waits (dead time, still racy).

## Event contract deltas

- INTENT gains `action: "hold"` (params empty; resources required).
- New periodic event `ARBITER_ALIVE` {t_mono, latched, lease_count} at
  1 Hz on "arbiter".
- No changes to SAFETY_*, LEASE_*, STOP_* semantics.

## Adversarial checklist additions (design time)

12. Misbehaving client streams a far set_target: every dispatched step
    ≤ the per-axis clamp from the anchor — named test.
13. Clamp × freeze interaction: the stop path's measured-pose target
    clamps to itself — named test proves the stop is never softened.
14. `hold` from a non-holder acts as acquire (consistent semantics);
    an IDLE camper is still preempted immediately — named test.
15. goto duration floor: duration < 0.1 s is raised to 0.1 s at
    execution — named test.
16. Flutter mechanism A/B on the rig: (a) identical-head-pose stream →
    flutter expected present; (b) hold-based session → expected absent.
    If (b) still flutters, the F5 mechanism theory is FALSIFIED and the
    finding reopens — the experiment result is recorded either way.
17. Wave-back with interleaved holds must still meet the ≤150 ms wave
    budget (holds are extra bus traffic in the gesture's critical
    path) — row #33 successor re-measured.

## Vendor alignment (per standing rule, `docs/reachy_kb.md`)

- §2 set_target semantics (hold-on-omit; body dedupe vs head no-dedupe;
  100 Hz same-value motor rewrites are normal) — newly source-verified
  2026-08-28, drives A2/F5.
- §5e lifecycle contract untouched — no wake/sleep surface changes.
- §6c rig-matching: right-antenna gearbox looseness is consistent with
  known antenna hardware variance; the channel-order check (daemon docs
  say [right, left]) rides the next rig session.
- Divergence recorded: vendor apps stream targets directly with no
  arbitration layer; our clamp/hold layer has no vendor precedent —
  rationale: multi-writer arbitration is this architecture's point, and
  the vendor's single-app assumption doesn't survive Day 14+.

## Out of scope (amendment)

Client-side integration freeze on rejection (A3 refinement, only if the
gate's feel demands it). Velocity-continuous trajectory shaping.
Antenna channel-order fix (verify first — 30 s rig check). Anything
touching torque/wake/sleep.

## Phasing (amendment)

- **Mac half:** core `hold` semantics + runner clamp/floor/heartbeat +
  engine (wave-back holds, keepalive→hold, reseed unchanged) —
  test-first, items 12–15 as named tests.
- **Rig half:** item 16 A/B experiment; conductor session re-run
  (expects: no steals during wave backlog, gentle handovers, no
  flutter); rows re-frozen where the topology's numbers moved (#33
  successor per item 17).
- **HUMAN GATE (Pranav):** the same live gate that failed 2026-08-28 —
  feel, stop/release resume, kill/restart resume, stare-under-attack,
  and no right-antenna flutter. Day 13 closes on his verdict.

## Amendment verification record

- 2026-08-28 (same evening, Pranav: "go, jetson is live too, execute mac
  and the jetson part"): Mac half SHIPPED — hold semantics, slew clamp
  (+re-anchor on acquisition/stop), goto duration floor, ARBITER_ALIVE
  heartbeat, engine keepalive→hold + wave-back holds; items 12–15 are
  named passing tests; suite 129 green on Mac AND on the Jetson.
- 2026-08-28 item 16 A/B (`run_0048`): **F5 mechanism theory FALSIFIED**
  — identical-head-pose streaming at 3.3 and 20 Hz did NOT ring the
  parsed-right antenna (sd 0.00000 in all four phases). Probe 2
  (`run_0049`): the wave-back left the parsed-RIGHT servo hunting
  (31.4 zc/s, sd 0.00215 — session-scale/visible) while a hunt on the
  other antenna persisted for MINUTES until an antenna move cleared it;
  software loopback confirmed (our-left index reads back on parsed
  ant_l). Probe 3 (`run_0050`, 3×2 trials): ending-speed does NOT
  decide it — gentle endings sometimes leave the biggest hunt, fast
  endings sometimes none. Conclusion: the flutter is a bistable
  stiction/backlash servo limit cycle whose onset is a per-move
  LOTTERY; it persists indefinitely and only another move re-rolls it.
  **F5 REOPENED** with a proposed F5b fix awaiting Pranav's decision:
  detect-and-settle — the reflex runner already samples state; after an
  antenna gesture, verify stillness (~1 s of samples, zc-rate
  threshold), and if hunting, re-goto rest (re-roll), bounded retries.
  The hold keepalive stays regardless (it fixes F1; its F5 role is
  demoted from fix to excitation-reduction).
- 2026-08-28: **F5b APPROVED** (Pranav: "approve F5b, build it right
  away"). Pinned shape: `AntennaSettle` in the REFLEX runner (the
  behavior that makes the gestures owns their cleanup; the arbiter
  still never originates motion — decision 7 intact). Non-blocking:
  one state read per loop iteration only while a ~1 s watch window is
  open (loop cadence ≥ ~30 Hz suffices to zc-count a 13 Hz hunt; an
  aliased UNDERCOUNT still clears the threshold). Hunting = zc ≥
  8 /s AND sd ≥ 0.0004 rad on either antenna (quiet phases measured
  ≤ 3.4 zc/s, sd ≤ 0.0003; hunts ≥ 21.8 zc/s — initial values, tuned
  at the rig verify). Re-roll = rest goto 0.3 s; MAX 2 retries per
  external gesture, then give up loudly (bench event) — a re-roll is
  itself a lottery ticket, unbounded retries could oscillate forever.
  REJECTED: always-on 50 Hz poller thread in the runner (pays row
  #28's +3 ms p95 disturbance all session for ~2 s/gesture of need);
  burst-blocking reads (re-creates F1's starvation); settle logic in
  the arbiter (it would originate motion, breaking decision 7).
- 2026-08-28 check_collision (item 10 discovery): it is a daemon LAUNCH
  flag (default False, `daemon.py:230`) — evaluation requires a daemon
  restart, i.e. a torque-drop window under invariants #2/#3; rides the
  next human session, back-to-back set_target bench with flag on/off.
- 2026-08-28 F5b rig-tuned across four verify sessions (runs 0052/0054/
  0056/0062): plain rest re-goto ≈ lottery (2 gave-ups/9); directional
  approach ~75%/roll; visibility floor sd 0.0015 sits in the measured
  gap (real hunts ≥ 0.0023, decaying/noise ≤ 0.00094) and correctly
  ignores sub-visible micro-wobbles. Residual finding: a HARD hunt
  survived five fixed-0.15 rad settles and yielded instantly to the
  next full-amplitude wave → settle excursion now ESCALATES per retry
  (0.15/0.35/0.6/0.9 rad; tested, pushed). Final tuned values: zc ≥
  8/s, sd ≥ 0.0015, MAX_RETRIES 4, escalating offsets. Escalation
  awaits ONE batched rig verification at the live gate session, per
  the announce-and-batch rule adopted after the same evening's
  unannounced-session incident (worklog).
