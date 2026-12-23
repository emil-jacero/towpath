#!/usr/bin/env python3
"""Tries the list of the parts, as the agent of a main thread uses it.   python3 tests/parts.py

Every call runs in a throwaway home folder, with a stand-in for Plannotator that keeps the checklist that it is given.
After each call the checklist is held against the list.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/parts.py"
sys.path.insert(0, str(PROGRAM.parent))
import parts as program  # noqa: E402

STAND_IN = """#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home = Path(os.environ["HOME"])
if (home / "down").exists():
    sys.exit("no_inbox: Plannotator is not running")
assert sys.argv[1:4] == ["inbox", "call", "steps"], sys.argv
steps = json.loads(sys.argv[4])
assert steps["thread_id"] == "msg_1" and len(steps["steps"]) <= 12, steps
assert all(len(s["step"]) <= 80 and len(s.get("note", "")) <= 80 and s["status"] in ("todo", "doing", "done", "waiting", "dropped") for s in steps["steps"]), steps
(home / "steps.json").write_text(json.dumps(steps["steps"]))
"""
TEXT = """Every place that greets somebody uses the same greeting.

## Parts

- [ ] 1. greeter: gives the greeting for a language
  - State: designing · Needs: nothing
- [ ] 2. page: shows the greeting
  - Needs: 1
- [ ] 3. bot: answers with the greeting
  - State: designing · Needs: 1
- [ ] 4. page: a switch for the language
  - State: designing · Needs: 2

## What passes between the parts
- 1 to 2 and 3: `greeting(language)` gives one line of text

