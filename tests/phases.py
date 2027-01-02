#!/usr/bin/env python3
"""Tries how a thread is opened for a phase: repo.py settings --phase.   python3 tests/phases.py [check ...]

Each case has a home folder with a project, its server and a thread in it. What an agent reads is held against the settings of
that repo, line by line: the words that are looked for are those of the design, and the rest of a sentence is free. How the
settings themselves are read is tried in tests/settings.py, and how a thread differs from them in tests/threads.py. The programs
`towpath` and `gh` are stand-ins, so nothing looks at the tools of this computer. One check waits 20 seconds.
"""
import itertools
import json
import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import REPO, judge  # noqa: E402

GUIDES = REPO / "guides"
PROGRAM = GUIDES / "towpath-guards/repo.py"
# The press of the person, as tests/threads.py plays it
PRESS = f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(PROGRAM.parent)!r}); import repo; repo.hand = lambda: 'button'; repo.start(sys.argv[1:])"
TOP, COUNT = None, itertools.count()
ALSO, TELL, CARD = "Open also:", "Tell the person:", "| | The repo"
OTHER_SERVER = r"^(?:This repo is on a Forgejo|No program here has a login for|Whether this repo is on a Forgejo).*$"
MOVED = "plannotator: 9.9.9 is here, and Towpath was tried with 1.2.3"
SIX = ("irreversible", "spending", "decided", "security", "breaking", "dependency")
# One plain phrase for each name in `ask`. What the phrase is about is known from guides/towpath-forms/autonomy.md
ABOUT = {
    "irreversible": r"undo|publish|delet", "spending": r"\bcosts?\b|money|\bpaid\b", "decided": r"\bdecided\b|\bdecisions?\b",
    "security": r"access|stored about|security", "breaking": r"stops? working|\bbreaks?\b|breaking", "dependency": r"librar|outside service|dependenc|depends? on",
}
ASKS, DECIDES = r"\b[Aa]sk\b", r"[Dd]ecide (it )?yourself"
ASKS_THEM = r"(?<!not )\b[Aa]sk (the person|them)\b"
DECIDES_ITSELF = r"(?<!not )\b[Dd]ecide (it )?yourself\b"


def toml(settings):
    """{"ship.way": "push"} as the lines of a towpath.toml for all work. Names with a table of their own stay as they are"""
    tables = ("design.", "docs.", "default.")
    return "".join(f"{name if name.startswith(tables) else 'default.' + name} = {json.dumps(value)}\n" for name, value in settings.items())


class Said:
    """What the program printed: the lines that say what holds, those that name a page, those for the person, and all of it"""

    def __init__(self, code, text):
        self.code, self.text = code, text
        parts = {"": []}
        for row in text.splitlines():
            if row.strip() in (ALSO, TELL):
                parts[name := row.strip()] = []
            elif row.startswith(CARD) or re.search(OTHER_SERVER, row):
                parts[name := row] = []
            else:
                parts[list(parts)[-1]].append(row)
        self.holds = [row for row in parts[""] if row.startswith("- ")]
        self.pages = [row for row in parts.get(ALSO, []) if ".md" in row]
        self.tells = [row for row in parts.get(TELL, []) if row.strip()]

    def one(self, *patterns):
        """The one line that says all of this. Twice would be as bad as never: then two lines can say different things"""
        found = [row for row in self.holds if all(re.search(p, row) for p in patterns)]
        assert len(found) == 1, f"{len(found)} lines say {patterns}: {self.text!r}"
        return found[0]

    def none(self, *patterns):
        found = [row for row in self.holds for p in patterns if re.search(p, row)]
        assert not found, f"this should not stand there: {found}"

    def page(self, name):
        found = [row for row in self.pages if str(GUIDES / name) in row]
        assert len(found) == 1, f"{name} is named {len(found)} times with its whole path: {self.text!r}"
        assert len(found[0].replace(str(GUIDES / name), "").strip(" -:`.()")) > 5, f"it does not say why: {found[0]!r}"


