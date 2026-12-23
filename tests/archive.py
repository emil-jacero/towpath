#!/usr/bin/env python3
"""Tries what becomes of a thread at its end.   python3 tests/archive.py

Everything lies in a throwaway home: made-up sessions, a thread, and a small program in place of Plannotator that keeps one
conversation in a file. That the real one answers in this way is tried by the check `archived` of tests/container.py.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAMS = REPO / "guides/towpath-guards"
MINE, OTHER, OLD = "11111111-aaaa", "22222222-bbbb", "33333333-cccc"
INBOX = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
at = Path(os.environ["HOME"]) / "inbox.json"
words = [w for w in sys.argv[2:] if w not in ("--json", "--all")]
d = json.loads(at.read_text())
with open(at.with_name("calls"), "a") as f:
    f.write(" ".join(words) + "\\n")
if d.get("broken") in words:
    sys.exit("not_found: it does not work today")
if words[:2] == ["call", "read_thread"]:
    print(json.dumps({"thread": {"thread_id": "msg_1", "messages": d["messages"][d.get("lacks", 0):]}, "url": "x"}))
elif words[:2] == ["threads", "show"]:
    seen = [{"id": m["id"]} for m in d["messages"] if not m.get("hidden")]
    print(json.dumps({"thread": {"id": "msg_1", "name": d["name"], "state": d["state"], "unread": d["unread"], "questions": d["questions"], "action_items": 0, "picked": 0}, "messages": seen, "total": len(seen), "next": None}))
elif words[:2] == ["threads", "archive"]:
    d["state"] = "archived"; at.write_text(json.dumps(d)); print('{"ok": true}')
elif words[:2] == ["files", "list"]:
    print(json.dumps({"files": [{"id": "att_1", "name": "plan.md", "missing": False}, {"id": "att_2", "name": "gone.png", "missing": True}]}))
elif words[:2] == ["files", "save"]:
    (Path(words[words.index("--to") + 1]) / "plan.md").write_text("the plan"); print('{"saved": [{"id": "att_1"}]}')
else:
    sys.exit("bad usage: " + " ".join(words))
'''


class Home:
    def __init__(self, at, **inbox):
        self.at, self.thread, self.saved = at, at / ".towpath/threads/laundry/swap", at / ".towpath/threads/laundry/swap/saved"
        self.sessions, self.claude, self.project = at / ".towpath/sessions", at / ".claude/projects/-laundry", at / "laundry"
        for folder in (self.thread, self.sessions, self.claude, self.project, at / "bin", at / ".towpath/threads/laundry/other"):
            folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", self.project], check=True)
        (at / "bin/plannotator").write_text(INBOX)
        (at / "bin/plannotator").chmod(0o755)
        self.inbox(name="swap", state="quiet", unread=False, questions=0, messages=[
            {"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": MINE}, "body": "a plan"},
            {"id": "m2", "author": {"kind": "person", "host": None, "session": None}, "body": "yes"},
            {"id": "m3", "author": {"kind": "person"}, "hidden": True, "body": "a note"}], **inbox)
        self.session(MINE, "swap", "one\ntwo\n")
        self.session(OTHER, "other", "of another thread\n")

    def inbox(self, **new):
        file = self.at / "inbox.json"
        file.write_text(json.dumps((json.loads(file.read_text()) if file.exists() else {}) | new))

    def session(self, name, thread, text):
        (self.claude / name / "subagents").mkdir(parents=True, exist_ok=True)
        (self.claude / f"{name}.jsonl").write_text(text)
        (self.claude / name / "subagents/agent-1.jsonl").write_text("helper of " + text)
        if thread:
            (self.sessions / name).write_text(f"{self.thread.with_name(thread)}\t{self.project}\n")

    def run(self, *words, program="archive.py"):
        env = {"HOME": str(self.at), "PATH": f"{self.at / 'bin'}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null"}
        done = subprocess.run([PROGRAMS / program, *words], cwd=self.project, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def end(self, *more, messages="msg_1"):
        return self.run("--thread", "swap", *(["--messages", messages] if messages else []), *more)

    def state(self):
        return json.loads((self.at / "inbox.json").read_text())["state"]

    def marks(self):
        return sorted(p.name for p in (self.at / ".towpath/to-archive").glob("*"))

    def all_there(self):
        """Whether each file of the session stands in the folder as it is at Claude Code"""
        return all((self.saved / p.relative_to(self.claude)).read_bytes() == p.read_bytes() for p in self.claude.rglob("*") if p.is_file() and MINE in str(p))

    def left(self):
        return [str(p) for p in self.saved.rglob(".*")]


def without(h):
    """archive = ask or no: everything is copied, and the conversation stays"""
    code, out = h.end()
    assert not code and h.state() == "quiet" and h.all_there() and not h.marks(), out
    assert len(json.loads((h.saved / "messages.json").read_text())["thread"]["messages"]) == 3, out
    assert (h.saved / "files/plan.md").read_text() == "the plan" and "gone.png" in out, out
    assert not (h.saved / f"{OTHER}.jsonl").exists(), "the session of another thread was copied"
    code, out = h.end("--archive")   # the answer to the question was yes
    assert not code and h.state() == "archived", out


def at_once(h):
    """archive = yes: copied and archived in one go, and once more changes nothing"""
    code, out = h.end("--archive")
    assert not code and h.state() == "archived" and h.all_there(), out
    before = {p: p.stat().st_size for p in h.saved.rglob("*")}
    code, out = h.end("--archive")
    assert not code and "archived already" in out and before == {p: p.stat().st_size for p in h.saved.rglob("*")}, out


def unread(h):
    """Something unread: it stays, and goes when it was read, from whatever thread"""
    h.inbox(unread=True)
    code, out = h.end("--archive")
    assert not code and h.state() == "quiet" and h.marks() == ["msg_1.json"] and "unread" in out, out
    code, out = h.run("--waiting")
    assert not code and h.state() == "quiet" and h.marks() and not out, out
    h.inbox(unread=False)
    code, out = h.run("--thread", "other")
    assert not code and h.state() == "archived" and not h.marks() and "swap" in out, out


def written(h):
    """A new message after the copies: the conversation stays, because the copy lacks it"""
    h.inbox(unread=True)
    h.end("--archive")
    d = json.loads((h.at / "inbox.json").read_text())
    h.inbox(unread=False, messages=[*d["messages"], {"id": "m4", "author": {"kind": "person"}, "body": "one more thing"}])
    code, out = h.run("--waiting")
    assert h.state() == "quiet" and not h.marks() and "a message came" in out, out
    code, out = h.end("--archive")
    assert not code and h.state() == "archived" and "m4" in (h.saved / "messages.json").read_text(), out


def question(h):
    """An open question keeps it in the list"""
    h.inbox(questions=1)
    code, out = h.end("--archive")
    assert not code and h.state() == "quiet" and h.marks() and "open question" in out, out


def failed(h):
    """A session cannot be copied: named, the conversation stays, the rest is copied, and the next run mends it"""
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = h.end("--archive")
    assert code and "NOT COPIED" in out and h.state() == "quiet" and not h.marks(), out
    assert (h.saved / MINE / "subagents/agent-1.jsonl").exists() and (h.saved / "messages.json").exists() and not h.left(), out
    main.chmod(0o600)
    code, out = h.end("--archive")
    assert not code and h.state() == "archived" and h.all_there(), out


def no_space(h):
    """The folder cannot be written: nothing is archived"""
    h.saved.write_text("in the way")
    code, out = h.end("--archive")
    assert code and "NOT COPIED" in out and h.state() == "quiet", out


def no_mark(h):
    """The mark for later cannot be written: it says so, and the conversation stays"""
    h.inbox(unread=True)
    (h.at / ".towpath/to-archive").write_text("in the way")
    code, out = h.end("--archive")
    assert code and "could not be read or written" in out and "Traceback" not in out and h.state() == "quiet", out


def inbox_fails(h):
    """The Inbox does not answer, answers with too little, or cannot save the files: the sessions are copied, and nothing is archived"""
    for broken in ({"broken": "read_thread"}, {"broken": "show"}, {"broken": "save"}, {"broken": None, "lacks": 1}):
        h.inbox(**broken)
        code, out = h.end("--archive")
        assert code and "NOT COPIED" in out and h.state() == "quiet" and h.all_there() and not h.left(), (broken, out)
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho nonsense\n")
    code, out = h.end("--archive")
    assert code and "NOT COPIED" in out and h.all_there(), out


def no_inbox(h):
    """Without a conversation, the sessions are copied all the same"""
    code, out = h.end(messages=None)
    assert not code and h.all_there() and not (h.at / "calls").exists(), out
    code, out = h.end("--archive", messages=None)
    assert code and "archive.py --thread" in out, out


def grown(h):
    """The session goes on after the first copy, and Claude Code deletes it after the second"""
    h.end()
    h.session(MINE, "swap", "one\ntwo\nthree\n")
    h.end()
    assert h.all_there() and not list(h.saved.glob("*earlier*"))
    (h.claude / f"{MINE}.jsonl").write_text("shorter\n")
    h.end()
    assert (h.saved / f"{MINE}.earlier-1.jsonl").read_text() == "one\ntwo\nthree\n" and h.all_there()
    shutil.rmtree(h.claude)
    code, out = h.end("--archive")
    assert not code and "The earlier copy stays" in out and (h.saved / f"{MINE}.jsonl").exists() and h.state() == "archived", out


def not_noted(h):
    """A thread from before the notes: the sessions that wrote in the conversation are copied"""
    (h.sessions / MINE).write_text("")
    code, out = h.end()
    assert not code and h.all_there(), out
    h.session(OLD, "swap", "")
    shutil.rmtree(h.claude / OLD)
    (h.claude / f"{OLD}.jsonl").unlink()
    code, out = h.end()
    assert not code and "There is no copy of it" in out, out


def wrong_one(h):
    """The conversation of another thread is left alone"""
    h.inbox(name="another", messages=[{"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": OTHER}, "body": "x"}])
    code, out = h.end("--archive")
    assert code and "Nothing was done" in out and h.state() == "quiet" and not h.saved.exists(), out
    code, out = h.run("--thread", "nobody")
    assert code and "there is no folder" in out, out


def values(h):
    """What the person allowed ends too, and moves into the folder"""
    assert not h.run("override", "--thread", "swap", "autonomy=full", program="repo.py")[0]
    record = h.at / ".towpath/allowed/laundry/swap.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"thread": "laundry/swap", "values": {"default": {"autonomy": "full"}}, "pressed": [{"at": "now"}]}))
    code, out = h.end()
    assert not code and not record.exists() and (h.saved / "allowed.json").exists() and (h.saved / "thread.toml").exists(), out


def two_folders(h):
    """A session that went on in another folder is copied from both"""
    there = h.claude.with_name("-laundry-worktree")
    there.mkdir()
    (there / f"{MINE}.jsonl").write_text("in a worktree\n")
    code, out = h.end()
    assert not code and {p.read_text() for p in h.saved.glob("*.jsonl")} == {"one\ntwo\n", "in a worktree\n"}, out


CHECKS = [without, at_once, unread, written, question, failed, no_space, no_mark, inbox_fails, no_inbox, grown, not_noted, wrong_one, values, two_folders]


def judge(check, top):
    originals = lambda h: {p: p.read_bytes() for p in (h.at / ".claude").rglob("*") if p.is_file() and OTHER in str(p)}
    try:
        home = Home(top / check.__name__)
        before = originals(home)
        check(home)
        assert check is grown or before == originals(home), "a file of another thread changed"
    except Exception as e:  # noqa: BLE001  a failed check must not stop the others
        return f"FAIL {check.__name__}: {check.__doc__}\n     {type(e).__name__}: {str(e)[:900]}"


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    wrong = [w for w in pool.map(lambda c: judge(c, Path(temp).resolve()), CHECKS) if w]
print("\n".join(wrong) or f"All right: {len(CHECKS)} ends of a thread. What could be copied was, what could not was named, and no conversation left the list too early")
sys.exit(bool(wrong))
