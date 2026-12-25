#!/usr/bin/env python3
"""The agents of the parts: how one is started, woken and stopped, and what it does now. `parts.py` uses it, nobody calls it.

This is the only place that knows the program behind an agent. Another program gets a class of its own with the same four
calls, and its name in KINDS. Today there is Claude Code, and nothing else was tried.

An agent gets the rights that the person's own rules give, in auto mode. It never gets the mode that skips permissions. What
needs a permission goes through permission.py into the main thread.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from repo import Stop  # noqa: E402

ASKS = Path(__file__).resolve().parent / "permission.py"
# What the session of the main agent put there about itself. With it, the new agent would write to the person as the main agent.
OF_THE_CALLER = re.compile(r"CLAUDECODE|CLAUDE_(PID|EFFORT)|CLAUDE_CODE_(SESSION|CHILD|ENTRYPOINT|EXECPATH|MESSAGING|STARTER|SSE).*|AI_AGENT|PLANNOTATOR_(SESSION|LAUNCH).*")

SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|AUTH")   # what is written down holds none of these


class ClaudeCode:
    """A session of Claude Code in the background. `id` is the short name that `claude agents` shows"""

    def call(self, *words, folder=None):
        env = {k: v for k, v in os.environ.items() if not OF_THE_CALLER.fullmatch(k)}
        try:
            done = subprocess.run(["claude", *map(str, words)], cwd=folder or Path.home(), env=env, capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
        except OSError as e:
            raise Stop(f"claude could not be started: {e.strerror}") from e
        except subprocess.TimeoutExpired as e:
            raise Stop(f"claude {words[0]} gave no answer in time") from e
        if done.returncode:
            raise Stop(f"claude {words[0]} failed: {(done.stderr or done.stdout).strip()[-600:]}")
        return done.stdout

    def start(self, name, folder, words, main, n, model=None, effort=None):
        """(id, session). `main` is the folder of the main thread, and `n` the number of the part"""
        file = Path(main) / "agents" / f"{n}.json"
        file.parent.mkdir(mode=0o700, exist_ok=True)
        # A session in the background does not get all of this from the call, so it stands here.
        env = {k: v for k, v in os.environ.items() if (k == "PATH" or k.startswith(("PLANNOTATOR_", "TOWPATH_"))) and not OF_THE_CALLER.fullmatch(k) and not SECRET.search(k)}
        hook = {"type": "command", "command": f"exec {shlex.quote(str(ASKS))} {shlex.quote(str(main))} {n}", "timeout": 345600}   # four days, the most that there is
        file.write_text(json.dumps({"env": env, "permissions": {"allow": ["mcp__plannotator__plannotator_inbox"]}, "hooks": {"PermissionRequest": [{"matcher": "*", "hooks": [hook]}]}}, indent=1))
        file.chmod(0o600)
        options = [w for option, value in (("--model", model), ("--effort", effort)) if value for w in (option, value)]
        said = self.call("--bg", "--name", name, "--settings", file, "--permission-mode", "auto", *options, words, folder=folder)
        found = re.search(r"backgrounded\W+(\w+)|claude stop (\w+)", said)
        if not found:
            raise Stop(f"claude did not say which session it started: {said.strip()[:300]}")
        id = found[1] or found[2]
        for _ in range(20):
            if session := self.all().get(id, {}).get("sessionId"):
                return id, session
            time.sleep(0.5)
        self.call("stop", id)
        raise Stop(f"the session {id} was started and is not in the list of Claude Code. It is stopped again")

    def all(self):
        """By its short name each session in the background, and by its session id each one, also the others"""
        try:
            return {key: s for s in json.loads(self.call("agents", "--json", "--all")) for key in (s.get("id"), s.get("sessionId")) if key}
        except (ValueError, TypeError, AttributeError) as e:
            raise Stop(f"claude agents gave something else than a list: {e}") from e

    def states(self, there=None):
        """What each session does: working, idle, waiting for a permission, or stopped. One that is not there is gone. It is `status`
        that says it, also while a helper of the session works. `state` calls a session at rest "blocked" at times. Claude Code
        ends the program of a session that rests for long, and that counts as stopped"""
        there = self.all() if there is None else there
        commands = self.commands() if any(s.get("status") == "idle" for s in there.values()) else set()   # ps only when it can change something
        return {id: "working" if s.get("status") == "idle" and s.get("pid") in commands else {None: "stopped", "busy": "working"}.get(s.get("status"), s.get("status")) for id, s in there.items()}

    def commands(self):
        """The processes under which a command of the Bash tool runs, also one in the background: its shell reads a file of
        `shell-snapshots/` first. A second sign beside `busy`, for a session that would call itself idle meanwhile"""
        try:
            found = subprocess.run(["ps", "-ww", "-e", "-o", "ppid=,args="], capture_output=True, text=True, timeout=60).stdout
        except (OSError, subprocess.TimeoutExpired):
            return set()
        return {int(line.split()[0]) for line in found.splitlines() if "shell-snapshots/" in line}

    def silent(self, session):
        """For how many seconds the session and its helpers have written nothing into their records, or None when there are none"""
        projects = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
        written = []
        for pattern in (f"*/{session}.jsonl", f"*/{session}/subagents/**/*.jsonl"):
            for file in projects.glob(pattern):
                try:
                    written.append(self.last_record(file))
                except OSError:
                    pass
        return max(0, time.time() - max(written)) if written else None

    def last_record(self, file):
        """When the session did something last. A message that arrives is written down also when nothing reads it, as one of the watcher
        to a session that hangs, so that does not count. When the end of the file tells nothing, it is when it was written"""
        with open(file, "rb") as records:
            records.seek(max(0, file.stat().st_size - 262144))
            lines = records.read().splitlines()
        for line in reversed(lines):
            try:
                record = json.loads(line)
                if record["type"] != "queue-operation":
                    return datetime.fromisoformat(record["timestamp"].replace("Z", "+00:00")).timestamp()
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
        return file.stat().st_mtime

    def wake(self, id, seconds=40):
        """Starts a stopped one again in the same session, and says what it does then"""
        self.call("respawn", id)
        end = time.time() + seconds
        while (now := self.states().get(id, "gone")) in ("stopped", "gone") and time.time() < end:
            time.sleep(1)
        return now

    def stop(self, id):
        for _ in range(20):
            if self.states().get(id, "stopped") == "stopped":
                return
            self.call("stop", id)
            time.sleep(0.5)
        raise Stop(f"the session {id} does not stop")


KINDS = {"claude-code": ClaudeCode()}


def of(kind=None):
    if (kind or "claude-code") not in KINDS:
        raise Stop(f"parts are done by {' or '.join(KINDS)}, and {kind} is not one of them. Towpath starts the agents itself, and has no way for that one yet")
    return KINDS[kind or "claude-code"]
