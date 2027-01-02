#!/usr/bin/env python3
"""Tries how a thread is made and opened for a phase: repo.py start, and repo.py settings --phase.   python3 tests/phases.py [check ...]

Each case has a home folder with a project, its server and a thread in it. What an agent reads is held against the settings of
that repo, line by line: the words that are looked for are those of the design, and the rest of a sentence is free. How the
settings themselves are read is tried in tests/settings.py, and how a thread differs from them in tests/threads.py. The programs
`towpath`, `gh` and all that archive.py could call are stand-ins, so nothing looks at the tools, the Inbox or the agents of this
computer. One check waits 20 seconds.
"""
import itertools
import json
import os
import re
import shutil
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
PHASES = ("idea", "build", "verify", "ship")
SIX = ("irreversible", "spending", "decided", "security", "breaking", "dependency")
# One plain phrase for each name in `ask`. What the phrase is about is known from guides/towpath-forms/autonomy.md
ABOUT = {
    "irreversible": r"undo|publish|delet", "spending": r"\bcosts?\b|money|\bpaid\b", "decided": r"\bdecided\b|\bdecisions?\b",
    "security": r"access|stored about|security", "breaking": r"stops? working|\bbreaks?\b|breaking", "dependency": r"librar|outside service|dependenc|depends? on",
}
ASKS, DECIDES = r"\b[Aa]sk\b", r"[Dd]ecide (it )?yourself"
ASKS_THEM = r"(?<!not )\b[Aa]sk (the person|them)\b"
DECIDES_ITSELF = r"(?<!not )\b[Dd]ecide (it )?yourself\b"
ASK_LINE = r"before you decide"   # the line about what is asked whatever else holds, in Idea and Build


