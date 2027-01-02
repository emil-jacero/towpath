#!/usr/bin/env python3
"""Tries what Setup is told about a repo, repo.py settings --phase setup, and that no phase grows back.   python3 tests/setup.py [check ...]

Each case has a home folder of its own, as in tests/phases.py, with the same stand-ins: nothing looks at the tools, the Inbox or the
agents of this computer. What is printed is held against the design, and the rest of a sentence is free. What is new comes from the
list of settings in the guide itself, so a setting that is added there needs no change here. One check waits until a `towpath` that
hangs is given up.
"""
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
import phases  # noqa: E402
from container import judge  # noqa: E402
from phases import ALSO, GUIDES, MOVED, OTHER_SERVER, TELL, toml  # noqa: E402

COUNTS, SHOWS, DAY = "What counts now:", "What this repo shows:", "The day for the comment of the file: "
SEVERAL, EMPTY = "This folder holds several repos: ", "This repo has no commit yet"
GOES = "The file goes out "
HAS, NONE, UNKNOWN = "This repo has a towpath.toml on its main branch", "This repo has no towpath.toml", "Whether this repo has a towpath.toml is not known"
NEWER = "There is a newer Towpath: 1234567. Here is 7654321. To get it: towpath update"
ASK = "irreversible, spending, decided, security, breaking, dependency"
PAGES = {name: f"towpath-setup/{name}.md" for name in ("a-file-is-there", "several-repos", "openspec-or-i2c")} | {"agy": "towpath-forms/agy.md"}


def knew(day):
    return f"# How Towpath behaves in this repo. Set up with /towpath-setup, which knew the settings up to {day}.\n"


def plain(text):
    """A text without the marks of Markdown and with single spaces"""
    return " ".join(re.sub(r"[*`]", "", text).split())


def the_list():
    """The list of settings in the guide: for each row its fields, the names of its values, what it changes, and its latest day"""
    rows = [[cell.strip() for cell in row.strip().strip("|").split(" | ")] for row in (GUIDES / "towpath-setup/settings.md").read_text().splitlines() if row.startswith("| `")]
    assert len(rows) > 15 and all(len(row) == 4 for row in rows), f"the list of settings has another form: {rows}"
    return [(re.findall(r"`([^`]+)`", fields), re.findall(r"`([^`]+)`", values), plain(changes), max(re.findall(r"\d{4}-\d\d-\d\d", since))) for fields, values, changes, since in rows]


class Said:
    """What the program printed, in its blocks: those with an empty line between them"""

    def __init__(self, code, text):
        self.code, self.text = code, text
        self.blocks = [block.splitlines() for block in re.split(r"\n[ \t]*\n", text.strip())]
        self.case = self.blocks[0][0] if self.blocks[0] else ""

    def under(self, head):
        """The rows of the block with this heading, or none"""
        found = [block[1:] for block in self.blocks if block and re.match(head, block[0])]
        assert len(found) < 2, f"{head!r} stands there {len(found)} times: {self.text}"
        return found[0] if found else []

    def one(self, head, *patterns):
        """The one row of a block that says all of this"""
        found = [row for row in self.under(head) if all(re.search(p, row) for p in patterns)]
        assert len(found) == 1, f"{len(found)} rows say {patterns} under {head!r}: {self.text}"
        return found[0]

    def none(self, head, *patterns):
        found = [row for row in self.under(head) for p in patterns if re.search(p, row)]
        assert not found, f"this should not stand there: {found}"

    def value(self, field, value, source):
        """The row of a field with its value. `source`: whether it is the default or stands in the file"""
        row = self.one(COUNTS, rf"^\W*{re.escape(field)}(?![\w.])")
        assert re.search(rf"(?<![\w-]){re.escape(value)}(?![\w-])", row), f"{field} is not {value}: {row!r}"
        assert ("towpath.toml" in row) == (source == "file") and (source == "file" or "default" in row), f"{field} comes from the {source}: {row!r}"

    def pages(self, *names):
        rows = self.under(ALSO)
        for name in names:
            page = str(GUIDES / PAGES[name])
            found = [row for row in rows if page in row]
            assert len(found) == 1 and len(found[0].replace(page, "").strip(" -:`.()")) > 5, f"{name}: not there once with its whole path and why: {self.text}"
            assert Path(page).exists(), f"{page} is named, and is not there"
        assert len(rows) == len(names), f"other pages than {names}: {rows}"


