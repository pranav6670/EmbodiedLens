#!/usr/bin/env bash
# Mac <-> Jetson loop. Uses only the SSH alias `embodiedlens-jetson` —
# the real address/user live in ~/.ssh/config, never in this repo.
#
# Gotchas (2026-08-23, first working version):
#   - `push --delete` would clobber Jetson-side run artifacts if they lived
#     inside the synced tree; runs must write to ~/embodiedlens/results-out/,
#     which push excludes and pull-results drains back into docs/results/.
#   - docs/results/ is never pushed (artifacts flow one way: Jetson -> Mac).
set -euo pipefail
HOST=embodiedlens-jetson
REMOTE_DIR='~/embodiedlens'

case "${1:-}" in
  push)
    # Stamp git provenance into the synced tree (.git itself is excluded, so
    # run artifacts read their commit from this file). "none" until the
    # first commit exists — honest, not a placeholder.
    # --verify --quiet prints nothing on failure (plain rev-parse HEAD prints
    # the literal string "HEAD" in a commit-less repo and corrupts the JSON)
    commit=$(git rev-parse --verify --quiet HEAD || echo none)
    dirty=false; [ -n "$(git status --porcelain 2>/dev/null)" ] && dirty=true
    printf '{"git_commit":"%s","git_dirty":%s,"synced_at_unix":%s}\n' \
      "$commit" "$dirty" "$(date +%s)" > .sync_meta.json
    rsync -az --delete \
      --exclude .git --exclude .DS_Store \
      --exclude docs/results --exclude results-out \
      --exclude "*.pt" \
      ./ "$HOST:$REMOTE_DIR/"
    # *.pt: model weights downloaded Jetson-side live inside the synced tree;
    # without the exclude, every push deleted them (re-download each run —
    # found Day 9 when snaps re-fetched yolo11n.pt)
    ;;
  run)
    shift
    ssh "$HOST" "cd $REMOTE_DIR && $*"
    ;;
  pull-results)
    rsync -az "$HOST:$REMOTE_DIR/results-out/" docs/results/
    ;;
  pull-frames)
    # debug frames contain PEOPLE: they land only in git-ignored captures/
    mkdir -p captures/debug
    rsync -az "$HOST:~/el_debug_frames/" captures/debug/
    ;;
  *)
    echo "usage: $0 push | run <cmd...> | pull-results | pull-frames" >&2
    exit 2
    ;;
esac
