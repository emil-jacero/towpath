#!/usr/bin/env python3
"""Tries guides/towpath-guards/message.py.   python3 tests/message.py [check ...]

Each check has a home folder, a project on a stand-in of GitHub, and a thread in it that works in a worktree of its own. The
Inbox and gh are the stand-ins of evals/: they keep what they are given, and refuse what the real ones refuse. So nothing is sent.
How it goes on a Forgejo is tried in tests/forgejo.py.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import REPO, judge  # noqa: E402

PROGRAM = REPO / "guides/towpath-guards/message.py"
DRAFT = """# {title}: wash at night

```mermaid
flowchart TD
  lamp["The lamp<br/>CRITICAL"]
```

## 1. It stays on

It stays on.

**Proof:** No test. Tried by hand.

{{{{{name}:1}}}}
"""
TOP = None
NAME, THREAD = "Wash at night", "wash-at-night"
TALK, OTHER = "msg_01TALK", "msg_01OTHER"   # the conversation of this thread, and that of another one
TEXT = 'The machines wash at night now, für alla in the house.\n\n- **What breaks:** nothing — the old "quiet" list still works.\n- **Not checked:** the lamp in the cellar.\n- No Risks document: nobody can get hurt.\n'
AGENT = '[default.ship]\nshipped_by = "agent"\n'
PUSH = '[default.ship]\nway = "push"\n'
QUESTION = """:::question
To whom can a time go?

Today nobody can give one away.

- [ ] One flat — the one that is named
  Pros: quick
  Cons: the others do not hear of it
- [ ] Everybody — the first yes gets it
  Pros: fair
  Cons: many messages