class House(phases.House):
    """A home with one project, its server, and a thread, which Setup has nothing to do with"""

    def setup(self, *words, code=0, **more):
        done = self.call("settings", "--phase", "setup", *words, **more)
        assert bool(done.code) == bool(code), f"it ended with {done.code}: {done.text!r}"
        said = Said(done.code, done.text)
        if not code:
            assert len(said.blocks[0]) == 1 and said.case.startswith((SEVERAL, EMPTY, HAS, NONE, UNKNOWN)), f"it does not begin with the case: {said.text!r}"
        return said

    def put(self, files, title="More", day="2026-12-01", folder=None, push=True):
        """Commits files on that day, and brings them to the server"""
        for name, text in files.items():
            path = (folder or self.project) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        when = f"{day}T12:00:00+0000"
        self.sh(folder or self.project, f"export GIT_AUTHOR_DATE={when} GIT_COMMITTER_DATE={when}; git add .; git commit -q --allow-empty -m '{title}'" + ("; git push -q origin HEAD:trunk" if push else ""))

    def elsewhere(self, files, title="More"):
        """Somebody else brings files to the server, and this computer has not heard of it"""
        self.sh(self.home, "git clone -q far other")
        self.put(files, title, folder=self.home / "other")

    def without(self, program):
        """A PATH without this program"""
        return os.pathsep.join(folder for folder in self.env["PATH"].split(os.pathsep) if not (Path(folder) / program).exists())

    def yard(self, *repos, file=None):
        """A folder that is no git repo, with these repos in it"""
        at = self.home / "yard"
        for name in repos:
            (at / name).mkdir(parents=True)
            self.sh(at / name, "git init -q -b main; git commit -q --allow-empty -m a")
        at.mkdir(exist_ok=True)
        if file is not None:
            (at / "towpath.toml").write_text(file)
        return at


def each(cases, does):
    """Does it for each case at the same time, and names all that are wrong"""
    def one(case):
        try:
            does(*case)
        except AssertionError as e:
            return f"{case[0]}: {e}"
    with ThreadPoolExecutor(6) as pool:
        wrong = [w for w in pool.map(one, cases) if w]
    assert not wrong, f"{len(wrong)} of {len(cases)}: " + " | ".join(wrong)


# ---- the form

def order():
    """the blocks stand in the order of the design, with an empty line between them, and the line about the server is the last"""
    h = House("order", text=knew("2026-12-24") + '[default]\nhelpers = "some"\n')
    h.put({"openspec/specs/a.md": "a"})
    h.program("towpath", f"echo '{MOVED}'")
    h.on_server("https://forge.test/house/laundry.git")
    said = h.setup()
    heads = [HAS, COUNTS, SHOWS, GOES, r"New since 2026-12-24:$", DAY + r"\d{4}-\d\d-\d\d$", ALSO, TELL, OTHER_SERVER]
    assert len(said.blocks) == len(heads) and all(re.match(head, block[0]) for head, block in zip(heads, said.blocks)), said.text
    assert all(len(block) > 1 for block, head in zip(said.blocks, heads) if head.endswith((":", ":$"))), f"a heading with nothing below it: {said.text}"


def nothing_more():
    """where there is nothing to say, the block is left out with its heading"""
    said = House("nothing-more").setup()
    assert [block[0] for block in said.blocks[1:]] and len(said.blocks) == 5, said.text
    assert said.case.startswith(NONE) and [block[0] for block in said.blocks[1:3]] == [COUNTS, SHOWS] and said.blocks[3][0].startswith(GOES) and said.blocks[4][0].startswith(DAY), said.text


def changes_nothing():
    """it writes nothing into the repo and nothing into ~/.towpath, and opens, notes and names no thread, also where several are open"""
    h = House("changes-nothing", text=knew("2026-12-24"))
    h.start("fold")
    yard = h.yard("a", "b", file="[workspace]\n")

    def state():
        git = subprocess.run("git for-each-ref; git status --porcelain=v2 --branch; git stash list; git config --list --local", shell=True, cwd=h.project, env=h.env, capture_output=True, text=True).stdout
        return h.kept(), git, sorted(str(p) for p in yard.iterdir()), (yard / "towpath.toml").read_text()
    before = state()
    for folder in (h.project, yard):
        said = h.setup(folder=folder)
        assert "swap" not in said.text and ".towpath/threads" not in said.text, f"it speaks of a thread: {said.text}"
        assert state() == before, f"something was written from {folder}"


def same_from_anywhere():
    """a folder of the repo and a folder that is named give the same as the repo itself"""
    h = House("anywhere", text=knew("2026-12-25"))
    h.put({"docs/adr/1.md": "a", "cliff.toml": "", "openspec/a.md": "a", "i2c.yaml": "a", "deep/down/a": "a"})
    top = h.setup().text
    for words, folder in (([], h.project / "deep/down"), ([h.project], h.home), (["laundry"], h.home)):
        said = h.setup(*words, folder=folder).text
        assert said == top, f"{words} in {folder}: {said} | {top}"


