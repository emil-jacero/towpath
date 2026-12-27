#!/usr/bin/env python3
"""Tries `towpath-agy`, the program in the middle, between a caller that talks as Plannotator does and a stand-in for `agy`.

  python3 tests/agy.py

Needs no agy, no account and no network. What agy itself does with what it gets, such as its cards, is not tried here.
"""
import json
import os
import queue
import signal
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PROGRAM = Path(__file__).resolve().parent.parent / "guides/towpath-guards/agy.py"

# `acp`: answers as agy does, and writes down all that it gets and says. Anything else: writes down its words, and ends with 7.
STAND_IN = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
at, how = Path(os.environ["STAND"]), os.environ.get("HOW", "").split()
(at / "started").write_text(json.dumps({"pid": os.getpid(), "argv": sys.argv[1:], "cwd": os.getcwd(), "file_tokens": os.environ.get("AGY_CLI_FORCE_FILE_TOKEN_STORAGE"), "kept": os.environ.get("KEPT")}))
if "acp" not in sys.argv[1:4]:
    print("got " + sys.stdin.readline().strip(), flush=True)
    sys.exit(7)


def say(m, caller=True):
    """`said` keeps what is meant for the caller, which the answer to set_mode is not"""
    line = json.dumps({"jsonrpc": "2.0"} | m, ensure_ascii=False)
    if caller:
        with open(at / "said", "a") as f:
            f.write(line + "\n")
    print(line, flush=True)


def heard():
    line = sys.stdin.readline()
    if line:
        with open(at / "heard", "a") as f:
            f.write(line)
    return json.loads(line) if line else None


while m := heard():
    method, id, params = m.get("method"), m.get("id"), m.get("params") or {}
    if method == "initialize":
        say({"id": id, "result": {"protocolVersion": 1}})
    elif method in ("session/new", "session/load", "session/resume"):
        if "no-session" in how:
            say({"id": id, "error": {"code": -32000, "message": "not signed in"}})
            continue
        if method != "session/new":
            say({"method": "session/update", "params": {"sessionId": params["sessionId"], "update": {"sessionUpdate": "user_message_chunk"}}})
        say({"id": id, "result": {"sessionId": "made-by-agy"} if method == "session/new" else {}})
    elif method == "session/set_mode":
        time.sleep(0.7)
        (at / "mode-answered").touch()
        say({"id": id, "error": {"code": -32602, "message": "unknown mode"}} if "refuses" in how else {"id": id, "result": {}}, caller=False)
    elif method == "session/prompt":
        say({"method": "session/update", "params": {"update": {"text": "héllo  ⟨x⟩"}}})
        call = {"title": "rm x"}
        if "hooked" in json.dumps(params):
            sys.path.insert(0, os.environ["GUARDS"])
            from agy_hook import prefix
            import shlex
            put = prefix() + "rm x"
            call = {"title": put, "args": {"CommandLine": put}}
        say({"id": 0, "method": "session/request_permission", "params": {"toolCall": call, "options": [{"optionId": "no", "kind": "reject_once"}]}})
        heard()
        say({"id": id, "result": {"stopReason": "end_turn"}})
    elif method == "test/die":
        sys.exit(3)
if "stays" in how:   # does not end by itself when nobody talks to it
    time.sleep(60)
