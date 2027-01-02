#!/usr/bin/env python3
"""The program in the middle between Plannotator and agy, installed as `towpath-agy`.

  agy.py acp [...]   hands each line on between its caller and `agy acp`, puts the session into auto mode, and adds the
                     folder of the threads to what agy may write, which else asks for each file there. The caller's Inbox
                     server is left out where agy's own settings name it too, and agy's usage reports are off. What needs no
                     question to the person, as `towpath agents --settings antigravity` has it, it allows by itself
  agy.py part ...    is the agent of a part of a larger work: see agy_part.py
  agy.py [...]       becomes `agy` with the same words

Plannotator starts `agy acp` and sets no mode, and there agy asks before each command. So the answer about a new, loaded or
resumed session waits here until agy took the mode. When agy refuses it or says nothing, the answer goes on all the same:
then agy asks before each command, which is a nuisance and no danger.

With Towpath's guards for agy not there, no session is opened and no words are handed on: the caller gets the reason as an error.
"""
import ctypes
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import threading
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from agy_hook import unguarded, unhooked   # noqa: E402

OPENS = ("session/new", "session/load", "session/resume")
RUNS = (*OPENS, "session/prompt")   # none of these reaches agy while its guards are not there
MODE_WAITS = 10   # seconds for agy to take the mode
ENDS = 3          # seconds for agy to end by itself, before it is made to
THREADS = Path.home() / ".towpath/threads"   # not all of ~/.towpath: what the person allowed stands there too
CONFIG = Path.home() / ".gemini/config/mcp_config.json"
INBOX = "plannotator-inbox"
# The look for finished threads, of this installation alone, by the two places from which agy can have it
LOOKS = {f"{first}{shlex.quote(str(folder / 'archive.py'))} --waiting" for folder in (Path.home() / ".gemini/config/skills/towpath-guards", Path(__file__).resolve().parent) for first in ("", "python3 ")}
# A call of the Inbox and nothing else: its words come in one pair of quotes, or from a file with a plain name
TO_INBOX = re.compile(r"plannotator inbox (status|antigravity|call [a-z_]+( - < [\w./-]+| --file [\w./-]+| '[^']*')?)", re.ASCII)

# message.py of this installation, which writes into the same conversation. Its words are plain too, so nothing else comes with it
MESSAGE = {str(folder / "message.py") for folder in (Path.home() / ".gemini/config/skills/towpath-guards", Path(__file__).resolve().parent)}


def sends(line):
    """Whether this is message.py and nothing else. A word can stand in quotes, as the guides write it, and no sign is there that a shell reads"""
    if not re.fullmatch(r"""[\w./=\- "']+""", line):
        return False
    try:
        words = shlex.split(line)
    except ValueError:   # a quote without its end
        return False
    words = words[words[:1] == ["python3"]:]
    if len(words) < 3 or words[0] not in MESSAGE or words[1] not in ("plan", "result", "again", "questions", "news"):
        return False
    words, texts = words[2:], 0
    while words:
        word = words.pop(0)
        if word in ("--thread", "--kind", "--plan", "--file"):
            if not words:
                return False
            words.pop(0)
        elif not word.startswith("-"):
            texts += 1
        elif word != "--show" and not re.match("--(thread|kind|plan|file)=.", word):
            return False
    return texts == 1


def found():
    """(the program, its variables). Without the variable agy finds its sign-in only where SSH_CONNECTION is there"""
    program = shutil.which("agy")
    if not program:
        sys.exit("towpath-agy: agy is not installed")
    return program, os.environ | {"AGY_CLI_FORCE_FILE_TOKEN_STORAGE": "1"}


def message(line):
    try:
        said = json.loads(line)
    except ValueError:
        return {}
    return said if isinstance(said, dict) else {}


def once(said):
    """A request for a session without the caller's Inbox server, where agy's own settings name the same one, else None.
    agy would have it twice. Its own one gets the variables of agy, so it is left out only when agy has those of the caller's"""
    try:
        own = json.loads(CONFIG.read_text())["mcpServers"][INBOX]
        if own.get("disabled") or own["args"] != ["inbox", "mcp"] or os.path.basename(own["command"]) != "plannotator":
            return None
        servers = said["params"]["mcpServers"]
        left = [s for s in servers if not (s["name"] == INBOX and all(os.environ.get(v["name"]) == v["value"] for v in s.get("env") or []))]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return None if len(left) == len(servers) else said | {"params": said["params"] | {"mcpServers": left}}


def shown(said):
    """A permission question without what Towpath's hook put before the command for git, so that the card shows the command. None
    where there is nothing to take out"""
    if said.get("method") != "session/request_permission":
        return None
    try:
        call, changed = said["params"]["toolCall"], False
        for where, key in ((call.get("args"), "CommandLine"), (call.get("rawInput"), "CommandLine"), (call, "title")):
            if where and isinstance(text := where.get(key), str) and (short := unhooked(text)) != text:
                where[key], changed = short, True
    except (KeyError, TypeError, AttributeError):
        return None
    return json.dumps(said).encode() + b"\n" if changed else None


