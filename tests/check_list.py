#!/usr/bin/env python3
"""Tries guides/towpath-guards/check_list.py.   python3 tests/check_list.py [check ...]

Each check has a thread folder and a project of its own, without git. The list is read as the agent reads it that fills it in: a
sentence, and below it its four lines. A sentence is looked for by its words, without the marks around it, such as quotes and stars.
The example of this repo, the laundry room, is one of the plans.
"""
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import REPO, judge  # noqa: E402

PROGRAM = REPO / "guides/towpath-guards/check_list.py"
EXAMPLE = REPO / "examples/laundry-room"
TOP = None
FIELDS = ("where", "tried", "came out", "holds")
WELL = {"where": "laundry/offers.py:2", "tried": "said yes twice", "came out": "the second one was refused", "holds": "yes"}
PLAN = """# Give a time away

Neighbours trade times with notes. The notes get lost.

**Kind of work:** default

## Product design

### How it is used
Somebody gives a time away. The page shows it.

### What must hold
1. A flat can give a time away. It names one flat, or the whole house.
2. An offer ends two hours before the time starts.
3. Nobody learns who asked.

### Left out
- No mail, because half the house has none.
- No list of past offers.

### Decisions
| Decision | Why |
| --- | --- |
| The first yes gets the time (yours) | That is how the notes work. Nobody has to wait |
| One offer for a time | Two would sell it twice |

## Architecture design
The server holds the rules. The page holds none.

| Part | What it does |
| --- | --- |
| `laundry/offers.py` | Holds the offers |

### Decisions
| Decision | Why |
| --- | --- |
| No clock runs in the background | The computer is switched off at night |

## The pieces
1. The rules come first.
2. The page comes second.

- **Z1.** This piece has a name of its own.

### More about them
1. Each one is tried.

## How the whole is proved
- All old tests pass.
- Two flats say yes at once. One gets the time.

## The way back
1. One commit undoes it.
- **Z2.** The table stays.
"""
IN_PLAN = [   # each sentence of PLAN that gets its lines
    "A flat can give a time away.", "It names one flat, or the whole house.", "An offer ends two hours before the time starts.", "Nobody learns who asked.",
    "No mail, because half the house has none.", "No list of past offers.",
    "The first yes gets the time (yours)", "That is how the notes work.", "Nobody has to wait", "One offer for a time", "Two would sell it twice",
    "No clock runs in the background", "The computer is switched off at night",
    "All old tests pass.", "Two flats say yes at once.", "One gets the time.",
]
HEAD = "# Give a time away\n\n**Name:** Give a time away\n**Project:** {project} · **Branch:** give · **Messages:** none\n**Next:** Verify\n\n## Idea\nGive times away. Swap them too.\n"
SMALL = "# Small\n\n## Product design\n\n### What must hold\n1. The lamp is green. It blinks.\n2. The door opens.\n"


def plain(text):
    """The words of a sentence, without quotes and stars around them and without the word that says what it is"""
    text = " ".join(re.sub(r'[*"“”]', "", text).split())
    return re.sub(r"^(Answer|Decided by the agent|Decided|Reason|Why): ", "", text)


