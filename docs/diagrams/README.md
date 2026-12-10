# Diagrams — convention (adopted from ../ondevice, 2026-08-26)

- `scenes/generate.py` — the LAYOUT PLANNER: scenes are generated, not
  hand-placed. Every box is auto-sized from its text (Virgil metrics +
  padding → text can never leak out of a box); rows are laid out with
  enforced gaps; zones are computed bounding boxes; long-haul arrows are
  elbows routed through reserved corridors; labels sit in known
  whitespace. Edit the generator and re-run it; hand edits to scene JSONs
  survive only until the next generation.
- `scenes/NN-slug.json` — Excalidraw scene sources (real Excalidraw
  format, importable at excalidraw.com). Numbered in creation order,
  never renumbered.
- `NN-slug.png` — rendered exports of the same number+slug, referenced
  from specs/worklogs/README. Rendered by `render.html` (copied from
  ../ondevice/spec/render.html, per its instructions): serves the real
  Excalidraw library's `exportToSvg` — genuine Virgil hand-drawn font.
  To re-render after editing a scene:
  1. `cd docs/diagrams && python3 -m http.server 8902`
  2. open `http://127.0.0.1:8902/render.html?scene=scenes/NN-slug.json`
     (needs network once for the esm.sh library import)
  3. full-page screenshot → `NN-slug.png` (the page tight-fits to the
     SVG, so a fullPage screenshot IS the crop; playwright does this
     headlessly).
  Gotcha (fixed in our copy, documented for posterity): ondevice's
  original imports `@excalidraw/utils@0.1.2` first, which draws every
  `\n` of a multiline label at the same y — invisible with their
  single-line labels, garbage with ours. Our copy imports
  `@excalidraw/excalidraw@0.18.0` first. Scene JSONs are real Excalidraw
  format (standalone text elements, no MCP `label` sugar), importable at
  excalidraw.com for hand editing.
- Diagrams follow the record discipline: numbers shown in a diagram must
  come from frozen `docs/numbers.md` rows (row # cited in the label);
  provisional values are marked PROVISIONAL. A superseded diagram gets a
  successor number; the old scene stays.

## Scenes

| # | scene | shows |
|---|-------|-------|
| 01 | `01-hld-system.json` | System HLD after Week 2: Mac dev loop, Jetson host, real-time plane (capture→framestore→detector→bus→reflex→controller/envelope→daemon→robot), instrumentation plane (Bench, StatePoller, correlate, freeze table), cognitive plane placeholder (Week 4+, not built), iPhone truth instrument |
| 02 | `02-lld-week1-robot-foundation.json` | Week 1 LLD: ReachyController ABC → Mock/Real, envelope clamp rules + invariants, daemon REST routes with measured latencies, world-frame IK fact, event bus + telemetry, decision records |
| 03 | `03-lld-week2-perception-reflex.json` | Week 2 LLD: the three-process pipeline with internals (YOLO26-pose, person gate, tracker, wave detector, engine v7 constants), event payload contract (t_frame everywhere), correlation instrument row (poller, bench, wave deltas, xcorr), clock discipline |

## House style (portable)

`EXCALIDRAW-STYLE.md` → `skill/SKILL.md`: the aesthetic + layout rules
distilled from ../ondevice (D1–D10, xkit engine, PLOT-STYLE semantics)
and this repo's rejections, packaged as a Claude Code skill with the
layout kit (`skill/excalidraw_kit.py`), the renderer (`render.html`) and
a rendered reference (`skill/demo.png`). Installed user-level at
`~/.claude/skills/excalidraw-diagrams/` (any session, any repo) by
`scripts/setup/agent_stack.sh`. Written 2026-09-12 on Pranav's ask:
"by default, claude generates ugly designs".
