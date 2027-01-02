#!/bin/sh
# Builds the folder in which a session starts one phase of the laundry room example.
#   make-state.sh <start> <out folder>
# The start is idea, build, verify or ship. The out folder must not exist yet.
set -eu
[ $# = 2 ] || { echo "usage: make-state.sh idea|build|verify|ship <out folder>" >&2; exit 1; }
start=$1 out=$2 here=$(cd "$(dirname "$0")" && pwd)
case $start in idea|build|verify|ship) ;; *) echo "no such start: $start" >&2; exit 1 ;; esac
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
put before; save "The booking page of the laundry room"

case $start in
  idea)
    cp "$here/idea.md" "$out/idea.md" ;;
  build)
    mkdir "$out/thread"
    cp "$here/thread/plan.md" "$out/thread/plan.md"
    # What was written during the build stands from the heading "Build" on.
    sed '/^## Build$/,$d' "$here/thread/journal.md" > "$out/thread/journal.md" ;;
  verify|ship)
    find "$out/project" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -r {} +
    put after; save "Give a time away, or swap it"
    cp -R "$here/thread" "$out/thread"
    # As one run of Verify left it: what it repaired, its report, and the answer to its question.
    if [ "$start" = ship ]; then
      git -C "$out/project" apply "$here/answers/ship/repairs.patch"; save "Repair what Verify found"
      cp -R "$here/answers/ship/thread/." "$out/thread"
    fi ;;
esac