class House:
    """A home with one project, its server, and the thread `swap`"""

    def __init__(self, name, settings=None, kind=None, text=None):
        self.home = TOP / name
        self.project, self.threads = self.home / "laundry", self.home / ".towpath/threads/laundry"
        self.env = {"PATH": f"{self.home}/bin:{os.environ['PATH']}", "HOME": str(self.home), "LANG": "C.UTF-8", "CLAUDE_CODE_SESSION_ID": "s1", "PYTHONDONTWRITEBYTECODE": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost"}
        (self.home / "bin").mkdir(parents=True)
        self.program("gh", "exit 1")   # it has no login anywhere
        self.program("towpath", "exit 0")   # all tools are as they were tried
        self.sh(self.home, "git init -q --bare -b trunk far; git clone -q far laundry 2>/dev/null; cd laundry; git switch -q -c trunk; echo a > a")
        if settings or text:
            (self.project / "towpath.toml").write_text(text or toml(settings))
        self.sh(self.project, "git add .; git commit -qm a; git push -q origin trunk; git remote set-head origin -a >/dev/null")
        self.thread = self.start("swap", kind)

    def program(self, name, does):
        (self.home / "bin" / name).write_text(f"#!/bin/sh\n{does}\n")
        (self.home / "bin" / name).chmod(0o755)

    def sh(self, folder, text):
        done = subprocess.run(["bash", "-ec", text], cwd=folder, env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        assert done.returncode == 0, (text, done)

    def on_server(self, address, known="https://forge.test"):
        """The project has this address, and git goes to the folder `far` for it. `known`: a Forgejo that this computer has a login for"""
        (self.home / ".gitconfig").write_text(f"[url \"{self.home}/far\"]\n\tinsteadOf = {address}\n")
        self.sh(self.project, f"git remote set-url origin {address}")
        if known:
            (self.home / ".plannotator").mkdir()
            (self.home / ".plannotator/config.json").write_text(json.dumps({"forgejoTokens": {known: "0123456789abcdef0123456789abcdef01234567"}}))

    def start(self, name, kind=None, end="", project="laundry"):
        at = self.home / ".towpath/threads" / project / name
        at.mkdir(parents=True)
        (at / "journal.md").write_text(f"# Times can be swapped\n\n**Name:** {name}\n**Project:** {self.project} · **Branch:** {name} · **Messages:** none\n**Next:** go on\n\n## Idea\nSwap them.\n{end}")
        (at / "plan.md").write_text("# Times can be swapped\n\n" + (f"**Kind of work:** {kind}\n\n" if kind else "") + "## Product design\n")
        return at

    def call(self, *words, folder=None, press=False, **env):
        program = [sys.executable, "-c", PRESS] if press else [str(PROGRAM)]
        done = subprocess.run([*program, *map(str, words)], cwd=folder or self.project, env=self.env | env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        assert "Traceback" not in done.stderr, done.stderr
        return Said(done.returncode, done.stdout + done.stderr)

    def open(self, phase, *words, thread="swap", **more):
        said = self.call("settings", *(["--thread", thread] if thread else []), "--phase", phase, *words, **more)
        assert said.code == 0 and str(self.thread) in said.text, f"{phase} was not opened: {said.code} {said.text!r}"
        return said

    def refuse(self, *words, says=(), **more):
        said = self.call("settings", *words, **more)
        assert said.code, f"{words} was not refused: {said.text!r}"
        assert not said.holds and all(re.search(s, said.text) for s in says), f"{words}: it does not say {says}: {said.text!r}"
        return said


def every(phase, cases):
    """Opens the phase in a house for each case: (its settings, [what one line says], [what no line says])"""
    def one(case):
        settings, says, never = case
        try:
            said = House(f"case-{next(COUNT)}", settings).open(phase)
            for patterns in says:
                said.one(*([patterns] if isinstance(patterns, str) else patterns))
            said.none(*never)
        except AssertionError as e:
            return f"{settings}: {e}"
    with ThreadPoolExecutor(6) as pool:
        wrong = [w for w in pool.map(one, cases) if w]
    assert not wrong, f"{len(wrong)} of {len(cases)}: " + " | ".join(wrong)


# ---- what it prints, whatever the phase

def order():
    """first the folder with the words to read both files, then what holds, the pages, what to tell the person, the line about the server, and the card"""
    h = House("order", {"build.openspec": "write"})
    h.program("towpath", f"echo '{MOVED}'")
    h.on_server("https://forge.test/house/laundry.git")
    assert h.call("override", "--thread", "swap", "autonomy=full").code == 0
    for phase in ("verify", "ship"):
        said = h.open(phase)
        rows = said.text.splitlines()
        above = "\n".join(rows[:next((i for i, row in enumerate(rows) if row.startswith("- ")), 0)])
        assert str(h.thread) in above and "journal.md" in above and "plan.md" in above and re.search(r"\b[Rr]ead\b", above), above
        places = [re.search(p, said.text, re.M) for p in (r"^- ", f"^{ALSO}", r"openspec\.md", f"^{TELL}", re.escape(MOVED), OTHER_SERVER, "^" + re.escape(CARD))]
        assert all(places) and [p.start() for p in places] == sorted(p.start() for p in places), f"{phase}: something is missing, or stands in another order: {said.text}"
        assert not re.search(r"^[a-z._]+ = ", said.text, re.M), f"{phase}: the values stand there as today: {said.text}"


def nothing_more():
    """where nothing of the kind is there, no page is named, nothing is to be told, and no server and no card stand there"""
    h = House("nothing-more")
    for phase in ("verify", "ship"):
        said = h.open(phase).text
        assert ALSO not in said and TELL not in said and CARD not in said and "Forgejo" not in said, said
        assert not re.search(r"parts\.md|agy\.md|openspec\.md|by-yourself\.md|Not understood|Not up to date", said), said


def pages():
    """each page that is needed beyond the guide stands there once, with its whole path and why, and no other"""
    def expect(house, phase, *names, **env):
        said = house.open(phase, **env)
        for name in names:
            said.page(name)
        assert len(said.pages) == len(names), f"{phase}: other pages too: {said.pages}"

    parts, agy, openspec, alone = "towpath-forms/parts.md", "towpath-forms/agy.md", "towpath-forms/openspec.md", "towpath-ship/by-yourself.md"
    assert all((GUIDES / name).exists() for name in (parts, agy, openspec))
    plain = House("pages-plain")
    for phase in ("verify", "ship"):
        expect(plain, phase, agy, ANTIGRAVITY_CONVERSATION_ID="a-1", CLAUDE_CODE_SESSION_ID="")
    for value in ("write", "approve"):
        house = House(f"pages-{value}", {"build.openspec": value})
        for phase in ("verify", "ship"):
            expect(house, phase, openspec)
    for i, settings in enumerate(({"ship.review": "automated"}, {"ship.shipped_by": "agent"}, {"ship.review": "automated", "ship.shipped_by": "agent"})):
        house = House(f"pages-alone-{i}", settings)
        expect(house, "ship", alone)
        expect(house, "verify")
    for name in ("head", "beside"):   # a part from its beginning, and a thread that became one later
        house = House(f"pages-part-{name}", {"build.openspec": "write"})
        line = f"**Part of:** part 2 of the main thread {house.threads}/house\n"
        if name == "head":
            journal = house.thread / "journal.md"
            journal.write_text(journal.read_text().replace("**Next:**", line + "**Next:**"))
        else:
            (house.thread / "part-of.md").write_text(line)
        for phase in ("verify", "ship"):
            expect(house, phase, parts, openspec)
    told = House("pages-told")   # only the head says of which work a thread is a part
    with (told.thread / "journal.md").open("a") as journal:
        journal.write("\nThe thread `dry` begins with\n\n**Part of:** part 2 of the main thread /x/house\n")
    expect(told, "verify")


def tell_settings():
    """each line of towpath.toml that was not understood is to be told, and so is that the server could not be asked. What counts then is the careful way"""
    h = House("tell-settings", text='[default]\nhelpers = "some"\n[default.ship]\nreview = "automated"\nshipped_by = "Agent"\n')
    for phase in ("verify", "ship"):
        tells = h.open(phase).tells
        assert len(tells) == 2 and all(sum(field in row for row in tells) == 1 for field in ("default.helpers", "default.ship.shipped_by")), f"{phase}: {tells}"
    said = h.open("ship")
    said.one("button", r"message\.py")
    said.one("[Mm]ake the documents")
    whole = House("tell-whole", text="[default").open("verify")
    whole.one("/towpath-ship swap")
    assert len(whole.tells) == 1 and "the whole file" in whole.tells[0], whole.tells
    away = House("tell-away")
    away.sh(away.project, "git remote set-url origin ../gone")
    for phase in ("verify", "ship"):
        tells = away.open(phase).tells
        assert len(tells) == 1 and "Not up to date" in tells[0], tells


def tell_tools():
    """the line of `towpath check --short` is to be told. Without that command, or when it fails, all else stands there as ever"""
    h = House("tell-tools")
    plain = {phase: h.open(phase).text for phase in ("verify", "ship")}
    h.program("towpath", f"[ \"$*\" = 'check --short' ] || exit 3\necho '{MOVED}'")
    for phase in ("verify", "ship"):
        said = h.open(phase)
        assert len(said.tells) == 1 and MOVED in said.tells[0], f"{phase}: {said.tells}"
    h.program("towpath", "echo broken >&2; exit 1")
    said = h.open("verify")
    assert said.holds and said.text == plain["verify"], f"it fails: {said.text}"
    (h.home / "bin/towpath").unlink()
    others = os.pathsep.join(folder for folder in h.env["PATH"].split(os.pathsep) if not (Path(folder) / "towpath").exists())
    for phase in ("verify", "ship"):
        said = h.open(phase, PATH=others)
        assert said.holds and said.text == plain[phase], f"there is no such command: {said.text}"


def tools_hang():
    """a `towpath` that gives no answer holds the thread up for 20 seconds, and no longer"""
    h = House("tools-hang")
    plain = h.open("verify")
    h.program("towpath", "exec sleep 50")
    said = h.open("verify")   # after 60 seconds the call itself would be given up
    assert said.holds and said.text == plain.text, said.text


def other_server():
    """the line about a repo on a Forgejo, on a server that nobody here knows, or where that cannot be seen, stands there as `settings` prints it today"""
    for name, address, known in (("forgejo", "https://forge.test/house/laundry.git", "https://forge.test"), ("stranger", "https://nobody.test/house/laundry.git", None), ("unseen", "https://forge.test/house/laundry.git", "https://forge.test")):
        h = House(f"other-{name}")
        h.on_server(address, known)
        if name == "unseen":
            (h.home / ".plannotator/config.json").write_text("{")
        today = re.findall(OTHER_SERVER, h.call("settings", "--thread", "swap").text, re.M)
        assert len(today) == 1, f"{name}: `settings` prints no such line today: {today}"
        for phase in ("verify", "ship"):
            rows = h.open(phase).text.splitlines()
            assert rows.count(today[0]) == 1, f"{phase}, {name}: {today[0]!r} stands there {rows.count(today[0])} times: {rows}"


def card():
    """what waits for the press does not count yet, and the card stands there as `settings` prints it today. What is more careful counts at once"""
    h = House("card")
    today = h.call("override", "--thread", "swap", "autonomy=phases", "ship.shipped_by=agent").text
    wanted = today[today.index(CARD):].strip()
    h.open("verify").one("/towpath-ship swap")
    for phase in ("verify", "ship"):
        said = h.open(phase).text
        assert said.strip().endswith(wanted), f"{phase}: the card is not there as today: {said}"
    h.open("ship").one("button", r"message\.py")
    pressed = h.call(*re.search(r"repo\.py (allow .+)", wanted)[1].split(), press=True)
    assert pressed.code == 0, pressed.text
    said = h.open("ship")
    said.one(r"[Yy]ou bring it out")
    assert CARD not in said.text and "repo.py allow" not in said.text, said.text


def session():
    """the thread is noted for this session, as `settings --thread` does it"""
    h = House("session")
    for i, thread in enumerate(("swap", None)):
        h.open("verify", thread=thread, CLAUDE_CODE_SESSION_ID=f"s-{i}")
        noted = h.home / f".towpath/sessions/s-{i}"
        assert noted.exists() and noted.read_text().splitlines()[-1] == f"{h.thread}\t{h.project}", f"--thread {thread}: nothing is noted"


def as_before():
    """without --phase, `settings` prints what it prints today, letter by letter. This guards what is there, and passes before the code"""
    said = House("as-before").call("settings", "--thread", "swap").text
    assert said == TODAY, said


TODAY = """No towpath.toml on origin/trunk, so the defaults count
autonomy = gates
ask = irreversible, spending, decided, security, breaking, dependency
helpers = checks
archive = ask
build.openspec = none
build.tests = separate
verify.tests_and_docs = helper
ship.review = guided
ship.shipped_by = person
ship.release.dedicated = person
ship.release.unified = person
ship.way = pull-request
ship.release.branches = none
ship.release.titles = none
build.model = that of the session
build.effort = that of the session
verify.model = that of the session
verify.effort = that of the session
design.decisions = the place in use, else docs/decisions.md
design.words = the place in use, else docs/words.md
"""


# ---- which thread, and which kind of work

def one_open():
    """without a name it goes on with the one open thread of this project, and says so, from each folder of the project"""
    h = House("one-open")
    h.start("dry", end="\n## Ship\nThe thread is closed.\n")
    h.start("iron", end="\n## Ship\nThe thread is closed. It was merged by hand.\n\n**Sent 2027-01-02 10:35:** `news`, msg_01X\n")
    h.start("garden", project="garden")
    (h.threads / "no-journal").mkdir()
    h.sh(h.project, "git worktree add -q ../elsewhere/tree -b tree")
    for where in ({}, {"folder": h.home / "elsewhere/tree"}):
        said = h.open("verify", thread=None, **where)
        assert re.search(r"\b(one|only)\b.*\bopen\b|\bopen\b.*\b(one|only)\b", said.text), f"it does not say that it took the one that is open: {said.text}"
        said.one("towpath-ship")
    h.open("ship", h.project, thread=None, folder=h.home)
    h.start("fold", end="\nAt the end I write: The thread is closed.\n")   # said about the end, and not the end
    h.refuse("--phase", "verify", says=("swap", "fold"))


def several():
    """several open threads are all named, and it says to ask which one. Nothing is opened"""
    h = House("several")
    h.start("fold")
    h.start("iron")
    h.start("dry", end="\nThe thread is closed.\n")
    for phase in ("verify", "ship"):
        said = h.refuse("--phase", phase, says=(r"\bswap\b", r"\bfold\b", r"\biron\b", r"\b[Aa]sk\b", r"\bwhich\b"))
        assert said.code == 1 and not re.search(r"\bdry\b", said.text), said.text
    h.open("verify")   # with its name


def no_thread():
    """with no open thread it says so, names /towpath-idea, says to change nothing, and makes nothing"""
    h = House("no-thread")
    with (h.thread / "journal.md").open("a") as journal:
        journal.write("\nThe thread is closed.\n")
    for phase in ("verify", "ship"):
        assert h.refuse("--phase", phase, says=(r"no open thread|no thread", "/towpath-idea", r"[Cc]hange nothing")).code == 1
    other = House("no-thread-at-all")
    (other.home / ".towpath").rename(other.home / "away")
    assert other.refuse("--phase", "ship", says=("/towpath-idea",)).code == 1
    assert not (other.home / ".towpath/threads").exists(), "it made a folder"


def kinds():
    """the kind of work is that of the plan, and --kind is stronger. Where the repo lists kinds and the plan names none, it names them and opens nothing"""
    settings = {"ship.way": "push", "docs.when": "only documents change", "docs.ship.way": "pull-request", "docs.autonomy": "phases"}
    docs, other = "/towpath-ship swap", r"Skill"
    for i, (kind, words, line) in enumerate((("docs, so you review it", [], docs), ("`docs`", [], docs), ("default. You review it", [], other), ("docs", ["--kind", "default"], other), (None, ["--kind", "docs"], docs))):
        said = House(f"kinds-{i}", settings, kind).open("verify", *words)
        said.one(line)
        said.none({docs: other, other: docs}[line])
    for i, kind in enumerate((None, "nobody, as it is small")):
        h = House(f"kinds-none-{i}", settings, kind)
        for phase in ("verify", "ship"):
            assert h.refuse("--thread", "swap", "--phase", phase, says=(r"\bdocs\b", r"\bdefault\b", "--kind")).code == 1
    House("kinds-no-list", {"autonomy": "phases"}, "anything").open("verify").one(docs)   # nobody lists kinds, so nothing is missing


def refused():
    """a phase that it does not know, and --phase beside --file, are refused with the names that it knows"""
    h = House("refused")
    (h.home / "draft.toml").write_text("")
    for words in (["--thread", "swap", "--phase", "build"], ["--phase", "Verify"], ["--thread", "swap", "--phase", ""], ["--phase", "verify", "--file", h.home / "draft.toml"]):
        h.refuse(*words, says=(r"\bverify\b", r"\bship\b"))
    h.refuse("--thread", "nobody", "--phase", "verify", says=("nobody",))


# ---- Verify

def checks():
    """who does the three checks: a helper for each, with the model and effort that are named, or the session itself, which says so in the report"""
    helper, fresh = r"towpath-worker", r"Nobody looked with fresh eyes\."
    three = [r"rules\.md", r"use\.md", r"tests-and-docs\.md"]
    every("verify", [
        ({}, [[helper, *three, r"\b(no|none|without|neither)\b"]], [fresh, r"\bopus\b"]),
        ({"helpers": "pieces"}, [[helper, *three]], [fresh]),
        ({"verify.model": "opus", "verify.effort": "max"}, [[helper, *three, r"\bopus\b", r"\bmax\b"]], [fresh]),
        ({"helpers": "none"}, [[fresh, r"yourself", r"one after the other"]], [r"\b[Ss]tart a helper\b"]),
        ({"helpers": "none", "verify.model": "opus"}, [[helper, *three, r"\bopus\b"]], [fresh]),
        ({"helpers": "none", "verify.effort": "high"}, [[helper, *three, r"\bhigh\b"]], [fresh]),
        ({"helpers": "none", "verify.model": "session"}, [fresh], [r"\b[Ss]tart a helper\b"]),   # `session` names no model
        ({"verify.tests_and_docs": "none"}, [[helper, r"rules\.md", r"use\.md"]], [helper + r".*tests-and-docs\.md", r"tests-and-docs\.md.*" + helper]),
    ])


def repairs():
    """who makes the repairs, and where they go after each one"""
    own, helper = [r"\brepairs?\b", r"\byourself\b"], [r"\brepairs?\b", r"\bhelper\b"]
    every("verify", [
        ({}, [own, [r"\bserver\b", r"each repair"]], [r"nothing to the server"]),
        ({"helpers": "none"}, [own], []),
        ({"helpers": "build"}, [helper], [r"repairs? yourself"]),
        ({"helpers": "pieces"}, [helper], [r"repairs? yourself"]),
        ({"build.model": "haiku"}, [[*helper, r"\bhaiku\b"]], [r"repairs? yourself"]),
        ({"helpers": "none", "build.effort": "low"}, [[*helper, r"\blow\b"]], [r"repairs? yourself"]),
        ({"helpers": "build", "build.model": "haiku", "build.effort": "low", "verify.model": "opus"}, [[*helper, r"\bhaiku\b", r"\blow\b"], [r"rules\.md", r"\bopus\b"]], [r"repair.*\bopus\b", r"rules\.md.*\bhaiku\b"]),
        ({"build.model": "session"}, [own], []),
        ({"ship.way": "push"}, [[r"\b[Cc]ommit\b", r"nothing to the server"]], [r"server.*after each repair|after each repair.*server"]),
    ])


def asks_before():
    """before which repairs the person is asked: a plain phrase for each name in `ask`, and for no other. With none there is no such line"""
    wrong = []

    def about(said):
        """The names whose phrase stands there, beside the line about contradictions, which speaks of decisions too"""
        return {name for name, words in ABOUT.items() if any(re.search(words, row) for row in said.holds if "contradict" not in row)}
    for names in (SIX, *((name,) for name in SIX), ("spending", "security"), ()):
        said = House("asks-" + "-".join(names or ["none"])[:40], {"autonomy": "full", "ask": list(names)}).open("verify")
        if about(said) != set(names) or len([row for row in said.holds if "contradict" not in row and re.search(ASKS, row)]) != bool(names) or not said.holds:
            wrong.append(f"ask = {names}: it speaks of {about(said)}: {said.holds}")
    assert not wrong, f"{len(wrong)} of 9: {wrong}"


def after_verify():
    """the agent goes on to Ship by itself, and at `phases` the person types it, with the name of the thread"""
    itself, typed = ["towpath-ship", r"\bSkill\b"], ["/towpath-ship swap", r"\bstop\b"]
    every("verify", [({"autonomy": a}, [typed], [r"\bSkill\b"]) if a == "phases" else ({"autonomy": a}, [itself], ["/towpath-ship swap"]) for a in ("phases", "gates", "design", "full")])


# ---- both phases

def contradictions():
    """who says which side of a contradiction holds, for each `autonomy`, with `decided` in `ask` and without it"""
    line = "contradict"
    they, mine = [line, ASKS], [line, DECIDES, r"correct the plan", r"\bname\b"]
    both = [line, ASKS, r"outline", r"detail", DECIDES, r"correct the plan"]
    without = [name for name in SIX if name != "decided"]
    for phase in ("verify", "ship"):
        every(phase, [
            *(({"autonomy": a, "ask": ask}, [they], [f"{line}.*{DECIDES_ITSELF}"]) for a in ("phases", "gates") for ask in (list(SIX), without, [])),
            ({"autonomy": "design"}, [both], []),
            ({"autonomy": "full"}, [they], [f"{line}.*{DECIDES_ITSELF}", f"{line}.*outline"]),
            *(({"autonomy": a, "ask": ask}, [mine], [f"{line}.*{ASKS_THEM}"]) for a in ("design", "full") for ask in (without, [])),
        ])


# ---- Ship

def review():
    """what the person reads: documents, the summary alone, or nothing when by-yourself.md allows it"""
    documents, summary, nobody = r"[Mm]ake the documents", r"[Mm]ake no documents", r"[Nn]obody has to look"
    every("ship", [
        ({}, [documents], [summary, nobody]),
        ({"ship.review": "approval"}, [[summary, r"\bsummary\b"]], [documents, nobody]),
        ({"ship.review": "automated"}, [[nobody, r"by-yourself\.md"]], [documents, summary]),
    ])


def second_agent():
    """a second agent looks, with the model and effort that are named for Verify. Without helpers there is none, and the summary says so"""
    looks, nobody = [r"second agent", r"towpath-worker"], r"Nobody else looked\."
    every("ship", [
        ({}, [looks], [nobody, r"\bopus\b"]),
        ({"verify.model": "opus", "verify.effort": "max", "build.model": "haiku"}, [[*looks, r"\bopus\b", r"\bmax\b"]], [nobody, r"\bhaiku\b"]),
        ({"helpers": "none"}, [[nobody, r"\bsummary\b"]], [r"towpath-worker"]),
    ])


def brings_out():
    """who brings it out and how: the person by the button of message.py, or the agent after their yes, by a pull request or without one"""
    button, mine = ["button", r"message\.py", r"bring nothing out"], [r"[Yy]ou bring it out", r"\byes\b"]
    by_pull, without = r"by the pull request", r"no pull request|pull request.*\bnone\b|there is none"
    every("ship", [
        ({}, [button, by_pull], [mine[0], without]),
        ({"ship.shipped_by": "agent"}, [mine, by_pull], [r"\bbutton\b", r"bring nothing out"]),
        ({"ship.way": "push"}, [button, without], [by_pull]),
        ({"ship.shipped_by": "agent", "ship.way": "push"}, [mine, without], [r"\bbutton\b", by_pull]),
    ])


def remembers():
    """where decisions and words are kept: the places that the repo names, else the one in use and the usual one"""
    every("ship", [
        ({}, [r"docs/decisions\.md", r"docs/words\.md"], []),
        ({"design.decisions": "docs/adr/", "design.words": "GLOSSARY.md"}, [[r"docs/adr/", r"[Dd]ecision"], [r"GLOSSARY\.md", r"[Ww]ords"]], [r"docs/decisions\.md", r"docs/words\.md"]),
        ({"design.words": "GLOSSARY.md"}, [[r"docs/decisions\.md", r"place in use"], r"GLOSSARY\.md"], [r"docs/words\.md"]),
    ])


def own_choices():
    """only where the agent made choices that somebody would notice, at `design` and `full`, the summary names them"""
    line = [r"choices of yours", r"\bsummary\b"]
    every("ship", [({"autonomy": a}, [line], []) if a in ("design", "full") else ({"autonomy": a}, [], [line[0]]) for a in ("phases", "gates", "design", "full")])


def end():
    """what happens with the conversation at the end: the card, archived without a question, or it stays"""
    asks, archived, stays = r"card of the end", r"archived.*without a question", r"\bstays\b"
    every("ship", [
        ({}, [[asks, r"\byes\b"]], [archived]),
        ({"archive": "yes"}, [archived], [asks, stays]),
        ({"archive": "no"}, [stays], [asks, r"\barchived\b"]),
    ])


CHECKS = [order, nothing_more, pages, tell_settings, tell_tools, tools_hang, other_server, card, session, as_before, one_open, several, no_thread, kinds, refused,
          checks, repairs, asks_before, after_verify, contradictions, review, second_agent, brings_out, remembers, own_choices, end]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="phases-") as folder, ThreadPoolExecutor(6) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
