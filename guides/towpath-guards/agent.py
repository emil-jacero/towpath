#!/usr/bin/env python3
"""The agents of the parts: how one is started, woken and stopped, and what it does now. `parts.py` uses it, nobody calls it.

This is the only place that knows the program behind an agent. A program has a class of its own with the same calls, and its name
in KINDS: Claude Code, and Antigravity (agy).

  agent.py agents [--json]            the agents of the parts of every large work
  agent.py agents --stop <id>         stops the agent of a part that agy does
  agent.py agents --ready antigravity whether a part can be done by agy, else why not in one line

An agent gets the rights that the person's own rules give, in auto mode. It never gets the mode that skips permissions. What
needs a permission goes through permission.py into the main thread.
"""
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import repo  # noqa: E402
from repo import Stop  # noqa: E402

ASKS = Path(__file__).resolve().parent / "permission.py"
# What the session of the main agent put there about itself. With it, the new agent would write to the person as the main agent.
OF_THE_CALLER = re.compile(r"CLAUDECODE|CLAUDE_(PID|EFFORT)|CLAUDE_CODE_(SESSION|CHILD|ENTRYPOINT|EXECPATH|MESSAGING|STARTER|SSE).*|AI_AGENT|PLANNOTATOR_(SESSION|LAUNCH|ANTIGRAVITY).*|ANTIGRAVITY_.*")

SECRET = re.compile(r"KEY|TOKEN|SECRET|PASSW|CREDENTIAL|AUTH")   # what is written down holds none of these


class ClaudeCode:
    """A session of Claude Code in the background. `id` is the short name that `claude agents` shows"""

    def ready(self):
        pass

    def known_as(self, id):
        """Another name by which the Inbox knows the agent, beside its session"""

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


# ---- agy. Its agent is `towpath-agy part` in a unit of the person's systemd, which keeps a file about itself

AGENTS = repo.ROOT / "agents"
THREADS = Path(os.environ.get("TOWPATH_THREADS") or repo.ROOT / "threads")
AGY_MIN = "1.6.4"   # as agy_min in installer/versions
UNIT = "towpath-part-"   # each unit of an agy part begins so


def state_of(unit):
    try:
        return json.loads((AGENTS / f"{unit}.json").read_text())
    except (OSError, ValueError):
        return {}


def keep(unit, **new):
    AGENTS.mkdir(parents=True, exist_ok=True)
    now = state_of(unit)
    if any(now.get(k) != v for k, v in new.items()):
        repo.replace(AGENTS / f"{unit}.json", json.dumps(now | new, indent=1) + "\n")


def queue_of(main, n):
    return Path(main) / "agents" / f"{n}.queue"


def put(main, n, words):
    """Says something to the agy agent of a part. It gets it when its turn has ended"""
    file = queue_of(main, n)
    file.parent.mkdir(mode=0o700, exist_ok=True)
    with open(file, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(words) + "\n")


