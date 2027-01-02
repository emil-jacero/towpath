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
    elif method == "session/prompt" and "asks" in params:   # each of these questions in turn, and what came back for it
        for n, asked in enumerate(params["asks"], 100):
            say({"id": n, "method": "session/request_permission", "params": asked})
            with open(at / "answers", "a") as f:
                f.write(json.dumps(heard()) + "\n")
        say({"id": id, "result": {"stopReason": "end_turn"}})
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
        subprocess.run([repo / "installer/guides", "--agy", self.at / ".gemini/config/skills"], env=env, check=True, capture_output=True)   # where agy reads them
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

    def questions(self, id, *asks):
        """A prompt in which agy asks these. For each: whether the caller heard of it, and what agy got as answer. The caller says no"""
        before, seen = len(self.answers()), []
        self.send({"id": id, "method": "session/prompt", "params": {"sessionId": "made-by-agy", "asks": asks}})
        while (m := self.read()).get("id") != id or "method" in m:
            if m.get("method") == "session/request_permission":
                seen.append(m["id"])
                self.send({"id": m["id"], "result": {"outcome": {"outcome": "selected", "optionId": "o-no"}}})
        got = self.answers()[before:]
        assert [a.get("id") for a in got] == [*range(100, 100 + len(asks))] and all(a.get("jsonrpc") == "2.0" for a in got), f"agy did not get one answer for each question: {got}"
        return [(n in seen, a.get("result", {}).get("outcome")) for n, a in enumerate(got, 100)]

    def answers(self):
        return [json.loads(l) for l in (self.at / "answers").read_text().splitlines()] if (self.at / "answers").exists() else []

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


OPTIONS = [{"optionId": "o-always", "name": "Always", "kind": "allow_always"}, {"optionId": "o-yes", "name": "Allow", "kind": "allow_once"}, {"optionId": "o-no", "name": "Deny", "kind": "reject_once"}]
BY_ITSELF, BY_CALLER = (False, {"outcome": "selected", "optionId": "o-yes"}), (True, {"outcome": "selected", "optionId": "o-no"})


def about(line, options=OPTIONS, **call):
    """The question about a command, as agy 1.6.4 puts it"""
    args = {"CommandLine": line, "WaitMsBeforeAsync": 5000, "toolSummary": "Look which finished threads wait"}
    return {"sessionId": "made-by-agy", "options": options, "toolCall": {"toolCallId": "call_1", "name": "run_command", "args": args, "status": "pending", "kind": "execute", "title": line, "rawInput": args} | call}


def look_for_finished(c):
    """The two ways to call `archive.py --waiting` of this installation: where agy has the guides, and beside this program"""
    return [f"{first}{folder}/towpath-guards/archive.py --waiting" for folder in (c.at / ".gemini/config/skills", PROGRAM.parent.parent) for first in ("", "python3 ")]


def finished_threads(c):
    """The look for finished threads, with which each thread begins, runs without a question to the person: this once each time, also with
    what Towpath's hook puts in front and outside the sandbox. The question after it reaches the caller"""
    c.ask(1, "session/new", cwd=str(c.at))
    hook = f". {c.at}/.towpath/sessions-git-env-0.sh; "
    lines = [before + line for line in look_for_finished(c) for before in ("", hook)]
    got = dict(zip(lines, c.questions(2, *map(about, lines))))
    assert not (asked := [line for line, is_ in got.items() if is_ != BY_ITSELF]), f"the person is asked, or agy may not run it, {len(asked)} of {len(got)}: {asked}"
    ours = about(lines[1])
    outside = {"CommandLine": lines[1], "BypassSandbox": True, "Cwd": str(c.at)}
    got = c.questions(3, ours, about("git push origin HEAD:main"), about(lines[1], args=outside, rawInput=outside), about(lines[1], options=OPTIONS[::-1]))
    assert got == [BY_ITSELF, BY_CALLER, BY_ITSELF, BY_ITSELF], got


def the_inbox(c):
    """To write to the person and to read there needs no question either, by the tool or by the command, and nothing else comes with it"""
    c.ask(1, "session/new", cwd=str(c.at))
    hook = f". {c.at}/.towpath/sessions-git-env-0.sh; "
    lines = ["plannotator inbox status", hook + "plannotator inbox antigravity", f"plannotator inbox call send_message - < {c.at}/a.json", "plannotator inbox call read_thread '{\"thread_id\": \"msg_1; rm x\"}'",
             f"plannotator inbox call send_message --file {c.at}/a.json"]
    tool = {"ServerName": "plannotator-inbox", "ToolName": "send_message", "Arguments": {}}
    got = c.questions(2, *map(about, lines), about("Send", name="call_mcp_tool", args=tool, rawInput=tool))
    assert got == [BY_ITSELF] * 6, got
    for folder in (f"{c.at}/.gemini/config/skills/towpath-guards", PROGRAM.parent):
        ours = f"{folder}/message.py"
        good = [f"{ours} result --thread swap {c.at}/a.md", f"{hook}python3 {ours} plan --thread swap --plan {c.at}/b.md --file x.png --show a.md", f"{ours} news a.md --thread swap",
                f'"{ours}" result --thread swap "{c.at}/my words.md"', f"python3 '{ours}' news --thread=swap --file 'x.png' a.md"]
        got = dict(zip(good, c.questions(4, *map(about, good))))
        assert not (wrong := [line for line, is_ in got.items() if is_ != BY_ITSELF]), wrong
        bad = [f"{ours} news --thread swap a.md; rm x", f"{ours} news --thread swap a.md\nrm x", f"{ours} news --thread swap $(rm x)", f"{ours} news --thread swap 'a.md' rm", f"{ours} --help", f"{ours} ship --thread swap a.md", f'"{ours}" news --thread swap "$(rm x)"', f'"{ours}" news --thread swap "`rm x`"', f'"{ours}" news --thread swap "a.md', f"{ours} news --thread swap a.md b.md", f"{ours} news --thread",
               f"{ours} news --thread swap a.md --other", f"{ours} news --thread swap a.md & rm x", f"{ours} news --thread swap $HOME/a.md", f"python3 python3 {ours} news a.md", f"{ours} news --thread swap a.md > /x",
               f"{c.at}/message.py news --thread swap a.md", f"message.py news --thread swap a.md", f"X=1 {ours} news --thread swap a.md", f"{folder}/real_lines.py news --thread swap a.md"]
        got = dict(zip(bad, c.questions(5, *map(about, bad))))
        assert not (wrong := [line for line, is_ in got.items() if is_ != BY_CALLER]), wrong
    others = ["plannotator inbox", "plannotator inbox agents stop x", "plannotator inbox status; rm x", "plannotator inbox call send_message - < a.json; rm x", "plannotator inbox call send_message - < $(rm x)",
              "plannotator inbox call x '{}' '$(rm x)'", "plannotator inbox call x --file a.json; rm x", "plannotator inbox call x --file $(rm x)", "plannotator inbox call x --file a.json b", "plannotator inbox call x \"$(rm x)\"", "plannotator inbox call x '{}'\"$(rm x)\"", "plannotator inbox call x '{}'\nrm x", "./plannotator inbox status", "plannotator --end-container"]
    got = dict(zip(others, c.questions(3, *map(about, others))))
    assert not (wrong := [line for line, is_ in got.items() if is_ != BY_CALLER]), wrong


