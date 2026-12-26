#!/usr/bin/env python3
"""The agents: how one is started, woken, stopped and taken off the list, and what it does now. `parts.py` and `archive.py`
use it, nobody calls it.

This is the only place that knows the program behind an agent. Another program gets a class of its own with the same
calls, and its name in KINDS. Today there is Claude Code, and nothing else was tried.

An agent gets the rights that the person's own rules give, in auto mode. It never gets the mode that skips permissions. What
needs a permission goes through permission.py into the main thread.
"""
import contextlib
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
from repo import Stop  # noqa: E402

ASKS = Path(__file__).resolve().parent / "permission.py"
# What the session of the main agent put there about itself. With it, the new agent would write to the person as the main agent.
OF_THE_CALLER = re.compile(r"CLAUDECODE|CLAUDE_(PID|EFFORT)|CLAUDE_CODE_(SESSION|CHILD|ENTRYPOINT|EXECPATH|MESSAGING|STARTER|SSE).*|AI_AGENT|PLANNOTATOR_(SESSION|LAUNCH).*")

SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|AUTH")   # what is written down holds none of these


def apart(work):
    """Runs `work` in a process that is not below this one, and gives back its words. It goes on also when this process is ended
    with everything below it"""
    heard, said = os.pipe()
    if not (between := os.fork()):
        try:
            os.close(heard)
            os.setsid()
            if not os.fork():   # the one between ends at once, so the other one hangs below nothing of ours
                nothing = os.open(os.devnull, os.O_RDWR)
                for stream in (0, 1, 2):   # nobody waits for it, and it can write after this process is gone
                    os.dup2(nothing, stream)
                os.write(said, (work() or "").encode("utf-8", "replace"))
        finally:
            os._exit(0)
    os.close(said)
    os.waitpid(between, 0)
    with os.fdopen(heard, "rb") as words:
        return words.read().decode("utf-8", "replace")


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
        try:
            return {s["id"]: s for s in json.loads(self.call("agents", "--json", "--all")) if s.get("id")}
        except (ValueError, TypeError, AttributeError) as e:
            raise Stop(f"claude agents gave something else than a list: {e}") from e

    def states(self):
        """What each session does: working, idle, waiting for a permission, or stopped. One that is not there is gone. It is `status`
        that says it, also while a helper of the session works. `state` calls a session at rest "blocked" at times. Claude Code
        ends the program of a session that rests for long, and that counts as stopped"""
        return {id: {None: "stopped", "busy": "working"}.get(s.get("status"), s.get("status")) for id, s in self.all().items()}

    def note(self, id):
        """What Claude Code notes about one in the background. Nothing when that cannot be read"""
        file = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "jobs" / id / "state.json"
        try:
            return dict(json.loads(file.read_text()))
        except (OSError, ValueError, TypeError):
            return {}

    def unchecked(self, id):
        """Whether a stopped one would go on in the mode that skips every permission check. When its note cannot tell, it would.
        A program starts no such one"""
        flags = self.note(id).get("respawnFlags")
        return not isinstance(flags, list) or any("bypassPermissions" in str(f) or "dangerously-skip-permissions" in str(f) for f in flags)

    def going(self, id):
        """Whether one that runs has something of its own going on while it rests, such as a timer, a command or a helper"""
        pending = self.note(id).get("inFlight")
        return isinstance(pending, dict) and any(pending.get(what) for what in ("tasks", "queued", "drainableMonitors", "kinds"))

    def wake(self, id, seconds=40):
        """Starts a stopped one again in the same session, and says what it does then"""
        self.call("respawn", id)
        end = time.time() + seconds
        while (now := self.states().get(id, "gone")) in ("stopped", "gone") and time.time() < end:
            time.sleep(1)
        return now

    def remove(self, id, refused=None):
        """Takes a session off the list, with its own worktree when nothing in that is unsaved. Gives back why it was refused,
        and hands that to `refused` too. No flag that discards work is ever given.

        It can be the session that runs this. Claude Code then ends it with all that it started, `claude rm` among them, and at
        times before that is done. So a process that is not below this one makes the call, and `refused` runs there"""
        def work():
            try:
                self.call("rm", id)
            except Exception as e:  # noqa: BLE001  whatever it is, the session is not known to be gone
                with contextlib.suppress(Stop):
                    if id not in self.all():   # another run was quicker
                        return ""
                if refused:
                    refused(str(e))
                return str(e) or type(e).__name__
        return apart(work) or None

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