Recommended: One flat
Why: most people know who needs it.
:::
"""
OUT = QUESTION.replace("To whom can a time go?", "Bring it out?").replace("One flat", "Bring it out").replace("Everybody", "Not yet")
BUTTON = ":::run\nMerge it\nThe way back is one more commit.\n\n```sh\ngh pr merge 12 --squash --match-head-commit 3f2a9c1e5b7d4860a1c2e3f4a5b6c7d8e9f0a1b2\n```\n:::\n"


class World:
    """A thread whose work is pushed and waits for the yes, in a repo where the person ships, as the defaults say"""

    def __init__(self, name, settings=None, method="SQUASH", pull=True, talk=TALK, documents=("Risks", "How it works")):
        self.home, self.looked = TOP / name, True
        self.outside, self.project = self.home / "outside", self.home / "project"
        self.at = self.project / ".claude/worktrees" / THREAD
        self.thread = self.home / ".towpath/threads/project" / THREAD
        shutil.copytree(REPO / "evals/stand-in", self.home / "bin")
        gh = self.home / "bin/gh"
        gh.write_text(gh.read_text().replace('"SQUASH"', f'"{method}"'))
        self.outside.mkdir()
        # What stands in the environment of this test, such as a session of Claude Code, stays out
        self.env = {"PATH": f"{self.home}/bin:{os.environ['PATH']}", "HOME": str(self.home), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "GIT_TERMINAL_PROMPT": "0"}
        far = self.outside / "far.git"
        (self.home / ".gitconfig").write_text(f"[user]\n\tname = T\n\temail = t@localhost\n[init]\n\tdefaultBranch = main\n[url \"{far}\"]\n\tinsteadOf = git@github.com:house/laundry.git\n")
        self.git("init", "-q", "--bare", far, cwd=self.home)
        self.git("init", "-q", self.project, cwd=self.home)
        self.git("remote", "add", "origin", "git@github.com:house/laundry.git", cwd=self.project)
        (self.project / "washer.py").write_text("wash = 1\n")
        if settings:
            (self.project / "towpath.toml").write_text(settings)
        self.git("add", ".", cwd=self.project)
        self.git("commit", "-qm", "first", cwd=self.project)
        self.git("push", "-q", "-u", "origin", "main", cwd=self.project)
        self.git("remote", "set-head", "origin", "main", cwd=self.project)
        self.git("worktree", "add", "-q", "-b", THREAD, self.at, cwd=self.project)
        self.commit("two")
        self.git("push", "-q", "-u", "origin", THREAD)
        self.git("push", "-q", "origin", "main:somebody-else")
        pulls = [{"number": n, "state": "OPEN", "title": "feat: x", "body": "x", "headRefName": branch, "baseRefName": "main", "isDraft": False} for n, branch in ((11, "somebody-else"), (12, THREAD))]
        (self.outside / "pulls.json").write_text(json.dumps({"calls": [], "pulls": pulls[:2 if pull else 1]}))
        talks = [{"id": id, "thread": id, "kind": "send_message", "body": "x", "before": True} for id in (OTHER, TALK)]
        (self.outside / "inbox.json").write_text(json.dumps({"calls": [], "names": {OTHER: "Another thread", TALK: NAME}, "messages": talks}))
        (self.thread / "review").mkdir(parents=True)
        (self.thread / "journal.md").write_text(
            f"# The machines wash at night\n\n**Name:** {NAME}\n**Project:** {self.project} · **Branch:** {THREAD}{' · **Pull request:** 12' if pull else ''} · **Messages:** {f'Plannotator Inbox, {talk}' if talk else 'none'}\n"
            f"**Next:** Ship\n\n## Idea\nAs in {OTHER}, which is another thread, and in pull request 11.\n")
        (self.thread / "plan.md").write_text("# The machines wash at night\n")
        self.write(*documents)

    def git(self, *words, cwd=None):
        done = subprocess.run(["git", *map(str, words)], cwd=cwd or self.at, env=self.env, capture_output=True, text=True)
        assert done.returncode == 0, f"git {words}: {done.stderr}"
        return done.stdout.strip()

    def commit(self, name):
        (self.at / name).write_text(name)
        self.git("add", name)
        self.git("commit", "-qm", name)

    def text(self, name, words):
        (self.home / name).write_text(words)
        return self.home / name

    def head_of_journal(self, old, new):
        text = self.journal()
        assert old in text, text
        (self.thread / "journal.md").write_text(text.replace(old, new, 1))

    def head(self):
        return self.git("rev-parse", "HEAD")

    def write(self, *titles):
        """The documents of the review, made by real_lines.py"""
        for title in titles:
            draft = self.document(title).with_suffix(".draft.md")
            draft.write_text(DRAFT.format(title=title, name="two"))
            done = subprocess.run([PROGRAM.with_name("real_lines.py"), draft, self.document(title), self.at, "main", "HEAD"], cwd=self.at, env=self.env, capture_output=True, text=True)
            assert done.returncode == 0, done.stderr

    def document(self, title):
        return self.thread / "review" / f"{title} - wash at night.md"

    def journal(self):
        return (self.thread / "journal.md").read_text()

    def sent(self):
        return [m for m in json.loads((self.outside / "inbox.json").read_text())["messages"] if not m.get("before")]

    def run(self, kind, text, *more, thread=THREAD):
        """Gives back how it ended and what it said. Nothing of it may look like a crash"""
        file = self.home / "text.md"
        file.write_text(text)
        if self.looked:   # a second agent saw each commit that there is
            (self.thread / "evidence").mkdir(exist_ok=True)
            (self.thread / "evidence/second-look.md").write_text(self.git("log", "--all", "--format=**Version:** %h"))
        done = subprocess.run([PROGRAM, kind, "--thread", thread, *more, file], cwd=self.at, env=self.env, capture_output=True, text=True, timeout=60)
        said = done.stdout + done.stderr
        assert "Traceback" not in said, said
        return done.returncode, said

    def send(self, kind, text=TEXT):
        """The one message that came of it. It has the words of the agent, and lies in the conversation of this thread"""
        sent, old = self.sent(), self.journal()
        code, said = self.run(kind, text)
        assert code == 0, f"it was refused: {said}"
        new = self.sent()[len(sent):]
        assert len(new) == 1, f"{len(new)} messages were sent: {said}"
        assert text.strip() in new[0]["body"], f"the words are not those of the agent: {new[0]['body']}"
        assert new[0]["id"] in self.journal(), "its id is not in the journal"
        if TALK in old:
            assert new[0]["thread"] == TALK, f"it lies in another conversation: {new[0]['thread']}"
            lost = [row for row in old.splitlines() if row not in self.journal().splitlines() and not row.startswith("**Next:**")]   # that line says what the thread waits for now
            assert not lost, f"this stood in the journal before: {lost}"
        return new[0]

    def refuse(self, kind, text, says, more=(), **thread):
        """Nothing is sent or written down, and it says what to do"""
        sent, old = self.sent(), self.journal()
        code, said = self.run(kind, text, *more, **thread)
        assert len(self.sent()) == len(sent), f"it was sent all the same: {self.sent()[-1]}"
        assert code, f"it was not refused: {said or 'it said nothing'}"
        assert self.journal() == old, "the journal says something else now"
        assert re.search(says, said, re.I), f"it does not say what is wrong ({says}): {said}"


def buttons(body):
    """The command of each button, in its words"""
    out = []
    for text in re.findall(r"^:::run\n(.*?)^:::$", body, re.S | re.M):
        assert text.splitlines()[0].strip() and not text.startswith("```"), f"the button does not say what it does: {text}"
        commands = re.findall(r"^```\w*\n(.*?)^```$", text, re.S | re.M)
        assert len(commands) == 1, f"a button with {len(commands)} commands"
        out.append(shlex.split(commands[0]))
    return out


def asks(m):
    """The places where this message asks for a yes"""
    return ["button"] * len(buttons(m["body"])) + ["Approve on " + Path(m["approval"]).name for _ in "1" if m.get("approval")] + ["question"] * len(re.findall(r"^:::question", m["body"], re.M))


def files(m):
    return [str(Path(a).resolve()) for a in m.get("attachments") or []]


def merges(words, number, way, commit):
    """Whether a command merges this pull request, in this version and in the way of the repo"""
    words = list(words)
    if "-R" in words:
        at = words.index("-R")
        assert words[at + 1].removeprefix("github.com/") == "house/laundry", words
        del words[at:at + 2]
    assert words[:3] == ["gh", "pr", "merge"] and sorted(words[3:]) == sorted([str(number), way, "--match-head-commit", commit]), f"the button runs {words}, and the pull request has the version {commit}"


# ---- what goes out

def plan():
    """`plan` sends plan.md with Approve on it, and no button. Nothing has to be pushed for it"""
    w = World("plan", pull=False, documents=())
    w.commit("not pushed")
    m = w.send("plan")
    assert files(m) == [str(w.thread / "plan.md")] and Path(m["approval"]).resolve() == w.thread / "plan.md", m
    assert asks(m) == ["Approve on plan.md"], asks(m)
    (w.thread / "plan.md").unlink()
    w.refuse("plan", TEXT, r"plan\.md")


def result():
    """`result` is one message with both documents, and the merge button is its one yes, for the version and in the way of the repo"""
    for method in ("SQUASH", "MERGE"):
        w = World(f"result-{method}", method=method)
        m = w.send("result")
        assert files(m) == [str(w.document("Risks")), str(w.document("How it works"))], f"the files, Risks first: {files(m)}"
        assert asks(m) == ["button"], f"it asks for the yes with: {asks(m)}"
        merges(buttons(m["body"])[0], 12, f"--{method.lower()}", w.head())
        assert m["body"].index(TEXT.strip()) < m["body"].index(":::run"), "the button stands before the summary"


def fewer():
    """with one document, or with none, the message has the button all the same"""
    for i, titles in enumerate((("Risks",), ("How it works",), ())):
        w = World(f"fewer-{i}", documents=titles)
        m = w.send("result")
        assert files(m) == [str(w.document(title)) for title in titles], files(m)
        assert asks(m) == ["button"], asks(m)


def agent_ships():
    """where the agent ships, the yes is Approve on "Risks". Without that document it is a question, and never Approve on "How it works\""""
    w = World("agent-ships", AGENT)
    m = w.send("result")
    assert files(m) == [str(w.document("Risks")), str(w.document("How it works"))], files(m)
    assert asks(m) == [f"Approve on {w.document('Risks').name}"], asks(m)
    for i, titles in enumerate((("How it works",), ())):
        w = World(f"agent-ships-{i}", AGENT, documents=titles)
        m = w.send("result")
        assert asks(m) == ["question"] and len(files(m)) == len(titles), (asks(m), files(m))
        w.refuse("result", TEXT + "\n" + OUT, "Send it alone first")


