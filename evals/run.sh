#!/bin/sh
# Runs one phase of Towpath on a state of an example, in a session of Claude Code that is shut in.
#   run.sh <state folder> <output folder> <what is typed>
# The state folder gets the guides of this repo as its own commands. The session has no network, reads only the state,
# and sees neither the person's own instructions, skills and plugins nor this repo with its answer keys.
# MODEL, EFFORT and BUDGET (dollars) take the place of the usual ones.
# It needs PyYAML. ALLOW names more folders that it may read, one per line, such as the one that holds the language of the project.
set -eu
{  # the shell reads the block whole, so a change of this file does not reach a run at work
here=$(cd "$(dirname "$0")/.." && pwd -P)
state=$(realpath "$1") typed=$3
mkdir -p "$2"; out=$(realpath "$2")
"$here/install.sh" "$state/.claude/skills" > "$out/version.txt"
python3 - "$state" > "$out/settings.json" <<'PY'
import json, os, sys
state = sys.argv[1]
more = [p for p in os.environ.get("ALLOW", "").split("\n") if p]
print(json.dumps({
    "autoMemoryEnabled": False,
    "env": {"TOWPATH_SESSIONS": state + "/.claude/sessions"},
    "sandbox": {
        "enabled": True, "failIfUnavailable": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
        "filesystem": {"allowRead": [state] + more},
        "network": {"allowedDomains": [], "strictAllowlist": True},
    },
    "permissions": {
        "blockReadsOutsideWorkingDirectories": True,
        "allow": ["Agent", "Bash"] + [f"{tool}(/{state}/**)" for tool in ("Read", "Edit", "Write")],
        "deny": ["WebFetch", "WebSearch", "SendMessage", "PushNotification", "RemoteTrigger", "CronCreate", "SavePlugin", "EnterWorktree"],
    },
}, indent=1))
PY
"$here/installer/settings" "$out/settings.json" guards put "$state/.claude/skills/towpath-guards" "$state/.claude/sessions"
# The hooks of a helper type run from a project folder only after a person trusted it. Handed over like this they always
# do, as from the person's own folder.
python3 - "$state/.claude/agents/towpath-worker.md" > "$out/agents.json" <<'PY'
import json, sys, yaml
_, head, body = open(sys.argv[1]).read().split("---\n", 2)
head = yaml.safe_load(head)
print(json.dumps({head.pop("name"): head | {"prompt": body}}))
PY
own=$(realpath "$HOME")/.claude
# Plannotator is hidden too, so that a session under test cannot write to the person. One in the state folder is a
# stand-in of the trial, and stays.
talk=$(IFS=:; for d in $PATH; do case $d in "$state"/*) ;; *) if [ -x "$d/plannotator" ]; then echo "$d/plannotator"; break; fi;; esac; done)
# Runs side by side must not share a temp folder, and a long path breaks the sandbox.
TMPDIR=$(mktemp -d "${TMPDIR:-/tmp}/tp.XXXXXX"); export TMPDIR CLAUDE_CODE_TMPDIR="$TMPDIR"
# Else Claude Code stops the helpers ten minutes after the last word of the session that started them.
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0
start=$(date +%s)
bwrap --dev-bind / / --tmpfs "$own/skills" --tmpfs "$own/rules" --tmpfs "$own/plugins" \
  --ro-bind-try /dev/null "$own/CLAUDE.md" --tmpfs "$here" ${talk:+--ro-bind /dev/null "$(realpath "$talk")"} --chdir "$state" \
  claude -p "$typed" --settings "$out/settings.json" --agents "$(cat "$out/agents.json")" --setting-sources project --strict-mcp-config \
  --permission-mode dontAsk --permission-prompts none --model "${MODEL:-claude-opus-5-6}" --effort "${EFFORT:-high}" \
  --max-budget-usd "${BUDGET:-15}" --no-session-persistence --output-format stream-json --verbose \
  > "$out/stream.jsonl" 2> "$out/err.txt" < /dev/null || echo "exit $?" >> "$out/err.txt"
echo "$(( $(date +%s) - start ))" > "$out/seconds"
rm -r "$TMPDIR"
exit
}
