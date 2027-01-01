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
TOP = None
NAME, THREAD = "Wash at night", "wash-at-night"
TALK, OTHER = "msg_01TALK", "msg_01OTHER"   # the conversation of this thread, and that of another one
TEXT = 'The machines wash at night now, für alla in the house.\n\n- **What breaks:** nothing — the old "quiet" list still works.\n- **Not checked:** the lamp in the cellar.\n'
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
        self.home = TOP / name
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

    def head(self):
        return self.git("rev-parse", "HEAD")

    def write(self, *titles):
        """The documents of the review as real_lines.py ends them: with the version whose code they show"""
        for title in titles:
            self.document(title).write_text(f"# {title}: wash at night\n\nThe code is that of version `{self.head()[:12]}`.\n")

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
            lost = [row for row in old.splitlines() if row not in self.journal().splitlines()]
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
        m = w.send("result", TEXT + "\n" + OUT)
        assert asks(m) == ["question"] and len(files(m)) == len(titles), (asks(m), files(m))
        code, said = w.run("result", TEXT)   # the text asks nothing. Then the program asks, or it does not go out
        assert code and re.search("question", said, re.I) and len(w.sent()) == 1 or len(w.sent()) == 2 and asks(w.sent()[1]) == ["question"], f"a result went out that asks for nothing: {said}"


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


def more_files():
    """a picture goes along with each kind, and never gets Approve. Another text takes the place of plan.md"""
    w = World("more-files")
    picture, change = w.home / "page.png", w.home / "swap.md"
    picture.write_bytes(b"x")
    change.write_text("# Swap\n")
    for kind, files_before in (("news", []), ("result", [w.document("Risks"), w.document("How it works")]), ("plan", [w.thread / "plan.md"])):
        code, said = w.run(kind, TEXT, "--file", picture)
        m = w.sent()[-1]
        assert code == 0 and files(m) == [str(f) for f in [*files_before, picture]] and m.get("approval") != str(picture), (said, files(m))
    assert w.run("plan", TEXT, "--file", picture, "--file", change)[0] == 0
    m = w.sent()[-1]
    assert m["approval"] == str(change) and sorted(files(m)) == sorted(map(str, (change, picture))), m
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
    for kind in ("plan", "result", "again", "news"):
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


CHECKS = [plan, result, fewer, agent_ships, one_place, own_thread, by_push, again, questions, news, first_message, more_files, show,
          too_long, bad_questions, not_pushed, old_documents, moved, own_button, no_pull_request, nothing_there, inbox_refuses]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="message-") as folder, ThreadPoolExecutor(8) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
