#!/usr/bin/env python3
"""What `agy-hook` asks about one tool of agy. Reads agy's input, and prints agy's answer.

The rules are those of leave-to-person.py and keep-work.sh, which get what Claude Code would hand them. Only here stands
what agy's input looks like. A session is its root conversation, so a helper is held as its main conversation is. A command
is judged by `toolCall.args.CommandLine` alone, because `lastUserInput` holds the words of the person, which only serve to
note the session.

A fault in here ends the program, and agy-hook answers "deny" then.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

GUARDS = Path(__file__).resolve().parent
PROGRAMS = ("repo.py", "parts.py", "archive.py", "forgejo.py", "message.py", "real_lines.py", "check_list.py")
# agy judges each command of a line by itself, so it would ask the person about the one that stands before the pipe
PIPED = re.compile(r"(?<!\|)\|&?\s*plannotator\s+inbox\s+call\b")
QUOTED = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*\"""")
BY_TOOL = ("Towpath stopped this: agy would ask the person about this line before your message reaches them. Send it with message.py, as the message form says, or use the tool of the server "
           "plannotator-inbox, such as send_message. Or write its fields as JSON into a file, and run `plannotator inbox call <action> --file <that file>` as a command of its own.")
CHANGES = ("push_files", "create_or_update_file", "delete_file", "create_release")   # tools of a server of GitHub


def hook_entry(folder):
    """What Towpath puts into agy's hooks.json, under `towpath`, for the guards in this folder"""
    hook = {"type": "command", "command": shlex.quote(f"{folder}/agy-hook"), "timeout": 30}
    return {"PreToolUse": [{"matcher": "run_command|call_mcp_tool|invoke_subagent|manage_task", "hooks": [hook]}]}


def answers(folder):
    """Whether the installed hook holds for real. It is asked as agy asks it, in a session made up for this: it has to deny a merge
    for the reason of the guards, and not because its check failed, and to allow a harmless command. Its notes go into a folder
    that is gone afterwards"""
    try:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "sessions").mkdir()
            Path(tmp, "sessions/made-up").touch()
            env = os.environ | {"TOWPATH_SESSIONS": f"{tmp}/sessions", "PYTHONDONTWRITEBYTECODE": "1"}

            def ask(command):
                event = {"conversationId": "made-up", "toolCall": {"name": "run_command", "args": {"CommandLine": command, "Cwd": tmp}}}
                said = subprocess.run([str(folder / "agy-hook")], input=json.dumps(event), capture_output=True, text=True, timeout=20, env=env, cwd=tmp, check=True)
                return json.loads(said.stdout)

            merge = ask("gh pr merge 1")
            return merge["decision"] == "deny" and "it holds a merge" in merge["reason"] and ask("true")["decision"] == "allow"
    except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError):
        return False


def unguarded():
    """One line about why agy is not guarded as `towpath install` leaves it, else None. It looks at agy's hooks.json and at the
    programs that the hook there runs, and then lets that hook answer"""
    folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "skills/towpath-guards"
    hooks = Path.home() / ".gemini/config/hooks.json"
    try:
        there = json.loads(hooks.read_text())["towpath"]
    except (OSError, ValueError, KeyError, TypeError):
        there = None
    runs = ("agy-hook", "agy_hook.py", "leave-to-person.py", "keep-work.sh", "pre-push.py", "repo.py", "forgejo.py")
    if there != hook_entry(folder) or not all((folder / name).is_file() for name in runs) or not os.access(folder / "agy-hook", os.X_OK) or not answers(folder):
        return "Towpath's guards for agy are not there as they should be, so Towpath does not start agy. To put them back: towpath install"


def runs_towpath(command):
    """Whether the command runs a program of towpath-guards. Reading one is no such thing"""
    for segment in re.split(r"[\n;&|()]", command):
        words = [w.strip("'\"") for w in segment.split()]
        while words and (re.match(r"\w+=", words[0]) or os.path.basename(words[0]) in ("env", "exec", "timeout", "nice", "nohup") or words[0].isdigit()):
            del words[0]
        if words and re.fullmatch(r"python[\d.]*", os.path.basename(words[0])):
            words = [w for w in words[1:] if not w.startswith("-")]
        if words and os.path.basename(words[0]) in PROGRAMS and os.path.basename(os.path.dirname(words[0])) == "towpath-guards":
            return True
    return False


def git_variables():
    """Those that make git ask pre-push.py, added after the ones that are there, so that ours are the last and win"""
    at = int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    ours = [("hook.towpath.event", "pre-push"), ("hook.towpath.command", f"exec {shlex.quote(str(GUARDS / 'pre-push.py'))}"), ("hook.towpath.enabled", "true")]
    out = {"GIT_CONFIG_COUNT": str(at + len(ours))}
    for i, (key, value) in enumerate(ours, at):
        out[f"GIT_CONFIG_KEY_{i}"], out[f"GIT_CONFIG_VALUE_{i}"] = key, value
    return out