def toml(settings):
    """{"ship.way": "push"} as the lines of a towpath.toml for all work. Names with a table of their own stay as they are"""
    tables = ("design.", "docs.", "infra.", "default.")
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
        assert (GUIDES / name).exists(), f"{name} is named, and is not there"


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
        for name in ("plannotator", "claude", "agy", "tmux", "systemctl", "systemd-run"):   # the real ones are never asked
            self.program(name, "exit 1")
        self.repo = PROGRAM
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
        program = [sys.executable, "-c", PRESS] if press else [str(self.repo)]
        done = subprocess.run([*program, *map(str, words)], cwd=folder or self.project, env=self.env | env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        assert "Traceback" not in done.stderr, done.stderr
        return Said(done.returncode, done.stdout + done.stderr)

    def open(self, phase, *words, thread="swap", **more):
        said = self.call("settings", *(["--thread", thread] if thread else []), "--phase", phase, *words, **more)
        assert said.code == 0 and str(self.thread) in said.text, f"{phase} was not opened: {said.code} {said.text!r}"
        return said

    def new(self, *words, **more):
        """Idea, where no thread is named"""
        said = self.call("settings", "--phase", "idea", *words, **more)
        assert said.code == 0 and said.holds, f"Idea without a thread: {said.code} {said.text!r}"
        return said

    def begin(self, name, *words, code=0, **more):
        said = self.call("start", "--name", name, *words, **more)
        assert bool(said.code) == bool(code) and said.text.strip(), f"start {name!r} {words}: {said.code} {said.text!r}"
        return said

    def kept(self):
        """All that lies in ~/.towpath, each file with what stands in it and when it was written"""
        at = self.home / ".towpath"
        return {str(p.relative_to(at)): (p.stat().st_mtime_ns, p.read_bytes()) if p.is_file() else None for p in sorted(at.rglob("*"))}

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
    for phase in PHASES:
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
    for phase in PHASES:
        said = h.open(phase).text
        assert ALSO not in said and TELL not in said and CARD not in said and "Forgejo" not in said, said
        assert not re.search(r"parts\.md|agy\.md|openspec\.md|by-yourself\.md|with-a-helper\.md|Not understood|Not up to date", said), said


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
    for phase in PHASES:
        expect(plain, phase, agy, ANTIGRAVITY_CONVERSATION_ID="a-1", CLAUDE_CODE_SESSION_ID="")
    for value in ("write", "approve"):
        house = House(f"pages-{value}", {"build.openspec": value})
        for phase in PHASES:
            expect(house, phase, openspec)
    for i, settings in enumerate(({"ship.review": "automated"}, {"ship.shipped_by": "agent"}, {"ship.review": "automated", "ship.shipped_by": "agent"})):
        house = House(f"pages-alone-{i}", settings)
        expect(house, "ship", *[alone] * bool(i))   # where the person presses the button, they look
        for phase in ("idea", "build", "verify"):
            expect(house, phase)
    for name in ("head", "beside"):   # a part from its beginning, and a thread that became one later
        house = House(f"pages-part-{name}", {"build.openspec": "write"})
        line = f"**Part of:** part 2 of the main thread {house.threads}/house\n"
        if name == "head":
            journal = house.thread / "journal.md"
            journal.write_text(journal.read_text().replace("**Next:**", line + "**Next:**"))
        else:
            (house.thread / "part-of.md").write_text(line)
        for phase in PHASES:
            expect(house, phase, parts, openspec)
    told = House("pages-told")   # only the head says of which work a thread is a part
    with (told.thread / "journal.md").open("a") as journal:
        journal.write("\nThe thread `dry` begins with\n\n**Part of:** part 2 of the main thread /x/house\n")
    expect(told, "verify")


def tell_settings():
    """each line of towpath.toml that was not understood is to be told, and so is that the server could not be asked. What counts then is the careful way"""
    h = House("tell-settings", text='[default]\nhelpers = "some"\n[default.ship]\nreview = "automated"\nshipped_by = "Agent"\n')
    for phase in PHASES:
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
    for phase in PHASES:
        tells = away.open(phase).tells
        assert len(tells) == 1 and "Not up to date" in tells[0], tells


def tell_tools():
    """the line of `towpath check --short` is to be told. Without that command, or when it fails, all else stands there as ever"""
    h = House("tell-tools")
    plain = {phase: h.open(phase).text for phase in PHASES}
    h.program("towpath", f"[ \"$*\" = 'check --short' ] || exit 3\necho '{MOVED}'")
    for phase in PHASES:
        said = h.open(phase)
        assert len(said.tells) == 1 and MOVED in said.tells[0], f"{phase}: {said.tells}"
    h.program("towpath", "echo broken >&2; exit 1")
    said = h.open("verify")
    assert said.holds and said.text == plain["verify"], f"it fails: {said.text}"
    (h.home / "bin/towpath").unlink()
    others = os.pathsep.join(folder for folder in h.env["PATH"].split(os.pathsep) if not (Path(folder) / "towpath").exists())
    for phase in PHASES:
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
        for phase in PHASES:
            rows = h.open(phase).text.splitlines()
            assert rows.count(today[0]) == 1, f"{phase}, {name}: {today[0]!r} stands there {rows.count(today[0])} times: {rows}"


def card():
    """what waits for the press does not count yet, and the card stands there as `settings` prints it today. What is more careful counts at once"""
    h = House("card")
    today = h.call("override", "--thread", "swap", "autonomy=phases", "ship.shipped_by=agent").text
    wanted = today[today.index(CARD):].strip()
    h.open("verify").one("/towpath-ship swap")
    for phase in PHASES:
        said = h.open(phase).text
        assert said.strip().endswith(wanted), f"{phase}: the card is not there as today: {said}"
    h.open("ship").one("button", r"message\.py")
    pressed = h.call(*re.search(r"repo\.py (allow .+)", wanted)[1].split(), press=True)
    assert pressed.code == 0, pressed.text
    h.open("build").one("/towpath-verify swap")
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
        h.open("build", thread=None, **where).one("towpath-verify")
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
    for phase in ("build", "verify", "ship"):
        said = h.refuse("--phase", phase, says=(r"\bswap\b", r"\bfold\b", r"\biron\b", r"\b[Aa]sk\b", r"\bwhich\b"))
        assert said.code == 1 and not re.search(r"\bdry\b", said.text), said.text
    h.open("verify")   # with its name


def no_thread():
    """with no open thread it says so, names /towpath-idea, says to change nothing, and makes nothing"""
    h = House("no-thread")
    with (h.thread / "journal.md").open("a") as journal:
        journal.write("\nThe thread is closed.\n")
    for phase in ("build", "verify", "ship"):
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
        for phase in ("build", "verify", "ship"):
            assert h.refuse("--thread", "swap", "--phase", phase, says=(r"\bdocs\b", r"\bdefault\b", "--kind")).code == 1
    House("kinds-no-list", {"autonomy": "phases"}, "anything").open("verify").one(docs)   # nobody lists kinds, so nothing is missing


def refused():
    """a phase that it does not know, and --phase beside --file, are refused with the names that it knows"""
    h = House("refused")
    (h.home / "draft.toml").write_text("")
    for words in (["--thread", "swap", "--phase", "lead"], ["--phase", "Verify"], ["--thread", "swap", "--phase", ""], ["--phase", "verify", "--file", h.home / "draft.toml"]):
        h.refuse(*words, says=[rf"\b{phase}\b" for phase in PHASES])
    for phase in ("verify", "idea"):
        h.refuse("--thread", "nobody", "--phase", phase, says=("nobody",))


def another_folder():
    """a thread that is opened from another folder is not said to be missing: the folder of its project is named. With two of that name the person is asked"""
    h = House("another-folder")
    said = h.refuse("--thread", "swap", "--phase", "ship", says=("another folder", "`cd`"), folder=h.home)
    assert said.text.count(str(h.project)) == 1 and h.call("settings", "--thread", "swap", "--phase", "ship", folder=h.project).holds, said.text
    h.refuse("--thread", "swop", "--phase", "ship", says=("there is no folder",), folder=h.home)
    (h.home / "other").mkdir()
    at = h.start("swap", project="other")
    (at / "journal.md").write_text((at / "journal.md").read_text().replace(str(h.project), str(h.home / "other")))
    h.refuse("--thread", "swap", "--phase", "ship", says=("another folder", "Ask the person", re.escape(str(h.project)), re.escape(str(h.home / "other"))), folder=h.home)


def above_the_repo():
    """a thread that is begun one folder above its repo is not made under the wrong project: the repo is named. With a ` .` it belongs to that folder, and with several repos too"""
    h = House("above-the-repo")
    top = h.home / "top"
    (top / "garden/.git").mkdir(parents=True)
    said = h.call("start", "--name", "Dry", folder=top)
    assert said.code and f"cd {top}/garden" in said.text and not list((h.home / ".towpath/threads").glob("*/dry")), said.text
    assert not h.call("start", "--name", "Dry", ".", folder=top).code and (h.home / ".towpath/threads/top/dry/journal.md").is_file()
    (top / "shed/.git").mkdir(parents=True)
    assert not h.call("start", "--name", "Wet", folder=top).code and (h.home / ".towpath/threads/top/wet/journal.md").is_file()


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
    for phase in ("build", "verify", "ship"):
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
        ({"ship.review": "automated", "ship.shipped_by": "agent"}, [[nobody + " at", r"by-yourself\.md"]], [documents, summary]),
        ({"ship.review": "automated"}, [[summary, r"\bsummary\b"]], [documents, nobody]),   # the person presses, so they look
    ])