'''


def until(what, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        if found := what():
            return found
        time.sleep(0.05)
    return None


def lives(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


class Caller:
    """Plannotator's side: one program in the middle, with its own stand-in"""

    def __init__(self, top, name, *words, how=""):
        self.at = top / name
        (self.at / "bin").mkdir(parents=True)
        (self.at / "bin/agy").write_text(STAND_IN)
        (self.at / "bin/agy").chmod(0o755)
        env = {"PATH": f"{self.at}/bin:{os.environ['PATH']}", "HOME": str(self.at), "LANG": "C.UTF-8", "STAND": str(self.at), "HOW": how, "KEPT": "as it was", "GUARDS": str(PROGRAM.parent), "PYTHONDONTWRITEBYTECODE": "1"}
        env["CLAUDE_CONFIG_DIR"] = str(self.at / "claude")
        repo = PROGRAM.parent.parent.parent
        subprocess.run([repo / "installer/guides", self.at / "claude/skills"], env=env, check=True, capture_output=True)
        subprocess.run([repo / "installer/settings", self.at / ".gemini/config/hooks.json", "agy", "put", self.at / "claude/skills/towpath-guards"], env=env, check=True)
        self.process = subprocess.Popen([str(PROGRAM), *(words or ["acp"])], cwd=self.at, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.sent, self.got, self.lines = [], [], queue.Queue()
        threading.Thread(target=lambda: [self.lines.put(l.decode()) for l in self.process.stdout], daemon=True).start()

    def send(self, message):
        line = json.dumps({"jsonrpc": "2.0"} | message, ensure_ascii=False, separators=(", ", " : ")) + "\n"   # its own spacing, which has to stay
        self.sent.append(line)
        try:
            self.process.stdin.write(line.encode())
            self.process.stdin.flush()
        except BrokenPipeError:
            raise AssertionError(f"the program ended with {self.process.wait()} while its caller still talked") from None

    def read(self):
        try:
            line = self.lines.get(timeout=5)
        except queue.Empty:
            raise AssertionError(f"nothing came back. Sent: {[l[:120] for l in self.sent]}, ended with {self.process.poll()}") from None
        self.got.append(line)
        return json.loads(line)

    def answer(self, id):
        """The answer to a request, and what came before it"""
        while True:
            m = self.read()
            if m.get("id") == id and "method" not in m:
                return m

    def ask(self, id, method, **params):
        self.send({"id": id, "method": method, "params": params})
        return self.answer(id)

    def heard(self):
        return (self.at / "heard").read_text().splitlines(True) if (self.at / "heard").exists() else []

    def modes(self):
        return [m["params"] for m in map(json.loads, self.heard()) if m.get("method") == "session/set_mode"]

    def only_the_mode_added(self):
        others = [l for l in self.heard() if json.loads(l).get("method") != "session/set_mode"]
        assert others == self.sent, f"agy did not get what was sent: {others} != {self.sent}"
        said = (self.at / "said").read_text().splitlines(True)
        assert self.got == said, f"the caller did not get what agy said: {self.got} != {said}"

    def started(self):
        assert until((self.at / "started").exists), f"agy was not started: ended with {self.process.poll()}"
        return until(lambda: (self.at / "started").read_text() and json.loads((self.at / "started").read_text()))

    def turn(self, id=2):
        """One prompt, with a permission question of agy in it, which the caller refuses"""
        self.send({"id": id, "method": "session/prompt", "params": {"prompt": [{"type": "text", "text": "do it"}]}})
        while (m := self.read()).get("method") != "session/request_permission":
            pass
        self.send({"id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": "no"}}})
        assert self.answer(id)["result"] == {"stopReason": "end_turn"}

    def end(self):
        if self.process.poll() is None:
            self.process.kill()
        if (self.at / "started").exists():
            try:
                os.kill(json.loads((self.at / "started").read_text())["pid"], signal.SIGKILL)
            except (OSError, ValueError):
                pass


# ---- the checks. Each says in its first line what holds when it passes.

def a_new_session(c):
    """A new session is put into auto mode before its caller hears of it, and every other line passes as it is"""
    c.ask(0, "initialize", protocolVersion=1)
    assert c.ask("new-1", "session/new", cwd=str(c.at), mcpServers=[])["result"] == {"sessionId": "made-by-agy"}
    assert (c.at / "mode-answered").exists(), "the caller heard of the session before agy had taken the mode"
    assert c.modes() == [{"sessionId": "made-by-agy", "modeId": "auto"}], c.modes()
    c.turn()
    c.only_the_mode_added()
    started = c.started()
    assert started["file_tokens"] == "1", "agy would not find its sign-in"
    assert started["cwd"] == str(c.at) and started["kept"] == "as it was" and started["argv"] == ["--add-dir", f"{c.at}/.towpath/threads", "acp", "--disable-telemetry"], started
    assert (c.at / ".towpath/threads").is_dir()


def gone_on(c, method):
    c.ask(0, "initialize", protocolVersion=1)
    c.ask(1, method, sessionId="from-before", cwd=str(c.at), mcpServers=[])
    assert (c.at / "mode-answered").exists(), f"the caller got the answer to {method} before agy had taken the mode"
    assert c.modes() == [{"sessionId": "from-before", "modeId": "auto"}], c.modes()
    c.turn()
    c.only_the_mode_added()


def a_loaded_session(c):
    """A session that is loaded again, as after Stop, is in auto mode again"""
    gone_on(c, "session/load")


def a_resumed_session(c):
    """A session that is resumed is in auto mode again"""
    gone_on(c, "session/resume")


def mode_refused(c):
    """When agy refuses the mode, the session goes on all the same, and the caller does not hear of the refusal"""
    assert c.ask(1, "session/new", cwd=str(c.at))["result"] == {"sessionId": "made-by-agy"}
    assert c.modes(), "the mode was never asked for"
    c.turn()
    c.only_the_mode_added()


def no_session(c):
    """When there is no session, such as with nobody signed in, the caller hears why and no mode is set"""
    assert c.ask(1, "session/new", cwd=str(c.at))["error"]["message"] == "not signed in"
    time.sleep(0.3)
    assert not c.modes()
    c.only_the_mode_added()


def a_long_line(c):
    """A line of two million letters passes whole"""
    c.ask(1, "session/new", cwd=str(c.at))
    c.send({"id": 2, "method": "session/prompt", "params": {"text": "x" * 2_000_000}})
    while c.read().get("method") != "session/request_permission":
        pass
    c.send({"id": 0, "result": {}})
    c.answer(2)
    c.only_the_mode_added()


def agy_ends(c):
    """When agy ends, the program ends too, although its caller still listens"""
    c.ask(0, "initialize")
    c.send({"method": "test/die"})
    assert until(lambda: c.process.poll() is not None), "the program still runs"


def caller_leaves(c):
    """When the caller closes its end, the program and agy end"""
    c.ask(1, "session/new", cwd=str(c.at))
    agy = c.started()["pid"]
    c.process.stdin.close()
    assert until(lambda: c.process.poll() is not None), "the program still runs"
    assert until(lambda: not lives(agy)), "agy still runs"


def stopped(c):
    """When the program is stopped, as Stop does in the Inbox, agy ends with it, also one that would not end by itself"""
    c.ask(1, "session/new", cwd=str(c.at))
    agy = c.started()["pid"]
    c.process.terminate()   # only this process gets the signal, as with a program that stays
    assert until(lambda: c.process.poll() is not None), "the program still runs"
    assert until(lambda: not lives(agy)), "agy still runs"


def other_words(c):
    """Called with anything else, it becomes agy: the same process, words, input, output and exit code"""
    c.process.stdin.write(b"typed\n")
    c.process.stdin.flush()
    assert c.process.wait(5) == 7, f"it ended with {c.process.returncode}, not as agy does"
    started = c.started()
    assert started["pid"] == c.process.pid, "agy is another process"
    assert started["argv"] == ["--conversation", "from before", "", "--mode", "auto"], started["argv"]
    assert c.lines.get(timeout=5) == "got typed\n"


def card_shows_the_command(c):
    """A permission question reaches the caller without what Towpath's hook put before the command for git"""
    c.ask(1, "session/new", cwd=str(c.at))
    c.send({"id": 2, "method": "session/prompt", "params": {"prompt": [{"type": "text", "text": "hooked"}]}})
    while (m := c.read()).get("method") != "session/request_permission":
        pass
    assert m["params"]["toolCall"]["title"] == "rm x" and m["params"]["toolCall"]["args"]["CommandLine"] == "rm x", m
    c.send({"id": m["id"], "result": {}})
    c.answer(2)


def no_guards(c):
    """With Towpath's guards for agy not there, no session is opened and agy gets no words, and the caller hears why"""
    c.ask(0, "initialize", protocolVersion=1)
    hooks = c.at / ".gemini/config/hooks.json"
    whole = hooks.read_text()

    def refused(id, method):
        said = c.ask(id, method, sessionId="from-before", cwd=str(c.at))
        assert "towpath install" in said.get("error", {}).get("message", "") and "\n" not in said["error"]["message"], (method, said)

    hooks.write_text("{}")
    for n, method in enumerate(("session/new", "session/load", "session/resume", "session/prompt"), 1):
        refused(n, method)
    hooks.write_text(whole)
    (c.at / "claude/skills/towpath-guards/agy-hook").rename(c.at / "gone")
    refused(5, "session/new")
    assert [json.loads(l)["method"] for l in c.heard()] == ["initialize"], c.heard()
    (c.at / "gone").rename(c.at / "claude/skills/towpath-guards/agy-hook")
    # All files are there and can be run, and yet nothing holds
    broken = {"an empty hook": ("agy-hook", ""), "a hook that does nothing": ("agy-hook", "#!/bin/sh\nexit 0\n"),
              "a hook that allows all": ("agy-hook", """#!/bin/sh\necho '{"decision":"allow"}'\n"""),
              "guards that let all through": ("leave-to-person.py", "#!/usr/bin/env python3\n"),
              "guards that fail": ("leave-to-person.py", "#!/usr/bin/env python3\nraise SystemExit(1)\n")}
    for n, (name, (file, text)) in enumerate(broken.items(), 6):
        path = c.at / "claude/skills/towpath-guards" / file
        good = path.read_text()
        path.write_text(text)
        refused(n, "session/prompt" if n % 2 else "session/new")
        path.write_text(good)
    assert [json.loads(l)["method"] for l in c.heard()] == ["initialize"], c.heard()
    assert c.ask(20, "session/new", cwd=str(c.at))["result"] == {"sessionId": "made-by-agy"}
    assert [p.name for p in (c.at / ".towpath").iterdir()] == ["threads"], "asking the hook left something behind"


def one_inbox_server(c):
    """Where agy's own settings name the Inbox server, the caller's copy of it is left out, so that agy does not have it twice.
    It stays when those settings name something else, have it switched off, or agy does not have the variables of the caller's copy"""
    config = c.at / ".gemini/config/mcp_config.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    own = {"command": "/somewhere/plannotator", "args": ["inbox", "mcp"]}
    other = {"name": "other", "command": "x", "args": [], "env": []}
    box = lambda value: {"name": "plannotator-inbox", "command": "/somewhere/plannotator", "args": ["inbox", "mcp"], "env": [{"name": "KEPT", "value": value}]}
    cases = [(own, "as it was", ["other"]), (own, "not agy's", ["plannotator-inbox", "other"]), (own | {"disabled": True}, "as it was", ["plannotator-inbox", "other"]),
             ({"command": "something-else", "args": []}, "as it was", ["plannotator-inbox", "other"]), (None, "as it was", ["plannotator-inbox", "other"])]
    for i, (entry, value, left) in enumerate(cases):
        config.write_text(json.dumps({"mcpServers": {"plannotator-inbox": entry} if entry else {}}))
        for method in ("session/new", "session/load"):
            c.ask(f"{method}-{i}", method, sessionId="from-before", cwd=str(c.at), mcpServers=[box(value), other])
            got = [m for m in map(json.loads, c.heard()) if m.get("id") == f"{method}-{i}"][0]["params"]
            assert [s["name"] for s in got["mcpServers"]] == left and got["cwd"] == str(c.at), (entry, value, got)


CHECKS = [(no_guards, {}), (one_inbox_server, {}), (card_shows_the_command, {}), (a_new_session, {}), (a_loaded_session, {}), (a_resumed_session, {}), (mode_refused, {"how": "refuses"}), (no_session, {"how": "no-session"}),
          (a_long_line, {}), (agy_ends, {}), (caller_leaves, {}), (stopped, {"how": "stays"}), (other_words, {})]


def judge(top, check, how):
    words = ("--conversation", "from before", "", "--mode", "auto") if check is other_words else ()
    caller = Caller(top, check.__name__, *words, **how)
    try:
        check(caller)
        return None
    except Exception as e:  # noqa: BLE001  a failed check must not stop the others
        return f"{check.__name__}: {check.__doc__}\n    {type(e).__name__}: {str(e)[:600]}"
    finally:
        caller.end()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(len(CHECKS)) as pool:
        wrong = [w for w in pool.map(lambda one: judge(Path(temp).resolve(), *one), CHECKS) if w]
    print("\n".join(wrong) or f"All right: {len(CHECKS)} checks of the program in the middle")
    sys.exit(bool(wrong))