def refused():
    """--thread, --kind and --file do not go with it. A folder that is no repo and holds fewer than two is refused with 1, and it says so"""
    h = House("refused", {"docs.when": "only documents change"})
    (h.home / "draft.toml").write_text("")
    for words in (["--thread", "swap"], ["--kind", "docs"], ["--kind", "default"], ["--file", h.home / "draft.toml"]):
        said = h.setup(*words, code=1)
        assert words[0] in said.text and COUNTS not in said.text, f"{words}: {said.text!r}"
    for name, repos, file in (("none", (), None), ("one", ("a",), None), ("one-and-a-file", ("a",), "[workspace]\nat_once = 3\n")):
        other = House(f"refused-{name}")
        at = other.yard(*repos, file=file)
        (at / "pictures").mkdir()
        said = other.setup(folder=at, code=1)
        assert said.code == 1 and re.search(r"\brepos?\b", said.text) and "--phase takes" not in said.text and COUNTS not in said.text, f"{name}: {said.code} {said.text!r}"
    assert re.search(r"\bsetup\b", h.call("settings", "--phase", "lead").text), "a wrong phase is answered without the name of this one"


# ---- the case

def case():
    """which case it is. Only the main branch counts, as the server has it now, and a repo is empty only when it is so here and there"""
    file = {"towpath.toml": toml({"autonomy": "design"})}

    def on_a_branch(h):
        h.sh(h.project, "git switch -q -c other")
        h.put(file, push=False)

    def only_on_the_disk(h):
        (h.project / "towpath.toml").write_text(file["towpath.toml"])

    def fresh(h, *commands):
        """The project is a new repo in place of the clone"""
        shutil.rmtree(h.project)
        h.project.mkdir()
        h.sh(h.project, "; ".join(["git init -q -b main", *commands]))

    def server_is_empty(h):
        h.sh(h.home, "rm -rf far; git init -q --bare -b trunk far")

    def empty_clone(h):
        server_is_empty(h)
        h.sh(h.home, "rm -rf laundry; git clone -q far laundry 2>/dev/null")

    def empty_here(h):
        h.put(file)
        fresh(h, "git remote add origin ../far")

    def empty_there(h):
        server_is_empty(h)
        fresh(h, "git remote add origin ../far", "git commit -q --allow-empty -m a")

    def no_server(h):
        fresh(h)
        h.put(file, push=False)

    each([("no file", NONE, lambda h: None), ("a file", HAS, lambda h: h.put(file)), ("a file on another branch", NONE, on_a_branch), ("a file that is not committed", NONE, only_on_the_disk),
          ("a file that came to the server meanwhile", HAS, lambda h: h.elsewhere(file)), ("a file in a folder", NONE, lambda h: h.put({"sub/towpath.toml": ""})),
          ("an empty file", HAS, lambda h: h.put({"towpath.toml": ""})), ("empty here and there", EMPTY, empty_clone), ("empty, and no server", EMPTY, fresh),
          ("empty here, and not there", HAS, empty_here), ("empty there, and not here", NONE, empty_there), ("no server", HAS, no_server)],
         lambda name, line, does: case_is(House("case-" + re.sub(r"\W+", "-", name)), line, does))


def case_is(h, line, does):
    does(h)
    said = h.setup()
    assert said.case.startswith(line), f"{said.case!r} and not {line!r}"


def several():
    """several repos are named in the order of the alphabet, also where the folder is a repo itself. Its own worktrees and submodules, and repos further down, do not count"""
    h = House("several")
    said = h.setup(folder=h.yard("meter", "app", "billing", "deep/down"))
    assert re.match(re.escape(SEVERAL) + r"app, billing, meter(?![\w,])", said.case), said.case
    own = House("several-own", {"autonomy": "design"})
    own.sh(own.home, "git init -q --bare -b trunk part.git; git clone -q part.git part 2>/dev/null; cd part; git switch -q -c trunk; git commit -q --allow-empty -m a; git push -q origin trunk")
    own.sh(own.project, "git worktree add -q tree -b tree; git worktree add -q wood -b wood; git -c protocol.file.allow=always submodule --quiet add ../part.git sub; git init -q one; git init -q deep/two; cd one; git commit -q --allow-empty -m a; git worktree add -q ../of-one -b two")
    assert own.setup().case.startswith(HAS), own.setup().case
    own.sh(own.project, "git init -q alone")
    assert re.match(re.escape(SEVERAL) + r"alone, one(?![\w,])", own.setup().case), own.setup().case   # before the row about the file


def not_known():
    """when the main branch cannot be read, and never was, nobody says that there is no file, and none is to be written"""
    h = House("not-known")
    h.sh(h.home, "rm -rf laundry; git init -q laundry; cd laundry; git remote add origin ../gone; git commit -q --allow-empty -m a")
    case = h.setup().case
    assert case.startswith(UNKNOWN) and "Write none" in case, case


