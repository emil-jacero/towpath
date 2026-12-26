#!/usr/bin/env python3
"""Tries what becomes of a thread at its end.   python3 tests/archive.py

Everything lies in a throwaway home: made-up sessions, a thread, and a small program in place of Plannotator that keeps one
conversation in a file. That the real one answers in this way is tried by the check `archived` of tests/container.py.
"""
import hashlib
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
AGENT = {"kind": "agent", "host": "claude-code", "session": MINE}
# A conversation of agy, one of another thread, and a helper of agy. The Inbox knows the agent by an id of its own (BOX), not by
# agy's conversation: only the message that started it names both, as a real Inbox kept it on 2026-12-26.
AGY, AGY_OTHER, AGY_HELPER = "dd470f13-aaaa", "ee581024-bbbb", "ff692135-cccc"
BOX, BOX_OTHER = "553dc51a-aaaa", "664ed62b-bbbb"
INBOX = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
at = Path(os.environ["HOME"]) / "inbox.json"
words = [w for w in sys.argv[2:] if w not in ("--json", "--all")]
d = json.loads(at.read_text())
with open(at.with_name("calls"), "a") as f:
    f.write(" ".join(words) + "\\n")
if signs := sorted(n for n in os.environ if n.startswith(("PLANNOTATOR_ANTIGRAVITY", "PLANNOTATOR_SESSION", "ANTIGRAVITY_", "CLAUDE_CODE_SESSION"))):
    at.with_name("as-the-agent").write_text(" ".join(signs))
if d.get("broken") in words:
    sys.exit("not_found: it does not work today")
if words[:2] == ["call", "read_thread"]:
    for m in d["messages"]:   # the real one notes each read, also one without a name, from the next answer on
        m |= {"read_by_agent": {"session": None}} if d.get("read") else {}
    at.write_text(json.dumps(json.loads(at.read_text()) | {"read": True}))
    print(json.dumps({"thread": {"thread_id": "msg_1", "messages": [m | ({"body": ""} if d.get("empty") else {}) for m in d["messages"][d.get("lacks", 0):]]}, "url": "x"}))
elif words[:2] == ["threads", "show"]:
    if d.get("shape"):
        print(json.dumps({"waiting_for": "laptop"})); sys.exit()
    seen = [m for m in d["messages"] if not m.get("hidden")]
    seen = [m | {"author": {"kind": "person"}} if m.get("by_program") else m for m in seen]   # so the window shows it
    print(json.dumps({"thread": {"id": "msg_1", "name": d["name"], "project": d.get("project", "laundry"), "state": d["state"], "unread": d["unread"], "questions": d["questions"], "action_items": d.get("tasks", 0), "picked": 0, "pinned": d.get("pinned", False), "snoozed_until": d.get("snoozed")}, "messages": seen, "total": len(seen), "next": None}))
elif words[:2] == ["threads", "archive"]:
    d["state"] = "archived"; at.write_text(json.dumps(d)); print('{"ok": true}')
elif words[:2] == ["files", "list"]:
    print(json.dumps({"files": [] if d.get("unlisted") else [{"id": "att_1", "name": "plan.md", "missing": False}, {"id": "att_2", "name": "plan.md", "missing": True}]}))