class House:
    """A thread folder with a plan and a journal, and its project"""

    def __init__(self, name, plan=PLAN, journal="", project=True):
        self.home = TOP / name
        self.project, self.at = self.home / "laundry room", self.home / ".towpath/threads/laundry/give"
        self.at.mkdir(parents=True)
        self.list = self.at / "reports/check-list.md"
        if project:
            (self.project / "laundry").mkdir(parents=True)
            (self.project / "laundry/offers.py").write_text("one\ntwo\nthree\n")
            (self.project / "laundry/page.html").write_text("one\ntwo\n")
        if plan is not None:
            (self.at / "plan.md").write_text(plan)
        self.journal(journal)

    def journal(self, text):
        (self.at / "journal.md").write_text(HEAD.format(project=self.project) + text)

    def files(self):
        return {str(f.relative_to(self.home)): f.read_bytes() for f in self.home.rglob("*") if f.is_file()}

    def run(self, *words):
        """The code that it ends with, and what it says. No program is in reach, so git is not either"""
        before = self.files()
        done = subprocess.run([sys.executable, str(PROGRAM), *map(str, words or [self.at])], cwd=TOP, env={"PATH": "/nowhere", "HOME": str(self.home), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
                              capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        said, after = done.stdout + done.stderr, self.files()
        assert "Traceback" not in said, said
        changed = {name for name in before.keys() | after.keys() if before.get(name) != after.get(name)}
        assert changed <= {str(self.list.relative_to(self.home))}, f"it wrote other files than the list: {changed}"
        return done.returncode, said

    def make(self):
        code, said = self.run()
        assert self.list.exists(), f"no list was written: {code} {said!r}"
        assert code == 0, f"it ends with {code}: {said}"
        return said

    def read(self):
        """Each name of the list with its sentence, the heading above it, the text between them, and its four lines"""
        out, heading, between, rows = {}, None, [], self.list.read_text().split("\n")
        for i, row in enumerate(rows):
            if row.startswith("## "):
                heading, between = row, []
            if found := re.fullmatch(r"\*\*(\S+)\*\* (.+)", row):
                name, sentence = found.groups()
                assert name not in out, f"{name} stands for two sentences: {out[name]['sentence']!r} and {sentence!r}"
                below = {}
                for field, line in zip(FIELDS, rows[i + 1:i + 5]):
                    assert line.startswith(f"- {name} {field}:"), f"below {name} there is {line!r} and not its line `{field}`"
                    below[field] = line.split(":", 1)[1].strip()
                out[name] = {"sentence": plain(sentence), "heading": heading, "between": "\n".join(between)} | below
            elif not row.startswith("- "):
                between.append(row)
        return out

    def sentences(self):
        return [entry["sentence"] for entry in self.read().values()]

    def named(self, sentence):
        """The name that a sentence has in the list"""
        found = [name for name, entry in self.read().items() if entry["sentence"] == plain(sentence)]
        assert len(found) == 1, f"{sentence!r} stands there {len(found)} times: {self.sentences()}"
        return found[0]

    def fill(self, name, **values):
        """Fills in the lines of a sentence, as an agent does it. `came` stands for `came out`"""
        text = self.list.read_text()
        for field, value in values.items():
            field = {"came": "came out"}.get(field, field)
            text, done = re.subn(rf"(?m)^- {re.escape(name)} {field}:.*$", lambda _: f"- {name} {field}: {value}".rstrip(), text)
            assert done == 1, f"{name} has {done} lines `{field}`"
        self.list.write_text(text)

    def fill_all(self, **values):
        for name in self.read():
            self.fill(name, **{"where": WELL["where"], "tried": WELL["tried"], "came": WELL["came out"], "holds": WELL["holds"]} | values)

    def good(self):
        code, said = self.run()
        assert code == 0, f"it does not take a list that is filled: {said}"
        return said

    def bad(self, *says):
        """Not all is filled or right, and it says what. The list stays as it is"""
        before = self.list.read_text()
        code, said = self.run()
        assert code, f"it took the list: {said!r}"
        assert self.list.read_text() == before, "it changed the list"
        for words in says:
            assert words in said, f"it does not speak of {words!r}: {said!r}"
        return said


def made(name, plan=PLAN, journal="", **more):
    house = House(name, plan, journal, **more)
    house.make()
    return house


def same(house, wanted):
    """Exactly these sentences have their lines"""
    got, want = sorted(house.sentences()), sorted(map(plain, wanted))
    assert got == want, f"not in the list: {[w for w in want if w not in got]}. Not wanted there: {[g for g in got if g not in want]}. Twice: {sorted({g for g in got if got.count(g) > want.count(g) and g in want})}"


# ---- what gets a line

def plan():
    """points, what is left out, decisions with their reasons and the proof of the whole get their lines. The pieces, the way back and all else do not"""
    same(made("plan"), IN_PLAN)


def names():
    """points without a name of their own get one that says what they are, and its sentences are counted from 1. The heading above names the place"""
    h = made("names", journal="\n### 7. Product design: To whom?\n**Answer:** One flat. Or everybody.\n")
    for sentence, kind, number, place in (
            ("It names one flat, or the whole house.", "P", 2, "plan.md, What must hold"), ("Nobody learns who asked.", "P", 1, "plan.md, What must hold"), ("No list of past offers.", "O", 1, "plan.md, Left out"),
            ("Nobody has to wait", "D", 3, "plan.md, Decisions"), ("One gets the time.", "W", 2, "plan.md, How the whole is proved"), ("Or everybody.", "J7", 2, "journal.md")):
        name = h.named(sentence)
        point, _, count = name.rpartition(".")
        assert point.startswith(kind) and point[1:].isdigit() and count == str(number), f"{sentence!r} is named {name}"
        heading = h.read()[name]["heading"]
        assert heading.startswith(f"## {point} · ") and place in heading, f"above {name} stands {heading!r}"


def example():
    """the plan and the journal of the laundry room: each of their points, and none of their pieces"""
    h = House("example", plan=(EXAMPLE / "thread/plan.md").read_text())
    (h.at / "journal.md").write_text((EXAMPLE / "thread/journal.md").read_text())
    h.make()
    listed = h.read()
    points = {name.rpartition(".")[0] for name in listed}
    wanted = {*(f"R{i}" for i in range(1, 15)), *(f"J{i}" for i in range(1, 15))}
    assert wanted <= points and len([p for p in points - wanted if p[0] == "O"]) == 5 and len([p for p in points - wanted if p[0] == "W"]) == 4 and len(points) == 37, sorted(points)
    assert [(n, e["sentence"]) for n, e in listed.items() if n.startswith("R5.")] == [
        ("R5.1", "An offer can be made and accepted while there are more than two hours left before the time starts."),
        ("R5.2", "In a swap the earlier of the two times counts."), ("R5.3", "After that the offer has run out, and it is in no list any more.")]
    assert listed["R5.1"]["heading"] == "## R5 · plan.md, Answer an offer", listed["R5.1"]["heading"]
    for said in ("You know, the two who fell out.", "Two is two.", "We do not write the new flat into the old row.", "An offer must run out all the same."):
        h.named(said)
    assert not [s for s in h.sentences() if "Marta read the plan" in s or "All 37 tests pass" in s], "a line that belongs to no entry"


def sentences():
    """a sentence ends where the next one begins, and never inside of a number, a path, a word or a short form. Also where it goes over two lines"""
    h = made("sentences", "# T\n\n## Product design\n\n### What must hold\n"
             "1. It waits 0.5 seconds. Then it stops.\n"
             "2. The rules stand in laundry/offers.py and in `laundry/page.html`. Nothing else holds one.\n"
             "3. A place, e.g. the cellar, has a lamp. It is green.\n"
             "4. It runs on Python 3.12.1. Older ones are refused.\n"
             "5. The address is laundry.example.org. Does it need a login? No!\n"
             "6. A long point goes\n   over two lines. It is\n   one point.\n")
    listed = h.read()
    text = " | ".join(e["sentence"] for e in listed.values())
    for sentence in ("It waits 0.5 seconds.", "Then it stops.", "The rules stand in laundry/offers.py and in `laundry/page.html`.", "Nothing else holds one.", "A place, e.g. the cellar, has a lamp.", "It is green.",
                     "It runs on Python 3.12.1.", "Older ones are refused.", "The address is laundry.example.org.", "Does it need a login?", "No!", "A long point goes over two lines.", "It is one point."):
        assert sum(e["sentence"] == plain(sentence) for e in listed.values()) == 1, f"{sentence!r} is no sentence of its own: {text}"


def journal():
    """the entries of the journal in both forms, each answer with its question above it. One that was replaced is left out"""
    h = made("journal", SMALL, """
### 1. Product design: Until when can somebody say yes?
**Answer:** Two hours before. "After that people are on the stairs."

### 2. Program design: what ends an offer
**Decided by the agent:** No clock runs. The program has no timer today.

### 3. Product design: Who may see it?
**Answer:** Only the flat. Replaced by 6

## Build

**4. Asked: Can it be given on?**
"Sure. It's theirs then."

**5. Decided: The old booking is closed.** Reason: a time counts once. The row stays.

**6. Decided: Everybody may see it.** This replaces 3.

**7. Decided: The lamp is red.** Nobody likes green. Replaced by 8

**8. Asked: Which colour?**
"Green."

Piece 1 is built. It took an hour.

**Next:** Verify.
""")
    same(h, ["The lamp is green.", "It blinks.", "The door opens.", "Two hours before.", "After that people are on the stairs.", "No clock runs.", "The program has no timer today.",
             "Sure.", "It's theirs then.", "The old booking is closed.", "a time counts once.", "The row stays.", "Everybody may see it.", "This replaces 3.", "Green."])
    for sentence, number, question in (("Two hours before.", 1, "Until when can somebody say yes?"), ("Sure.", 4, "Can it be given on?"), ("Green.", 8, "Which colour?")):
        name = h.named(sentence)
        entry = h.read()[name]
        assert name == f"J{number}.1" and question in entry["heading"] + entry["between"], f"{name}: the question does not stand above it: {entry}"


def once():
    """a name stands for one sentence only, also when two lists begin with 1 and the journal has a number twice"""
    h = made("once", "# T\n\n## Product design\n\n### How it is used\n1. Somebody presses.\n2. It opens.\n\n### What must hold\n1. It opens once.\n2. It closes.\n\n- **P1.** It is a door.\n",
             "\n### 1. Product design: Where?\n**Answer:** Here.\n\n## Build\n\n### 1. Program design: how\n**Decided by the agent:** Slowly.\n")
    same(h, ["Somebody presses.", "It opens.", "It opens once.", "It closes.", "It is a door.", "Here.", "Slowly."])


# ---- the first call

def first():
    """the first call writes the list with empty lines, says where it is and how many sentences there are, and on top how to fill it"""
    h = House("first")
    said = h.make()
    listed = h.read()
    assert str(h.list) in said and re.search(rf"\b{len(IN_PLAN)}\b", said), said
    assert not [name for name, entry in listed.items() if any(entry[field] for field in FIELDS)], "a line is filled"
    top = h.list.read_text().split("\n## ", 1)[0]
    assert all(words in top for words in (*FIELDS, "yes", "not seen", "no rule", "nowhere")), f"on top it does not say how to fill it: {top!r}"


def nothing_there():
    """where the plan has no points, or is not there, it writes nothing and says what it looks for"""
    for name, text in (("no-points", "# A plan\n\nIt will be good.\n\n## The pieces\n1. All of it.\n"), ("empty", ""), ("no-plan", None)):
        h = House(f"nothing-{name}", text, "\n### 1. Product design: Where?\n**Answer:** Here.\n")
        code, said = h.run()
        assert code == 1 and not (h.at / "reports").exists() and "plan.md" in said, f"{name}: {code} {said!r}"
        assert name == "no-plan" or re.search(r"numbered|\b1\.|\*\*R", said), f"{name}: it does not say what it looks for: {said}"
    h = House("nothing-folder")
    for words in ([h.home / "gone"], [h.at, h.at]):
        code, said = h.run(*words)
        assert code and said.strip() and not (h.home / "gone").exists(), f"{words}: {code} {said!r}"


# ---- the later calls

def empty():
    """a line that is empty is named, and only that one. The list stays as it is"""
    h = made("empty", SMALL)
    everything = h.read()
    h.bad(*everything)
    h.fill_all()
    a, b, c = everything
    for field in FIELDS:
        kept = h.list.read_text()
        h.fill(b, **{field.split()[0]: ""})
        said = h.bad(b, field)
        assert a not in said and c not in said, f"{field}: it names others too: {said}"
        h.list.write_text(kept)
    h.good()


def holds():
    """`holds` is yes, no, not seen or no rule, and words may follow. Anything else is named"""
    h = made("holds", SMALL)
    h.fill_all()
    a, b, _ = h.read()
    for value in ("yes", "yes, both times", "no", "no, it stays red", "no: it stays red", "not seen", "not seen, there is no lamp here", "no rule", "no rule, it tells a story"):
        h.fill(b, holds=value)
        h.good()
    for value in ("maybe", "ok", "nothing found", "now", "yesterday", "not", "holds"):
        h.fill(b, holds=value)
        assert a not in h.bad(b, "holds"), value


def no_rule():
    """a sentence that asks for nothing needs no other line, and the other three answers need them all"""
    h = made("no-rule", SMALL)
    h.fill_all()
    _, b, _ = h.read()
    h.fill(b, where="", tried="", came="", holds="no rule")
    h.good()
    for value in ("yes", "no", "not seen"):
        h.fill(b, holds=value)
        h.bad(b, "where", "tried", "came out")


def where():
    """`where` names a line that is there in the project, one or more, or begins with nowhere"""
    h = made("where", SMALL)
    h.fill_all()
    a, b, _ = h.read()
    for value in ("laundry/offers.py:1", "laundry/offers.py:3, laundry/page.html:2", "laundry/offers.py:3 and laundry/page.html:1", "nowhere", "nowhere, the page has no lamp"):
        h.fill(b, where=value)
        h.good()
    for value in ("laundry/offers.py", "offers", "in the page", "laundry/gone.py:1", "laundry/offers.py:900", "laundry/offers.py:0", "laundry:1", "laundry/offers.py:1, laundry/gone.py:1", "laundry/gone.py:1, laundry/offers.py:1"):
        h.fill(b, where=value)
        assert a not in h.bad(b, "where"), value


def other_worktree():
    """a file that stands only in a worktree of the project, where the branch of the thread is checked out, is found too"""
    h = made("other-worktree", SMALL)
    h.fill_all()
    a, b, _ = h.read()
    git = lambda *words, cwd=h.project: subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@localhost", *map(str, words)], cwd=cwd, check=True, capture_output=True)
    git("init", "-q")
    git("add", "-A")
    git("commit", "-qm", "first")
    git("worktree", "add", "-q", "-b", "swap", h.project.parent / "beside")
    (h.project.parent / "beside/new.py").write_text("one\ntwo\n")
    h.fill(b, where="new.py:2")
    h.good()
    h.fill(b, where="new.py:3")
    h.bad(b, "no line 3")


def project_gone():
    """where the project of the journal is not there, `where` still has its form, and nobody looks for the file"""
    h = made("project-gone", SMALL, project=False)
    h.fill_all(where="laundry/gone.py:900")
    h.good()
    name = list(h.read())[0]
    h.fill(name, where="in the page")
    h.bad(name, "where")


def result():
    """when all is filled it says how many hold, and shows each sentence with `no` or `not seen` with its four lines, and no other"""
    h = made("result", SMALL)
    h.fill_all(tried="opened the page")
    a, b, c = h.read()
    h.fill(a, came="it was as it should be")
    h.fill(b, where="laundry/page.html:2", tried="waited a minute", came="it did not blink", holds="no, it is always on")
    h.fill(c, where="nowhere, there is no door", tried="looked for a door", came="there was none to see", holds="not seen, no door")
    said = h.good()
    for name, words in ((b, ("It blinks.", "laundry/page.html:2", "waited a minute", "it did not blink", "no, it is always on")), (c, ("The door opens.", "nowhere, there is no door", "looked for a door", "there was none to see", "not seen, no door"))):
        assert name in said and all(word in said for word in words), f"{name} is not shown with its four lines: {said}"
    assert "it was as it should be" not in said, f"a sentence that holds is shown too: {said}"
    assert re.search(r"\b1\b", said.replace(b, "").replace(c, "")), f"it does not say that one holds: {said}"
    h.fill(b, holds="no rule")
    assert "waited a minute" not in h.good(), "`no rule` is taken for a `no`"


def new():
    """a sentence that is new since then is added with empty lines and named, wherever it stands. What was filled in stays with its sentence"""
    h = made("new", SMALL, "\n### 1. Product design: Where?\n**Answer:** Here.\n")
    h.fill_all()
    for i, name in enumerate(h.read()):
        h.fill(name, tried=f"trial {i}")
    before = {e["sentence"]: [e[f] for f in FIELDS] for e in h.read().values()}
    (h.at / "plan.md").write_text(SMALL.replace("1. The lamp", "1. There is a lamp. The lamp").replace("2. The door", "2. The bell rings.\n3. The door"))
    h.journal("\n### 1. Product design: Where?\n**Answer:** Here.\n\n### 2. Product design: When?\n**Answer:** Now.\n")
    code, said = h.run()
    after = {e["sentence"]: [e[f] for f in FIELDS] for e in h.read().values()}
    fresh = ["There is a lamp.", "The bell rings.", "Now."]
    assert {s: v for s, v in after.items() if s in before} == before, f"what was filled in went away, or to another sentence: {after}"
    assert sorted(after) == sorted([*before, *fresh]) and not any(any(after[s]) for s in fresh), after
    names = [h.named(s) for s in fresh]
    assert code and all(name in said for name in names), f"they are not named: {code} {said}"
    h.bad(*names)   # once more: nothing is added twice
    for name in names:
        h.fill(name, where="nowhere", tried="looked", came="nothing", holds="not seen")
    h.good()


def gone():
    """a sentence that is no longer in the plan or the journal is not asked for any more, and neither is an entry that was replaced since"""
    entry = "\n### 1. Product design: Where?\n**Answer:** Here.{}\n"
    h = made("gone", SMALL, entry.format(""))
    h.fill_all()
    for sentence in ("It blinks.", "Here."):
        h.fill(h.named(sentence), where="", tried="", came="", holds="")
    h.bad(h.named("It blinks."), h.named("Here."))
    (h.at / "plan.md").write_text(SMALL.replace(" It blinks.", ""))
    h.journal(entry.format(" Replaced by 2") + "\n### 2. Product design: Where now?\n**Answer:** There.\n")
    assert h.run()[0], "the entry that replaces it has empty lines"
    h.fill(h.named("There."), where="nowhere", tried="looked", came="it is there", holds="yes")
    h.good()


CHECKS = [plan, names, example, sentences, journal, once, first, nothing_there, empty, holds, no_rule, where, other_worktree, project_gone, result, new, gone]

if __name__ == "__main__":
    names_ = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names_):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names_)}")
    with tempfile.TemporaryDirectory(prefix="check-list-") as folder, ThreadPoolExecutor(8) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