# ---- what counts

def counts():
    """the four that are asked about always, then what else the file names under [default], then the other kinds of work. Each with its value, and whether it is the default or stands in the file"""
    said = House("counts-none").setup()
    for field, value in (("autonomy", "gates"), ("ask", ASK), ("ship.review", "guided"), ("ship.shipped_by", "person")):
        said.value(field, value, "default")
    assert len(said.under(COUNTS)) == 4, said.text
    said = House("counts-file", {"ship.shipped_by": "person", "ship.way": "push", "build.model": "haiku", "autonomy": "design", "docs.when": "only documents change", "docs.helpers": "none",
                                 "infra.when": "servers are set up", "infra.ship.review": "automated", "design.words": "TERMS.md"}).setup()
    said.value("autonomy", "design", "file")
    said.value("ask", ASK, "default")
    said.value("ship.review", "guided", "default")
    said.value("ship.shipped_by", "person", "file")   # what the file says counts as said, also when it is the default
    said.value("ship.way", "push", "file")
    said.value("build.model", "haiku", "file")
    said.one(COUNTS, r"\bdocs\b", "only documents change")
    said.one(COUNTS, r"\binfra\b", "servers are set up")
    rows = said.under(COUNTS)
    places = [next(i for i, row in enumerate(rows) if re.match(rf"\W*(kind\W+)?{re.escape(name)}(?![\w.])", row)) for name in ("autonomy", "ask", "ship.review", "ship.shipped_by", "ship.way", "build.model", "design.words", "docs", "infra")]
    assert len(rows) == 9 and set(places[:4]) == {0, 1, 2, 3} and set(places[4:7]) == {4, 5, 6} and set(places[7:]) == {7, 8}, f"other rows, or another order: {rows}"
    wrong = House("counts-wrong", {"autonomy": "Design", "ship.review": "automated", "ship.shipped_by": "Agent"}).setup()   # what counts, and not what somebody wrote
    for field, value in (("autonomy", "phases"), ("ship.review", "guided"), ("ship.shipped_by", "person")):
        wrong.one(COUNTS, rf"^\W*{re.escape(field)}(?![\w.])", rf"\b{value}\b")


def counts_workspace():
    """with several repos the four fields of [workspace] stand there and nothing else: from the disk where there is no git, else from the main branch"""
    file = '[default]\nautonomy = "full"\n[workspace]\nat_once = 3\n'
    h = House("counts-yard")
    repo = House("counts-yard-repo", text=file)
    repo.sh(repo.project, "git init -q app; git init -q shed")
    (repo.project / "towpath.toml").write_text("[workspace]\nat_once = 9\n")
    for said in (h.setup(folder=h.yard("a", "b", file=file)), repo.setup()):
        for field, value, source in (("questions", "main", "default"), ("at_once", "3", "file"), ("list", "file", "default")):
            said.value(f"workspace.{field}", value, source)
        said.one(COUNTS, r"^\W*workspace\.place(?![\w.])")
        assert len(said.under(COUNTS)) == 4, said.text
    none = House("counts-yard-none")
    none.setup(folder=none.yard("a", "b")).value("workspace.at_once", "2", "default")


# ---- what the repo shows

def by_pull_request():
    """how many of the last 50 commits on the main branch came by a pull request, by first parent: a merge that says so, or a number at the end of the first line"""
    def count(h, came, of):
        row = h.setup().one(SHOWS, r"came by a pull request")
        assert re.search(rf"\b{came} of the last {of} commits on the main branch came by a pull request", row), f"{came} of {of}: {row!r}"
    h = House("pulls")
    h.put({}, "Fix the door (#12)")
    for name, title in (("side", "Merge pull request #3 from house/side"), ("yard", "Merge branch yard")):
        h.sh(h.project, f"git switch -q -c {name}; git commit -q --allow-empty -m 'One (#98)'; git commit -q --allow-empty -m 'Two (#99)'; git switch -q trunk; git merge -q --no-ff -m '{title}' {name}")
    for title in ("Merge pull request #4 was a mistake", "Take (#5) back", "Talk\n\nAs in (#7)", "Door #8"):
        h.put({}, title)
    count(h, 3, 8)   # with the first commit of the house
    h.elsewhere({}, "Paint the door (#13)")
    count(h, 4, 9)
    many = House("pulls-many")
    many.sh(many.project, "for i in $(seq 20); do git commit -q --allow-empty -m \"Early (#$i)\"; done; for i in $(seq 45); do git commit -q --allow-empty -m late; done; git push -q origin trunk")
    count(many, 5, 50)
    none = House("pulls-none")
    none.put({}, "Straight")
    count(none, 0, 2)