def sessions_folder():
    return Path(os.environ.get("TOWPATH_SESSIONS") or Path.home() / ".towpath/sessions")


def variables_file(count=None, push=False):
    """Where the variables stand as a file, for as many as git has already, or for `count`. The one for a push looks at git too. agy drops the person's own deny and ask rules for a command whose text sets a GIT_CONFIG
    variable (seen with agy 1.6.4), and keeps them for one that only reads a file first"""
    at = sessions_folder()
    return at.with_name(f"{at.name}-git-env-{'push-' if push else ''}{int(os.environ.get('GIT_CONFIG_COUNT') or 0) if count is None else count}.sh")


def prefix(push=False):
    return f". {shlex.quote(str(variables_file(push=push)))}; "


def unhooked(command):
    """The command without what this hook puts before it for git, and only exactly that"""
    return next((command.removeprefix(p) for p in (prefix(), prefix(push=True)) if command.startswith(p)), command)


# Where agy does not say whether a command runs in its sandbox, the command finds out: only a git that asks can list who it asks
OLD_GIT = """case $(git hook -h 2>&1) in *"git hook list"*) ;; *)
  echo 'Towpath stopped this command before any of it ran: it holds a push, and the git in here does not ask Towpath, as in the sandbox of agy. Run the push in a command of its own with BypassSandbox true.' >&2
  exit 1;;
esac
"""


def put_variables(variables, push):
    """Written again before each command, so that it holds what it has to, also when something changed it"""
    text = "".join(f"export {name}={shlex.quote(value)}\n" for name, value in variables.items()) + (OLD_GIT if push else "")
    file = variables_file(push=push)
    if not file.exists() or file.read_text() != text:
        new = file.with_name(f"{file.name}.{os.getpid()}")
        new.write_text(text)
        new.replace(file)


def guard(name, event, env):
    return subprocess.run([str(GUARDS / name)], input=json.dumps(event), capture_output=True, text=True, timeout=10, env=env, check=True).stdout.strip()


def deny(reason):
    return {"decision": "deny", "reason": reason}


def judge(data):
    tool, args = data["toolCall"]["name"], data["toolCall"].get("args", {})
    if not isinstance(args, dict):
        raise ValueError("the arguments of the tool are not as expected")
    session = os.path.basename(str(data.get("rootConversationId") or data["conversationId"]))
    typed = tool == "manage_task" and args.get("Action") == "send_input"   # words typed into a running shell are a command too
    command = str(args.get("CommandLine") or "") if tool == "run_command" else str(args.get("Input") or "") if typed else ""
    sessions = sessions_folder()
    if not (sessions / session).exists():
        if not (re.search(r"^\s*/towpath-", str(data.get("lastUserInput") or ""), re.M) or runs_towpath(command)):
            return {"decision": "allow"}
        sessions.mkdir(parents=True, exist_ok=True)
    (sessions / session).touch()
    helper = os.path.basename(str(data["conversationId"]))
    if helper != session:   # archive.py copies what was said in it too
        helpers = sessions.with_name(sessions.name + "-helpers")
        helpers.mkdir(exist_ok=True)
        if helper not in (known := (helpers / session).read_text().split() if (helpers / session).exists() else []):
            (helpers / session).write_text("\n".join([*known, helper]) + "\n")
    if tool == "call_mcp_tool":
        server, name = str(args.get("ServerName") or ""), str(args.get("ToolName") or "")
        if "merge" in name or (name in CHANGES and "github" in server.lower()):
            return deny("Towpath stopped this: a merge, a release and a change to the main branch are the person's own act. Give them the act on a button.")
        return {"decision": "allow"}
    cwd = str(args.get("Cwd") or data.get("cwd") or (data.get("workspacePaths") or ["/"])[0])
    if tool == "invoke_subagent":
        guard("keep-work.sh", {"tool_name": "Agent", "tool_input": {}, "cwd": cwd}, os.environ.copy())
    if tool != "run_command" and not typed:
        return {"decision": "allow"}
    if PIPED.search(QUOTED.sub("''", command)) and not typed:
        return deny(BY_TOOL)
    variables = git_variables()
    env = os.environ | variables
    # When it asks for each act, agy has no such argument and no sandbox. In its auto mode one that is left out means the sandbox
    unsaid = tool == "run_command" and "BypassSandbox" not in args
    event = {"session_id": session, "tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd,
             "agy_sandbox": not unsaid and str(args.get("BypassSandbox")).lower() != "true"}
    guard("keep-work.sh", event, env)
    if said := guard("leave-to-person.py", event, env):
        return deny(json.loads(said)["hookSpecificOutput"]["permissionDecisionReason"])
    if typed:
        return {"decision": "allow"}
    push = unsaid and bool(guard("leave-to-person.py", event | {"agy_sandbox": True}, env))
    put_variables(variables, push)
    return {"decision": "allow", "overwrite": {"CommandLine": prefix(push) + command}}


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    print(json.dumps(judge(json.load(sys.stdin))))