def take(main, n):
    """All that waits for the agent, in the order in which it was said. It waits no more then"""
    try:
        with open(queue_of(main, n), "r+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            words = [json.loads(line) for line in f.read().splitlines()]
            f.seek(0)
            f.truncate()
    except FileNotFoundError:
        return []
    return words


def found_agy():
    program = shutil.which("agy") or shutil.which("agy", path=str(Path.home() / ".local/bin"))
    if not program:
        raise Stop("agy is not installed")
    return program


def command(*words, check=True):
    try:
        done = subprocess.run([*map(str, words)], capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL, env=os.environ | {"AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Stop(f"{words[0]} could not be run: {e}") from e
    if check and done.returncode:
        raise Stop(f"{words[0]} failed: {(done.stderr or done.stdout).strip()[-600:]}")
    return done


def lives(units):
    """Which of these units run"""
    if not units:
        return set()
    said = command("systemctl", "--user", "is-active", *[f"{u}.service" for u in units], check=False).stdout.split("\n")
    return {unit for unit, state in zip(units, said) if state in ("active", "activating", "reloading")}


class Antigravity:
    """An agent of agy. `id` is the name of its unit, `session` the conversation"""

    def ready(self):
        program = found_agy()
        said = command(program, "--version", check=False).stdout
        version = re.search(r"\d+(\.\d+)+", said)
        numbers = lambda text: [int(x) for x in text.split(".")]
        if not version or numbers(version[0]) < numbers(AGY_MIN):
            raise Stop(f"agy is {version[0] if version else 'of an unknown version'}, and Towpath needs {AGY_MIN} or newer")
        if command(program, "login", "--status", check=False).returncode:
            raise Stop("agy is not signed in: run `agy login`")

    def run(self, unit):
        """Starts the unit that holds the agent, or starts it again"""
        now = state_of(unit)
        env = {k: v for k, v in os.environ.items() if (k in ("HOME", "PATH", "LANG") or k.startswith(("PLANNOTATOR_", "TOWPATH_"))) and not OF_THE_CALLER.fullmatch(k) and not SECRET.search(k)}
        words = [sys.executable, Path(__file__).resolve().parent / "agy.py", "part", now["main"], now["part"], unit]
        words += [w for option, value in (("--resume", now.get("session")), ("--model", now.get("model")), ("--effort", now.get("effort"))) if value for w in (option, value)]
        keep(unit, state="working", open=False)
        command("systemd-run", "--user", "--collect", "--quiet", f"--unit={unit}", f"--working-directory={now['folder']}", "--property=KillMode=control-group",
                *[f"--setenv={k}={v}" for k, v in env.items()], "--", *words)

    def start(self, name, folder, words, main, n, model=None, effort=None):
        self.ready()
        mine = json.loads((Path(main) / "parts.json").read_text())["parts"][str(n)]
        unit = f"{UNIT}{hashlib.sha256(str(main).encode()).hexdigest()[:8]}-{n}-{os.urandom(3).hex()}"
        take(main, n)   # what waited for an agent before this one
        put(main, n, words)
        keep(unit, id=unit, inbox=str(uuid.uuid4()), session=None, main=str(main), part=str(n), folder=mine["tree"], thread=mine["folder"], model=model, effort=effort)
        self.run(unit)
        for _ in range(240):
            if session := state_of(unit).get("session"):
                return unit, session
            if unit not in lives([unit]):
                break
            time.sleep(0.25)
        self.stop(unit)
        raise Stop(f"the agent of agy did not begin a conversation. What it said: journalctl --user -u {unit}")

    def known_as(self, id):
        return state_of(id).get("inbox")

    def all(self):
        return {f.stem: now for f in sorted(AGENTS.glob(f"{UNIT}*.json")) if (now := state_of(f.stem))}

    def states(self):
        """What each agent does: working, idle, waiting for a permission, or stopped"""
        all = self.all()
        running = lives(list(all))
        def does(unit, now):
            if unit not in running:
                return "stopped"
            waits = queue_of(now["main"], now["part"])
            return "working" if now.get("state") == "idle" and waits.exists() and waits.stat().st_size else now.get("state", "working")
        return {unit: does(unit, now) for unit, now in all.items()}

    def wake(self, id, seconds=40):
        """Starts a stopped one again in the same conversation, and says what it does then"""
        if id not in lives([id]) and state_of(id).get("session"):
            self.run(id)
            end = time.time() + seconds
            while time.time() < end:   # until its conversation is open again, or it has ended
                if state_of(id).get("open") or id not in lives([id]):
                    break
                time.sleep(0.25)
        return self.states().get(id, "gone")

    def stop(self, id):
        if id in lives([id]):
            command("systemctl", "--user", "stop", f"{id}.service")
        for _ in range(50):
            if id not in lives([id]):
                if state_of(id):
                    keep(id, state="stopped")
                return
            time.sleep(0.2)
        raise Stop(f"the unit {id} does not stop")


KINDS = {"claude-code": ClaudeCode(), "antigravity": Antigravity()}


def of(kind=None):
    if (kind or "claude-code") not in KINDS:
        raise Stop(f"parts are done by {' or '.join(KINDS)}, and {kind} is not one of them. Towpath starts the agents itself, and has no way for that one yet")
    return KINDS[kind or "claude-code"]


def program_of(id):
    return "antigravity" if str(id).startswith(UNIT) else "claude-code"


def holder(id):
    """The program that has the agent with this id"""
    return KINDS[program_of(id)]


# ---- what `towpath agents` shows

def parts():
    """(number, what is kept, the id of its newest agent) of each part that Towpath started, in every large work that has not ended"""
    for file in sorted(THREADS.glob("*/*/parts.json")):
        try:
            kept = json.loads(file.read_text())
            if kept.get("way") == "own" and not kept.get("ended"):
                yield from ((int(n), mine, mine["agents"][-1]) for n, mine in kept["parts"].items() if mine.get("agents"))
        except (OSError, ValueError, KeyError) as e:
            print(f"Not understood: {file}: {e}", file=sys.stderr)


def listed():
    found, known = list(parts()), {}
    for kind in {program_of(id) for _, _, id in found}:
        try:
            states = KINDS[kind].states()
            sessions = {id: a.get("sessionId") or a.get("session") for id, a in KINDS[kind].all().items()}
        except Stop as e:
            print(f"The agents of {kind} cannot be listed: {e}", file=sys.stderr)
            continue
        known |= {id: (sessions.get(id), "idle" if state == "gone" else state) for id, state in states.items()}
    return [{"id": id, "program": program_of(id), "session": known[id][0], "folder": mine.get("tree"), "thread": mine.get("folder"), "part": n, "state": known[id][1]}
            for n, mine, id in found if id in known]


def main(words):
    if words[:2] == ["--ready", "antigravity"] and len(words) == 2:
        KINDS["antigravity"].ready()
        print("agy is ready for a part")
    elif words[:1] == ["--stop"] and len(words) == 2:
        if not (words[1].startswith(UNIT) and words[1] == os.path.basename(words[1]) and state_of(words[1])):
            raise Stop(f"{words[1]!r} is no agent of agy that Towpath started for a part, so nothing was stopped")
        KINDS["antigravity"].stop(words[1])
    elif words == ["--json"]:
        print(json.dumps(listed(), indent=1))
    elif not words:
        for a in listed():
            print(f"{a['id']}  {a['program']}  part {a['part']}  {a['state']}  {a['thread']}")
    else:
        raise Stop("towpath agents [--json | --stop <id> | --ready antigravity]")


if __name__ == "__main__":
    try:
        if sys.argv[1:2] != ["agents"]:
            sys.exit(__doc__)
        main(sys.argv[2:])
    except Stop as e:
        sys.exit(" ".join(str(e).split()))