def goes_out():
    """the one way in which the file gets to the main branch of this repo: a pull request where the server has them and the work uses them, else a push, and without a server on this computer"""
    def way(name, does, *said):
        h = House(f"goes-{name}")
        does(h)
        rows = [line for block in h.setup().blocks for line in block if line.startswith(GOES)]
        assert len(rows) == 1 and all(part in rows[0] for part in said), f"{name}: {rows}"
    hub, straight = "git@github.com:house/laundry.git", lambda h: [h.put({}, f"Work {i}") for i in range(4)]   # with the first commit there are five
    way("github", lambda h: h.on_server(hub), "by a pull request", "`gh`", "github.com/house/laundry")
    way("github-pushed", lambda h: (straight(h), h.on_server(hub)), "by a push to the main branch", "without pull requests")
    way("github-both", lambda h: (straight(h), h.put({}, "One more (#3)"), h.on_server(hub)), "by a pull request")
    way("file-says", lambda h: (h.put({"towpath.toml": toml({"ship.way": "push"})}), h.on_server(hub)), "by a push to the main branch")
    way("forgejo", lambda h: h.on_server("https://forge.test/house/laundry.git"), "by a pull request", "forgejo.py`")
    way("stranger", lambda h: h.on_server("https://forge.test/house/laundry.git", known=None), "by a push to the main branch", "no program here has a login", "forge.test")
    way("folder", lambda h: None, "by a push to the main branch")
    way("no-server", lambda h: h.sh(h.project, "git branch -q -m main; git remote remove origin"), "on this computer", "no server")


def releases():
    """the files of a release tool on the main branch by their names, and the newest tag. Without both it says so"""
    names = ["release-please-config.json", ".release-please-manifest.json", ".releaserc", ".releaserc.yml", "release.config.mjs", ".goreleaser.yml", ".goreleaser.yaml", "cliff.toml"]
    h = House("releases")
    h.put({name: "" for name in names} | {".changeset/config.json": "{}"})
    said = h.setup()
    for name in [*names, ".changeset"]:
        said.one(SHOWS, rf"(?<![\w.-]){re.escape(name)}(?![\w.-])")
    said.none(SHOWS, "no sign of releases")
    near = House("releases-near")
    near.put({"release.md": "", "releaserc.json": "", "cliff.md": "", "goreleaser.yml": "", "changeset/a": ""})
    near.sh(near.project, "git switch -q -c other")
    near.put({"cliff.toml": ""}, push=False)   # on another branch
    near.setup().one(SHOWS, "no sign of releases")
    tags = House("releases-tags")
    for tag, day in (("v0.9.0", "2026-11-01"), ("v0.10.0", "2026-12-01")):   # by the alphabet, 0.9 would be the newer one
        tags.put({}, day=day)
        tags.sh(tags.project, f"git tag {tag}; git push -q origin {tag}")
    said = tags.setup()
    said.one(SHOWS, r"(?<![\w.])v0\.10\.0(?![\w.])")
    said.none(SHOWS, r"v0\.9\.0", "no sign of releases")


def places():
    """files and folders for decisions and words, by their names, in small or large letters, anywhere on the main branch. Without any it says so"""
    h = House("places")
    h.put({"docs/ADR/0001-a.md": "", "docs/ADR/0002-b.md": "", "Decisions.md": "", "app/adrs/x.md": "", "GLOSSARY.md": "", "docs/words.md": "", "app/Context.md": ""})
    said = h.setup()
    for place in ("docs/ADR", "Decisions.md", "app/adrs", "GLOSSARY.md", "docs/words.md", "app/Context.md"):
        said.one(SHOWS, rf"(?<![\w./-]){re.escape(place)}(?![\w.-])")
    said.none(SHOWS, "0001-a", "0002-b", "no place for decisions or words")
    near = House("places-near")
    near.put({"words.txt": "", "src/context/a.py": "", "glossary/a": "", "decisions.py": "", "old-decisions.md": "", "swords.md": "", "context.md.bak": "", "quadrant.md": ""})
    (near.project / "GLOSSARY.md").write_text("")   # nobody committed it
    said = near.setup()
    said.one(SHOWS, "no place for decisions or words")
    said.none(SHOWS, "GLOSSARY", "words.txt", "context")