def second_agent():
    """a second agent looks at each guided review, with the model and effort that are named for Verify. Without helpers, or without documents, there is none, and the summary says what there was"""
    looks, nobody = [r"second agent", r"towpath-worker"], r"Nobody else looked\."
    every("ship", [
        ({}, [looks], [nobody, r"\bopus\b"]),
        ({"verify.model": "opus", "verify.effort": "max", "build.model": "haiku"}, [[*looks, r"\bopus\b", r"\bmax\b"]], [nobody, r"\bhaiku\b"]),
        ({"helpers": "none"}, [[nobody, r"\bsummary\b"]], [r"towpath-worker"]),
        ({"ship.review": "approval"}, [[r"no second agent", r"\bsummary\b.*Verify"]], [r"towpath-worker"]),
        ({"ship.review": "approval", "helpers": "none"}, [[nobody]], [r"towpath-worker"]),
    ])


def full_repairs():
    """a repair that would change what the person gets: at `full` the agent decides, at `design` when the outline stays, and else they are asked first"""
    line = r"repair that would change what the person gets"
    every("ship", [({"autonomy": "full"}, [[line, r"decide yourself"]], [r"ask them first"]), ({"autonomy": "design"}, [[line, r"ask them first when the outline changes", r"decide yourself"]], []),
                   *(({"autonomy": a}, [[line, r"ask them first"]], [line + ".*decide yourself"]) for a in ("phases", "gates"))])


def kind_of_the_plan():
    """without --phase and --kind, what a thread wants and what counts are about the kind that its plan names, so that a press is never for another one"""
    h = House("kind-plan", {"docs.when": "only documents change", "docs.autonomy": "phases"}, "docs")
    assert "autonomy = phases" in h.call("settings", "--thread", "swap").text and "autonomy = gates" in h.call("settings", "--thread", "swap", "--kind", "default").text
    card = h.call("override", "--thread", "swap", "autonomy=full").text
    assert "work of the kind docs" in card and "--kind docs" in card, card
    assert "fits none of the kinds" in h.call("override", "--thread", "swap", "--kind", "default", "autonomy=full").text
    other = House("kind-plan-none", {"docs.when": "only documents change", "docs.autonomy": "phases"}, "nobody")
    assert "autonomy = gates" in other.call("settings", "--thread", "swap").text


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


def own_release():
    """where the agent ships and a title makes a release that is the person's, Ship says so. Not where the agent makes the release, and not without titles"""
    line, agent, feat = r"makes a release, and that is the person's.*message\.py", {"ship.shipped_by": "agent"}, {"ship.release.titles": ["feat*"]}
    every("ship", [(agent | feat, [[r"feat\*", line]], []), (agent, [], [line]), (feat, [], [line]), (agent | feat | {"ship.release.unified": "agent"}, [], [line])])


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


# ---- Idea