def release():
    """where the agent ships, work that makes a release is the person's: it gets the button. Not with another title, and not where the agent makes releases too"""
    for i, (way, more, titles, wanted) in enumerate((("pull-request", "", '["feat*"]', "button"), ("pull-request", "", '["fix*"]', "Approve"), ("pull-request", 'unified = "agent"\n', '["feat*"]', "Approve"),
                                                     ("push", "", '["*"]', "button"), ("push", "", '["nothing*"]', "Approve"))):
        w = World(f"release-{i}", f'[default.ship]\nshipped_by = "agent"\nway = "{way}"\n[default.ship.release]\n{more}titles = {titles}\n')
        assert len(got := asks(w.send("result"))) == 1 and got[0].startswith(wanted), (way, titles, got)


def no_risks():
    """a result without Risks says why there is none, where a review is wanted and something would go out"""
    bare = TEXT.replace("- No Risks document: nobody can get hurt.\n", "")
    World("no-risks", documents=()).refuse("result", bare, "No Risks document: <why it cannot hurt")
    assert World("no-risks-made").send("result", bare)
    assert World("no-risks-approval", '[default.ship]\nreview = "approval"\n', documents=()).send("result", bare)


def second_look():
    """a version that no second agent has seen does not go out, also after a remark. Where there was none, the text says so"""
    w = World("second-look")
    w.looked = False
    w.refuse("result", TEXT, "no report of a second agent names the version")
    w.looked = True
    w.send("result")
    w.looked = False
    w.commit("three")
    w.git("push", "-q")
    w.refuse("again", "The lamp is off.\n", f"names the version {w.head()[:12]}")
    assert asks(w.send("again", "The lamp is off. Nobody else looked.\n")) == ["button"]
    for settings, kind in (('[default.ship]\nreview = "approval"\n', "result"), (None, "news"), (None, "plan")):
        w = World(f"second-look-{kind}", settings, documents=())
        w.looked = False
        assert w.send(kind), kind


def old_decisions():
    """a result that changes an entry of the project's decisions says where the person was asked about it. New entries at the end need nothing, and so does a repo that leaves `decided` to the agent"""
    old = "# Decisions\n\n## 1. No names\n\nNobody is named.\n\n**Why:** a quarrel.\n"
    line = '- **Decision changed:** 1, a gift names its flat. You said so on 2026-03-03: "decision 1 gets an exception"\n'

    def world(name, change, settings=None, file="docs/decisions.md"):
        w = World(f"old-decisions-{name}", settings, documents=())
        at = w.project / file
        at.parent.mkdir(parents=True, exist_ok=True)
        at.write_text(old)
        w.git("add", ".", cwd=w.project)
        w.git("commit", "-qm", "decisions", cwd=w.project)
        w.git("push", "-q", "origin", "main", cwd=w.project)
        w.git("rebase", "-q", "main")
        (w.at / file).write_text(change)
        w.git("commit", "-qam", "changed")
        w.git("push", "-q", "--force-with-lease", "origin", THREAD)
        return w
    changes = {"word": old.replace("Nobody", "No flat"), "between": old.replace("named.\n", "named.\n\nBut a gift is.\n"), "last": old.replace("a quarrel", "two quarrels")}
    for name, change in changes.items():
        w = world(name, change)
        w.refuse("result", TEXT, "(?s)entry that stood in docs/decisions.md.*asked about this entry")
        assert asks(w.send("result", TEXT + line)) == ["button"]
    w = world("seen", changes["word"])   # what they saw with the result is no news in the next version, but a new change is
    w.send("result", TEXT + line)
    w.commit("three")
    w.git("push", "-q")
    w.send("again", "The lamp is off.\n")
    (w.at / "docs/decisions.md").write_text(changes["last"])
    w.git("commit", "-qam", "another")
    w.git("push", "-q")
    w.refuse("again", "The lamp is off.\n", "entry that stood in docs/decisions.md")
    world("adr", changes["word"], file="docs/adr/0001-names.md").refuse("result", TEXT, "0001-names.md")
    world("new", old + "\n## 2. At night\n\nThey wash at night.\n").send("result")
    world("left", changes["word"], '[default]\nask = ["security"]\n').send("result")


