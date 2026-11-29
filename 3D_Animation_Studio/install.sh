#!/usr/bin/env bash
# 3D Animation Studio installer.
#   ./install.sh                 deps + CLI + skills into ~/.claude/skills (copies; existing skills are never overwritten)
#   ./install.sh --project DIR   skills into DIR/.claude/skills instead (per-project, keeps other sessions lean)
#   ./install.sh --no-deps       skip pip/npm (just CLI + skills)      ./install.sh --skills-only
#   ./install.sh --link          symlink skills instead of copying (edits in this repo apply immediately)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills"; DEPS=1; CLI=1; MODE=copy
while [ $# -gt 0 ]; do case "$1" in
  --project) DEST="$2/.claude/skills"; shift;;
  --no-deps) DEPS=0;; --skills-only) DEPS=0; CLI=0;; --link) MODE=link;;
  *) echo "unknown option $1"; exit 1;; esac; shift; done
if [ $DEPS = 1 ]; then
  PYV=$(python3 -c 'import sys;print(f"{sys.version_info[0]}.{sys.version_info[1]}")')
  echo "python $PYV"
  python3 -m pip install -q numpy scipy soundfile pillow opencv-python-headless
  if ! python3 -c "import bpy" 2>/dev/null && ! command -v blender >/dev/null && [ -z "$BLENDER" ]; then
    if [ "$PYV" = "3.13" ]; then echo "installing bpy 5.3 (~430 MB)"; python3 -m pip install -q bpy==5.3.0
    else echo "!! no Blender: install Blender 5.x and export BLENDER=/path/to/blender (bpy 5.3 wheels need Python 3.13)"; fi
  fi
  command -v ffmpeg >/dev/null || echo "!! ffmpeg missing (apt install ffmpeg / brew install ffmpeg)"
  command -v rubberband >/dev/null || echo "   optional: rubberband-cli (better pitch/formant), espeak-ng (scratch TTS)"
  if command -v npm >/dev/null; then (cd "$HERE/studio/xr" && npm install --no-audit --no-fund --loglevel=error); else echo "!! npm missing: WebXR export disabled"; fi
fi
if [ $CLI = 1 ]; then
  mkdir -p "$HOME/.local/bin"; ln -sf "$HERE/bin/studio" "$HOME/.local/bin/studio"
  echo "CLI: ~/.local/bin/studio -> $HERE/bin/studio (ensure ~/.local/bin is on PATH)"
fi
mkdir -p "$DEST"
for d in "$HERE"/skills/*/; do n=$(basename "$d")
  if [ -e "$DEST/$n" ]; then echo "skip (exists): $n"; continue; fi
  if [ $MODE = link ]; then ln -s "$d" "$DEST/$n"; else cp -r "$d" "$DEST/$n"; fi; echo "skill: $n"; done
echo "done. In Claude Code start with: 'Use the 3d-animation-director skill' or just describe your film + attach the asset."
command -v studio >/dev/null && studio doctor || true