def idea_new():
    """with no name, Idea opens no thread and notes none: it says how a new one is made, then which are open. What a thread wants does not count"""
    h = House("idea-new", {"autonomy": "gates"})
    h.start("fold")
    h.start("dry", end="\nThe thread is closed.\n")
    (h.thread / "thread.toml").write_text('autonomy = "phases"\n')
    before = h.kept()
    for where in ([], [h.project]):
        said = h.new(*where, folder=h.home if where else None)
        rows = [row for row in said.text.splitlines() if row.strip()]
        assert re.search(r"\bnew thread\b", rows[0]) and re.search(re.escape(str(PROGRAM)) + "[\"'`]? start\\b", rows[0]), rows[0]
        assert all(re.search(rf"\b{name}\b", rows[1]) for name in ("swap", "fold")) and not re.search(r"\bdry\b", said.text), said.text
        said.one("towpath-build", r"\bSkill\b", "<thread>")
        assert h.kept() == before, "something was written"
    (h.home / ".towpath").rename(h.home / "away")
    assert not re.search(r"\b(swap|fold|dry)\b", h.new().text) and not (h.home / ".towpath").exists()


def idea_new_rest():
    """with no thread, all else stands there as in one: the same lines but for its name, the pages, what to tell the person and the server"""
    for i, settings in enumerate(({}, {"autonomy": "phases", "ask": []}, {"autonomy": "full", "helpers": "pieces", "ship.way": "push"})):
        h = House(f"idea-same-{i}", settings)
        there, new = h.open("idea"), h.new()
        assert [row.replace("swap", "<thread>") for row in there.holds] == new.holds, f"{settings}: {there.holds} | {new.holds}"
        new.one("towpath-build", "<thread>")
    h = House("idea-new-rest", {"build.openspec": "write", "helpers": "some"})
    h.program("towpath", f"echo '{MOVED}'")
    h.on_server("https://forge.test/house/laundry.git")
    said = h.new(ANTIGRAVITY_CONVERSATION_ID="a-1", CLAUDE_CODE_SESSION_ID="")
    for name in ("towpath-forms/openspec.md", "towpath-forms/agy.md"):
        said.page(name)
    assert len(said.pages) == 2 and len(said.tells) == 2 and "default.helpers" in said.text and MOVED in said.text and re.search(OTHER_SERVER, said.text, re.M), said.text
    (h.home / "notes").mkdir()
    h.new(folder=h.home / "notes")   # without git


def idea_kinds():
    """Idea never ends because of the kind of work. Where nothing names one, `default` counts, and a line names each with its `when` and says what to do"""
    settings = {"docs.when": "only documents change", "docs.autonomy": "phases", "infra.when": "the servers of the house change"}
    asks = ("only documents change", r"\bdocs\b", "the servers of the house change", r"\binfra\b", r"\bdefault\b", re.escape("**Kind of work:**"), "--kind")
    itself, typed = r"\bSkill\b", "/towpath-build"

    def expect(said, line, named):
        said.one(line)
        said.none({itself: typed, typed: itself}[line])
        rows = [row for row in said.text.splitlines() if all(re.search(p, row) for p in asks)]
        assert len(rows) == (not named), f"{len(rows)} lines ask for the kind: {said.text}"
    for i, kind in enumerate((None, "nobody, as it is small")):
        h = House(f"idea-kinds-{i}", settings, kind)
        expect(h.open("idea"), itself, False)
        expect(h.open("idea", "--kind", "docs"), typed, True)
        expect(h.new(), itself, False)
        expect(h.new("--kind", "docs"), typed, True)
        said = h.call("settings", "--thread", "swap", "--phase", "idea", "--kind", "nobody")
        assert said.code == 0 and said.holds, f"a kind that is not in the list: {said.code} {said.text!r}"
    h = House("idea-kinds-plan", settings, "docs, so you review it")
    expect(h.open("idea"), typed, True)
    expect(h.open("idea", "--kind", "default"), itself, True)
    none = House("idea-kinds-no-list")
    for said in (none.open("idea"), none.new()):
        assert "Kind of work" not in said.text, said.text


def questions():
    """what Idea asks the person: all that somebody would notice, the outline, or nothing"""
    notice, outline, nothing = r"would notice", r"outline", r"\b[Aa]sk nothing\b"
    rest = r"[Dd]ecide the rest yourself"
    every("idea", [
        *(({"autonomy": a}, [[ASKS, notice, rest]], [outline, nothing]) for a in ("phases", "gates")),
        ({"autonomy": "design"}, [[ASKS, outline, r"for whom", r"what it does", r"never happen", rest]], [notice, nothing]),
        ({"autonomy": "full"}, [nothing], [notice, outline]),
    ])