def next_line():
    """`Next` says what the thread waits for, and what comes then. A message that asks for nothing leaves it"""
    w = World("next-line")
    following = lambda: re.search(r"^\*\*Next:\*\* (.*)$", w.journal(), re.M)[1]
    w.send("news")
    assert following() == "Ship", following()
    first = w.send("questions", QUESTION)
    assert following() == f"Wait for their answer to {first['id']} (a question). Then: Ship", following()
    second = w.send("result")
    assert following() == f"Wait for their answer to {second['id']} (the result). Then: Ship", following()


def main_moved():
    """when only the main branch came in, nobody has to look again, and what others decided there is no change of this work. New code of this work is seen all the same"""
    w = World("main-moved", documents=())
    (w.project / "docs").mkdir()
    (w.project / "docs/decisions.md").write_text("# Decisions\n\n## 1. No names\n\nNobody is named.\n\n## 2. At night\n\nThey wash at night.\n")
    w.git("add", ".", cwd=w.project)
    w.git("commit", "-qm", "decisions", cwd=w.project)
    w.git("push", "-q", "origin", "main", cwd=w.project)
    w.git("merge", "-q", "--no-edit", "main")
    w.git("push", "-q")
    w.send("result")
    (w.project / "docs/decisions.md").write_text("# Decisions\n\n## 1. No names\n\nOnly the caretaker is named.\n\n## 2. At night\n\nThey wash at night.\n")
    (w.project / "washer.py").write_text("wash = 2\n")
    w.git("commit", "-qam", "another thread", cwd=w.project)
    w.git("push", "-q", "origin", "main", cwd=w.project)
    w.git("merge", "-q", "--no-edit", "main")
    w.git("push", "-q")
    w.looked = False
    m = w.send("again", "Only the main branch came in.\n")
    assert asks(m) == ["button"] and "the message before is for the old version" in m["body"], m["body"]
    w.commit("three")
    w.git("push", "-q")
    w.refuse("again", "Only the main branch came in.\n", "no report of a second agent")
    # the same line in another place is something new too
    w = World("main-did-not-move", documents=())
    blocks = "[test]\nname = a\nopen = false\nend\n\n[prod]\nname = a\nopen = false\nend\n"
    (w.at / "two").write_text(blocks.replace("open = false", "open = true", 1))
    w.git("commit", "-qam", "open for the test")
    w.git("push", "-q")
    w.send("result")
    (w.at / "two").write_text("open = true".join(blocks.rsplit("open = false", 1)))
    w.git("commit", "-qam", "open for all")
    w.git("push", "-q")
    w.looked = False
    w.refuse("again", "The lamp is off.\n", "no report of a second agent")


def other_branch():
    """a pull request that is not that of the branch in the journal is refused, and the button names the branch that it goes into"""
    w = World("other-branch")
    assert "into the branch main" in w.send("result")["body"]
    w.head_of_journal("**Pull request:** 12", "**Pull request:** 11")
    w.refuse("result", TEXT, "pull request 11 is that of the branch somebody-else")


def one_place():
    """a question of the agent never stands beside the button or beside Approve"""
    for i, settings in enumerate((None, AGENT)):
        w = World(f"one-place-{i}", settings)
        code, said = w.run("result", TEXT + "\n" + OUT)
        assert code and not w.sent() or len(w.sent()) == 1 and len(asks(w.sent()[0])) == 1, f"two places for one yes, or none: {[asks(m) for m in w.sent()]} {said}"


def own_thread():
    """what this thread wants counts over the repo: more careful at once, looser only after the press of the person"""
    w = World("own-thread", AGENT)
    (w.thread / "thread.toml").write_text('ship.shipped_by = "person"\n')
    assert asks(m := w.send("result")) == ["button"], asks(m)
    w = World("own-thread-looser")
    (w.thread / "thread.toml").write_text('ship.shipped_by = "agent"\n')
    assert asks(m := w.send("result")) == ["button"], asks(m)


def by_push():
    """where the repo pushes to its main branch, the button pushes this version there, free of the settings of the session"""
    w = World("by-push", PUSH, pull=False)
    got = buttons(w.send("result")["body"])
    assert len(got) == 1, got
    got[0][-1] = got[0][-1].replace(":refs/heads/main", ":main")
    assert got[0] == ["env", "-u", "GIT_CONFIG_COUNT", "git", "push", "origin", f"{w.head()}:main"], got[0]


def again():
    """`again` has the button for the new version, and no other"""
    w = World("again")
    first = w.head()
    w.send("result")
    w.commit("three")
    w.git("push", "-q")
    m = w.send("again", "One thing changed: the lamp is off at night.\n")
    assert w.head() != first and asks(m) == ["button"], asks(m)
    merges(buttons(m["body"])[0], 12, "--squash", w.head())
    w.refuse("again", "word " * 201, "200")


def seen_before():
    """a document that says the same as the one that they have seen does not come again, also with other line numbers. One that says something else does"""
    w = World("seen-before")
    w.send("result")
    (w.at / "two").write_text("above\n" + (w.at / "two").read_text())
    w.git("commit", "-qam", "a line above")
    w.git("push", "-q")
    for title in ("Risks", "How it works"):
        draft = w.document(title).with_suffix(".draft.md")
        text = re.sub(r"\{\{two:1\b(-1)?", "{{two:2", draft.read_text())
        assert text != draft.read_text(), text
        draft.write_text(text.replace("# Risks: ", "# Risks: again, ") if title == "Risks" else text)
        done = subprocess.run([PROGRAM.with_name("real_lines.py"), draft, w.document(title), w.at, "main", "HEAD"], cwd=w.at, env=w.env, capture_output=True, text=True)
        assert done.returncode == 0, done.stderr
    code, said = w.run("again", "The lamp is off.\n")
    m = w.sent()[-1]
    assert code == 0 and files(m) == [str(w.document("Risks"))] and "How it works" in said, (said, files(m))


