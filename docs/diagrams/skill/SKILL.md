---
name: excalidraw-diagrams
description: House style + toolkit for Excalidraw architecture diagrams that look hand-drawn but are laid out by rules. Use whenever asked for an architecture/system/pipeline/sequence/schema diagram, an "excalidraw" or "hand-drawn" diagram, or a diagram for a spec, blog post, README, or worklog. Replaces default AI diagram output (rainbow boxes, hand-placed coordinates, text leaking out of boxes, arrows through text, fake fonts).
---

# Excalidraw diagrams — the house style

Distilled from two shipped projects (LocalLens: 10 blog diagrams D1–D10
plus 6 spec diagrams; EmbodiedLens: HLD/LLD set) and the rejections
that shaped them. Companion code lives next to this file:
`excalidraw_kit.py` (layout engine — import it, don't hand-place),
`render.html` (real Excalidraw renderer → genuine Virgil font),
`demo_scene.py` + `demo.png` (what "right" looks like).

**One rule above all: one glance = the story.** The title states the
finding, one element is the hero, everything else stays quiet. A diagram
is judged as a FINISHED ARTIFACT — the rendered PNG — never as a JSON
diff. Font authenticity AND planned layout both gate acceptance.

## What default AI output gets wrong (each was a real rejection)

| Default behavior | Why it fails | Rule |
|---|---|---|
| Hand-placed x/y coordinates | boxes collide, arrows cross text, nothing lines up | generate layout from rules (`excalidraw_kit.Scene`) |
| Fixed box sizes | "text leaking out of boxes" | size boxes FROM text: Virgil ≈ 0.62 × fontSize per char, line height 1.25, padding 20/16 |
| MCP `label:` shorthand on shapes | excalidraw.com drops it; labels vanish | real bound text: `containerId` + `boundElements` (kit `node()` does this) |
| PIL / matplotlib / mermaid renders | "need the same font as excalidraw" | render with the real Excalidraw library (`render.html`) or export from excalidraw.com |
| Rainbow fills, one color per box | color carries no meaning | color = ROLE/PLANE, constant across the whole diagram set |
| Diagonal arrows across content | unreadable | long arrows are ELBOWS through reserved corridors |
| Floating notes anywhere | "so much crampy and no planning" | captions centered under their box, inside their zone |
| Everything one font size | no hierarchy | 4-level type scale (below) |
| One giant diagram | nobody reads it | 35–70 elements, 3–4 zones; split and NUMBER otherwise |
| claude-design / generated "pretty" output | rejected as "ai slop" | Excalidraw is the tool of record |
| Numbers typed from memory | wrong numbers in a published picture | numbers only from a frozen/verified source, cite the row |

## Stack

- Scenes are REAL Excalidraw JSON (`type: excalidraw, version 2`) written
  by a Python generator — editable at excalidraw.com, regenerable
  forever. Keep the generator next to the scene; the scene is a build
  artifact, the generator is the source.
- Render: `python3 -m http.server 8902` in the folder holding
  `render.html` + scenes, open
  `http://127.0.0.1:8902/render.html?scene=<file>.excalidraw`, take a
  full-page screenshot (playwright does this headlessly; the page
  tight-fits to the SVG so full-page = the crop). Needs network once for
  the esm.sh library import. Or import the scene at excalidraw.com and
  export PNG at 2× — publish at 2400–2700 px wide.
- fontFamily is ALWAYS 1 (Virgil / Excalifont). roughness 1. Solid fills.

## Palette — never decorate, always mean

Fills are Excalidraw's pastels at opacity 100 for boxes, opacity 30 for
zones; strokes are ink `#1e1e1e` width 2 (boxes) / 1 (zones). Assign a
pastel to each PLANE or ROLE once, then hold it across every diagram of
the project (LocalLens: blue = camera/sensors, orange = GPU, purple =
ANE/models, yellow = CPU/storage, teal = "ours"/the fast plane).

| Fill (box) | Zone title / caption ink | Typical role |
|---|---|---|
| blue `#a5d8ff` | `#1971c2` | inputs, sensors, camera |
| teal `#c3fae8` | `#0d9488` | the primary plane / "ours" |
| purple `#d0bfff` | `#8b5cf6` | models, inference, cognition |
| yellow `#fff3bf` | `#eab308` | CPU work, storage, budgets |
| orange `#ffd8a8` | `#f59e0b` | GPU, motors, hardware |
| green `#d3f9d8` | `#22c55e` | verified-good, outputs |
| gray `#e9ecef` | `#868e96` | not built / placeholder / external |

Semantic accents (the only non-pastel colors allowed):
- **amber `#f59e0b` dashed** — gates, clamps, control, budgets
- **cyan `#06b6d4` dashed** — a highlight band (lookahead, the thing to look at)
- **gray `#868e96` dashed** — future / N+1 / inactive
- **green `#15803d`** — the "so what" line, verified affirmations
- **coral/red `#ef4444`** — danger or THE hero payoff; at most one per diagram
- muted `#6b7280` titles/subtitles; faint `#adb5bd` axes and "schematic, not to scale" notes

## Typography — four levels, Virgil only

| Level | fontSize | color | use |
|---|---|---|---|
| title | 28–30 | muted `#6b7280` | ONE line that states the finding |
| subtitle | 16–17 | muted | context: what/where/conditions |
| zone title | 16 | the zone's stroke ink | short, often UPPERCASE |
| box label | 17–21 | ink | ≤ 3 lines, ≤ ~40 chars/line (median 27) |
| caption | 14 | the zone's ink | one line under the box: the number + its row # |
| axis note | 13 | faint | "time (schematic, not to scale)" |

The kit lifts sizes < 24 by 22 % (cap 21) so diagrams stay legible at
blog column width — layout and render both use the lifted size.

## Layout grammar (the numbers the kit enforces)

- Box ≥ 200 × 70, rounded (`roundness type 3`), label bound + centered.
- Zone padding 40 · zone gap ≥ 100–130 · zone header 58 · row gap 44 ·
  caption gap 10. Zones are computed bounding boxes of their members —
  never a guessed rectangle. Leftover column height is spread evenly.
- Arrows: solid ink 2 px = data/control flow, single end arrowhead, no
  start head. Straight only when nothing lies between the two boxes
  (`connect`); otherwise an elbow through a reserved corridor
  (`elbow(via_x=…)`), never diagonal across text. Arrow labels: short,
  stacked, placed in verified whitespace.
- Dashed box + amber stroke = future / not built; dashed gray arrow =
  the N+1 / inactive path.
- Swimlanes for time: lanes are zones, a faint time axis on top labeled
  "schematic, not to scale", frame N solid and N+1 dashed.
- Everything trailing (so-what line, legends) is positioned RELATIVE TO
  COMPUTED GEOMETRY (`geom[zone][1] + geom[zone][3] + 30`), never at an
  absolute y guessed before layout.
- Density: 35–70 elements, 3–4 zones, canvas ≈ 1500–3000 × 600–1400 at 1×.

## Story rules

- Title = the claim ("One choke point owns motion", not "Architecture").
- Exactly one hero; baselines and alternatives are gray.
- Captions carry the numbers; every number cites its frozen row (`row #31`)
  or is marked PROVISIONAL. Per-run numbers, never silently pooled.
- Placeholders are honest: dashed, gray, labeled "not built".
- A superseded diagram gets a new number; the old scene stays.
- Diagram numbering `NN-slug` (specs) or `dN-slug` (blog), never renumbered.

## Process checklist — every diagram

1. Write/extend the generator; boxes from text, zones from members,
   arrows through corridors. `scene.check()` — it raises on overlaps.
2. Render with the real library (`render.html`) or excalidraw.com.
3. **LOOK at the PNG before showing anyone.** Check: text clipped at any
   edge; label/arrow collisions; glyphs missing from Virgil (⊕ is not in
   the font — write "+"); hero reads as the hero at thumbnail size;
   title states a finding; numbers match the freeze.
4. Save three artifacts together: generator `.py`, scene `.excalidraw`,
   rendered `.png` (2× for publishing). Reference the PNG from the doc;
   alt text describes the mechanism, not "diagram".

## Kit API (excalidraw_kit.py)

```python
from excalidraw_kit import Scene, PASTEL, STROKE, AMBER, CYAN, GRAY_DASH
s = Scene()
s.title(cx, 40, "finding", "context")            # 30 + 16, muted, centered
geom = s.columns(ZONES, zy=140)                   # column zones w/ boxes+captions
#   ZONES = [{"id","title","color", "nodes":[(id,label,lfs,box_color,h,caption,dashed)]}]
s.auto_node("x", x, y, PASTEL["teal"], "label")   # free-placed box sized from text
s.caption("xc", "x", "p50 4.2 ms · row #12")     # centered under box x
s.zone("z", ["x","y"], "TITLE", "teal")           # bounding box of members, 30% fill
s.connect("a", "x", "y")                          # straight, nearest edges
s.elbow("b", "x", "y", via_x=corridor_x, color=AMBER, dash=True)
s.so_what(cx, geom["z"][1]+geom["z"][3]+30, "…") # green takeaway, relative y
s.check(); s.save("01-slug.excalidraw")           # white bg; transparent: background=None
```

Gotchas baked in: standalone text needs fontFamily/width/height/
textAlign/verticalAlign or the exporter produces NaN; `render.html`
must import `@excalidraw/excalidraw@0.18` BEFORE the old
`@excalidraw/utils@0.1.2` (the latter draws every `\n` at the same y);
element `seed`/`version`/`versionNonce` must be present and unique.