def approval():
    """whether the plan waits for them, and what the message says where it does not"""
    waits, built, goes_on = r"\bwaits?\b.*approv", r"[Nn]othing is built before", r"without waiting"
    every("idea", [
        *(({"autonomy": a}, [["plan", waits, built]], [goes_on, r"\bshort\b"]) for a in ("phases", "gates")),
        ({"autonomy": "design"}, [["plan", waits, built, r"\bshort\b", r"leaves to you"]], [goes_on]),
        ({"autonomy": "full"}, [["plan", r"\bsen[dt]\b", goes_on, r"stop you"]], [waits, built]),
    ])


def searches():
    """only with a helper for each piece, one makes each larger search"""
    every("idea", [({"helpers": "pieces"}, [["towpath-worker", r"larger search"]], [])] + [({"helpers": value}, ["towpath-build"], ["towpath-worker", r"larger search"]) for value in ("none", "checks", "build")])


def first_message():
    """what to say first about how far the agent goes: the values that count, and who set each of them"""
    thread, file, default = r"\bthis thread\b", r"towpath\.toml", r"\bthe default\b"

    def line(said, *has):
        row = said.one(r"first message", "autonomy", r"\bask\b")
        assert all(re.search(p, row) for p in has) and not any(re.search(p, row) for p in (thread, file, default) if p not in has), f"{has}: {row!r}"
        return row
    line(House("first-default").open("idea"), default, r"\bgates\b", *SIX)
    row = line(House("first-file", {"autonomy": "design", "ask": ["spending"]}).open("idea"), file, r"\bdesign\b", r"\bspending\b")
    assert not re.search("irreversible|dependency", row), row
    kind = House("first-kind", {"docs.when": "only documents change", "docs.autonomy": "phases", "docs.ask": []})
    line(kind.new("--kind", "docs"), file, r"\bphases\b")
    line(kind.new("--kind", "default"), default, r"\bgates\b")
    own = House("first-thread")
    assert own.call("override", "--thread", "swap", "autonomy=phases").code == 0
    line(own.open("idea"), thread, default, r"\bphases\b", *SIX)
    asked = own.call("override", "--thread", "swap", "autonomy=full").text   # waits for the press, so it does not count
    assert not re.search(r"\bfull\b", line(own.open("idea"), default, r"\bgates\b"))
    assert own.call(*re.search(r"repo\.py (allow .+)", asked)[1].split(), press=True).code == 0
    line(own.open("idea"), thread, default, r"\bfull\b")
    # The same values, and only who set which of them is the other way round
    one, other = (line(House(f"first-{name}", {name: value}).open("idea"), file, default) for name, value in (("autonomy", "gates"), ("ask", list(SIX))))
    assert one != other, f"who set `autonomy` and who set `ask` cannot be told apart: {one!r}"


def for_the_plan():
    """who reviews and who brings it out, as the plan has to say it. Each of the three settings changes that line"""
    rows = []
    for i, (settings, *has) in enumerate((
            ({}, r"guided|documents|through", r"\bperson\b|\bbutton\b|\bthey\b", r"pull request"),
            ({"ship.review": "approval"}, r"approval|summary"),
            ({"ship.review": "automated", "ship.shipped_by": "agent"}, r"automated|[Nn]obody"),
            ({"ship.shipped_by": "agent"}, r"\bagent\b|[Yy]ou bring"),
            ({"ship.way": "push"}, r"no pull request|main branch|\bpush"))):
        rows.append(House(f"for-the-plan-{i}", settings).open("idea").one(r"\bplan\b", r"\bbrings?\b.*\bout\b|\bmerges?\b|\bships?\b", *has))
    assert len(set(rows)) == len(rows), f"two settings say the same: {rows}"


def after_idea():
    """the agent goes on to Build by itself, and at `phases` the person types it, with the name of the thread"""
    itself, typed = ["towpath-build", r"\bSkill\b"], ["/towpath-build swap", r"\bstop\b"]
    every("idea", [({"autonomy": a}, [typed], [r"\bSkill\b"]) if a == "phases" else ({"autonomy": a}, [itself], ["/towpath-build swap"]) for a in ("phases", "gates", "design", "full")])