def other_questions(c):
    """Every other question reaches the caller, and agy gets the caller's answer: more in the same line, other words for archive.py, another
    archive.py, another tool, a question in a shape that is not known, and one with no way to allow it once"""
    c.ask(1, "session/new", cwd=str(c.at))
    ours, python, *_ = look_for_finished(c)
    at, hook = ours.removesuffix(" --waiting"), f". {c.at}/.towpath/sessions-git-env-0.sh; "
    lines = [f"{ours}; rm x", f"{ours} && rm x", f"rm x; {ours}", f"{ours} | sh", f"{ours} > {c.at}/x", f"{ours} &", f"{ours}\nrm x", f"{ours} $(rm x)", f"{ours} `rm x`",
             at, f"{ours} --row", f"{ours} --thread other --archive yes", f"{at} --thread other --messages msg_1 --archive yes", f"{at} --waiting-", f"{at} --stop-own-agent a b c d",
             f"{c.at}/towpath-guards/archive.py --waiting", f"{c.at}/.gemini/config/skills/../../../towpath-guards/archive.py --waiting", "archive.py --waiting", "./towpath-guards/archive.py --waiting",
             f"PYTHONPATH={c.at} {ours}", f"{c.at}/python3 {ours}", f"python3 -i {ours}", f"python3 -c {ours}", f"sh {ours}", f"echo {ours}",
             f". {c.at}/other.sh; {ours}", f"{hook}{hook}rm x; {ours}", f"{hook}rm x", python.replace("archive.py", "parts.py"), ours.replace("archive.py", "repo.py"), ""]
    got = dict(zip(lines, c.questions(2, *map(about, lines))))
    assert not (wrong := {line: is_ for line, is_ in got.items() if is_ != BY_CALLER}), "not left to the caller: " + json.dumps(wrong, indent=1)
    args, rm = {"CommandLine": ours}, {"CommandLine": "rm x"}
    strange = {"typed into a running shell": about(ours, name="manage_task", args={"Action": "send_input", "Input": ours}, rawInput={"Action": "send_input", "Input": ours}),
               "a tool of a server": about(ours, name="call_mcp_tool", args={"ServerName": "x", "ToolName": "y"}, rawInput={"ServerName": "x", "ToolName": "y"}), "a file of that name": about(ours, name="write_file", args={"TargetFile": at}, rawInput={"TargetFile": at}),
               "only the title says it": about(ours, args=rm, rawInput=rm), "two commands": about(ours, rawInput=rm), "the other way round": about(ours, args=rm), "no arguments": about(ours, args=None, rawInput=None),
               "arguments as a list": about(ours, args=[ours], rawInput=[ours]), "a command as a list": about(ours, args={"CommandLine": [ours]}, rawInput={"CommandLine": [ours]}),
               "no tool": {"options": OPTIONS}, "a tool as text": {"toolCall": ours, "options": OPTIONS},
               "no Allow once": about(ours, options=[OPTIONS[0], OPTIONS[2]]), "nothing to choose": about(ours, options=[]), "no options": about(ours, options=None), "options as text": about(ours, options="allow_once")}
    got = dict(zip(strange, c.questions(3, *strange.values())))
    assert not (wrong := {what: is_ for what, is_ in got.items() if is_ != BY_CALLER}), "not left to the caller: " + json.dumps(wrong, indent=1)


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
    for n, name in ((5, "agy-hook"), (50, "forgejo.py")):   # the second one is needed by the guard of a push
        (c.at / "claude/skills/towpath-guards" / name).rename(c.at / "gone")
        refused(n, "session/new")
        assert [json.loads(l)["method"] for l in c.heard()] == ["initialize"], c.heard()
        (c.at / "gone").rename(c.at / "claude/skills/towpath-guards" / name)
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


CHECKS = [(no_guards, {}), (one_inbox_server, {}), (card_shows_the_command, {}), (finished_threads, {}), (the_inbox, {}), (other_questions, {}), (a_new_session, {}), (a_loaded_session, {}), (a_resumed_session, {}), (mode_refused, {"how": "refuses"}), (no_session, {"how": "no-session"}),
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