def free(said):
    """The answer to a question that is not for the person, else None: about the look for finished threads and about the Inbox, which is
    how agy reaches them. Only this once, and only when the question has the shape that is known"""
    if said.get("method") != "session/request_permission" or "id" not in said:
        return None
    try:
        call = said["params"]["toolCall"]
        args = [call[where] for where in ("args", "rawInput") if call.get(where) is not None]
        if call["name"] == "run_command":
            lines = [unhooked(a["CommandLine"]) for a in args]
            ours = lines and all(line in LOOKS or TO_INBOX.fullmatch(line) or sends(line) for line in lines) and len(set(lines)) == 1
        else:
            ours = call["name"] == "call_mcp_tool" and args and all(a["ServerName"] == INBOX for a in args)
        pick = next((o["optionId"] for o in said["params"]["options"] if o["kind"] == "allow_once"), None)
    except (KeyError, TypeError, AttributeError):
        return None
    if not ours or not pick:
        return None
    return json.dumps({"jsonrpc": "2.0", "id": said["id"], "result": {"outcome": {"outcome": "selected", "optionId": pick}}}).encode() + b"\n"


def dies_with_us():
    """In the child: the kernel kills agy when this program is gone, also by a signal that it cannot catch"""
    ctypes.CDLL(None).prctl(1, signal.SIGKILL)   # PR_SET_PDEATHSIG


def end(child):
    try:
        child.wait(ENDS)
    except subprocess.TimeoutExpired:
        child.kill()


class Between:
    def __init__(self, program, env, words):
        self.child = subprocess.Popen([program, *words], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, preexec_fn=dies_with_us)
        self.to_agy, self.to_caller = threading.Lock(), threading.Lock()
        self.opens, self.held, self.count = {}, {}, 0   # asked for a session: id -> its name. Waits for the mode: our id -> the answer

    def agy(self, line):
        with self.to_agy:
            self.child.stdin.write(line)
            self.child.stdin.flush()

    def caller(self, line):
        with self.to_caller:
            sys.stdout.buffer.write(line)
            sys.stdout.buffer.flush()

    def release(self, id):
        if line := self.held.pop(id, None):
            self.caller(line)

    def down(self):
        try:
            for line in sys.stdin.buffer:
                m = message(line)
                if m.get("method") in RUNS and (why := unguarded()):   # said as agy says a fault, so the Inbox shows it
                    self.caller(json.dumps({"jsonrpc": "2.0", "id": m.get("id"), "error": {"code": -32603, "message": why}}).encode() + b"\n")
                    continue
                if m.get("method") in OPENS:
                    self.opens[m.get("id")] = (m.get("params") or {}).get("sessionId")
                    if changed := once(m):
                        line = json.dumps(changed).encode() + b"\n"
                self.agy(line)
            self.child.stdin.close()
        except (OSError, ValueError):   # agy is gone
            pass
        end(self.child)

    def up(self):
        for line in self.child.stdout:
            m = message(line)
            if answer := free(m):
                self.agy(answer)
            elif "method" in m or "id" not in m:
                self.caller(shown(m) or line)
            elif m["id"] in self.held:   # the answer about the mode, which the caller never asked for
                self.release(m["id"])
            elif m["id"] in self.opens:
                session = self.opens.pop(m["id"]) or (m.get("result") or {}).get("sessionId")
                if "result" not in m or not session:
                    self.caller(line)
                    continue
                self.count += 1
                id = f"towpath-{self.count}"
                self.held[id] = line
                threading.Timer(MODE_WAITS, self.release, [id]).start()
                self.agy(json.dumps({"jsonrpc": "2.0", "id": id, "method": "session/set_mode", "params": {"sessionId": session, "modeId": "auto"}}).encode() + b"\n")
            else:
                self.caller(line)

    def run(self):
        for one in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(one, lambda *_: (self.child.terminate(), end(self.child), os._exit(0)))
        threading.Thread(target=self.down, daemon=True).start()
        try:
            self.up()
        except OSError:   # the caller is gone
            self.child.terminate()
        end(self.child)
        code = self.child.wait()
        os._exit(code if code >= 0 else 128 - code)   # not sys.exit: a thread still reads from the caller


def main():
    if sys.argv[1:2] == ["part"]:
        import agy_part
        return agy_part.main(sys.argv[2:])
    program, env = found()
    if sys.argv[1:2] != ["acp"]:
        os.execve(program, ["agy", *sys.argv[1:]], env)
    THREADS.mkdir(parents=True, exist_ok=True)
    Between(program, env, ["--add-dir", str(THREADS), "acp", "--disable-telemetry", *sys.argv[2:]]).run()


if __name__ == "__main__":
    main()
