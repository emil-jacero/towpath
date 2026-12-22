#!/bin/sh
# Runs one phase of Towpath on a state of an example, in a session of Claude Code that is shut in.
#   run.sh <state folder> <output folder> <what is typed>
# The state folder gets the guides of this repo as its own commands. The session has no network, reads only the state,
# and sees neither the person's own instructions, skills and plugins nor this repo with its answer keys.
# MODEL, EFFORT and BUDGET (dollars) take the place of the usual ones.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd -P)
state=$(realpath "$1") typed=$3
mkdir -p "$2"; out=$(realpath "$2")
"$here/install.sh" "$state/.claude/skills" > "$out/version.txt"
python3 - "$state" > "$out/settings.json" <<'PY'
import json, sys
state = sys.argv[1]
print(json.dumps({
    "autoMemoryEnabled": False,
    "sandbox": {
        "enabled": True, "failIfUnavailable": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
        "filesystem": {"allowRead": [state]},
        "network": {"allowedDomains": [], "strictAllowlist": True},
    },
    "permissions": {
        "blockReadsOutsideWorkingDirectories": True,
        "allow": ["Agent", "Bash"] + [f"{tool}(/{state}/**)" for tool in ("Read", "Edit", "Write")],
        "deny": ["WebFetch", "WebSearch", "SendMessage", "PushNotification", "RemoteTrigger", "CronCreate", "SavePlugin", "EnterWorktree"],
    },
}, indent=1))
PY
own=$(realpath "$HOME")/.claude
# Plannotator is hidden too, so that a session under test cannot write to the person.
talk=$(command -v plannotator || true)
start=$(date +%s)
bwrap --dev-bind / / --tmpfs "$own/skills" --tmpfs "$own/rules" --tmpfs "$own/plugins" \
  --ro-bind-try /dev/null "$own/CLAUDE.md" --tmpfs "$here" ${talk:+--ro-bind /dev/null "$(realpath "$talk")"} --chdir "$state" \
  claude -p "$typed" --settings "$out/settings.json" --setting-sources project --strict-mcp-config \
  --permission-mode dontAsk --permission-prompts none --model "${MODEL:-claude-opus-5-6}" --effort "${EFFORT:-high}" \
  --max-budget-usd "${BUDGET:-15}" --no-session-persistence --output-format stream-json --verbose \
  > "$out/stream.jsonl" 2> "$out/err.txt" < /dev/null || echo "exit $?" >> "$out/err.txt"
echo "$(( $(date +%s) - start ))" > "$out/seconds"
