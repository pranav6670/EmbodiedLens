# Worklog — Unit 0 (2026-08-22) — day-zero scaffold

**Status:** shipped · **Tests:** 0 → 0

## Goal

Stand up the measured-engineering record and contract file before any spec,
plan, or code exists, so nothing about the record needs retrofitting.

## What was built

- Git repo initialized; identity set repo-locally to
  `pranav6670 <pranavnat24@gmail.com>` (sourced from `../ondevice` at Pranav's
  direction). No commits yet — none asked for.
- `CLAUDE.md` — contract file from the measured-engineering invariants
  template. Identity and build/verify loop filled from Pranav's answers;
  hard-invariants section left as an explicit stub until the architecture
  earns its first one.
- `docs/numbers.md` — empty freeze table; row #1 reserved for the untouched
  baseline; declared-unknowns note guarding against quoting blueprint targets
  as results.
- `docs/retrospective.md` (unit 0 entry + standing critique), `docs/worklog/`
  (this entry), `docs/ledger.md` (armed, no derived artifact yet),
  `docs/results/` (README stating the no-artifact-no-row rule), `docs/specs/`,
  `docs/plans/`, `.gitignore` (macOS noise only, for now).

## What was measured

Nothing — by design. The freeze table is empty; the first number to enter it
is the untouched baseline captured on the Jetson by Task 1's harness.

## Decisions

- Scaffold before spec, harness as Task 1, untouched baseline as row #1 — the
  three things nearly free on day zero and painful to retrofit (the top
  would-redo items from Pranav's prior project LocalLens), per the kickoff.
- The blueprint is treated as input to interrogate, not transcribe. It stays in
  the repo root as the source of intent and is progressively superseded by
  dated specs.
- Full rig (Jetson + Reachy Mini) reported in hand and SSH-reachable → the
  build/verify loop is edit-on-Mac / run-on-Jetson; exact topology (hostname,
  JetPack, Reachy variant and connection) gets recorded at first connection,
  not guessed.
- The blueprint's own `docs/00–15` product-doc layout was NOT created. Whether
  to adopt it, and how it coexists with this engineering record, is a
  spec-phase question.

## Dead ends and gotchas

- The blueprint is full of numbers that read like results (SLO table, 150 ms
  wave reflex, "Confidence: 94%"). They are targets and illustrations from a
  planning document. Guarded in `docs/numbers.md` and `CLAUDE.md` so they can
  never leak into derived documents as measurements.

## Artifacts

- `CLAUDE.md`, `docs/numbers.md`, `docs/retrospective.md`, `docs/ledger.md`,
  `docs/results/README.md` — the record itself.
