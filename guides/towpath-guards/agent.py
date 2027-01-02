#!/usr/bin/env python3
"""The agents: how one is started, woken, stopped and taken off the list, and what it does now. `parts.py` and `archive.py`
use it, nobody calls it.

This is the only place that knows the program behind an agent. A program has a class of its own with the same calls, and its name
in KINDS: Claude Code, and Antigravity (agy).

  agent.py agents [--json]            the agents of the parts of every large work
  agent.py agents --stop <id>         stops the agent of a part that agy does
  agent.py agents --wake <id> -       says the words on its input to the agent of a part that agy does, and starts it again when it had stopped
  agent.py agents --ready antigravity whether a part can be done by agy, else why not in one line
  agent.py agents --settings antigravity
                                      agy's settings for one session of Towpath in a terminal: what it need not ask about

An agent gets the rights that the person's own rules give, in auto mode. It never gets the mode that skips permissions. What
needs a permission goes through permission.py into the main thread.
"""
import contextlib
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
from agy_hook import unguarded, variables_file  # noqa: E402
from repo import Stop  # noqa: E402

ASKS = Path(__file__).resolve().parent / "permission.py"
# What the session of the main agent put there about itself. With it, the new agent would write to the person as the main agent.
OF_THE_CALLER = re.compile(r"CLAUDECODE|CLAUDE_(PID|EFFORT)|CLAUDE_CODE_(SESSION|CHILD|ENTRYPOINT|EXECPATH|MESSAGING|STARTER|SSE).*|AI_AGENT|PLANNOTATOR_(SESSION|LAUNCH|ANTIGRAVITY).*|ANTIGRAVITY_.*")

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


# ---- agy. Its agent is `towpath-agy part` in a unit of the person's systemd, which keeps a file about itself

AGENTS = repo.ROOT / "agents"
THREADS = Path(os.environ.get("TOWPATH_THREADS") or repo.ROOT / "threads")
AGY_MIN = "1.6.4"   # as agy_min in installer/versions
UNIT = "towpath-part-"   # each unit of an agy part begins so
OVERVIEW = Path.home() / ".local/share/towpath-overview/agy"   # what the overview notes about each agy that it runs in a terminal
TERMINAL = re.compile(r"agy-[0-9a-f]{8}")   # the name of such a note, and of its window of tmux
AT_WORK = "it is at work"   # what a removal gives back when the agent was not at rest after all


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


def waiting(main, n):
    """What waits for the agent of a part, and stays there"""
    try:
        return [json.loads(line) for line in queue_of(main, n).read_text().splitlines()]
    except FileNotFoundError:
        return []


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


BEFORE_YOU = ("Said to this part before you started. As far as Towpath knows, no agent finished it, so look first whether it is done, wholly or in part. "
              "It may have been meant for the one before you: ")


def left_over(main, n):
    """What waits that no agent of the part is known to have finished, taken out of the queue and said so, for the next one. The first words of an
    earlier agent are not among it, as the next one gets its own"""
    return [w if w.startswith(BEFORE_YOU) else BEFORE_YOU + w for w in take(main, n) if not w.startswith(f"You do part {n} of ")]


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


def tmux(*words, check=True):
    return command("tmux", "-L", "towpath", "-u", *words, check=check)


def windows():
    """The program of each terminal of the overview that runs, and whether somebody looks at it now"""
    said = tmux("list-panes", "-a", "-F", "#{session_name} #{pane_pid} #{pane_dead} #{session_attached}", check=False)
    if said.returncode:
        if re.search(r"no server running|error connecting.*No such file", said.stderr):
            return {}
        raise Stop(f"the terminals of the overview cannot be asked: {said.stderr.strip()[-300:]}")
    return {name: (pid, seen != "0") for name, pid, dead, seen in (line.split() for line in said.stdout.splitlines() if len(line.split()) == 4) if dead == "0"}


def screen_says(screen):
    """What agy does, as its screen shows it: the footer, above it the keys of a question, and below the input box a line for each
    command that runs on, such as `● [22:06:26] sleep 90 running`, and for each helper at work, such as
    `● Agent(towpath-worker: Look)`, also while agy rests. The footer names helpers too, but not in a narrow terminal, and is another
    one while words wait for the end of its turn. It says it nowhere else"""
    lines = [line.strip() for line in screen.splitlines() if line.strip()]
    footer, end = lines[-1] if lines else "", "\n".join(lines[-2:])
    if "⚑" in footer and "need" in footer or "↑/↓ Navigate" in end:
        return "waiting"
    box = max((i for i, line in enumerate(lines) if (line == ">" or line.startswith("> ")) and not line.startswith(("> ● [", "> ● Agent("))), default=None)
    if box is not None and any(re.match(r"(> )?● (\[\d\d:\d\d:\d\d\] |Agent\()", line) for line in lines[box + 1:]):   # its start, as a long command is cut
        return "busy"
    return "busy" if footer.startswith(("esc to cancel", "Press up to edit queued")) else "idle"