def asks_always():
    """Idea and Build: what is asked whatever else holds, a plain phrase for each name in `ask`, and for no other. With none there is no such line, and none speaks of it"""
    wrong = []
    for far in ("gates", "full"):
        for names in (SIX, *((name,) for name in SIX), ("spending", "security"), ()):
            h = House(f"always-{far}-" + "-".join(names or ["none"])[:40], {"autonomy": far, "ask": list(names)})
            for phase in ("idea", "build"):
                said = h.open(phase)
                rows = [i for i, row in enumerate(said.holds) if re.search(ASK_LINE, row)]
                about = {name for name, words in ABOUT.items() for i in rows if re.search(words, said.holds[i])}
                if not said.holds or len(rows) != bool(names) or about != set(names) or rows and not re.search(ASKS, said.holds[rows[0]]):
                    wrong.append(f"{phase}, {far}, ask = {names}: it speaks of {about}: {said.holds}")
                if phase == "idea" and far == "full":   # "ask nothing, but for what the next line names"
                    nothing = next((i for i, row in enumerate(said.holds) if re.search(r"\b[Aa]sk nothing\b", row)), None)
                    if nothing is None or ("next line" in said.holds[nothing]) != bool(names) or names and rows != [nothing + 1]:
                        wrong.append(f"ask = {names}: the next line is not the one that is meant: {said.holds}")
    assert not wrong, f"{len(wrong)} wrong: {wrong}"


# ---- Build

def builds():
    """who builds: the session itself, one helper for all pieces, or one for each, with the model and effort that are named. A page says how it goes with one"""
    helper, page = r"\b[Hh]elper\b|towpath-worker", "towpath-build/with-a-helper.md"
    own, all_of_it, each = [r"\b[Yy]ou build\b", r"piece by piece"], [helper, r"\bbuilds all\b"], [helper, r"\beach piece\b", r"one after the other"]
    no_own, no_all, no_each = own[0], all_of_it[1], each[2]
    every("build", [
        ({}, [own], [no_all, no_each, r"\bopus\b"]),
        ({"helpers": "none"}, [own], [no_all, no_each]),
        ({"build.model": "session", "build.effort": "session", "verify.model": "opus"}, [own], [no_all, no_each, r"\bopus\b"]),
        ({"helpers": "build"}, [all_of_it], [no_own, no_each]),
        ({"helpers": "build", "build.model": "haiku", "build.effort": "low", "verify.model": "opus"}, [[*all_of_it, r"\bhaiku\b", r"\blow\b"]], [no_own, no_each, r"\bopus\b"]),
        ({"helpers": "none", "build.model": "haiku"}, [[*all_of_it, r"\bhaiku\b"]], [no_own, no_each]),
        ({"build.effort": "low"}, [[*all_of_it, r"\blow\b"]], [no_own, no_each]),
        ({"helpers": "pieces"}, [each], [no_own, no_all]),
        ({"helpers": "pieces", "build.model": "haiku", "build.effort": "low"}, [[*each, r"\bhaiku\b", r"\blow\b"]], [no_own, no_all]),
    ])
    for i, settings in enumerate(({"helpers": "build"}, {"helpers": "pieces"}, {"build.model": "haiku"}, {"helpers": "none", "build.effort": "low"})):
        h = House(f"builds-page-{i}", settings)
        assert not h.open("idea").pages and not h.open("verify").pages
        said = h.open("build")
        assert len(said.pages) == 1, said.pages
        said.page(page)
    for i, settings in enumerate(({"helpers": "none"}, {"build.model": "session"})):
        assert not (said := House(f"builds-alone-{i}", settings).open("build")).pages, said.pages


def writes_tests():
    """who writes the tests before the code: another helper, or whoever builds. Or nobody has to"""
    other, same = r"\b[Aa]nother helper\b", r"\b[Ww]hoever builds\b"
    first = [r"\btests\b", r"before (its|the) code", r"tests\.md"]
    every("build", [
        *((settings, [[other, *first]], [same]) for settings in ({}, {"helpers": "build"}, {"helpers": "pieces"}, {"build.model": "haiku"})),
        *((settings, [[same, *first]], [other]) for settings in ({"helpers": "none"}, {"helpers": "none", "build.model": "haiku"}, {"build.tests": "first"}, {"build.tests": "first", "helpers": "pieces"}, {"build.tests": "first", "helpers": "none"})),
        *((settings, [[r"\b[Tt]ests\b", r"as you see fit"]], [other, same, r"tests\.md"]) for settings in ({"build.tests": "free"}, {"build.tests": "free", "helpers": "none"})),
    ])


def plan_is_wrong():
    """what happens when the plan turns out wrong, for each `autonomy`"""
    line, decides, correct = r"\bplan\b.*\bwrong\b", r"\b[Dd]ecide\b", r"correct the plan"
    every("build", [
        *(({"autonomy": a}, [[line, ASKS, r"something else than they approved"]], [f"{line}.*{correct}", f"{line}.*outline"]) for a in ("phases", "gates")),
        ({"autonomy": "design"}, [[line, ASKS, r"outline", decides, correct, r"say so"]], []),
        ({"autonomy": "full"}, [[line, decides, correct, r"say so"]], [f"{line}.*{ASKS_THEM}", f"{line}.*outline"]),
    ])