def openspec_and_i2c():
    """openspec/ with the day of its last commit, and whether this computer has the program, and i2c.yaml. Only when they are on the main branch"""
    h = House("openspec")
    h.put({"openspec/specs/a.md": "a"}, day="2026-10-04")
    h.put({"openspec/specs/a.md": "b"}, day="2026-11-05")
    h.put({"b": "b"}, day="2026-12-06")
    bare = h.setup(PATH=h.without("openspec"))
    missing = bare.one(SHOWS, r"openspec/", "2026-11-05")
    assert re.search(r"\b(no|not|without|missing)\b", missing), f"it does not say that the program is missing: {missing!r}"
    bare.none(SHOWS, r"i2c\.yaml", "2026-10-04")
    h.program("openspec", "exit 0")
    there = h.setup().one(SHOWS, r"openspec/", "2026-11-05")
    assert there != missing and not re.search(r"\b(no|not|without|missing)\b", there), f"the program is there: {there!r}"
    other = House("i2c")
    other.put({"i2c.yaml": "gates: on"})
    (other.project / "openspec").mkdir()
    (other.project / "openspec/a.md").write_text("")   # nobody committed it
    said = other.setup()
    said.one(SHOWS, r"i2c\.yaml")
    said.none(SHOWS, r"openspec/")


def half_way():
    """a branch `towpath-settings`, here or as it was last fetched from the server, is a setup to go on with. One with a similar name is not"""
    def does(name, commands, found):
        h = House(f"half-way-{name}")
        h.sh(h.project, commands)
        said = h.setup()
        if found:
            said.one(SHOWS, r"(?<![\w-])towpath-settings(?![\w-])", r"\b[Gg]o on\b")
        else:
            said.none(SHOWS, "towpath-settings")
    each([("here", "git branch towpath-settings", True), ("there", "git push -q origin HEAD:refs/heads/towpath-settings; git fetch -q", True),
          ("at its end", "git branch towpath-settings; echo > towpath.toml; git add .; git commit -qm a; git push -q origin trunk; git branch -f towpath-settings", False),
          ("both", "git branch towpath-settings; git push -q origin towpath-settings; git fetch -q", True), ("similar", "git branch towpath-settings-old; git branch my-towpath-settings", False)], does)


# ---- what is new

def is_new(said, day, rows):
    """Exactly these rows of the list stand there as new since that day, each with its fields, its values and what it changes"""
    if not rows:
        assert f"Nothing is new since {day}." in said.text.splitlines() and "New since" not in said.text, f"{day}: {said.text}"
        return
    assert "Nothing is new" not in said.text and said.under(f"New since {day}:$"), f"{day}: {said.text}"
    shown = [plain(row) for row in said.under(f"New since {day}:$")]
    for fields, values, changes, since in the_list():
        found = [row for row in shown if changes in row]
        if (fields, values, changes, since) not in rows:
            assert not found, f"{fields} of {since} is not new since {day}: {found}"
            continue
        assert len(found) == 1, f"{fields} of {since} stands there {len(found)} times since {day}: {shown}"
        before = found[0][:found[0].index(changes)]
        assert all(re.search(rf"(?<![\w.]){re.escape(plain(name))}(?!\w)", before) for name in [*fields, *values]), f"{fields}: its fields and values {values} do not all stand before what it changes: {before!r}"


def is_workspace(row):
    return row[0][0].startswith("workspace.")


def new_by_comment():
    """with a day in the comment of the file, each row of the list that came later is new, by the later of two days, and none of [workspace]. What the file has already is not"""
    every = [row for row in the_list() if not is_workspace(row)]
    assert next(row for row in every if "build.model" in row[0])[3] == "2026-12-23", "the row with two days does not count by the later one"
    each([(day,) for day in ("2026-12-21", *sorted({row[3] for row in the_list()}), "2030-01-01")],
         lambda day: is_new(House(f"new-{day}", text=knew(day) + '[default]\nautonomy = "design"\n').setup(), day, [row for row in every if row[3] > day and row[0] != ["autonomy"]]))
    half = [House(f"new-has-{i}", text=knew("2026-12-21") + file).setup().text for i, file in enumerate(('[default.build]\nmodel = "opus"\n', '[default.build]\nmodel = "opus"\n[default.verify]\nmodel = "opus"\n'))]
    assert ["- `build.model`, `verify.model`:" in text for text in half] == [True, False], "a row with two fields is new until the file has both"


def new_by_age():
    """without such a day, the one on which the file was made counts, and what came on that day is new too. Without a file nothing is called new or not new"""
    def does(made, changed):
        h = House(f"age-{made}")
        h.put({"towpath.toml": toml({"autonomy": "design"})}, day=made)
        h.put({"towpath.toml": toml({"autonomy": "full"})}, day=changed)
        is_new(h.setup(), made, [row for row in the_list() if row[3] >= made and not is_workspace(row) and row[0] != ["autonomy"]])
    each([("2026-12-23", "2026-12-26"), ("2026-12-26", "2026-12-31"), ("2030-01-01", "2030-01-02")], does)
    said = House("age-none").setup().text
    assert "New since" not in said and "Nothing is new" not in said, said