def rules():
    """What agy need not ask about in a session of Towpath, as its settings for that session only: to write to the person in the Inbox
    and read there, and the look for finished threads with which a thread begins. Without them its auto mode stops at these, before
    the person has heard anything. agy judges each command of a line by itself, so the file that Towpath's hook reads first is there too"""
    archive, message = (shlex.quote(str(Path.home() / ".gemini/config/skills/towpath-guards" / name)) for name in ("archive.py", "message.py"))
    files = dict.fromkeys(shlex.quote(str(variables_file(n, push))) for push in (False, True) for n in (0, None))   # agy can have other variables of git than who asks here
    free = [*(f". {file}" for file in files), *(f"plannotator inbox {one}" for one in ("status", "antigravity", "call")), *(f"{first}{path}" for first in ("", "python3 ") for path in dict.fromkeys((message, f'"{message}"'))), f"{archive} --waiting", f"python3 {archive} --waiting"]
    return {"permissions": {"allow": ["mcp(plannotator-inbox/*)", *(f"command({one})" for one in free)]}}


def held(pid):
    """The conversations that a program has open, by the locks that agy holds on them"""
    found = set()
    with contextlib.suppress(OSError):
        for file in Path(f"/proc/{pid}/fd").iterdir():
            with contextlib.suppress(OSError):
                to = Path(os.readlink(file))
                if to.parent.name == "presence" and to.suffix == ".lock":
                    found.add(to.stem)
    return found


def terminals():
    """The agents of agy in terminals of the overview, in the shape of `claude agents`"""
    notes = [file for file in sorted(OVERVIEW.glob("*.json")) if TERMINAL.fullmatch(file.stem)]
    if not notes:
        return {}
    open_ones, found = windows(), {}
    for file in notes:
        try:
            noted = json.loads(file.read_text())
            sessions = {noted.get("conversation"), *noted.get("past", [])}
        except (OSError, ValueError, TypeError, AttributeError) as e:
            print(f"Not understood: {file}: {e}", file=sys.stderr)
            continue
        pid, seen = open_ones.get(file.stem, (None, False))
        status = None
        if pid:
            screen = tmux("capture-pane", "-p", "-t", f"={file.stem}:", check=False)
            status = "busy" if screen.returncode else screen_says(screen.stdout)
            sessions |= held(pid)   # the note is only as new as the last look of the overview
        found[file.stem] = {"id": file.stem, "where": "terminal", "kind": "background", "sessions": sessions - {None, ""}, "status": status, "looked_at": seen, "pid": pid}
    return found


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
        if why := unguarded():
            raise Stop(why)
        if command(program, "login", "--status", check=False).returncode:
            raise Stop("agy is not signed in: run `agy login`")

    def run(self, unit):
        """Starts the unit that holds the agent, or starts it again"""
        if why := unguarded():
            raise Stop(why)
        now = state_of(unit)
        env = {k: v for k, v in os.environ.items() if (k in ("HOME", "PATH", "LANG", "CLAUDE_CONFIG_DIR") or k.startswith(("PLANNOTATOR_", "TOWPATH_"))) and not OF_THE_CALLER.fullmatch(k) and not SECRET.search(k)}
        words = [sys.executable, Path(__file__).resolve().parent / "agy.py", "part", now["main"], now["part"], unit]
        words += [w for option, value in (("--resume", now.get("session")), ("--model", now.get("model")), ("--effort", now.get("effort"))) if value for w in (option, value)]
        keep(unit, state="working", open=False, removed=False)
        command("systemd-run", "--user", "--collect", "--quiet", f"--unit={unit}", f"--working-directory={now['folder']}", "--property=KillMode=control-group",
                *[f"--setenv={k}={v}" for k, v in env.items()], "--", *words)

    def start(self, name, folder, words, main, n, model=None, effort=None):
        self.ready()
        mine = json.loads((Path(main) / "parts.json").read_text())["parts"][str(n)]
        unit = f"{UNIT}{hashlib.sha256(str(main).encode()).hexdigest()[:8]}-{n}-{os.urandom(3).hex()}"
        for one in (words, *left_over(main, n)):
            put(main, n, one)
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
        return {f.stem: now for f in sorted(AGENTS.glob(f"{UNIT}*.json")) if (now := state_of(f.stem)) and not now.get("removed")}

    def listed(self):
        """Its agents for parts and in terminals of the overview, in the shape of `claude agents`, with all conversations of each.
        Those that the Inbox started are not among them: the Inbox knows these, and `archive.py` asks it"""
        states = self.states()
        parts = {unit: {"id": unit, "where": "part", "kind": "background", "sessions": {now.get("session")} - {None},
                        "status": {"working": "busy", "stopped": None}.get(states.get(unit, "stopped"), states.get(unit))}
                 for unit, now in self.all().items() if unit in states}
        return parts | terminals()

    def going(self, id):
        """Only asked of one that has no conversations in the list, which none of agy is. A command that runs on in a terminal shows
        on its screen, and screen_says counts it as work, unless it is the one that ends its own thread. Of an agent of the Inbox or of a part, no sign of one has been seen"""
        return False

    def unchecked(self, id):
        """Towpath and the Inbox start none of agy that skips every permission check"""
        return False

    def remove(self, one, own=False, refused=None):
        """Takes one of listed() off: a part off `towpath agents`, a terminal off the overview. Gives back why that failed. Its
        conversation stays in agy, which has no way to delete one. `own` when it is the one that runs this: what failed then goes to
        `refused`, because nobody is left to read it"""
        id = one["id"]
        if one["where"] == "part":
            keep(id, removed=True)
            queue_of(state_of(id)["main"], state_of(id)["part"]).unlink(missing_ok=True)
            try:
                if own:   # its unit ends with this program in it, so systemd does it by itself
                    command("systemctl", "--user", "stop", "--no-block", f"{id}.service")
                else:
                    self.stop(id)
            except Stop as e:
                keep(id, removed=False)
                if refused:
                    refused(str(e))
                return str(e)
            return None

        def work():
            try:
                if one["pid"]:
                    tmux("kill-session", "-t", f"={id}")
                    for _ in range(100):
                        with contextlib.suppress(OSError):
                            if Path(f"/proc/{one['pid']}/comm").read_text().strip() == "agy":
                                time.sleep(0.1)
                                continue
                        break
                    else:
                        raise Stop("its terminal is closed, and its program still runs")
                for file in (f"{id}.words", f"{id}.json"):
                    (OVERVIEW / file).unlink(missing_ok=True)
            except (Stop, OSError) as e:
                if refused:
                    refused(str(e))
                return str(e)
        return (apart(work) if own else work()) or None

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
        known |= {id: (sessions.get(id), "idle" if state == "gone" else state, KINDS[kind].known_as(id) or sessions.get(id)) for id, state in states.items()}
    return [{"id": id, "program": program_of(id), "session": known[id][0], "folder": mine.get("tree"), "thread": mine.get("folder"), "part": n, "state": known[id][1],
             "inbox": known[id][2]} for n, mine, id in found if id in known]


