#!/usr/bin/env python3
"""The agent of a part that agy does, run by `towpath-agy part` in a unit of the person's systemd.

  agy.py part <main thread> <number> <unit> [--resume <conversation>] [--model m] [--effort e]

It talks to `agy acp` the way Plannotator does. What is said to the part waits in a queue file of the main thread, and is given to
agy when its turn has ended, the first words too. What agy asks permission for goes through permission.py, so the person sees the
same card as for a part of Claude Code. What it does now stands in a file that agent.py reads. It ends when agy does.
"""
import json
import os
import queue
import re
import shlex
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

GUARDS = Path(__file__).resolve().parent
sys.path.insert(0, str(GUARDS))
sys.dont_write_bytecode = True
import agent   # noqa: E402
from agy_hook import unguarded, unhooked   # noqa: E402
import repo    # noqa: E402

# A command that the shell takes word for word: no second command, no substitution, nothing sent elsewhere
PLAIN = re.compile(r"""(?:[\w./=:@%+, \t-]|'[^']*'|"[^"$`\\]*")+""")


class Gone(Exception):
    """agy has ended"""


class Part:
    def __init__(self, main, n, unit, resume=None, model=None, effort=None):
        self.main, self.n, self.unit, self.resume = Path(main), str(n), unit, resume
        self.wanted = {"model": model, "thought_level": "xhigh" if effort == "max" else effort}
        mine = json.loads((self.main / "parts.json").read_text())["parts"][self.n]
        self.tree, self.folder = mine["tree"], mine["folder"]
        self.child, self.asks, self.count = None, None, 0
        self.lines = queue.Queue()
        self.refused = ""

    def note(self, **new):
        agent.keep(self.unit, **new)

    def say(self, **message):
        try:
            self.child.stdin.write(json.dumps({"jsonrpc": "2.0"} | message) + "\n")
            self.child.stdin.flush()
        except OSError as e:
            raise Gone from e

    def call(self, method, params):
        """The result of a request to agy. What it asks meanwhile is answered"""
        self.count += 1
        me = self.count
        self.say(id=me, method=method, params=params)
        while True:
            line = self.lines.get()
            if line is None:
                raise Gone
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if m.get("method") == "session/request_permission":
                self.say(id=m["id"], result={"outcome": self.permission(m["params"])})
            elif "method" in m:
                if "id" in m:
                    self.say(id=m["id"], error={"code": -32601, "message": "not here"})
            elif m.get("id") == me:
                if "error" in m:
                    self.refused = str(m["error"].get("message", m["error"]) if isinstance(m["error"], dict) else m["error"])
                    print(f"agy refused {method}: {m['error']}", flush=True)
                    return None
                return m.get("result") or {}

    def reports(self, command):
        """Whether the command only takes the part's name in the swarm, or tells the main agent something. That is what a part is
        told to do, and each of these would else be a card for the person"""
        if not PLAIN.fullmatch(command):
            return False
        words = shlex.split(command)
        if words[:1] == ["python3"]:
            del words[0]
        skills = (GUARDS.parent, Path.home() / ".claude/skills", Path.home() / ".gemini/config/skills")
        return (len(words) > 3 and os.path.isabs(words[0]) and os.path.realpath(words[0]) in {os.path.realpath(s / "towpath-guards/parts.py") for s in skills}
                and words[1] == "--thread" and words[2] in (str(self.main), self.main.name) and (words[3:] == ["join"] or words[3:5] == ["tell", "main"] and len(words) == 6))

    def permission(self, asked):
        tool = asked.get("toolCall") or {}
        args = tool.get("args") or tool.get("rawInput") or {}
        name = tool.get("name") or str(tool.get("title"))
        allowed, words = False, ""
        if name == "call_mcp_tool" and args.get("ServerName") == "plannotator-inbox":   # as for a part of Claude Code
            allowed = True
        elif name == "run_command" and self.reports(unhooked(str(args.get("CommandLine")))):
            allowed = True
        else:
            if name == "run_command":
                given = {"command": unhooked(str(args.get("CommandLine"))), "description": args.get("toolSummary")}
                if str(args.get("BypassSandbox")).lower() == "true":
                    given["outside agy's sandbox"] = True
                event = {"tool_name": "Bash", "tool_input": given, "cwd": args.get("Cwd") or self.tree}
            else:
                event = {"tool_name": name, "tool_input": args, "cwd": self.tree}
            self.note(state="waiting")
            self.asks = subprocess.Popen([sys.executable, str(GUARDS / "permission.py"), str(self.main), self.n], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
            out = self.asks.communicate(json.dumps(event))[0]
            self.asks = None
            self.note(state="working")
            try:
                decision = json.loads(out)["hookSpecificOutput"]["decision"]
                allowed, words = decision["behavior"] == "allow", decision.get("message", "")
            except (ValueError, KeyError, TypeError):
                words = "The question could not be put to the person, so it does not run."
        options = {o.get("kind"): o.get("optionId") for o in asked.get("options") or []}
        pick = options.get("allow_once") if allowed else options.get("reject_once") or options.get("reject_always")
        if words and not allowed:   # agy takes no words with a no, so they are its next ones
            agent.put(self.main, self.n, f"About {unhooked(str(args.get('CommandLine') or name))[:300]!r}: {words}")
        return {"outcome": "selected", "optionId": pick} if pick else {"outcome": "cancelled"}

    def open(self):
        # By this name the Inbox knows the part, in its commands and in its Inbox tool alike, as with an agent that the Inbox starts
        env = os.environ | {"AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1", "PLANNOTATOR_ANTIGRAVITY_SESSION": agent.state_of(self.unit)["inbox"]}
        agent.THREADS.mkdir(parents=True, exist_ok=True)
        words = [agent.found_agy(), "--add-dir", str(agent.THREADS), "acp", "--disable-telemetry"]
        self.child = subprocess.Popen(words, cwd=self.tree, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        threading.Thread(target=self.read, daemon=True).start()
        first = self.call("initialize", {"protocolVersion": 1, "clientCapabilities": {}})
        where = {"cwd": self.tree, "mcpServers": []}
        if self.resume:
            able = (first or {}).get("agentCapabilities", {}).get("sessionCapabilities", {})
            said = self.call("session/resume" if "resume" in able else "session/load", where | {"sessionId": self.resume})
            session = self.resume
        else:
            said = self.call("session/new", where)
            session = (said or {}).get("sessionId")
        if said is None or not session or not re.fullmatch(r"[\w-]+", session):
            raise Gone
        # Before its first words, so that the guards know it from its first command on
        note = Path(os.environ.get("TOWPATH_SESSIONS") or repo.ROOT / "sessions") / session
        if not note.exists():
            note.parent.mkdir(parents=True, exist_ok=True)
            note.write_text(f"{self.folder}\t{repo.main_folder(self.tree)}\n")
        self.note(session=session)
        self.call("session/set_mode", {"sessionId": session, "modeId": "auto"})
        for option in said.get("configOptions") or []:
            if wanted := self.wanted.get(option.get("id")):
                values = [o["value"] for o in option.get("options") or []]
                if value := next((v for v in values if v == wanted), None) or next((v for v in values if wanted in v.split("-")), None):
                    self.call("session/set_config_option", {"sessionId": session, "configId": option["id"], "value": value})
                else:
                    print(f"agy has no {option['id']} {wanted}, so it keeps its own", flush=True)
        return session

    def read(self):
        for line in self.child.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def stop(self, *_):
        if self.asks:   # it takes its card back
            self.asks.terminate()
            try:
                self.asks.wait(4)
            except subprocess.TimeoutExpired:
                pass
        if self.child:
            self.child.kill()
        self.note(state="stopped")
        os._exit(0)

    def failed(self, words, why):
        """A turn that agy did not do: what it was told waits for the next one, and the main agent hears why"""
        for one in words:
            agent.put(self.main, self.n, one)
        import parts   # here, because parts.py is large and a part that works well does not need it
        parts.to_main(self.main, parts.Thread(str(self.main)).inbox, f"The agent of part {self.n} could not do what it was told. {why[:300]}. "
                      f'It is stopped, and what it was told waits. It gets it with the next `tell {self.n} "..."`.', lambda line: print(line, flush=True))

    def run(self):
        for one in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(one, self.stop)
        words = []
        try:
            session = self.open()
            self.note(open=True)
            while self.child.poll() is None:
                waiting = agent.queue_of(self.main, self.n)
                if waiting.exists() and waiting.stat().st_size and (why := unguarded()):   # before they are taken, so they stay as they are
                    self.failed([], why)
                    break
                if words := agent.take(self.main, self.n):
                    self.note(state="working")
                    if self.call("session/prompt", {"sessionId": session, "prompt": [{"type": "text", "text": "\n\n".join(words)}]}) is None:
                        self.failed(words, f"agy said: {self.refused}")
                        break
                    words = []
                else:
                    self.note(state="idle")
                    time.sleep(0.2)
        except (Gone, FileNotFoundError) as e:
            print(f"agy ended: {e!r}", flush=True)
            if words:
                self.failed(words, "agy ended in the middle of the turn")
        self.stop()


def main(words):
    options = dict(zip(words[3::2], words[4::2]))
    Part(*words[:3], **{name.removeprefix("--"): value for name, value in options.items()}).run()
