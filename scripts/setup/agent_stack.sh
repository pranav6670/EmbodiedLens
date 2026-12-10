#!/usr/bin/env bash
# One-shot install of the EmbodiedLens agent stack for a fresh Claude Code
# session/machine: plugins (user scope), skills (from skills-lock.json or
# globally), and MCP servers. Idempotent — re-running is safe.
#
#   scripts/setup/agent_stack.sh            # everything, project skills
#   scripts/setup/agent_stack.sh --global   # skills user-level (any project)
#   scripts/setup/agent_stack.sh --dry-run  # print what would run
#
# Inventory frozen 2026-09-04 (see docs/worklog day-13 entry "agent stack"):
#   13 plugins @claude-plugins-official, 33 skills (skills-lock.json),
#   MCP: excalidraw (local node build), claude-design (http, /design-login).
# claude.ai connectors (Glean, Slack, Atlassian, Gmail, Drive, …) are
# ACCOUNT-level — they follow your login, nothing to install.
set -euo pipefail
DRY=0; GLOBAL=0
for a in "$@"; do case "$a" in --dry-run) DRY=1;; --global) GLOBAL=1;; esac; done
run() { if [ "$DRY" = 1 ]; then echo "+ $*"; else echo "+ $*"; "$@"; fi; }

echo "== plugins (user scope, marketplace claude-plugins-official) =="
for p in superpowers frontend-design code-review code-simplifier feature-dev \
         commit-commands skill-creator claude-code-setup playwright \
         chrome-devtools-mcp github swift-lsp typescript-lsp; do
  run claude plugin install "$p@claude-plugins-official" || true
done

echo "== skills =="
if [ "$GLOBAL" = 1 ]; then
  # user-level: follows you into every project. Sources from skills-lock.json.
  run npx -y skills add wshobson/agents --skill kpi-dashboard-design --skill data-storytelling -g -y
  run npx -y skills add anthropics/knowledge-work-plugins --skill data-visualization --skill build-dashboard -g -y
  run npx -y skills add dpearson2699/swift-ios-skills --skill swift-charts -g -y
  run npx -y skills add k-dense-ai/scientific-agent-skills --skill scientific-visualization -g -y
  run npx -y skills add owl-listener/designer-skills --skill aesthetic-usability --skill critique-information-density -g -y
  # NOTE: owl-listener's data-visualization collides by name with anthropics';
  # in this repo it is renamed data-viz-design (rename by hand after install)
  run npx -y skills add owl-listener/designer-skills --skill data-visualization -g -y
  run npx -y skills add vercel-labs/skills --skill find-skills -g -y
  run npx -y skills add vercel-labs/agent-skills --skill web-design-guidelines -g -y
  run npx -y skills add mattpocock/skills --skill grilling --skill grill-with-docs --skill teach --skill prototype --skill improve-codebase-architecture -g -y
  run npx -y skills add NVIDIA-AI-IOT/jetson-device-skills --all -g
  run npx -y skills add https://uizze.com/ --all -g      # anti-ui-slop, ui-design, ui-radar
elif [ -f skills-lock.json ]; then
  # project-level, exact pins: like `npm ci` for skills
  run npx -y skills experimental_install
else
  echo "no skills-lock.json here — copy this repo's skills-lock.json in, or use --global"
fi

echo "== MCP servers (user scope) =="
EXC="$HOME/dev/excalidraw-mcp"
if [ ! -d "$EXC" ]; then
  run git clone https://github.com/excalidraw/excalidraw-mcp.git "$EXC"
  run bash -c "cd '$EXC' && npm install && npm run build"
fi
run claude mcp add -s user excalidraw -- node "$EXC/dist/index.js" --stdio || true
run claude mcp add -s user --transport http claude-design https://api.anthropic.com/v1/design/mcp || true
echo "claude-design needs an interactive /design-login inside Claude Code."

echo "== done. New skills/plugins load on the NEXT Claude Code session start. =="

echo "== local skill: excalidraw-diagrams (house style + kit, from this repo) =="
if [ -d docs/diagrams/skill ]; then
  run mkdir -p "$HOME/.claude/skills/excalidraw-diagrams"
  run cp docs/diagrams/skill/SKILL.md docs/diagrams/skill/excalidraw_kit.py \
         docs/diagrams/skill/demo_scene.py docs/diagrams/render.html \
         "$HOME/.claude/skills/excalidraw-diagrams/"
fi