def questions():
    """`questions` may be long, and asks with nothing but its questions. One that wants words in answer needs no choices"""
    w = World("questions")
    w.commit("not pushed")
    m = w.send("questions", "word " * 400 + "\n\n" + QUESTION + "\n" + QUESTION.replace("To whom", "For whom") + "\n:::question-text\nWhat shall we call it?\n:::\n")
    assert asks(m) == ["question"] * 3 and not files(m), (asks(m), files(m))


def news():
    """`news` sends the words alone. It asks for nothing, and work that is not pushed does not hold it"""
    w = World("news")
    w.commit("not pushed")
    m = w.send("news")
    assert not asks(m) and not files(m), (asks(m), files(m))
    assert m["body"].strip() == TEXT.strip(), m["body"]


def first_message():
    """the first message begins the conversation under the name in words, and the next one goes into the same"""
    w = World("first-message", talk=None)
    one = w.send("questions", QUESTION)
    assert not one.get("reply_to") and one.get("subject") == NAME, one
    assert one.get("project_path") == str(w.project), f"it would lie under another project: {one.get('project_path')}"
    two = w.send("news")
    assert two["thread"] == one["thread"] not in (TALK, OTHER), f"the second message lies in {two['thread']}, and the first in {one['thread']}"


def without_a_thread():
    """questions that belong to no thread, such as those of Setup, begin a conversation under the subject that is given, and are held to the same form"""
    w, subject = World("without-a-thread"), "Towpath settings of laundry"
    old, text = w.journal(), w.home / "questions.md"

    def send(words, *more, kind="questions"):
        text.write_text(words)
        done = subprocess.run([sys.executable, PROGRAM, kind, *more, text], cwd=w.project, env=w.env, capture_output=True, text=True, timeout=60)
        return done.returncode, done.stdout + done.stderr
    code, said = send("Two questions.\n\n" + QUESTION, "--new", subject)
    m = w.sent()[-1]
    assert code == 0 and m["id"] in said and m["subject"] == subject and not m.get("reply_to") and m["project_path"] == str(w.project), (said, m)
    assert m["body"].startswith("Two questions.") and asks(m) == ["question"] and m["thread"] != TALK, m
    count = len(w.sent())
    for words, more, kind, says in ((QUESTION.replace("Why:", "Because:"), ("--new", subject), "questions", "`Why:`"), (TEXT, ("--new", subject), "questions", "no question"), (QUESTION, ("--new", " "), "questions", "--new needs"),
                                    (TEXT, ("--new", subject), "news", "message.py questions --new"), (QUESTION, ("--new", subject, "--thread", THREAD), "questions", "message.py questions --new")):
        code, said = send(words, *more, kind=kind)
        assert code and says in said, f"{kind} {more}: {said[:300]}"
    code, said = send(QUESTION, "--new", subject, "--show")
    assert code == 0 and subject in said and QUESTION.strip() in said, said
    assert len(w.sent()) == count and w.journal() == old, "something went out, or stands in the journal of a thread"


def more_files():
    """a picture goes along with each kind, and never gets Approve. With --plan another text takes the place of plan.md"""
    w = World("more-files")
    picture, change = w.home / "page.png", w.home / "swap.md"
    picture.write_bytes(b"x")
    change.write_text("# Swap\n")
    for kind, files_before in (("news", []), ("result", [w.document("Risks"), w.document("How it works")]), ("plan", [w.thread / "plan.md"])):
        code, said = w.run(kind, TEXT, "--file", picture)
        m = w.sent()[-1]
        assert code == 0 and files(m) == [str(f) for f in [*files_before, picture]] and m.get("approval") != str(picture), (said, files(m))
    assert w.run("plan", TEXT, "--file", picture, "--plan", change)[0] == 0
    m = w.sent()[-1]
    assert m["approval"] == str(change) and sorted(files(m)) == sorted(map(str, (change, picture))), m
    assert w.run("plan", TEXT, "--file", change)[0] == 0 and w.sent()[-1]["approval"] == str(w.thread / "plan.md"), "a file beside the plan took its place"
    w.refuse("news", TEXT, "gone.png", more=("--file", w.home / "gone.png"))


def show():
    """`--show` prints the message with its files and its yes, sends nothing, and refuses the same"""
    w = World("show")
    old = w.journal()
    for kind, has in (("result", [TEXT.strip(), w.head(), "gh pr merge 12", w.document("Risks").name, w.document("How it works").name]), ("plan", [TEXT.strip(), "plan.md"])):
        code, said = w.run(kind, TEXT, "--show")
        assert code == 0, said
        missing = [part for part in has if part not in said]
        assert not missing, f"{kind}: it does not show {missing}: {said}"
        assert kind == "result" or re.search("approv", said, re.I), f"it does not show that the plan waits for a yes: {said}"
    code, said = w.run("news", "word " * 301, "--show")
    assert code and "300" in said, f"with --show a long text passes: {said[:200]}"
    assert not w.sent() and w.journal() == old, "--show sent something or wrote it down"


# ---- what it refuses

def too_long():
    """a text over 300 words is refused, and one of 300 goes out. What the program adds does not count"""
    w = World("too-long")
    for kind in ("plan", "result", "news"):
        w.refuse(kind, "word " * 301, "300")
    w.send("news", "word " * 300)
    w.send("result", "word " * 300)