def main(words):
    if words[:2] == ["--ready", "antigravity"] and len(words) == 2:
        KINDS["antigravity"].ready()
        print("agy is ready for a part")
    elif words == ["--settings", "antigravity"]:
        print(json.dumps(rules()))
    elif words[:1] == ["--stop"] and len(words) == 2:
        if not (words[1].startswith(UNIT) and words[1] == os.path.basename(words[1]) and state_of(words[1])):
            raise Stop(f"{words[1]!r} is no agent of agy that Towpath started for a part, so nothing was stopped")
        KINDS["antigravity"].stop(words[1])
    elif words[:1] == ["--wake"] and words[2:] == ["-"]:
        id = words[1]
        if not id.startswith(UNIT) or id not in {newest for _, _, newest in parts()} or id not in KINDS["antigravity"].all():
            raise Stop(f"{id!r} is not the agent of a part that agy does, so nothing was said to it")
        if not (said := sys.stdin.read().strip()):
            raise Stop("there are no words for it on the input, so nothing was done")
        KINDS["antigravity"].ready()
        now = state_of(id)
        if said not in waiting(now["main"], now["part"]):   # they wait there when it did not start the last time
            put(now["main"], now["part"], said)
        if (does := KINDS["antigravity"].wake(id)) not in ("working", "waiting", "idle"):
            raise Stop(f"it does not start again, it is {does}. What was said waits for it. What it said: journalctl --user -u {id}")
        print(f"It is {does}")
    elif words == ["--json"]:
        print(json.dumps(listed(), indent=1))
    elif not words:
        for a in listed():
            print(f"{a['id']}  {a['program']}  part {a['part']}  {a['state']}  {a['thread']}")
    else:
        raise Stop("towpath agents [--json | --stop <id> | --wake <id> - | --ready antigravity | --settings antigravity]")


if __name__ == "__main__":
    try:
        if sys.argv[1:2] != ["agents"]:
            sys.exit(__doc__)
        main(sys.argv[2:])
    except Stop as e:
        sys.exit(" ".join(str(e).split()))
