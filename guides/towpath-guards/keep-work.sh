#!/bin/sh
# Before a command that can throw work away, saves everything that git does not hold yet.
# Claude Code calls it before each command, and before a helper agent starts, because only those of the type towpath-worker
# bring their commands here.
# It never blocks and never changes the project's files, index or branches.
input=$(cat)
command=$(printf %s "$input" | jq -r '.tool_input.command // empty')
if [ "$(printf %s "$input" | jq -r .tool_name)" = Agent ]; then command="a helper agent"
else printf %s "$command" | grep -Eq '(^|[^[:alnum:]_-])(reset|checkout|restore|clean|stash|switch|worktree|rm|mv|find|truncate|rsync)([^[:alnum:]_-]|$)' || exit 0; fi
cd "$(printf %s "$input" | jq -r '.cwd // empty')" 2>/dev/null || exit 0

# save <folder>: a copy of the project that the folder belongs to, when there is something to lose
save() {
  cd "$1" 2>/dev/null && top=$(git rev-parse --show-toplevel 2>/dev/null) && cd "$top" || return
  [ -n "$(git status --porcelain 2>/dev/null | head -n 1)" ] || return
  index=$(mktemp) || return
  trap 'rm "$index" 2>/dev/null' EXIT
  cp "$(git rev-parse --git-path index)" "$index" 2>/dev/null || rm "$index"
  export GIT_INDEX_FILE="$index"
  git add -A 2>/dev/null && tree=$(git write-tree 2>/dev/null) || return
  last=$(git for-each-ref --sort=-creatordate --count=1 --format='%(objectname)' refs/towpath/kept)
  [ -n "$last" ] && [ "$(git rev-parse "$last^{tree}")" = "$tree" ] && return
  commit=$(git -c user.name=Towpath -c user.email=towpath@localhost commit-tree "$tree" $(git rev-parse -q --verify HEAD | sed 's/^/-p /') -m "Kept before: $command") || return
  git update-ref "refs/towpath/kept/$(date +%Y%m%d-%H%M%S)-$$" "$commit"
}

# A command often goes to the project first: `cd <folder> && ...`, or `git -C <folder> ...`.
{ echo .; printf %s "$command" | grep -oE "(^|[^[:alnum:]_-])(cd|git -C) +(\"[^\"]+\"|'[^']+'|[^[:space:];&|]+)" | sed -E "s/^.*(cd|git -C) +//; s/^[\"'](.*)[\"']\$/\1/"; } |
  sort -u | head -n 5 | while IFS= read -r folder; do case $folder in "~"*) folder=$HOME${folder#"~"};; esac; (save "$folder"); done
exit 0