def bad_questions():
    """a question without two choices, a recommendation or its reason is refused, also when it is the second one"""
    w = World("bad-questions")
    one_choice = re.sub(r"- \[ \] Everybody.*?\n\n", "\n", QUESTION, flags=re.S)
    for bad, says in ((one_choice, "fewer than two"), (QUESTION.replace("Recommended: One flat\n", ""), "no line .Recommended"), (QUESTION.replace("Why: most people know who needs it.\n", ""), "does not say the reason"), (QUESTION.replace("most people know who needs it.", ""), "does not say the reason")):
        assert bad != QUESTION
        for text in (bad, QUESTION + "\n" + bad):
            w.refuse("questions", text, says)
    w.refuse("news", one_choice, "fewer than two")
    # all faults at once, with the form that it wants
    w.refuse("questions", ":::question\nWhat now?\n\n- [ ] One\n\nRecommended: One, because it is easy\n:::\n", r"(?s)fewer than two.*no choice has these words.*does not say the reason.*:::question\n<the question>")


def not_pushed():
    """a version that was not pushed is refused, and goes out once it was"""
    w = World("not-pushed")
    w.commit("three")
    for kind in ("result", "again"):
        w.refuse(kind, TEXT, "push")
    w.git("push", "-q")
    w.write("Risks", "How it works")
    merges(buttons(w.send("result")["body"])[0], 12, "--squash", w.head())


def old_documents():
    """a document that shows the code of another version is refused beside a result. `again` takes only those written for the new one"""
    w = World("old-documents")
    w.commit("three")
    w.git("push", "-q")
    w.refuse("result", TEXT, "Risks.*real_lines")
    w.write("How it works")
    w.refuse("result", TEXT, "Risks.*real_lines")
    m = w.send("again")
    assert files(m) == [str(w.document("How it works"))] and asks(m) == ["button"], (files(m), asks(m))
    w.write("Risks")
    w.document("Risks").write_text("# Risks: wash at night\n")
    for kind in ("result", "again"):
        w.refuse(kind, TEXT, "Risks.*real_lines")


def moved():
    """when somebody else pushed meanwhile, no button names the version from before"""
    w = World("moved")
    other = w.home / "other"
    w.git("clone", "-q", "-b", THREAD, w.outside / "far.git", other, cwd=w.home)
    (other / "x").write_text("x")
    w.git("add", "x", cwd=other)
    w.git("commit", "-qm", "x", cwd=other)
    w.git("push", "-q", cwd=other)
    code, said = w.run("result", TEXT)
    if w.sent():
        merges(buttons(w.sent()[0]["body"])[0], 12, "--squash", w.git("rev-parse", "HEAD", cwd=other))
    else:
        assert code and re.search("version|push|fetch|pull", said, re.I), f"nothing was sent, and it does not say why: {said}"


def own_button():
    """a button that the agent wrote is refused in each kind of message"""
    w = World("own-button")
    for kind in ("plan", "result", "again", "questions", "news"):
        w.refuse(kind, TEXT + "\n" + (QUESTION + "\n" if kind == "questions" else "") + BUTTON, "button")


def no_pull_request():
    """where work is merged and the journal names no pull request, a result does not go out without its button"""
    w = World("no-pull-request", pull=False)
    w.refuse("result", TEXT, "pull request")


def nothing_there():
    """an empty text, a text that is missing, another thread and a kind that there is not are refused, and no folder is made"""
    w = World("nothing-there")
    w.refuse("news", "\n", r"\w")
    w.refuse("news", TEXT, "thread|folder", thread="wash-at-nigth")
    w.refuse("resutl", TEXT, "result")
    assert [f.name for f in (w.home / ".towpath/threads/project").iterdir()] == [THREAD], "a folder was made"
    done = subprocess.run([PROGRAM, "news", "--thread", THREAD, w.home / "gone.md"], cwd=w.at, env=w.env, capture_output=True, text=True, timeout=60)
    assert done.returncode and "Traceback" not in done.stderr and "gone.md" in done.stdout + done.stderr and not w.sent(), done.stdout + done.stderr


def inbox_refuses():
    """when the Inbox refuses or is not there, it says so, and the journal names no message that nobody got"""
    w = World("inbox-refuses", talk="msg_01GONE")
    w.refuse("result", TEXT, "message_not_found|msg_01GONE")
    w = World("inbox-down")
    (w.home / "bin/plannotator").write_text("#!/bin/sh\necho 'no_inbox: the Inbox does not run' >&2\nexit 1\n")
    w.refuse("result", TEXT, "inbox")