def new_with_several():
    """in a folder with several repos only the fields of [workspace] can be new"""
    days = {row[3] for row in the_list() if is_workspace(row)}

    def does(day):
        h = House(f"new-yard-{day}")
        is_new(h.setup(folder=h.yard("a", "b", file=knew(day) + "[workspace]\nat_once = 3\n")), day, [row for row in the_list() if is_workspace(row) and row[3] > day and row[0] != ["workspace.at_once"]])
    each([("2026-12-21",), (max(days),)], does)
    h = House("new-yard-none")
    said = h.setup(folder=h.yard("a", "b")).text
    assert "New since" not in said and "Nothing is new" not in said, said
    (h.home / "yard/towpath.toml").write_text("[workspace]\nat_once = 3\n")
    h.setup(folder=h.home / "yard")   # no day, and no git that knows one: it ends well all the same


def the_day():
    """the newest day of the list stands there in each case, and a setting that is added to the list is new and brings its day"""
    newest = max(row[3] for row in the_list())
    h = House("day")
    shutil.copytree(GUIDES, h.home / "guides", ignore=shutil.ignore_patterns("__pycache__"))
    with (h.home / "guides/towpath-setup/settings.md").open("a") as settings:
        settings.write("| `ship.fanfare` | **`quiet`**, `loud` | Whether a trumpet sounds | 2031-05-06 |\n")
    yard = h.yard("a", "b")
    h.sh(h.home, "git init -q empty")
    h.put({"towpath.toml": knew(newest)})
    for program, day in ((h.repo, newest), (h.home / "guides/towpath-guards/repo.py", "2031-05-06")):
        h.repo = program
        for folder, case in ((h.project, HAS), (yard, SEVERAL), (h.home / "empty", EMPTY)):
            said = h.setup(folder=folder)
            assert said.case.startswith(case) and said.text.splitlines().count(DAY + day) == 1, f"{case}: {day} is not the day: {said.text}"
    h.setup().one(f"New since {newest}:$", "ship.fanfare", "quiet", "loud", "Whether a trumpet sounds")


# ---- pages, and what to tell

def pages():
    """each page that only some repos need stands there once when it is needed, with its whole path and why, and no other"""
    House("pages-none").setup().pages()
    House("pages-file", {"autonomy": "design"}).setup().pages("a-file-is-there")
    House("pages-agy").setup(ANTIGRAVITY_CONVERSATION_ID="a-1", CLAUDE_CODE_SESSION_ID="").pages("agy")
    for name in ("openspec/a.md", "i2c.yaml"):
        h = House("pages-" + name.split("/")[0].split(".")[0])
        h.put({name: "a"})
        h.setup().pages("openspec-or-i2c")
    h.put({"openspec/a.md": "a", "towpath.toml": ""})
    h.setup().pages("a-file-is-there", "openspec-or-i2c")
    yard = h.yard("a", "b")
    h.setup(folder=yard).pages("several-repos")
    (yard / "towpath.toml").write_text("[workspace]\n")
    h.setup(folder=yard).pages("several-repos", "a-file-is-there")


def shows_with_several():
    """with several repos nothing is said about what the folder shows, also when it is a repo itself"""
    h = House("shows-several")
    h.put({"cliff.toml": "", "docs/adr/1.md": ""})
    h.sh(h.project, "git init -q app; git init -q shed; git branch towpath-settings")
    said = h.setup()
    assert said.case.startswith(SEVERAL) and SHOWS not in said.text and "came by a pull request" not in said.text and "cliff.toml" not in said.text, said.text


def tell_settings():
    """what in the file was not understood is to be told, and that the server could not be asked. Then the file counts as it was last fetched"""
    tells = House("tell-settings", text='[default]\nhelpers = "some"\n[default.ship]\nshipped_by = "Agent"\n').setup().under(TELL)
    assert len(tells) == 2 and all(sum(field in row for row in tells) == 1 for field in ("default.helpers", "default.ship.shipped_by")), tells
    h = House("tell-yard")
    h.setup(folder=h.yard("a", "b", file='[workspace]\nquestions = "both"\n')).one(TELL, r"workspace\.questions")
    away = House("tell-away", {"autonomy": "design"})
    away.sh(away.project, "git remote set-url origin ../gone")
    said = away.setup()
    assert said.case.startswith(HAS) and len(said.under(TELL)) == 1, said.text
    said.one(TELL, "Not up to date")
    said.value("autonomy", "design", "file")


def tell_tools():
    """what `towpath check --short` and `towpath check --newer` say is to be told, each once. Without that command, or when it fails, all else stands there as ever"""
    h = House("tell-tools")
    before = h.setup().text
    assert TELL not in before, before
    h.program("towpath", f"case \"$*\" in 'check --short') echo '{MOVED}';; 'check --newer') echo '{NEWER}';; *) exit 3;; esac")
    for folder in (h.project, h.yard("a", "b")):
        said = h.setup(folder=folder)
        assert len(said.under(TELL)) == 2, said.text
        said.one(TELL, re.escape(MOVED))
        said.one(TELL, re.escape(NEWER))
    h.program("towpath", "echo broken >&2; exit 1")
    assert h.setup().text == before, f"it fails: {h.setup().text}"
    (h.home / "bin/towpath").unlink()
    assert h.setup(PATH=h.without("towpath")).text == before, "there is no such command"