elif words[:2] == ["files", "save"]:
    to, sent = Path(words[words.index("--to") + 1]), "--sent" in words
    (to / "plan.md").write_text(("cut" if d.get("cut") else "the plan") if sent else "as it is now"); (to / "plan (2).md").write_text("damaged" if d.get("damaged") else "the second plan")
    saved = [{"id": "att_1", "name": "plan.md", "saved_as": str(to / "plan.md")}, {"id": "att_2", "name": "plan.md", "saved_as": str(to / "plan (2).md")}]
    print(json.dumps({"saved": saved if sent and not d.get("unsaved") else saved[:1]}))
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
            {"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": MINE}, "body": "a plan", "attachments": [{"id": "att_1", "name": "plan.md", "size": 8}, {"id": "att_2", "name": "plan.md", "sent_sha256": hashlib.sha256(b"the second plan").hexdigest()}]},
            {"id": "m2", "author": {"kind": "person", "host": None, "session": None}, "body": "yes", "delivery": {"state": "delivered"}},
            {"id": "m3", "author": {"kind": "person"}, "hidden": True, "body": "a note"}, {"id": "m4", "author": AGENT, "body": "The thread is closed."}], **inbox)
        self.session(MINE, "swap", "one\ntwo\n")
        self.session(OTHER, "other", "of another thread\n")

    def brain(self, conversation):
        """Where agy keeps what was said in one conversation"""
        return self.at / ".gemini/antigravity-cli/brain" / conversation / ".system_generated/logs/transcript.jsonl"

    def agy(self, conversation, thread, text):
        """A conversation of agy, noted for a thread as repo.py notes it. With no thread it is noted as agy's hook does: with no line"""
        self.brain(conversation).parent.mkdir(parents=True, exist_ok=True)
        self.brain(conversation).write_text(text)
        (self.sessions / conversation).write_text(f"{self.thread.with_name(thread)}\t{self.project}\n" if thread else "")

    def agys_messages(self, conversation=AGY, box=BOX):
        """A conversation that an agent of agy began and closed"""
        by = {"kind": "agent", "host": "antigravity", "session": box}
        return [{"id": "m1", "author": {"kind": "agent", "name": "An agent"}, "body": "start", "delivery": {"state": "delivered"},
                 "launch": {"agent": "antigravity", "session": box, "session_ref": conversation}},
                {"id": "m2", "author": by, "body": "a plan"},
                {"id": "m3", "author": {"kind": "person"}, "body": "yes", "delivery": {"state": "delivered"}},
                {"id": "m4", "author": by, "body": "The thread is closed."}]

    def copied(self, conversation):
        """The files of saved/ that are named after this conversation of agy and hold what agy holds of it, byte for byte"""
        return [p for p in self.saved.rglob("*") if p.is_file() and conversation in str(p.relative_to(self.saved)) and p.read_bytes() == self.brain(conversation).read_bytes()]

    def inbox(self, **new):
        file = self.at / "inbox.json"
        file.write_text(json.dumps((json.loads(file.read_text()) if file.exists() else {}) | new))

    def session(self, name, thread, text):
        (self.claude / name / "subagents").mkdir(parents=True, exist_ok=True)
        (self.claude / f"{name}.jsonl").write_text(text)
        (self.claude / name / "subagents/agent-1.jsonl").write_text("helper of " + text)
        if thread:
            (self.sessions / name).write_text(f"{self.thread.with_name(thread)}\t{self.project}\n")

    def writes(self, author, text, more, new):
        d = json.loads((self.at / "inbox.json").read_text())
        id = f"m{len(d['messages']) + 1}"
        self.inbox(messages=[*d["messages"], {"id": id, "author": author, "body": text} | new], **more)
        return id

    def says(self, text, new={}, **more):
        """The person writes a message, as an answer or by themselves. No agent has got it"""
        return self.writes({"kind": "person"}, text, {"unread": False} | more, new)

    def agent(self, text, new={}, **more):
        return self.writes(AGENT, text, more, new)

    def run(self, *words, program="archive.py", **more):
        env = more | {"HOME": str(self.at), "PATH": f"{self.at / 'bin'}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null"}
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

    def later(self):
        """Another thread starts"""
        code, out = self.run("--waiting")
        assert not code, out
        return out

    def left(self):
        return [str(p) for p in self.saved.rglob(".*")]


YES = ("--archive", "yes")