def branch():
    """where the work goes while it is built: to the server after each piece with a draft, or nowhere"""
    every("build", [
        ({}, [[r"\bserver\b", r"after each piece", r"\bdraft\b", r"first piece"]], [r"nothing goes to the server", r"no pull request"]),
        ({"ship.way": "push"}, [[r"no pull request", r"nothing goes to the server"]], [r"\bdraft\b", r"after each piece"]),
    ])


def where_it_opens():
    """Build names the repo and the program for the draft. Not where there is no pull request, and not where the address is none of a server"""
    line = r"draft opens in the repo"
    h = House("opens-github")
    h.on_server("git@github.com:house/laundry.git", known=None)
    h.open("build").one(line, r"house/laundry, with `gh`")
    h = House("opens-forgejo")
    h.on_server("https://forge.test/house/laundry.git")
    h.open("build").one(line, r"forge\.test/house/laundry, with `\S*/forgejo\.py`")
    h = House("opens-push", {"ship.way": "push"})
    h.on_server("git@github.com:house/laundry.git", known=None)
    h.open("build").none(line)
    House("opens-folder").open("build").none(line)


def after_build():
    """the agent goes on to Verify by itself, and at `phases` the person types it, with the name of the thread"""
    itself, typed = ["towpath-verify", r"\bSkill\b"], ["/towpath-verify swap", r"\bstop\b"]
    every("build", [({"autonomy": a}, [typed], [r"\bSkill\b"]) if a == "phases" else ({"autonomy": a}, [itself], ["/towpath-verify swap"]) for a in ("phases", "gates", "design", "full")])


# ---- a new thread

JOURNAL = """# {name}

**Name:** {name}
**Project:** {project} · **Branch:** none yet · **Pull request:** none yet · **Messages:** none yet
**Next:** Idea: write the idea below in the words of the person, look at the project, then the first questions

## Idea
"""


def start_folder():
    """the folder is made from the name, or is the one that the person picked, and the journal keeps the name as it was written"""
    h = House("start-folder")
    wrong = []
    for name, folder, *words in (("Överblick för mätare", "overblick-for-matare"), ("O\u0308verblick fo\u0308r ma\u0308tare 2", "overblick-for-matare-2"), ("Crème brûlée à Malmö", "creme-brulee-a-malmo"),
                                 ("VM metrics", "vm-metrics"), ("Pay, then -- wash!", "pay-then-wash"), ("7 days", "7-days"), ("Swap a booking", "swap-it", "--thread", "swap-it")):
        at, others = h.threads / folder, set(h.threads.iterdir())
        said = h.begin(name, *words)
        made = {p.name for p in set(h.threads.iterdir()) - others}
        if made != {folder} or str(at) not in said.text:
            wrong.append(f"{name!r} gave {made}, and not {folder}: {said.text[:200]}")
        elif f"**Name:** {name}\n" not in (at / "journal.md").read_text():
            wrong.append(f"{name!r} stands there as {(at / 'journal.md').read_text()[:200]!r}")
    assert not wrong, wrong


def start_journal():
    """the journal is the one of the design, letter by letter, and names the main folder of the project, also from a worktree and from elsewhere"""
    h = House("start-journal")
    (h.home / ".towpath").rename(h.home / "away")   # the first thread of this computer
    h.sh(h.project, "git worktree add -q ../elsewhere/tree -b tree; mkdir deep")
    for i, (words, where) in enumerate((([], h.project), ([], h.project / "deep"), ([], h.home / "elsewhere/tree"), ([h.project], h.home))):
        h.begin(f"Dry the wash {i}", *words, folder=where)
        at = h.threads / f"dry-the-wash-{i}"
        assert at.is_dir(), f"{where}: there is no {at}"
        assert [p.name for p in at.iterdir()] == ["journal.md"], list(at.iterdir())
        text = (at / "journal.md").read_text()
        assert text.rstrip() == JOURNAL.format(name=f"Dry the wash {i}", project=h.project).rstrip(), f"{where}: {text}"


def start_prints():
    """then it prints what Idea prints for this thread, letter by letter, and the session is noted for it"""
    for i, settings in enumerate(({}, {"autonomy": "phases", "build.openspec": "write", "docs.when": "only documents change"})):
        h = House(f"start-prints-{i}", settings)
        said = h.begin("Dry the wash")
        noted = h.home / ".towpath/sessions/s1"
        assert noted.exists() and noted.read_text().splitlines()[-1] == f"{h.threads / 'dry-the-wash'}\t{h.project}", "nothing is noted"
        idea = h.call("settings", "--thread", "dry-the-wash", "--phase", "idea")
        assert idea.code == 0 and idea.holds and idea.text.strip() in said.text, f"{said.text} | {idea.text}"