def tools_hang():
    """a `towpath` that gives no answer is given up, and all else stands there as ever"""
    h = House("tools-hang")
    before = h.setup().text
    h.program("towpath", "exec sleep 300")
    assert h.setup().text == before, "something else is there"   # the call itself is given up after 60 seconds


def other_server():
    """the line about a server that is not GitHub stands at the end, as `settings` prints it today"""
    for name, address, known in (("forgejo", "https://forge.test/house/laundry.git", "https://forge.test"), ("stranger", "https://nobody.test/house/laundry.git", None)):
        h = House(f"other-{name}")
        h.on_server(address, known)
        today = re.findall(OTHER_SERVER, h.call("settings").text, re.M)
        assert len(today) == 1, f"{name}: `settings` prints no such line today: {today}"
        said = h.setup()
        assert said.blocks[-1] == today and said.text.count(today[0]) == 1, f"{name}: {said.text}"


# ---- no phase grows back

LIMIT = 3000
OPENS = {   # what each phase opens always, beside its SKILL.md
    "idea": ["towpath-forms/question.md", "towpath-forms/plan.md"],
    "build": ["towpath-forms/pull-request.md", "towpath-forms/report.md"],
    "verify": ["towpath-forms/report.md"],
    "ship": ["towpath-forms/review.md", "towpath-ship/after-their-answer.md"],
    "setup": ["towpath-forms/question.md"],
}
ONLY_IF = {   # what its SKILL.md names for one case only, or for a helper
    "idea": ["towpath-idea/new-thread.md", "towpath-idea/with-parts.md", "towpath-forms/autonomy.md"],
    "build": ["towpath-build/tests.md", "towpath-build/with-a-helper.md", "towpath-forms/question.md"],
    "verify": ["towpath-verify/rules.md", "towpath-verify/use.md", "towpath-verify/tests-and-docs.md", "towpath-forms/question.md"],
    "ship": ["towpath-ship/by-yourself.md", "towpath-forms/question.md"],
    "setup": [*PAGES.values(), "towpath-setup/settings.md"],
}


def names_pages(phase):
    """The pages of the guides that the SKILL.md of a phase names: by a link, by their path, or by the name alone when they lie beside it"""
    at = GUIDES / f"towpath-{phase}"
    text = (at / "SKILL.md").read_text()
    found = {(at / link).resolve() for link in re.findall(r"\]\((?!https?:)([^)#\s]+\.md)(?:#[^)]*)?\)", text)}
    found |= {GUIDES / path for path in re.findall(r"SKILLS_FOLDER/([\w/-]+\.md)", text)}
    found |= {at / name for name in re.findall(r"`([\w-]+\.md)`", text) if (at / name).exists()}
    return {str(path.relative_to(GUIDES)) for path in found} - {f"towpath-{phase}/SKILL.md"}   # its own, for a helper that does a step of it


def words():
    """an ordinary phase gives the agent 3,000 words to read at most: its SKILL.md, and the pages that it always opens"""
    counted = {phase: {name: len((GUIDES / name).read_text().split()) for name in (f"towpath-{phase}/SKILL.md", *opens)} for phase, opens in OPENS.items()}
    over = {phase: (sum(each.values()), each) for phase, each in counted.items() if sum(each.values()) > LIMIT}
    assert not over, f"more than {LIMIT}: {over}"
    return ", ".join(f"{phase} {sum(each.values())}" for phase, each in counted.items())


def words_of_every_page():
    """the count above leaves nothing out: each page that a SKILL.md names is one that it always opens, or one for a case or a helper"""
    wrong = []
    for phase, opens in OPENS.items():
        wrong += [f"{phase} names {name}. Is it always opened? Then it belongs into OPENS, else into ONLY_IF" for name in sorted(names_pages(phase) - set(opens) - set(ONLY_IF[phase]))]
    assert not wrong, " | ".join(wrong)


CHECKS = [order, nothing_more, changes_nothing, same_from_anywhere, refused, case, several, not_known, counts, counts_workspace,
          by_pull_request, goes_out, releases, places, openspec_and_i2c, half_way, shows_with_several, new_by_comment, new_by_age, new_with_several, the_day,
          pages, tell_settings, tell_tools, tools_hang, other_server, words, words_of_every_page]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="setup-") as folder, ThreadPoolExecutor(6) as pool:
        phases.TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