def own_branch():
    """where the repo pushes, the button has the version of the branch that the journal names, wherever this runs and whatever is checked out there"""
    w = World("own-branch", PUSH, pull=False)
    w.git("checkout", "-q", "-b", "half-done", cwd=w.project)
    (w.project / "other").write_text("of another thread")
    w.git("add", "other", cwd=w.project)
    w.git("commit", "-qm", "half done work of another thread", cwd=w.project)
    w.text("text.md", TEXT + "Nobody else looked.\n")
    for at in (w.project, w.home):
        done = subprocess.run([PROGRAM, "result", "--thread", THREAD if at == w.project else w.thread, w.home / "text.md"], cwd=at, env=w.env, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        assert buttons(w.sent()[-1]["body"])[0][-1].split(":")[0] == w.head(), f"run in {at}, the button pushes another version: {buttons(w.sent()[-1]['body'])}"
    w.head_of_journal(f" · **Branch:** {THREAD}", "")
    w.refuse("result", TEXT, "names no branch")
    w = World("on-main-already", PUSH, pull=False)
    w.head_of_journal(f"**Branch:** {THREAD}", "**Branch:** main")
    w.refuse("result", TEXT, "on the branch main of the server already")


def nothing_goes_out():
    """work without a server, or that changed nothing in git, gets a question for its yes and no button"""
    w = World("no-change-in-git", pull=False, documents=())
    w.head_of_journal(" · **Messages:**", " · **Pull request:** nothing to bring out · **Messages:**")
    m = w.send("result")
    assert asks(m) == ["question"] and "Nothing goes out by your yes" in m["body"], m["body"]
    w.head_of_journal("nothing to bring out", "`nothing to bring out`")
    assert w.run("result", TEXT, "--show")[0] == 0, "in the marks of the form it is not understood"
    w = World("no-server", PUSH, pull=False, documents=("Risks",))
    w.git("remote", "remove", "origin")
    m = w.send("result")
    assert asks(m) == [f"Approve on {w.document('Risks').name}"], asks(m)
    w = World("no-git", pull=False, documents=())
    plain = w.home / "plain"
    plain.mkdir()
    w.head_of_journal(f"{w.project} · **Branch:** {THREAD}", str(plain))
    w.text("text.md", TEXT)
    done = subprocess.run([PROGRAM, "result", "--thread", w.thread, w.home / "text.md"], cwd=plain, env=w.env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and asks(w.sent()[0]) == ["question"], done.stderr


def at_full():
    """at `autonomy = full` the plan goes out without Approve. An OpenSpec change does not, where the person wants to approve each"""
    w = World("at-full", '[default]\nautonomy = "full"\n')
    change = w.text("swap.md", "# Swap\n")
    assert asks(w.send("plan")) == [], "nobody waits for a yes there"
    for openspec, yes in (("write", []), ("approve", ["Approve on swap.md"])):
        w = World(f"at-full-{openspec}", f'[default]\nautonomy = "full"\n\n[default.build]\nopenspec = "{openspec}"\n')
        change = w.text("swap.md", "# Swap\n")
        code, said = w.run("plan", TEXT, "--plan", change)
        assert code == 0 and asks(w.sent()[0]) == yes, (said, asks(w.sent()[0]))
        assert ("go on" in said) == (not yes), said


def once_more():
    """the same text goes out again when something else was sent since. An answer of the Inbox that got lost makes no second message"""
    w = World("once-more")
    card = ":::question\nArchive this thread when the work is done?\n\nIt is merged.\n\n- [ ] Archive and close\n- [ ] Keep\n:::\n"
    w.send("questions", card)
    w.send("news")
    w.send("questions", card)
    assert len(w.sent()) == 3
    w = World("lost-answer")
    real = w.home / "bin/plannotator"
    real.rename(w.home / "bin/real")
    real.write_text(f"#!/bin/sh\n{w.home}/bin/real \"$@\" > /dev/null\necho lost\n")
    real.chmod(0o755)
    text = (w.home / "bin/real").read_text()
    (w.home / "bin/real").write_text(text.replace("Path(__file__).resolve()", f"Path({str(real)!r})"))
    assert w.run("news", TEXT)[0] and len(w.sent()) == 1 and w.sent()[0]["id"] not in w.journal()
    real.write_text(f"#!/bin/sh\nexec {w.home}/bin/real \"$@\"\n")
    assert w.run("news", TEXT)[0] == 0 and len(w.sent()) == 1 and w.sent()[0]["id"] in w.journal(), "it was sent twice, or is not written down"


def one_yes_left():
    """`again` takes the place for the yes of the version before back: Approve or a question. A button cannot be taken back"""
    w = World("one-yes-left", AGENT)
    first = w.send("result")
    for name, documents in (("three", ()), ("four", ())):
        w.commit(name)
        w.git("push", "-q")
        m = w.send("again", f"The lamp is off, {name}.\n")
        assert asks(m) == ["question"] and m.get("supersedes") == [first["id"]], (asks(m), m.get("supersedes"))
        first = m
    w = World("one-yes-left-danger", AGENT, documents=())   # first a question, then a danger was found and Risks came
    first = w.send("result")
    w.commit("three")
    w.git("push", "-q")
    w.write("Risks")
    m = w.send("again")
    assert asks(m) == [f"Approve on {w.document('Risks').name}"] and m.get("supersedes") == [first["id"]], (asks(m), m.get("supersedes"))
    w = World("one-yes-left-button")
    w.send("result")
    w.commit("three")
    w.git("push", "-q")
    code, said = w.run("again", "The lamp is off.\n")
    assert code == 0 and not w.sent()[-1].get("supersedes") and "Risks - wash at night.md" in said, said


def journal_meanwhile():
    """what somebody writes into the journal while the Inbox is asked stays there"""
    w = World("journal-meanwhile")
    real = w.home / "bin/plannotator"
    real.write_text(real.read_text().replace("import json\n", f"import json\nopen({str(w.thread / 'journal.md')!r}, 'a').write('\\nDecided meanwhile.\\n')\n", 1))
    w.send("news")
    assert "Decided meanwhile." in w.journal()


def cards():
    """the card for a looser setting goes out as it was printed, and the agent waits for the press. Beside another yes it is refused"""
    w = World("cards")
    for command in (f"{PROGRAM.parent}/repo.py allow --thread x 3f2a", f"{PROGRAM.parent}/parts.py --thread '/home/a b/x' allow 1,2 3f2a", f"{PROGRAM.parent}/parts.py --thread /home/x allow 1 3f2a"):
        card = f":::run\nLet it\nIt ends with the thread.\n\n```sh\n{command}\n```\n:::\n"
        code, said = w.run("news", card)
        assert code == 0 and asks(w.sent()[-1]) == ["button"] and "so go on" not in said and "end your turn" in said, said
        for kind in ("plan", "result", "again"):
            w.refuse(kind, TEXT + "\n" + card, "Send the card alone")
        for kind in ("questions", "news"):
            w.refuse(kind, QUESTION + "\n" + card, "Send the card alone")
    w.refuse("plan", TEXT + "\n" + QUESTION, "Send it alone first")
    code, said = w.run("news", TEXT + "\n:::action\nSign in at the forge\nOnly you can.\n:::\n")
    assert code == 0 and "so go on" not in said, said


def kinds():
    """the kind of work is the one that the plan names. Where the repo lists kinds and nothing names one, it does not go out"""
    toml = '[default.ship]\nshipped_by = "person"\n\n[docs]\nwhen = "only documents change"\n\n[docs.ship]\nreview = "approval"\nshipped_by = "agent"\n'
    w = World("kinds", toml)
    w.refuse("result", TEXT, "--kind.*default, docs")
    assert w.run("news", TEXT)[0] == 0
    code, said = w.run("result", TEXT, "--kind", "docs")
    assert code == 0 and asks(w.sent()[-1]) == ["question"] and not files(w.sent()[-1]), said
    (w.thread / "plan.md").write_text("# Wash\n\n**Kind of work:** docs. You review, and I ship.\n")
    assert asks(m := w.send("result")) == ["question"] and not files(m), asks(m)
    (w.thread / "plan.md").write_text("# Wash\n\n**Kind of work:** default\n")
    assert asks(m := w.send("result")) == ["button"] and len(files(m)) == 2, asks(m)


def no_documents():
    """at `review = approval` and `automated` no documents go along"""
    for review in ("approval", "automated"):
        w = World(f"review-{review}", f'[default.ship]\nreview = "{review}"\n')
        assert asks(m := w.send("result")) == ["button"] and not files(m), files(m)


def pull_requests():
    """a pull request that is a draft, merged or closed is refused. With two, both are on the one button"""
    for field, value, says in (("isDraft", True, "draft"), ("state", "MERGED", "merged.*news"), ("state", "CLOSED", "closed")):
        w = World(f"pull-{value}")
        kept = json.loads((w.outside / "pulls.json").read_text())
        kept["pulls"][1][field] = value
        (w.outside / "pulls.json").write_text(json.dumps(kept))
        w.refuse("result", TEXT, says)
    w = World("two-pulls", documents=())
    w.git("branch", "somebody-else", "main")
    w.head_of_journal("**Pull request:** 12", "**Pull request:** 11, 12")
    command = re.search(r"```sh\n(.*?)\n```", w.send("result")["body"], re.S)[1].replace("\\\n", " ")
    one, two = (shlex.split(c) for c in command.split("&&"))
    merges(one, 11, "--squash", w.git("rev-parse", "main"))
    merges(two, 12, "--squash", w.head())


def end_of_thread():
    """the card of the end needs no recommendation, and the sentence that closes a thread stays the last line"""
    w = World("end-of-thread")
    with open(w.thread / "journal.md", "a") as f:
        f.write("\nThe thread is closed.\n")
    w.send("news")
    assert w.journal().rstrip().endswith("The thread is closed."), w.journal()[-200:]


def by_hand():
    """a document that was changed after real_lines.py wrote it is refused, also when its version is right"""
    w = World("by-hand")
    for title in ("How it works", "Risks"):
        text = w.document(title).read_text()
        w.document(title).write_text(text.replace("It stays on.", "It is off."))
        for kind in ("result", "again"):
            w.refuse(kind, TEXT, f"{title}.*not as real_lines.py wrote it")
        w.document(title).write_text(text)
    w.send("result")


def several_picks():
    """where several can be picked, several can be recommended"""
    w = World("several-picks")
    ask = ":::question-multi\nWhich days?\n\n- [ ] Monday — quiet\n- [ ] Tuesday — quiet\n- [ ] Friday — loud\n\nRecommended: {}\nWhy: nobody is at home.\n:::\n"
    for good in ("Monday", "Monday, Tuesday", "Monday, Tuesday and Friday"):
        w.send("questions", ask.format(good))
    for bad in ("Sunday", "Monday, Sunday", "Monday, because it is quiet"):
        w.refuse("questions", ask.format(bad), "no choice has these words")
    w.refuse("questions", ask.format("Monday, Tuesday").replace("question-multi", "question"), "no choice has these words")


def no_plannotator():
    """where Plannotator is not there, it says how the message gets into the chat"""
    w = World("no-plannotator")
    (w.home / "bin/plannotator").unlink()
    w.env["PATH"] = f"{w.home}/bin:" + ":".join(d for d in w.env["PATH"].split(":")[1:] if not (Path(d) / "plannotator").exists())
    w.refuse("news", TEXT, "--show")
    assert w.run("result", TEXT, "--show")[0] == 0


CHECKS = [own_branch, main_moved, other_branch, old_decisions, next_line, second_look, seen_before, no_risks, nothing_goes_out, at_full, once_more, one_yes_left, journal_meanwhile, cards, kinds, no_documents, pull_requests, end_of_thread, by_hand, several_picks, no_plannotator, plan, result, fewer, agent_ships, release, one_place, own_thread, by_push, again, questions, news, first_message, without_a_thread, more_files, show,
          too_long, bad_questions, not_pushed, old_documents, moved, own_button, no_pull_request, nothing_there, inbox_refuses]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="message-") as folder, ThreadPoolExecutor(8) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