def start_taken():
    """a folder that is there already is never written into: it says whether that thread is open or closed, and to ask for another name"""
    h = House("start-taken")
    h.start("dry", end="\n## Ship\nThe thread is closed.\n")
    h.begin("Fold the wash")
    (h.threads / "empty").mkdir()
    before = h.kept()
    for name, words, state in (("Swap", [], "open"), ("Something else", ["--thread", "swap"], "open"), ("Fold  the wash!", [], "open"), ("Dry", [], "closed"), ("Empty", [], "")):
        said = h.begin(name, *words, code=1)
        assert said.code == 1 and not said.holds and re.search(r"\b[Aa]sk\b.*\b(another|other) name\b", said.text), f"{name}: {said.text}"
        assert not state or re.search(rf"\b{state}\b", said.text) and not (state == "open" and re.search(r"\bclosed\b", said.text)), f"{name} is {state}: {said.text}"
        assert h.kept() == before, f"{name}: something was written"
    h.start("iron", project="garden")
    h.begin("Iron")   # that one belongs to another project


def start_refused():
    """a name without a letter or a digit is refused, and so are no name and a folder that leads elsewhere. Nothing is made"""
    h = House("start-refused")
    before = h.kept()
    for words in (["--name", "!!! -- ?"], ["--name", ""], ["--name", "   "], ["--name", "Dry", "--thread", "../garden"], ["--name", "Dry", "--thread", ""], []):
        said = h.call("start", *words)
        assert said.code and said.text.strip() and not said.holds, f"start {words} was not refused: {said.code} {said.text!r}"
        assert h.kept() == before, f"start {words} made something: {set(h.kept()) - set(before)}"
    h.call("start", "--name", "洗濯")   # letters, and none that a folder can have. Whatever it says, the threads never lie in the journal of one
    assert not (h.threads / "journal.md").exists() and all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", p.name) for p in h.threads.iterdir()), list(h.threads.iterdir())
    h.begin("洗濯", "--thread", "wash")
    assert "**Name:** 洗濯\n" in (h.threads / "wash/journal.md").read_text()


def start_no_git():
    """in a folder without git it works too, and the project is that folder"""
    h = House("start-no-git")
    notes = h.home / "My notes"
    notes.mkdir()
    for i, (words, where) in enumerate((([], notes), ([notes], h.home))):
        h.begin(f"Sort them {i}", *words, folder=where).one("towpath-build")
        text = (h.home / f".towpath/threads/My notes/sort-them-{i}/journal.md").read_text()
        assert f"**Project:** {notes} · " in text, text


def start_looks_back():
    """then archive.py --waiting runs once, and what it prints stands below. When it fails, all else is as ever"""
    h = House("start-looks-back")
    mark = h.home / ".towpath/to-archive/msg_9.json"   # the real one names a note that it cannot read
    mark.parent.mkdir()
    mark.write_text("{")
    said = h.begin("Dry the wash")
    assert said.text.count(f"Not understood: {mark}") == 1 and said.text.index(str(mark)) > said.text.index(said.holds[-1]), said.text
    shutil.copytree(GUIDES, h.home / "guides", ignore=shutil.ignore_patterns("__pycache__"))
    h.repo = h.home / "guides/towpath-guards/repo.py"
    for name, ends in (("fold", "print('The person wrote: the page is white')"), ("iron", "sys.exit('it does not work today')")):
        (h.repo.parent / "archive.py").write_text(f"#!/usr/bin/env python3\nimport os, sys\nopen(os.path.expanduser('~/looked-{name}'), 'a').write(' '.join(sys.argv[1:]) + '\\n')\n{ends}\n")
        said = h.begin(name)
        looked = h.home / f"looked-{name}"
        assert looked.exists() and looked.read_text() == "--waiting\n", f"{name}: it did not run once"
        idea = h.call("settings", "--thread", name, "--phase", "idea").text.strip()
        assert idea in said.text and (h.threads / name / "journal.md").exists(), f"{name}: {said.text}"
        assert name == "iron" or said.text.index("the page is white") > said.text.index(idea), said.text


CHECKS = [order, nothing_more, pages, tell_settings, tell_tools, tools_hang, other_server, card, session, as_before, one_open, several, no_thread, kinds, refused, another_folder, above_the_repo,
          checks, repairs, asks_before, after_verify, contradictions, review, second_agent, full_repairs, kind_of_the_plan, brings_out, own_release, remembers, own_choices, end,
          idea_new, idea_new_rest, idea_kinds, questions, approval, searches, first_message, for_the_plan, after_idea, asks_always, builds, writes_tests, plan_is_wrong, branch, where_it_opens, after_build,
          start_folder, start_journal, start_prints, start_taken, start_refused, start_no_git, start_looks_back]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="phases-") as folder, ThreadPoolExecutor(6) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