def of_a_part(h):
    """A part that asks in the main thread never writes in its own conversation. The head of its journal names it"""
    h.inbox(name="1. greeter: greets", messages=[{"id": "m1", "author": {"kind": "agent", "name": "An agent"}, "body": "Your part is out"}])
    journal = h.thread / "journal.md"
    head = "# x\n\n**Project:** x · **Messages:** Plannotator Inbox, {}\n{}**Next:** x\n\n## Idea\nmsg_1\n"
    part = "**Part of:** part 1 of the main thread /x. What is different\n"
    for wrong_one in (head.format("msg_12", part), head.format("msg_1", "")):
        journal.write_text(wrong_one)
        code, out = h.end()
        assert code and "Nothing was done" in out and not h.saved.exists(), out
    journal.write_text(head.format("msg_1", part))
    code, out = h.end()
    assert not code and h.all_there() and h.state() == "quiet", out
    # a thread that was there before: its journal names the conversation from before, and part-of.md the one of the part
    journal.write_text(head.format("msg_12", ""))
    beside = h.thread / "part-of.md"
    beside.write_text(f"# This thread is a part\n\n{part}**Messages:** Plannotator Inbox, msg_12. x\n")
    code, out = h.end()
    assert code and "Nothing was done" in out, out
    beside.write_text(f"# This thread is a part\n\n{part}**Messages:** Plannotator Inbox, msg_1. x\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def in_the_main_thread(h):
    """A part that Towpath started itself has no conversation. It never archives the one of the whole work, also when it wrote there"""
    line = "**Part of:** part 1 of the main thread /x. What is different\n"
    for name in ("journal.md", "part-of.md"):
        (h.thread / "journal.md").write_text("# x\n\n**Messages:** Plannotator Inbox, msg_9\n")
        (h.thread / name).write_text(f"# x\n\n**Project:** x · **Messages:** in the main thread, msg_1, which is not yours: never archive it\n{line}")
        code, out = h.end(*YES)
        assert code and "Run this without --messages" in out and h.state() == "quiet" and not h.saved.exists(), out
    code, out = h.end(messages=None)
    assert not code and h.all_there() and h.state() == "quiet", out


def of_an_agent(h):
    """What another agent wrote into it needs no answer, although the window shows it as words of the person. Theirs does"""
    h.writes({"kind": "agent"}, "Your part is out. Close it.", {}, {"by_program": True})
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and "The person wrote" not in out, out
    h.inbox(state="quiet")
    h.says("and one more thing")
    code, out = h.end(*YES)
    assert h.state() == "quiet" and "and one more thing" in out and "Close it" not in out, out


def yes_in_words(h):
    """A file that the person approved in words is no open question, and a pick that a program has read needs no answer. A file after their words still waits"""
    file, got = lambda id: {"attachments": [{"id": id, "path": f"/p/{id}.md", "name": "plan.md", "needs_approval": True}]}, {"delivery": {"state": "delivered"}}
    h.agent("My plan waits for your yes.", file("att_1"), questions=1)
    h.says("yes, build it", got)
    h.writes({"kind": "agent"}, "May part 2 run this?", {}, {"by_program": True, "questions": [{"state": "sent", "sent_reply_id": f"m{len(json.loads((h.at / 'inbox.json').read_text())['messages']) + 2}"}]})
    h.says("Answered 1 question.")
    h.agent("Look at this too.", file("att_2"), questions=2)
    code, out = h.end(*YES)
    assert h.state() == "quiet" and "an open question" in out and "The person wrote" not in out, out
    h.says("yes", got)
    h.agent("Done.")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def still_waits(h):
    """A file that waits for a yes holds the row, also when another one has its verdict, when it is a newer version, or when the person only picked on a card since"""
    def waits(why):
        code, out = h.end(*YES)
        assert h.state() == "quiet" and "an open question" in out, (why, out)
    file, got = lambda id, path="/p/plan.md": {"attachments": [{"id": id, "path": path, "name": "x", "needs_approval": True}]}, {"delivery": {"state": "delivered"}}
    h.agent("My plan.", file("att_1"), questions=1)
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_1", "verdict": "approved"}}, questions=0)
    h.agent("And my report.", file("att_2", "/p/report.md"), questions=1)
    waits("the verdict was on another file")
    h.says("shorter, please", got)
    h.agent("Shorter.", file("att_3", "/p/report.md"), questions=1)
    waits("the words were about the version before")
    h.agent("May part 2 run this?", {"questions": [{"state": "sent", "sent_reply_id": f"m{len(json.loads((h.at / 'inbox.json').read_text())['messages']) + 2}"}]})
    h.says("Answered 1 question.", got)
    h.agent("Part 2 goes on.")
    waits("a pick on a card is no yes to a file")
    h.agent("And a drawing.", file("att_4", "/p/drawing.svg"), questions=2)
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_4", "verdict": "approved"}}, questions=1)
    h.agent("Good.")
    waits("the verdict was on the later one of two")
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_3", "verdict": "approved"}}, questions=0)
    h.agent("Done.")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def commands(out):
    """What the program offers to run, without its own name"""
    return [line.split()[1:] for line in out.splitlines() if "--answer" in line]


def without(h):
    """archive = no: everything is copied, and the conversation stays"""
    for more in ((), ("--archive", "no")):
        code, out = h.end(*more)
        assert not code and h.state() == "quiet" and h.all_there() and not h.marks(), out
    assert len(json.loads((h.saved / "messages.json").read_text())["thread"]["messages"]) == 4, out
    assert not (h.saved / f"{OTHER}.jsonl").exists(), "the session of another thread was copied"
    assert not [p for p in h.saved.rglob("*") if p.name == "messages.json" and p.stat().st_mode & 0o77], "others can read the messages"


def files(h):
    """Each file as it was sent, two of one name, and one whose original is gone. One that comes back damaged is named"""
    code, out = h.end()
    assert not code and {p.name: p.read_text() for p in (h.saved / "files").iterdir()} == {"plan.md": "the plan", "plan (2).md": "the second plan"}, out
    for fault in ("damaged", "unsaved", "cut"):   # the last has no sum in its message, only a size
        h.inbox(**({"damaged": False, "unsaved": False, "cut": False} | {fault: True}))
        code, out = h.end(*YES)
        assert code and "NOT COPIED" in out and "plan.md" in out and h.state() == "quiet", out
    h.inbox(cut=False, unlisted=True)
    code, out = h.end()
    assert not code and "does not have these files" in out and "plan.md, plan.md" in out, out


def at_once(h):
    """archive = yes, and nothing left to read: copied and archived in one go, and once more changes nothing"""
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.all_there(), out
    stands = lambda: {p: p.stat().st_size for p in h.saved.rglob("*") if p.name != "messages.json"}   # there the Inbox notes each read
    before = stands()
    code, out = h.end(*YES)
    assert not code and "archived already" in out and before == stands(), out


def asked(h):
    """archive = ask: it waits for the answer. The yes is a message, in words or on the card, and the question may still be open"""
    h.agent("Shall it leave your list?", {"questions": [{"state": "open"}]}, unread=True, questions=1)
    code, out = h.end("--archive", "ask")
    assert not code and h.state() == "quiet" and h.marks() and not h.later(), out
    yes = h.says("Yes, archive it.")
    for wrong in ("m1", "m2", "nonsense"):   # it does nothing, and the mark stays too
        code, out = h.end(*YES, "--answer", wrong)
        assert code and h.state() == "quiet" and "Nothing was done" in out and "Yes, archive it." in out and h.marks(), out
    code, out = h.end(*YES, "--answer", yes)
    assert not code and h.state() == "archived" and not h.marks() and yes in (h.saved / "messages.json").read_text(), out


def answered_late(h):
    """The yes comes when the session is gone: a later thread shows it once, and archives only when its agent says so"""
    h.inbox(unread=True, questions=1)
    h.end("--archive", "ask")
    yes = h.says("Yes, archive it.", questions=0)
    out = h.later()
    assert "Yes, archive it." in out and f"--answer {yes}" in out and "swap" in out and h.state() == "quiet", out
    assert yes in (h.saved / "messages.json").read_text() and not h.later(), "it was not copied, or told twice"
    code, out = h.run(*commands(out)[0])
    assert not code and h.state() == "archived" and not h.marks(), out


def set_aside(h):
    """The person read the question and set it aside: that is no yes"""
    h.inbox(unread=True, questions=1)
    h.end("--archive", "ask")
    h.inbox(unread=False, questions=0)
    assert not h.later() and h.state() == "quiet" and not h.marks()


def unread(h):
    """Something unread, an open question or a pin: it stays, and goes when that is over, from whatever thread"""
    for there, gone in (({"unread": True}, {"unread": False}), ({"questions": 1}, {"questions": 0}), ({"pinned": True}, {"pinned": False})):
        h.inbox(state="quiet", **there)
        code, out = h.end(*YES)
        assert not code and h.state() == "quiet" and h.marks() == ["msg_1.json"] and "stays for now" in out, out
        assert not h.later() and h.state() == "quiet" and h.marks()
        h.inbox(**gone)
        h.session(MINE, "swap", "one\ntwo\nwritten after the end\n")
        code, out = h.run("--thread", "other")
        assert not code and h.state() == "archived" and not h.marks() and "swap" in out and h.all_there(), out


def written(h):
    """The person writes before the program runs: their words are shown at every value, and nothing is archived over them"""
    wait = h.says("Wait, the page is white!")
    code, out = h.end("--archive", "no")
    assert not code and "| Wait, the page is white!" in out and not commands(out), out
    code, out = h.end(*YES)
    assert not code and h.state() == "quiet" and "the page is white!" in out and f"--answer {wait}" in out and not h.marks(), out
    more = h.says("Otherwise thanks!")
    code, out = h.end(*YES, "--answer", wait)
    assert code and "the page is white!" in out and "Otherwise thanks!" in out and h.state() == "quiet", "not all of the words were shown: " + out
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = h.end(*YES)
    main.chmod(0o600)
    assert code and "NOT COPIED" in out and "the page is white!" in out, "a copy that fails hides the words: " + out
    code, out = h.end(*YES, "--answer", more)
    assert not code and h.state() == "archived", out


def written_later(h):
    """The person writes twice while it waits, or their words cross with an agent's: a later thread shows all of it, once"""
    before = json.loads((h.at / "inbox.json").read_text())["messages"]
    for crossed in (False, True):
        h.inbox(unread=True, messages=before)
        h.agent("The thread is closed.")
        h.end(*YES)
        h.says("Wait, the page is white!")
        last = h.says("Otherwise thanks!")
        if crossed:
            h.agent("The checks are green.")
        out = h.later()
        assert "the page is white!" in out and "Otherwise thanks!" in out and f"--answer {last}" in out and h.state() == "quiet", out
        assert not h.later() and h.state() == "quiet" and not h.marks(), "told twice"


def crossed(h):
    """The person's words crossed with the last message, and no agent has read them. Asked, a thanks is no yes"""
    thanks = h.says("Thanks!")
    h.agent("The thread is closed. Shall it leave your list?", {"questions": [{"state": "open"}]}, unread=True, questions=1)
    code, out = h.end("--archive", "ask")
    assert not code and "| Thanks!" in out and not h.marks(), out
    code, out = h.run(*commands(out)[1])
    assert not code and h.marks() and f"--answer {thanks}" not in out and not h.later() and h.state() == "quiet", out
    yes = h.says("Yes.")
    out = h.later()
    assert "Yes." in out and "Thanks!" not in out and f"--answer {yes}" in out, out


def leave_it(h):
    """The person asks that it stays, and the agent says yes to that: it is never archived later"""
    h.says("Please leave it in my list.")
    code, out = h.end(*YES)
    assert not code and "leave it in my list" in out, out
    h.agent("It stays.", unread=True)
    h.later()
    h.inbox(unread=False)
    assert not h.later() and h.state() == "quiet"


def still_there(h):
    """The person said thanks, but has a pin, another question or a task there: it goes when that is over"""
    before, asks = json.loads((h.at / "inbox.json").read_text())["messages"], lambda text, state: h.agent(text, {"questions": [{"state": state}]})
    for there, gone in (({"pinned": True}, {"pinned": False}), ({"snoozed": "tomorrow"}, {"snoozed": None}), ({"tasks": 1}, {"tasks": 0})):
        h.inbox(state="quiet", questions=1, messages=before, **there)
        asks("Shall it leave your list?", "open")
        code, out = h.end(*YES, "--answer", h.says("Yes, thanks!"))
        assert not code and h.state() == "quiet" and h.marks() and "stays for now" in out and not h.later(), out
        h.inbox(**gone)   # the card of the question that was answered in words is still open
        assert "is archived" in h.later() and h.state() == "archived"
    h.inbox(state="quiet", questions=2, messages=before)
    asks("Which colour?", "open")
    asks("Shall it leave your list?", "open")
    code, out = h.end(*YES, "--answer", h.says("Yes, thanks!"))
    assert not code and h.state() == "quiet" and "an open question" in out and not h.later(), out


def strange_words(h):
    """A long message, one with half an emoji, one that is only a picture, and a message that nobody wrote"""
    h.says("Thanks. " * 100 + "But the page is white!")
    h.says("Half \ud83d of it")
    h.says("", {"files": ["white-page.png"]})
    h.says("x" * 5000)
    code, out = h.end(*YES)
    assert not code and all(w in out for w in ("But the page is white!", "Half \\ud83d of it", "white-page.png", "3000 letters more", "Look at it in the Inbox")) and h.state() == "quiet", out
    assert json.loads((h.saved / "messages.json").read_text())["thread"]["messages"][5]["body"] == "Half \ud83d of it"
    d = json.loads((h.at / "inbox.json").read_text())
    d["messages"][1]["author"] = None
    h.inbox(messages=d["messages"])
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and "Traceback" not in out and h.state() == "quiet", out


def changed(h):
    """Words that the newer record lacks stay in the earlier copy"""
    h.end()
    d = json.loads((h.at / "inbox.json").read_text())
    d["messages"][0]["body"] = "(removed)"
    h.inbox(messages=d["messages"])
    h.end()
    h.end()
    assert ["a plan" in p.read_text() for p in sorted(h.saved.glob("messages*"))] == [True, False]


def cut_short(h):
    """A copy that ends early without an error is no copy"""
    code = "import runpy, shutil, sys\nshutil.copy2 = lambda a, b: open(b, 'wb').write(open(a, 'rb').read()[:3])\nsys.argv = sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    env = {"HOME": str(h.at), "PATH": f"{h.at / 'bin'}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null"}
    done = subprocess.run([sys.executable, "-B", "-c", code, PROGRAMS / "archive.py", "--thread", "swap", "--messages", "msg_1", *YES], cwd=h.project, env=env, capture_output=True, text=True)
    assert done.returncode == 1 and "not the same" in done.stdout and h.state() == "quiet" and not (h.saved / f"{MINE}.jsonl").exists(), done.stdout + done.stderr


def old_mark(h):
    """What an earlier run wanted does not count after one that failed, or that wants no archiving"""
    for then in ("broken", "session", "no"):
        h.inbox(state="quiet", unread=True, broken=None)
        h.end(*YES)
        assert h.marks()
        h.inbox(unread=False, broken="read_thread" if then == "broken" else None)
        (h.claude / f"{MINE}.jsonl").chmod(0 if then == "session" else 0o600)
        code, out = h.end("--archive", "no" if then == "no" else "yes")
        assert bool(code) == (then != "no") and not h.marks(), out
        h.inbox(broken=None)
        (h.claude / f"{MINE}.jsonl").chmod(0o600)
        assert not h.later() and h.state() == "quiet", then
    h.inbox(unread=True)
    h.session(MINE, "bät", "one\ntwo\n")
    there = h.thread.rename(h.thread.with_name("bät"))   # a letter that JSON writes in another way
    assert not h.run("--thread", "bät", "--messages", "msg_1", *YES)[0] and h.marks()
    h.run("--thread", "bät")
    assert not h.marks()
    there.rename(h.thread)


def deleted(h):
    """The conversation or the folder is gone, or the Inbox is off: said once or as long as it lasts, and nothing is archived"""
    h.inbox(unread=True)
    h.end(*YES)
    h.inbox(broken="show", unread=False)
    assert "cannot be done now" in h.later() and h.marks()
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho thread_not_found >&2; exit 1\n")
    assert "was deleted" in h.later() and not h.marks() and not h.later()
    (h.at / "bin/plannotator").write_text(INBOX)
    h.inbox(broken=None, unread=True)
    h.end(*YES)
    h.inbox(unread=False)
    shutil.rmtree(h.thread)
    assert "is gone" in h.later() and not h.marks() and h.state() == "quiet"


def failed(h):
    """A session cannot be copied: named, the conversation stays, the rest is copied, and the next run mends it"""
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.state() == "quiet" and not h.marks(), out
    assert (h.saved / MINE / "subagents/agent-1.jsonl").exists() and (h.saved / "messages.json").exists() and not h.left(), out
    main.chmod(0o600)
    for folder in (h.claude, h.claude / MINE / "subagents"):   # a folder that may not be looked into is not a session that is gone
        folder.chmod(0)
        code, out = h.end(*YES)
        folder.chmod(0o700)
        assert code and "NOT COPIED" in out and "deleted" not in out and h.state() == "quiet", out
    main.unlink()
    shutil.rmtree(h.saved)
    code, out = h.end()   # only the files of its helpers are left
    assert not code and "deleted the session" in out and "There is no copy of it. Copied: 1 files" in out and (h.saved / MINE / "subagents/agent-1.jsonl").exists(), out
    h.session(MINE, "swap", "one\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.all_there(), out


def running(h):
    """The session that runs this and is not found is a fault, and not one that was deleted"""
    (h.sessions / OLD).write_text((h.sessions / MINE).read_text())
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, CLAUDE_CODE_SESSION_ID=OLD)
    assert code and "it runs this" in out and h.state() == "quiet", out
    (h.sessions / OLD).unlink()
    (h.claude / f"{MINE}.jsonl").unlink()   # also when the files of its helpers are there
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, CLAUDE_CODE_SESSION_ID=MINE)
    assert code and "it runs this" in out and h.state() == "quiet", out


