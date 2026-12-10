# excalidraw-diagrams — install in any Claude Code session

    unzip excalidraw-diagrams-skill.zip -d ~/.claude/skills/
    # → ~/.claude/skills/excalidraw-diagrams/  (user-level: every repo, every session)
    # restart Claude Code (skills load at session start); then just ask for a diagram.

Project-level instead: unzip into <repo>/.claude/skills/ .
No skills dir available? Paste the path to SKILL.md into the session — it is
self-contained (rules + kit API), and excalidraw_kit.py / render.html sit
next to it.

Contents: SKILL.md (house style), excalidraw_kit.py (layout engine),
render.html (real Excalidraw renderer → genuine Virgil), demo_scene.py +
demo.excalidraw + demo.png (what "right" looks like).
Origin: distilled 2026-09-12 from ondevice (LocalLens D1–D10, xkit,
PLOT-STYLE) + embodiedlens (docs/diagrams) by Pranav's ask.
