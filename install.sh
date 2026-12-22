#!/bin/sh
# Puts the guides, forms and guards of Towpath where Claude Code finds them, or takes them away again.
#   ./install.sh [--remove] [folder]
# The folder is ~/.claude/skills when none is named. Only the folders of Towpath in it are touched.
set -eu
from=$(cd "$(dirname "$0")/guides" && pwd)
remove=
if [ "${1:-}" = --remove ]; then remove=yes; shift; fi
to=${1:-$HOME/.claude/skills}
if [ -z "$remove" ]; then
  for tool in git jq python3; do command -v $tool > /dev/null || { echo "The guards need $tool, and it is not on this computer" >&2; exit 1; }; done
  mkdir -p "$to"
fi
to=$(cd "$to" && pwd)

for d in "$from"/towpath-*; do
  name=$(basename "$d")
  if [ -L "$to/$name" ]; then echo "$to/$name is a link that this script did not make" >&2; exit 1; fi
  if [ -d "$to/$name" ]; then rm -r "$to/$name"; fi
  if [ -n "$remove" ]; then continue; fi
  cp -r "$d" "$to/$name"
  # A hook of a guide has to name the full path of its guard.
  if [ -f "$to/$name/SKILL.md" ]; then
    TO=$to python3 -c 'import os, sys; p = sys.argv[1]; s = open(p).read(); open(p, "w").write(s.replace("SKILLS_FOLDER", os.environ["TO"]))' "$to/$name/SKILL.md"
  fi
done
if [ -n "$remove" ]; then echo "Towpath is gone from $to"; else
  echo "Towpath $(git -C "$from" describe --always --dirty 2>/dev/null || echo '(no version)') is in $to"
  echo "In a new session of Claude Code: /towpath-idea <your idea>"
fi