def no_space(h):
    """The folder cannot be written: nothing is archived"""
    h.saved.write_text("in the way")
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.state() == "quiet", out


def no_mark(h):
    """The mark for later cannot be written: it says so, and the conversation stays"""
    h.inbox(unread=True)
    (h.at / ".towpath/to-archive").write_text("in the way")
    code, out = h.end(*YES)
    assert code and "could not be read or written" in out and "Traceback" not in out and h.state() == "quiet", out


def inbox_fails(h):
    """The Inbox does not answer, answers with too little, or cannot save the files: the sessions are copied, and nothing is archived"""
    for broken in ({"broken": "read_thread"}, {"broken": "show"}, {"broken": "save"}, {"broken": None, "lacks": 1}, {"lacks": 0, "empty": True}, {"empty": False, "shape": True}):
        h.inbox(**broken)
        code, out = h.end(*YES)
        assert code and "NOT COPIED" in out and h.state() == "quiet" and h.all_there() and not h.left(), (broken, out)
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho nonsense\n")
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.all_there(), out


def no_inbox(h):
    """Without a conversation, the sessions are copied all the same"""
    code, out = h.end(messages=None)
    assert not code and h.all_there() and not (h.at / "calls").exists(), out
    code, out = h.end(*YES, messages=None)
    assert code and "archive.py --thread" in out, out
    code, out = h.end(*YES, messages="")
    assert code and "Traceback" not in out, out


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
    code, out = h.end(*YES)
    assert not code and "The earlier copy stays" in out and "deleted" in out and (h.saved / f"{MINE}.jsonl").exists() and h.state() == "archived", out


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
    for file in h.sessions.iterdir():
        file.unlink()
    code, out = h.end(messages=None)
    assert not code and "No session is known" in out, out


