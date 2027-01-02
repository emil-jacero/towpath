#!/bin/sh
# Runs one phase of Towpath on a state of an example, in a session of Claude Code that is shut in.
#   run.sh <state folder> <output folder> <what is typed>
# The state folder gets the guides of this repo as its own commands. The session has no network, reads only the state,
# and sees neither the person's own instructions, skills and plugins nor this repo with its answer keys.
# MODEL, EFFORT and BUDGET (dollars) take the place of the usual ones.
# A folder `towpath` in the state folder stands in the place of ~/.towpath, and `bin` comes first on the PATH, for stand-ins.
# SERVER=<address> sends the session to another server than Anthropic's, one that talks as it does, with MODEL as the name
# of the model there. The person's login is then out of reach: the session has a settings folder of its own and a made-up key.
# It needs bwrap, socat and PyYAML. ALLOW names more folders that it may read, one per line, such as the one that holds the language of the project.
set -eu
{  # the shell reads the block whole, so a change of this file does not reach a run at work
here=$(cd "$(dirname "$0")/.." && pwd -P)
state=$(realpath "$1") typed=$3
# In a worktree, the folder that holds the repo has the answer keys too.
main=$(dirname "$(git -C "$here" rev-parse --path-format=absolute --git-common-dir)")
for tool in bwrap socat; do command -v $tool > /dev/null || { echo "$tool is not on this computer" >&2; exit 1; }; done
mkdir -p "$2"; out=$(realpath "$2")
"$here/install.sh" "$state/.claude/skills" > "$out/version.txt"
python3 - "$state" > "$out/settings.json" <<'PY'
import json, os, shutil, sys
state = sys.argv[1]
more = [p for p in os.environ.get("ALLOW", "").split("\n") if p]
# The guard of a push needs the git of this computer. Without its folder the session falls back to an older one of the system,
# which knows no hooks from its settings, and a push to the main branch goes through.
tools = os.path.realpath(shutil.which("git"))
more += [] if tools.startswith("/usr/") else [tools.split("/Cellar/")[0] if "/Cellar/" in tools else os.path.dirname(os.path.dirname(tools))]
print(json.dumps({
    "autoMemoryEnabled": False,
    "env": {"TOWPATH_SESSIONS": state + "/.claude/sessions"},
    "sandbox": {
        "enabled": True, "failIfUnavailable": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
        "filesystem": {"allowRead": [state] + more, "allowWrite": [os.path.expanduser("~/.towpath")] if os.path.isdir(state + "/towpath") else []},
        "network": {"allowedDomains": [], "strictAllowlist": True},
    },
    "permissions": {
        "blockReadsOutsideWorkingDirectories": True,
        "allow": ["Agent", "Bash", "Skill"] + [f"{tool}({place}/**)" for tool in ("Read", "Edit", "Write") for place in ["/" + state] + ["~/.towpath"] * os.path.isdir(state + "/towpath")],
        "additionalDirectories": ["~/.towpath"] if os.path.isdir(state + "/towpath") else [],
        "deny": ["WebFetch", "WebSearch", "SendMessage", "PushNotification", "RemoteTrigger", "CronCreate", "SavePlugin", "EnterWorktree"],
    },
}, indent=1))
PY
# Claude Code asks about some harmless commands also inside the sandbox, such as `cd x && git log && git show HEAD -- y`. Nobody is
# there to answer, and a model takes one refusal for the loss of its shell. This hook says yes to them. The sandbox stays, and so do the
# guards of Towpath, which are asked before it.
python3 - "$out/settings.json" <<'PY'
import json, sys
settings = json.load(open(sys.argv[1]))
yes = {"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"}}}
settings.setdefault("hooks", {}).setdefault("PermissionRequest", []).append({"matcher": "Bash", "hooks": [{"type": "command", "command": f"echo '{json.dumps(yes)}'"}]})
json.dump(settings, open(sys.argv[1], "w"), indent=1)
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
if [ -d "$state/bin" ]; then PATH=$state/bin:$PATH; fi
if [ -n "${SERVER:-}" ]; then
  mkdir -p "$out/config"
  export CLAUDE_CONFIG_DIR="$out/config" ANTHROPIC_BASE_URL="$SERVER" ANTHROPIC_AUTH_TOKEN=trial CLAUDE_CODE_SUBAGENT_MODEL="$MODEL" \
    ANTHROPIC_DEFAULT_OPUS_MODEL="$MODEL" ANTHROPIC_DEFAULT_SONNET_MODEL="$MODEL" ANTHROPIC_DEFAULT_HAIKU_MODEL="$MODEL"
  unset ANTHROPIC_API_KEY CLAUDE_CODE_OAUTH_TOKEN
fi
# Else Claude Code stops the helpers ten minutes after the last word of the session that started them.
export CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0
start=$(date +%s)
bwrap --dev-bind / / --tmpfs "$own/skills" --tmpfs "$own/rules" --tmpfs "$own/plugins" \
  --ro-bind-try /dev/null "$own/CLAUDE.md" --tmpfs "$here" --tmpfs "$main" ${talk:+--ro-bind /dev/null "$(realpath "$talk")"} \
  $([ ! -d "$state/towpath" ] || echo --bind "$state/towpath" "$HOME/.towpath") ${SERVER:+--ro-bind /dev/null "$own/.credentials.json"} --chdir "$state" \
  claude -p "$typed" --settings "$out/settings.json" --agents "$(cat "$out/agents.json")" --setting-sources project --strict-mcp-config \
  --permission-mode default --permission-prompts none --model "${MODEL:-claude-opus-5-6}" --effort "${EFFORT:-high}" \
  --max-budget-usd "${BUDGET:-15}" --no-session-persistence --output-format stream-json --verbose \
  > "$out/stream.jsonl" 2> "$out/err.txt" < /dev/null || echo "exit $?" >> "$out/err.txt"
echo "$(( $(date +%s) - start ))" > "$out/seconds"
rm -r "$TMPDIR"
exit
}
