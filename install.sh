#!/bin/sh
# Puts the guides and forms of Towpath where Claude Code finds them, or takes them away again.
#   ./install.sh [--remove] [folder]
# The folder is ~/.claude/skills when none is named. Only the folders of Towpath in it are touched.
set -eu
from=$(cd "$(dirname "$0")/guides" && pwd)
remove=
if [ "${1:-}" = --remove ]; then remove=yes; shift; fi
to=${1:-$HOME/.claude/skills}

for d in "$from"/towpath-*; do
  name=$(basename "$d")
  if [ -L "$to/$name" ]; then echo "$to/$name is a link that this script did not make" >&2; exit 1; fi
  if [ -d "$to/$name" ]; then rm -r "$to/$name"; fi
  if [ -z "$remove" ]; then mkdir -p "$to"; cp -r "$d" "$to/$name"; fi
done
if [ -n "$remove" ]; then echo "Towpath is gone from $to"; else
  echo "Towpath $(git -C "$from" describe --always --dirty 2>/dev/null || echo '(no version)') is in $to"
  echo "In a new session of Claude Code: /towpath-idea <your idea>"
fi