def wrong_one(h):
    """The conversation of another thread is left alone"""
    for name in ("another", "swap"):   # another project can have a thread of the same name
        one_wrong(h, name)


def one_wrong(h, name):
    h.inbox(name=name, messages=[{"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": OTHER}, "body": "x"}])
    code, out = h.end(*YES)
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


def agy_alone(h):
    """A thread that agy did alone: what was said in its conversation is copied into saved/, that of another thread is not, and agy's own stays"""
    (h.sessions / MINE).unlink()
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    h.agy(AGY_OTHER, "other", "of another thread, by agy\n")
    before = {p: p.read_bytes() for p in (h.at / ".gemini").rglob("*") if p.is_file()}
    code, out = h.end(*YES)
    assert not code and h.copied(AGY), "the conversation of agy was not copied: " + out
    assert not [p for p in h.saved.rglob("*") if AGY_OTHER in str(p)], "that of another thread was copied"
    assert before == {p: p.read_bytes() for p in (h.at / ".gemini").rglob("*") if p.is_file()}, "something of agy changed"
    assert h.state() == "archived" and "Claude Code has deleted" not in out and BOX not in out, out


def agy_no_claude(h):
    """The same where Claude Code has not saved a session yet, so that its folder is not there"""
    shutil.rmtree(h.at / ".claude")
    (h.sessions / MINE).unlink()
    (h.sessions / OTHER).unlink()
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(messages=None)
    assert not code and h.copied(AGY), out


