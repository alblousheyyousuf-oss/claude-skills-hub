#!/usr/bin/env bash
# Contemporary Art Studio installer — copies skills into ~/.claude/skills (or a project), never overwrites.
#   ./install.sh                     own skills only (bundle: core)
#   ./install.sh core ideation       pick bundles        ./install.sh all        everything
#   ./install.sh list                show bundles
#   --project DIR                    install into DIR/.claude/skills (keeps other sessions lean)
#   --link                           symlink instead of copy (edits in this repo apply immediately)
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.claude/skills"; MODE=copy; BUNDLES=()
declare -A B=(
  [core]="skills"
  [ideation]="vendor/danium__lateral-thinking vendor/oaustegard__claude-skills"
  [critique]="vendor/yamatakeru__art-critique-skills vendor/sethmblack__paks-skills"
  [practice]="vendor/hermes-hq__hodios-dist vendor/wonsukchoi__domain-experts"
  [curatorial]="vendor/lerarussia__valeria-ai-art-skills"
)
ORDER="core ideation critique practice curatorial"
while [ $# -gt 0 ]; do case "$1" in
  --project) DEST="$2/.claude/skills"; shift;;
  --link) MODE=link;;
  list) for k in $ORDER; do echo "$k: ${B[$k]}"; done
        echo "note: curatorial = CC BY-NC-SA 4.0 (non-commercial)"; exit 0;;
  all) BUNDLES=($ORDER);;
  *) [ -n "${B[$1]}" ] || { echo "unknown bundle/option: $1 (try: list)"; exit 1; }; BUNDLES+=("$1");;
esac; shift; done
[ ${#BUNDLES[@]} -eq 0 ] && BUNDLES=(core)
mkdir -p "$DEST"
for b in "${BUNDLES[@]}"; do
  for src in ${B[$b]}; do
    find "$HERE/$src" -name SKILL.md | while read -r f; do d="$(dirname "$f")"; n="$(basename "$d")"
      if [ -e "$DEST/$n" ]; then echo "skip (exists): $n"; continue; fi
      if [ $MODE = link ]; then ln -s "$d" "$DEST/$n"; else cp -r "$d" "$DEST/$n"; fi; echo "installed: $n"; done
  done
done
echo "done → $DEST. Start with: 'use art-idea-director' or just describe your seed."
