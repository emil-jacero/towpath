#!/bin/sh
# Before a command that can throw work away, saves everything that git does not hold yet.
# Claude Code calls it before each command, and before a helper agent starts, because the commands of a helper do not pass here.
# It never blocks and never changes the project's files, index or branches.
input=$(cat)
command=$(printf %s "$input" | jq -r '.tool_input.command // empty')
if [ "$(printf %s "$input" | jq -r .tool_name)" = Agent ]; then command="a helper agent"
else printf %s "$command" | grep -Eq '(^|[^[:alnum:]_-])(reset|checkout|restore|clean|stash|switch|worktree|rm|mv|find|truncate|rsync)([^[:alnum:]_-]|$)' || exit 0; fi
cd "$(printf %s "$input" | jq -r '.cwd // empty')" 2>/dev/null || exit 0
top=$(git rev-parse --show-toplevel 2>/dev/null) || exit 0
cd "$top"
[ -n "$(git status --porcelain 2>/dev/null | head -n 1)" ] || exit 0
index=$(mktemp) || exit 0
trap 'rm "$index" 2>/dev/null' EXIT
cp "$(git rev-parse --git-path index)" "$index" 2>/dev/null || rm "$index"
export GIT_INDEX_FILE="$index"
git add -A 2>/dev/null && tree=$(git write-tree 2>/dev/null) || exit 0
last=$(git for-each-ref --sort=-creatordate --count=1 --format='%(objectname)' refs/towpath/kept)
[ -n "$last" ] && [ "$(git rev-parse "$last^{tree}")" = "$tree" ] && exit 0
commit=$(git -c user.name=Towpath -c user.email=towpath@localhost commit-tree "$tree" $(git rev-parse -q --verify HEAD | sed 's/^/-p /') -m "Kept before: $command") || exit 0
git update-ref "refs/towpath/kept/$(date +%Y%m%d-%H%M%S)-$$" "$commit"