def agy_helpers(h):
    """What a helper of agy said is copied too, as the hook noted it"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    h.brain(AGY_HELPER).parent.mkdir(parents=True)
    h.brain(AGY_HELPER).write_text("of its helper\n")
    helpers = h.sessions.with_name(h.sessions.name + "-helpers")
    helpers.mkdir()
    (helpers / AGY).write_text(f"{AGY_HELPER}\n")
    code, out = h.end(*YES)
    assert not code and h.copied(AGY) and h.copied(AGY_HELPER), out


def agy_runs_it(h):
    """agy, or a helper of it, ends its own thread: it is copied up to that moment. One that is not found is a fault, and nothing is archived"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    for running in ({"ANTIGRAVITY_CONVERSATION_ID": AGY}, {"ANTIGRAVITY_CONVERSATION_ID": AGY_HELPER, "ANTIGRAVITY_ROOT_CONVERSATION_ID": AGY}):
        h.inbox(state="quiet")
        code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, **running, PLANNOTATOR_ANTIGRAVITY_SESSION=BOX)
        assert not code and h.copied(AGY) and h.state() == "archived", (running, out)
        assert not (h.at / "as-the-agent").exists(), "the Inbox was read as the agent: " + (h.at / "as-the-agent").read_text()
    h.inbox(state="quiet")
    h.brain(AGY).unlink()
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, ANTIGRAVITY_CONVERSATION_ID=AGY)
    assert code and "it runs this" in out and h.state() == "quiet", out