## Not affected
- docs: names no greeting
"""
wrong, count = [], 0


class Try:
    """A home folder with a workspace and a main thread in it"""

    def __init__(self, text=TEXT, settings="", inbox="msg_1"):
        self.home = Path(tempfile.mkdtemp(dir=TEMP))
        (self.home / "bin").mkdir()
        (self.home / "bin/plannotator").write_text(STAND_IN)
        (self.home / "bin/plannotator").chmod(0o755)
        self.space = self.home / "house"
        self.space.mkdir()
        if settings:
            (self.space / "towpath.toml").write_text(settings)
        self.folder = self.home / ".towpath/threads/house/greetings"
        self.folder.mkdir(parents=True)
        (self.folder / "journal.md").write_text(f"# Greetings\n\n**Project:** {self.space} · **Messages:** Plannotator Inbox, {inbox}\n\n## Idea\n")
        (self.home / "text.md").write_text(text)
        self.list = self.folder / "parts.md"

    def call(self, *words):
        env = {"PATH": f"{self.home / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home)}
        return subprocess.run([PROGRAM, "--thread", "greetings", *words], cwd=self.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)

    def ok(self, name, *words, says=(), steps=True):
        global count
        count += 1
        done = self.call(*words)
        if done.returncode or done.stderr or any(s not in done.stdout for s in says):
            wrong.append(f"{name}: {words} gave {done.returncode}: {done.stdout[-600:]}{done.stderr[-900:]}")
        if steps:
            self.same(name)
        return done.stdout

    def no(self, name, *words, says):
        """It is refused with that reason, and nothing changed"""
        global count
        count += 1
        before = self.state()
        done = self.call(*words)
        if not done.returncode or says not in done.stderr or "Traceback" in done.stderr or self.state() != before:
            wrong.append(f"{name}: {words} should be refused with \"{says}\", and gave {done.returncode}: {done.stdout[-300:]}{done.stderr[-900:]}{' and changed something' if self.state() != before else ''}")

    def state(self):
        return [p.read_text() if p.exists() else None for p in (self.list, self.folder / "parts.json", self.home / "steps.json")]

    def same(self, name):
        """The checklist says for each part what the list says"""
        list = program.List(self.list.read_text())
        seen = json.loads((self.home / "steps.json").read_text())
        if seen != program.overview(list.parts):
            wrong.append(f"{name}: the overview says {seen}")

    def says(self, n):
        p = program.List(self.list.read_text()).parts[n]
        return p.state, p.needs, p.pull

    def expect(self, name, n, *what):
        if self.says(n)[:len(what)] != what:
            wrong.append(f"{name}: part {n} is {self.says(n)}, and not {what}")


def a_whole_work():
    t = Try()
    t.no("no list yet", "show", says="has no list yet")
    t.ok("make", "make", str(t.home / "text.md"), says=["with 4 parts"])
    t.expect("a part without a state begins with its design", 2, "designing", [1])
    t.no("a second list", "make", str(t.home / "text.md"), says="there is a list already")
    t.no("build before its plan is approved", "set", "1", "state=building", says="is not approved yet")
    t.ok("the plan waits", "set", "1", "state=waits for you: its plan")
    if [s["status"] for s in json.loads((t.home / "steps.json").read_text())] != ["waiting", "doing", "doing", "doing"]:
        wrong.append("the overview does not say that part 1 waits for the person")
    t.ok("approved", "set", "1", "state=can start", says=["Part 1: can start"])
    t.ok("approved, and it has to wait", "set", "2", "state=can start", says=["Part 2: waits for 1"])
    t.ok("another one", "set", "3", "state=can start")
    t.ok("building", "set", "1", "state=building")
    t.no("what it needs is not there", "set", "2", "state=building", says="needs 1, which is not ready yet")
    t.ok("with its pull request", "set", "1", "state=checking", "pull=house/greeter#3")
    t.ok("ready", "set", "1", "state=ready", says=["Part 2 can start now", "Part 3 can start now"])
    t.expect("ready", 1, "ready", [], "house/greeter#3")
    t.ok("two at the same time", "set", "2", "state=building")
    t.ok("two at the same time", "set", "3", "state=building")
    t.no("a changed need without a reason", "set", "4", "needs=2,3", says="takes a reason")
    t.no("a need that is not there", "set", "4", "needs=9", "why=x", says="there is no such part")
    t.no("a circle", "set", "1", "needs=4", "why=x", says="in a circle")
    t.ok("a changed need", "set", "4", "needs=2, 3", "why=the bot keeps the choice", "state=can start", says=["Part 4: waits for 2, 3"])
    if "part 4 needs 2 and 3, before it was 2: the bot keeps the choice" not in t.list.read_text():
        wrong.append("the changed need does not stand with its reason under what changed")
    t.ok("out", "set", "1", "state=out")
    if "- [x] 1. greeter" not in t.list.read_text():
        wrong.append("a part that is out is not ticked")
    t.ok("back to work after it was out", "set", "2", "state=ready")
    t.ok("a repair of a part that is out", "set", "1", "state=building")
    if "- [ ] 1. greeter" not in t.list.read_text():
        wrong.append("a part in repair is still ticked")
    t.no("no such part", "set", "7", "state=ready", says="there is no part 7")
    t.no("no such state", "set", "3", "state=nearly done", says="is no state")
    t.no("stopped without a word", "set", "3", "state=stopped", says="has to say why")
    t.ok("stopped", "set", "3", "state=stopped", "why=the club has no bot any more")
    t.expect("stopped", 3, "stopped: the club has no bot any more")
    t.ok("dropped", "set", "3", "state=dropped: nobody uses it", says=["Part 4 still needs it"])
    t.no("nothing to change", "set", "3", says="parts.py --thread")
    if "## Not affected\n- docs: names no greeting" not in t.list.read_text():
        wrong.append("the text beside the parts was lost")


def agreements():
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    t.no("a new wording without a reason", "agree", "1", "2,3", "gives None", says="takes a reason")
    t.no("only one of those who use it", "agree", "1", "2", "gives None", "why=x", says="has one agreement with 2 and 3")
    t.ok("before", "set", "2", "state=waits for you: its plan")
    t.ok("a changed agreement", "agree", "1", "2,3", "gives None for a language that it does not know", "why=the person wants no guess", says=["Tell part 1, 2 and 3", "Part 2 is waits for you"])
    t.ok("a new one", "agree", "3", "4", "the list of the languages", says=["Tell part 3 and 4"])
    t.ok("one more who uses it", "agree", "1", "2,3,4", "gives None", "why=the switch greets too")
    text = t.list.read_text()
    between = text.split("## What passes between the parts\n")[1].split("\n\n")[0]
    if between != "- 1 to 2, 3 and 4: gives None\n- 3 to 4: the list of the languages" or "what passes from 1 to 2 and 3: the person wants no guess" not in text:
        wrong.append(f"the agreements: {text}")
    t.no("with itself", "agree", "1", "1", "x", says="write: agree")
    bare = Try(TEXT.split("## What passes")[0])
    bare.ok("make", "make", str(bare.home / "text.md"))
    bare.ok("a need changes first", "set", "4", "needs=3", "why=x")
    bare.ok("the first agreement in a list without any", "agree", "1", "2", "one line of text")
    if bare.list.read_text().index("## What passes") > bare.list.read_text().index("## Changed"):
        wrong.append("the agreements stand below what changed")


def by_hand():
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    t.list.write_text(t.list.read_text().replace("- docs: names no greeting", "- docs: names no greeting\n- shop: closed").replace("3. bot: answers", "3. bot: greets").replace("\n", "\r\n"))
    t.no("a change by hand that nobody read", "set", "1", "state=can start", says="changed the list by hand")
    t.no("the same for an agreement", "agree", "1", "2,3", "x", "why=x", says="changed the list by hand")
    t.ok("it is shown", "show", says=["Somebody changed it by hand", "- shop: closed"])
    t.ok("then the change goes on", "set", "1", "state=can start")
    if "- shop: closed" not in t.list.read_text() or "3. bot: greets" not in t.list.read_text():
        wrong.append("the words of the person were overwritten")
    if "by hand" in t.ok("the second look", "show"):
        wrong.append("the same change is named twice")
    t.list.write_text(t.list.read_text().replace("- [ ] 2.", "- [x] 2.").replace("State: designing · Needs: 1\n", "State: nearly · Needs: 1\n").replace("State: nearly", "State: designing", 1))
    t.ok("a tick and a state that nobody knows", "show", says=['Put this right: part 3: "nearly" is no state', "Put this right: part 2 is ticked"])
    t.ok("and it is put right", "set", "2", "state=designing")
    t.ok("and it is put right", "set", "3", "state=designing")
    if "Put this right" in t.ok("nothing is left", "show"):
        wrong.append("what was put right is still named")
    for name, text, says in (("no parts", "Only words.\n", "no part stands"), ("a line that is no part", TEXT.replace("2. page", "page"), "is no part"), ("a number twice", TEXT.replace("2. page", "1. page"), "stands there twice"),
                             ("a circle", TEXT.replace("gives the greeting for a language\n  - State: designing · Needs: nothing", "x\n  - State: designing · Needs: 4"), "in a circle"), ("a word as a need", TEXT.replace("Needs: 2", "Needs: the page"), "is no list of parts")):
        bad = Try(text)
        bad.no(f"a first list with {name}", "make", str(bad.home / "text.md"), says=says)


def every_state():
    """Each state that the guide knows comes into the list and the overview, and nothing else does"""
    for state, shown in (("designing", "doing"), ("waits for you: a question", "waiting"), ("can start", "todo"), ("building", "doing"), ("checking", "doing"), ("ready", "doing"), ("out", "done"), ("stopped: x", "waiting"), ("dropped: x", "dropped")):
        t = Try(TEXT.replace("State: designing · Needs: nothing", "State: can start · Needs: nothing"))
        t.ok("make", "make", str(t.home / "text.md"))
        t.ok(f"the state {state}", "set", "1", f"state={state}")
        t.expect(f"the state {state}", 1, state)
        got = json.loads((t.home / "steps.json").read_text())[0]
        if got["status"] != shown:
            wrong.append(f"{state} is shown as {got}")


def many():
    """Fourteen parts, and long names"""
    text = "Much.\n\n## Parts\n\n" + "".join(f"- [ ] {n}. repo-{n}: {'`words` ' * 20}\n  - State: designing · Needs: nothing\n" for n in range(1, 15))
    t = Try(text, "[workspace]\nat_once = 3\n")
    t.ok("fourteen parts", "make", str(t.home / "text.md"))
    for n in (1, 2, 3):
        t.ok("out", "set", str(n), "state=out")
    t.ok("one waits", "set", "14", "state=waits for you: its plan")
    for n in (4, 5, 6, 7):
        t.ok("can start", "set", str(n), "state=can start")
    for n in (4, 5, 6):
        t.ok("three at the same time, as the workspace says", "set", str(n), "state=building")
    t.no("a fourth", "set", "7", "state=building", says="4, 5 and 6 build or check already, and the workspace allows 3")
    steps = json.loads((t.home / "steps.json").read_text())
    if len(steps) != 12 or steps[-1]["step"] != "and 3 more: 3 done" or not any(s["step"].startswith("14.") and s["status"] == "waiting" for s in steps):
        wrong.append(f"the overview of fourteen parts: {steps}")


def around():
    t = Try()
    (t.home / "down").touch()
    t.ok("without an Inbox the list is made", "make", str(t.home / "text.md"), says=["THE OVERVIEW OF THE PERSON WAS NOT SET"], steps=False)
    (t.home / "down").unlink()
    t.ok("and the next change brings it", "set", "1", "state=waits for you: its plan")
    t = Try(inbox="none yet")
    t.ok("no thread in the Inbox", "make", str(t.home / "text.md"), says=["names no thread of the Inbox"], steps=False)
    t = Try(settings='[workspace]\nat_once = "many"\n[default.ship]\nshipped_by = "agent"\n')
    t.ok("mistakes in the settings are named", "make", str(t.home / "text.md"), says=["workspace.at_once", "Only [workspace] counts"])
    t.ok("and the default counts", "set", "1", "state=can start")
    t = Try()
    (t.folder / "journal.md").write_text("# Greetings\n\n**Project:** house · **Messages:** msg_1\n")
    t.no("no whole path of the workspace", "make", str(t.home / "text.md"), says="does not name the workspace folder")
    other = t.home / ".towpath/threads/shop/greetings"
    other.mkdir(parents=True)
    t.no("two threads of one name", "show", says="several threads have this name")


with tempfile.TemporaryDirectory() as TEMP:
    for job in (a_whole_work, agreements, by_hand, every_state, many, around):
        job()
print("\n".join(wrong) or f"All right: {count} calls did what they should, and the overview said the same as the list after each one")
sys.exit(bool(wrong))
