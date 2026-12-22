#!/bin/sh
# Starts one session of Verify in a state, shut in.
#   run.sh <state folder> <output folder> [session id to go on from]
# PROMPT and MODEL take the place of the usual ones, for a try of the walls.
# DENY names the folders that the session must not read, one per line. ALLOW names the ones inside them that it may.
set -eu
state=$(realpath "$1") out=$2 from=${3:-}
mkdir -p "$out"; out=$(realpath "$out")
python3 - "$state" > "$out/settings.json" <<'PY'
import json, os, sys
state = sys.argv[1]
split = lambda name: [p for p in os.environ.get(name, "").split("\n") if p]
print(json.dumps({
    "sandbox": {
        "enabled": True, "failIfUnavailable": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
        "filesystem": {"denyRead": split("DENY"), "allowRead": [state] + split("ALLOW")},
        "network": {"allowedDomains": [], "strictAllowlist": True},
    },
    "permissions": {
        "blockReadsOutsideWorkingDirectories": True,
        "allow": [f"{tool}(/{state}/**)" for tool in ("Read", "Edit", "Write")],
        "deny": ["WebFetch", "WebSearch", "SendMessage", "PushNotification", "RemoteTrigger", "CronCreate", "SavePlugin", "EnterWorktree"],
    },
}, indent=1))
PY
cd "$state"
set -- -p "${PROMPT:-Do the work that verify.md in this folder describes. Read verify.md first.}" \
  --safe-mode --strict-mcp-config --setting-sources local --settings "$out/settings.json" \
  --permission-mode dontAsk --permission-prompts none \
  --model "${MODEL:-claude-opus-5-6}" --effort high --max-budget-usd "${BUDGET:-15}" \
  --output-format stream-json --verbose
if [ -n "$from" ]; then set -- "$@" --resume "$from" --fork-session; else set -- "$@" --no-session-persistence; fi
start=$(date +%s)
claude "$@" > "$out/stream.jsonl" 2> "$out/err.txt" < /dev/null || echo "exit $?" >> "$out/err.txt"
echo "$(( $(date +%s) - start ))" > "$out/seconds"
cp "$state/thread/reports/verify.md" "$out/verify-report.md" 2>/dev/null || echo "no report" >> "$out/err.txt"