def both_programs(h):
    """A thread that one program began and the other went on with: the sessions of both are copied, whichever of the two ends it"""
    h.agy(AGY, "swap", "one of agy\n")
    d = json.loads((h.at / "inbox.json").read_text())
    later = [m | {"id": f"a{i}"} for i, m in enumerate(h.agys_messages())]
    for messages in ([*d["messages"], *later], [*later, *d["messages"]]):   # Claude Code began it, or agy did
        for running in ({"CLAUDE_CODE_SESSION_ID": MINE}, {"ANTIGRAVITY_CONVERSATION_ID": AGY}):
            h.inbox(state="quiet", messages=messages)
            shutil.rmtree(h.saved, ignore_errors=True)
            code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, **running)
            assert not code and h.state() == "archived" and h.all_there() and h.copied(AGY), (running, out)


def agy_wrote_only(h):
    """A conversation of agy that is noted for no thread, and wrote in the thread's conversation, is copied: by agy's id, not by the Inbox's"""
    (h.sessions / MINE).unlink()
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, None, "one of agy\n")
    code, out = h.end()
    assert not code and h.copied(AGY), out
    assert BOX not in out, "the Inbox's name for the agent was taken for a conversation of agy: " + out


def agy_other_name(h):
    """The Inbox names the conversation of an agy agent itself. It is the thread's all the same, because a session of the thread wrote there"""
    h.inbox(name="greet-name", messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def agy_wrong_one(h):
    """The conversation of an agy agent of another thread is left alone, also when it has the thread's name"""
    h.inbox(messages=h.agys_messages(AGY_OTHER, BOX_OTHER))
    h.agy(AGY, "swap", "one of agy\n")
    h.agy(AGY_OTHER, "other", "of another thread, by agy\n")
    code, out = h.end(*YES)
    assert code and "Nothing was done" in out and h.state() == "quiet" and not h.saved.exists(), out


def agy_grown(h):
    """A conversation of agy that grew, got shorter or was deleted loses nothing that was copied before"""
    h.agy(AGY, "swap", "one\n")
    h.end()
    h.agy(AGY, "swap", "one\ntwo\n")
    h.end()
    assert h.copied(AGY) and not list(h.saved.rglob("*earlier*")), "not copied, or a copy that only grew was kept twice"
    holds = lambda text: any(p.is_file() and p.read_text(errors="replace") == text for p in h.saved.rglob("*"))
    h.brain(AGY).write_text("shorter\n")
    h.end()
    assert holds("one\ntwo\n") and h.copied(AGY), "the longer copy is gone, or the new one is not there"
    h.brain(AGY).unlink()
    code, out = h.end(*YES)
    assert not code and holds("shorter\n") and h.state() == "archived", out


def agy_failed(h):
    """A conversation of agy that cannot be read is named, the conversation in the Inbox stays, and the next run mends it"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    for closed, mode in ((h.brain(AGY), 0o600), (h.brain(AGY).parent, 0o700)):
        closed.chmod(0)
        code, out = h.end(*YES)
        closed.chmod(mode)
        assert code and "NOT COPIED" in out and AGY in out and h.state() == "quiet" and not h.left(), out
    code, out = h.end(*YES)
    assert not code and h.copied(AGY) and h.state() == "archived", out


def agy_after_the_end(h):
    """What agy said after the end is copied too, when a later thread finds the conversation read and archives it"""
    h.inbox(messages=h.agys_messages(), unread=True)
    h.agy(AGY, "swap", "one of agy\n")
    h.end(*YES)
    h.agy(AGY, "swap", "one of agy\nwritten after the end\n")
    h.inbox(unread=False)
    h.later()
    assert h.state() == "archived" and h.copied(AGY)


CHECKS = [agy_helpers, agy_alone, agy_no_claude, agy_runs_it, both_programs, agy_wrote_only, agy_other_name, agy_wrong_one, agy_grown, agy_failed, agy_after_the_end, in_the_main_thread, of_an_agent, yes_in_words, still_waits, without, of_a_part, files, at_once, asked, answered_late, set_aside, unread, written, written_later, crossed, leave_it, still_there, strange_words, changed, cut_short, old_mark, deleted, failed, running, no_space, no_mark, inbox_fails, no_inbox, grown, not_noted, wrong_one, values, two_folders]


def judge(check, top):
    originals = lambda h: {p: p.read_bytes() for p in (h.at / ".claude").rglob("*") if p.is_file() and OTHER in str(p)}
    try:
        home = Home(top / check.__name__)
        before = originals(home)
        check(home)
        assert check in (grown, agy_no_claude) or before == originals(home), "a file of another thread changed"
    except Exception as e:  # noqa: BLE001  a failed check must not stop the others
        return f"FAIL {check.__name__}: {check.__doc__}\n     {type(e).__name__}: {str(e)[:900]}"


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    wrong = [w for w in pool.map(lambda c: judge(c, Path(temp).resolve()), CHECKS) if w]
print("\n".join(wrong) or f"All right: {len(CHECKS)} ends of a thread. What could be copied was, what could not was named, and no conversation left the list too early")
sys.exit(bool(wrong))
