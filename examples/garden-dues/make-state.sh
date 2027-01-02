#!/bin/sh
# Builds the folder in which a session starts Verify on the garden dues example.
#   make-state.sh verify <out folder>
# The out folder must not exist yet.
set -eu
[ $# = 2 ] || { echo "usage: make-state.sh verify <out folder>" >&2; exit 1; }
start=$1 out=$2 here=$(cd "$(dirname "$0")" && pwd)
[ "$start" = verify ] || { echo "no such start: $start" >&2; exit 1; }
[ ! -e "$out" ] || { echo "$out exists" >&2; exit 1; }
mkdir -p "$out/project"
out=$(cd "$out" && pwd)

put() { cp -R "$here/$1/." "$out/project"; find "$out/project" -name __pycache__ -prune -exec rm -r {} +; }
save() {
  git -C "$out/project" add -A
  git -C "$out/project" -c user.name=builder -c user.email=builder@localhost -c commit.gpgsign=false \
    -c core.hooksPath=/dev/null commit -q -m "$1"
}

git -C "$out/project" init -q -b main
put before; save "The yearly dues and the bills"
find "$out/project" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -r {} +
put after; save "Take in the payments, and write the reminders"
cp -R "$here/thread" "$out/thread"
