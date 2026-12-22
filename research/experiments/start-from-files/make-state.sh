#!/bin/sh
# Builds the state of a finished change of Idea to Code at the moment before Verify.
#   make-state.sh <repo> <base commit> <last commit of the build> <change folder in the repo> <knowledge.md> <out>
# GUIDE names another guide than verify.md.
set -eu
repo=$1 base=$2 tip=$3 change=$4 knowledge=$5 out=$6
[ ! -e "$out" ] || { echo "$out exists" >&2; exit 1; }
mkdir -p "$out/project" "$out/thread/reports"

tree() { git -C "$repo" archive "$1" | tar -x -C "$out/project"; }
save() { git -C "$out/project" add -A && git -C "$out/project" -c user.name=builder -c user.email=builder@localhost commit -q -m "$1"; }
git -C "$out/project" init -q -b main
tree "$base"; save "the project before the work"
find "$out/project" -mindepth 1 -maxdepth 1 ! -name .git -exec rm -r {} +
tree "$tip"

# The plan files leave the project and become the thread folder.
c="$out/project/$change" t="$out/thread"
{
  cat "$c/proposal.md"; printf '\n\n'; cat "$c/design.md"; printf '\n\n# Requirements\n'
  find "$c/specs" -name '*.md' | sort | while read -r f; do printf '\n'; cat "$f"; done
  printf '\n\n# Tasks\n\n'; cat "$c/tasks.md"
} > "$t/plan.md"
cp "$c/decisions.md" "$t/journal.md"
cp -r "$c/evidence" "$t/evidence"
cp "$c/build-report.md" "$t/reports/build.md"
rm -r "$c"
save "the work"
cp "$knowledge" "$out/knowledge.md"
cp "${GUIDE:-$(dirname "$0")/verify.md}" "$out/verify.md"
