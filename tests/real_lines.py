#!/usr/bin/env python3
"""Tries guides/towpath-guards/real_lines.py on throwaway repos.   python3 tests/real_lines.py [check ...]

A draft is written as an agent would write it, and the document is read as a reader sees it: what stands in a block of code is
held against what git has in that version. Where the common indent of all lines of a block is taken away, that counts as the same.
"""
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

PROGRAM = REPO / "guides/towpath-guards/real_lines.py"
TOP = None
MAP = """```mermaid
flowchart TD
  ask["Asks for a time<br/>CHANGED"]
  wash["The machine starts<br/>CRITICAL"]
  ask --> wash
```

**CRITICAL:** a danger below lies there. **CHANGED:** it was there before. **NEW:** it was not."""
BEFORE = """import clock


def wash(time):
    check(time)
    book(time)
    return True


def dry(time):
    warm_up()
    tumble(time)
    cool_down()


def stop(why):
    print(why)
    unlock()
"""
# wash: one line became two. dry: three lines are gone. stop: nothing changed, and all of it stands two lines higher. night: new.
AFTER = """import clock


def wash(time):
    check(time, flat)
    limit(flat)  # two a week, för alla
    book(time)
    return True


def dry(time):
    pass


def stop(why):
    print(why)
    unlock()


def night(flat):
\tif flat.sleeps:   

\t\treturn "{{ quiet }} {{washer.py:1-2}}"
\treturn None
"""


def line(text, start):
    """The number of the line that begins with this"""
    return next(i for i, row in enumerate(text.split("\n"), 1) if row.startswith(start))


def rows(text, first, last):
    return text.split("\n")[first - 1:last]


class House:
    """A repo with a base and a version. What lies on the disk is something else again, as when the work goes on meanwhile"""

    def __init__(self, name, before=None, after=None):
        self.at = TOP / name / "repo"
        self.at.mkdir(parents=True)
        (TOP / name / "home").mkdir()
        self.env = {"PATH": os.environ["PATH"], "HOME": str(TOP / name / "home"), "LANG": "C.UTF-8"} | {f"GIT_{who}_{what}": "t@localhost" for who in ("AUTHOR", "COMMITTER") for what in ("NAME", "EMAIL")}
        self.git("init", "-q", "-b", "main")
        self.base = self.commit(before or {"washer.py": BEFORE, "old/rules.txt": "one\ntwo\nthree\n"})
        self.git("rm", "-rq", ".")
        self.version = self.commit(after or {"washer.py": AFTER})
        for file in (after or {"washer.py": AFTER}):
            (self.at / file).write_text("not this\n" * 99)

    def git(self, *words):
        return subprocess.run(["git", *words], cwd=self.at, env=self.env, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, files):
        for file, text in files.items():
            (self.at / file).parent.mkdir(parents=True, exist_ok=True)
            (self.at / file).write_bytes(text.encode())
        self.git("add", "-A")
        self.git("commit", "-qm", "x")
        return self.git("rev-parse", "HEAD")

    def run(self, draft, *where, title="Risks"):
        """Runs the program from another folder. Gives back how it ended, what it said, and the path of the document"""
        out = self.at.parent / "review"
        out.mkdir(exist_ok=True)
        given = self.at.parent / f"{title} - draft.md"
        given.write_bytes(draft.encode())
        document = out / f"{title} - wash at night.md"
        done = subprocess.run([PROGRAM, given, document, *(where or (self.at, self.base, self.version))], cwd=TOP, env=self.env, capture_output=True, text=True, timeout=60)
        said = done.stdout + done.stderr
        assert "Traceback" not in said, said
        return done.returncode, said, document

    def write(self, draft, *where, **more):
        """The document, when it has to be written"""
        code, said, document = self.run(draft, *where, **more)
        assert code == 0, f"it was refused: {said}"
        assert document.exists(), "no document was written"
        text = document.read_bytes().decode()
        at = 0
        for piece in re.split(r"\{\{[^{}]*\}\}", draft):   # all that the agent wrote stands there as it was, in its order
            found = text.find(piece.strip(), at)
            assert found >= 0, f"this is not in the document as it was written: {piece.strip()!r}"
            at = found + len(piece.strip())
        return text

    def refuse(self, draft, says, *where, **more):
        """It is refused, in words that help to mend it. What stood there before stands there still, and nothing else came"""
        document = self.at.parent / "review" / f"{more.get('title', 'Risks')} - wash at night.md"
        document.parent.mkdir(exist_ok=True)
        for there in (False, True):
            document.unlink(missing_ok=True)
            if there:
                document.write_text("the document of the round before\n")
            code, said, _ = self.run(draft, *where, **more)
            assert code, f"it was not refused{' over an older document' if there else ''}: {said or 'it said nothing'}"
            assert re.search(says, said, re.I), f"it does not say what is wrong ({says}): {said}"
            left = {f.name: f.read_text() for f in document.parent.iterdir()}
            assert left == ({document.name: "the document of the round before\n"} if there else {}), f"something was written: {left}"
        document.unlink()   # the next one starts with nothing there


def blocks(document):
    """What a reader of Markdown sees as code, without the map: the line above it, and its lines"""
    out, above, fence, inside = [], "", None, []
    for row in document.split("\n"):
        if fence:
            if re.fullmatch(rf" {{0,3}}{re.escape(fence[0])}{{{len(fence)},}}[ \t]*", row):
                out.append((above, inside, info))
                fence = None
            else:
                inside.append(row)
        elif opens := re.match(r" {0,3}(`{3,}|~{3,})([^`]*)$", row):
            fence, info, inside = opens[1], opens[2].strip(), []
        elif row.strip():
            above = row
    assert not fence, f"a block of code has no end: {inside[:3]}"
    return [(above, inside) for above, inside, info in out if info != "mermaid"]


def same(got, want):
    """Letter by letter, but for an indent that all lines have"""
    full = [w for w in want if w.strip()]
    common = next((i for i, signs in enumerate(zip(*full)) if len(set(signs)) > 1 or signs[0] not in " \t"), 0)
    return len(got) == len(want) and any(all(g == w[cut:] or not w.strip() and g == w for g, w in zip(got, want)) for cut in range(common + 1))


def holds(block, path, first, last, want):
    """A block shows these lines, and says above it which ones they are"""
    above, got = block
    assert same(got, want), "these are not the lines: " + repr(got) + " and not " + repr(want)
    assert path in above and all(re.search(rf"(?<!\d){n}(?!\d)", above) for n in (first, last)), f"above the lines stands {above!r}, and not {path}, {first} and {last}"


def holds_marked(block, path, first, last, want):
    """The same with a mark before each line: `-` for the old one, `+` for the new one, a space for one that stayed"""
    above, got = block
    good = any([row[:1] or " " for row in got] == [w[0] for w in want] and all(row[1:].startswith(gap) or len(row) < 2 for row in got) and same([row[1 + len(gap):] for row in got], [w[1:] for w in want]) for gap in ("", " "))
    assert good, "the lines with their marks are " + repr(got) + " and not " + repr(want)
    assert path in above and all(re.search(rf"(?<!\d){n}(?!\d)", above) for n in (first, last)), f"above the lines stands {above!r}, and not {path}, {first} and {last}"


def risks(*dangers):
    return f"# Risks: wash at night\n\nA machine now runs at night. No test holds all of it.\n\n{MAP}\n\n" + "\n\n".join(f"## {i}. {d}" for i, d in enumerate(dangers, 1)) + "\n\n---\n\nThe whole change: 9 lines.\n"


def danger(title="A neighbour wakes up", proof="**Proof:** a test starts the machine at two.", mark="{{washer.py:4-7}}"):
    return f"{title}\n\nThe machine is loud.\n\n{proof}\n\n{mark}".replace("\n\n\n\n", "\n\n")


# ---- the lines

def version():
    """the lines are those of the version, and not of the base or of the disk, with file and numbers above"""
    h = House("version")
    first = line(AFTER, "def wash")
    got = blocks(h.write(risks(danger(mark=f"{{{{washer.py:{first}-{first + 4}}}}}"))))
    assert len(got) == 1, got
    holds(got[0], "washer.py", first, first + 4, rows(AFTER, first, first + 4))


def letters():
    """tabs, blank lines, spaces at the end, other letters and marks that are code themselves come as they are"""
    h = House("letters")
    first, last = line(AFTER, "def night"), len(AFTER.split("\n")) - 1
    got = blocks(h.write(risks(danger(mark=f"{{{{washer.py:{first}-{last}}}}}"), danger(mark=f"{{{{washer.py:{line(AFTER, 'def wash') + 2}-{line(AFTER, 'def wash') + 2}}}}}"))))
    assert len(got) == 2, got
    holds(got[0], "washer.py", first, last, rows(AFTER, first, last))
    holds(got[1], "washer.py", 6, 6, ["    limit(flat)  # two a week, för alla"])


def fences():
    """a text with blocks of code in it stays one block, also when its fences are long"""
    text = "# Guide\n\n`````markdown\n````sh\nwash\n````\n`````\n\n~~~~~~\nx\n~~~~~~\n"
    h = House("fences", {"guide.md": "x\n"}, {"guide.md": text})
    got = blocks(h.write(risks(danger(mark="{{guide.md:1-11}}"))))
    assert len(got) == 1, f"the block falls apart into {len(got)}"
    holds(got[0], "guide.md", 1, 11, rows(text, 1, 11))


def counting():
    """lines are counted as git and an editor count them, also after a form feed, and the last one needs no end"""
    text = "one\x0cstill one\ntwo\u2028still two\nthree\nfour"
    h = House("counting", {"a list.txt": "x\n"}, {"a list.txt": text})
    got = blocks(h.write(risks(danger(mark="{{a list.txt:3-4}}"))))
    assert len(got) == 1, got
    holds(got[0], "a list.txt", 3, 4, ["three", "four"])


def changed():
    """with `changed`, the lines that were replaced stand above the new ones, marked - and +, and no others of the file"""
    h = House("changed")
    first = line(AFTER, "def wash")
    last, new = first + 4, line(AFTER, "def night")
    got = blocks(h.write(risks(danger(mark=f"{{{{washer.py:{first}-{last} changed}}}}"), danger(mark=f"{{{{washer.py:{first + 1}-{first + 2} changed}}}}"), danger(mark=f"{{{{washer.py:{new}-{new + 1} changed}}}}"))))
    assert len(got) == 3, got
    swap = ["-    check(time)", "+    check(time, flat)", "+    limit(flat)  # two a week, för alla"]
    holds_marked(got[0], "washer.py", first, last, [" def wash(time):", *swap, "     book(time)", "     return True"])
    holds_marked(got[1], "washer.py", first + 1, first + 2, swap)
    holds_marked(got[2], "washer.py", new, new + 1, ["+" + row for row in rows(AFTER, new, new + 1)])   # nothing stood there before


def removed():
    """with `removed`, the lines of the base stand there, and a reader sees that they are gone. Also when the whole file is"""
    h = House("removed")
    first = line(BEFORE, "def dry") + 1
    got = blocks(h.write(risks(danger(mark=f"{{{{washer.py:{first}-{first + 2} removed}}}}"), danger(mark="{{old/rules.txt:2-3 removed}}"))))
    assert len(got) == 2, got
    for (above, lines), path, a, want in ((got[0], "washer.py", first, rows(BEFORE, first, first + 2)), (got[1], "old/rules.txt", 2, ["two", "three"])):
        marked = all(row.startswith("-") for row in lines)
        assert marked or re.search("removed|gone|deleted|before", above, re.I), f"nobody sees that these are gone: {above!r} {lines}"
        (holds_marked if marked else holds)((above, lines), path, a, a + len(want) - 1, ["-" + w for w in want] if marked else want)


def own_settings():
    """what the person has set for git, such as colours or another program for changes, changes nothing"""
    h = House("own-settings")
    (Path(h.env["HOME"]) / ".gitconfig").write_text("[color]\n\tui = always\n[diff]\n\texternal = false\n\tnoprefix = true\n\tcontext = 0\n")
    first = line(AFTER, "def wash") + 1
    got = blocks(h.write(risks(danger(mark=f"{{{{washer.py:{first}-{first + 1} changed}}}}"), danger(mark=f"{{{{washer.py:{first}-{first + 1}}}}}"))))
    assert len(got) == 2, got
    holds_marked(got[0], "washer.py", first, first + 1, ["-    check(time)", "+    check(time, flat)", "+    limit(flat)  # two a week, för alla"])
    holds(got[1], "washer.py", first, first + 1, rows(AFTER, first, first + 1))


def several():
    """of several repos, each path begins with the name of its repo, and the lines come from that one"""
    one, two = House("several"), House("several-two", {"washer.py": "old\n"}, {"washer.py": "other\nhouse\n"})
    where = (f"house={one.at}", one.base, one.version, f"yard={two.at}", two.base, two.version)
    got = blocks(one.write(risks(danger(mark="{{house/washer.py:1-1}}"), danger(mark="{{yard/washer.py:1-2}}"), danger(mark="{{yard/washer.py:1-2 changed}}")), *where))
    assert len(got) == 3, got
    holds(got[0], "house/washer.py", 1, 1, ["import clock"])
    holds(got[1], "yard/washer.py", 1, 2, ["other", "house"])
    holds_marked(got[2], "yard/washer.py", 1, 2, ["-old", "+other", "+house"])
    one.refuse(risks(danger(mark="{{washer.py:1-1}}")), r"washer\.py", *where)
    one.refuse(risks(danger(mark="{{garden/washer.py:1-1}}")), "garden", *where)
    one.refuse(risks(danger(mark="{{yard/washer.py:1-2}}")), r"yard|no commit|version", *where[:-1], one.version)   # a commit, and of the other repo


# ---- what it refuses

def not_there():
    """a file or lines that are not in the version are refused, and the mark is named"""
    h = House("not-there")
    last = len(AFTER.split("\n")) - 1
    for mark in ("{{dryer.py:1-2}}", "{{old/rules.txt:1-2}}", "{{old:1-2}}", f"{{{{washer.py:{last}-{last + 1}}}}}", "{{washer.py:900-901}}", "{{washer.py:0-2}}", "{{washer.py:7-4}}", "{{washer.py:900-901 removed}}", "{{dryer.py:1-2 changed}}"):
        h.refuse(risks(danger(mark=mark), danger()), re.escape(mark.strip("{}").split(":")[0]))


def no_commit():
    """a version or a base that is no commit is refused"""
    h = House("no-commit")
    tree, blob = h.git("rev-parse", "HEAD^{tree}"), h.git("rev-parse", "HEAD:washer.py")
    for bad in ("nonsense", tree, blob, "0" * 40):
        h.refuse(risks(danger()), f"commit|{bad}", h.at, h.base, bad)
        h.refuse(risks(danger()), f"commit|{bad}", h.at, bad, h.version)


def nothing_changed():
    """`changed` and `removed` are refused where nothing changed, also when the lines only moved"""
    h = House("nothing-changed")
    now, before = line(AFTER, "def stop"), line(BEFORE, "def stop")
    assert now != before, "they did not move, so this shows nothing"
    for mark in ("{{washer.py:1-2 changed}}", f"{{{{washer.py:{now}-{now + 2} changed}}}}", "{{washer.py:1-2 removed}}", f"{{{{washer.py:{before}-{before + 2} removed}}}}"):
        h.refuse(risks(danger(mark=mark), danger()), r"washer\.py|nothing")


def strange_marks():
    """a mark that it does not understand is refused, and does not reach the person"""
    h = House("strange-marks")
    for mark in ("{{washer.py}}", "{{washer.py:4-7 chagned}}", "{{washer.py:four-seven}}", "{{washer.py:4-7 changed removed}}", "{{}}", "{{washer.py:4-7}"):
        h.refuse(risks(danger(mark=mark), danger()), r"washer\.py|mark|\{\{")


def five():
    """five dangers are written, and a sixth one is refused. What the copied code says does not count as one"""
    text = "## 6. Six\n## 7. Seven\n"
    h = House("five", {"guide.md": "x\n"}, {"guide.md": text, "washer.py": AFTER})
    got = blocks(h.write(risks(*[danger()] * 4, danger(mark="{{guide.md:1-2}}"))))
    assert len(got) == 5, f"{len(got)} blocks"
    h.refuse(risks(*[danger()] * 6), r"five|\b5\b|six|\b6\b")


def proof():
    """each danger has its proof or the words "No test". Those of its code, of the top or of another danger are not its own"""
    text = "**Proof:** a test.\nNo test\n"
    h = House("proof", {"guide.md": "x\n"}, {"guide.md": text, "washer.py": AFTER})
    h.write(risks(danger(proof="**No test.** It was tried by hand."), danger(proof="**Proof:** a test for two. **No test** for three.")))
    for bare in (danger("It floods", proof="It is loud."), danger("It floods", proof="**Proof:**"), danger("It floods", proof="", mark="{{guide.md:1-2}}")):
        for dangers in ((bare, danger()), (danger(), bare)):
            h.refuse(risks(*dangers), "It floods|no test|proof")


def how_it_works():
    """"How it works" has as many chapters as it needs, and asks for no proof"""
    h = House("how-it-works")
    draft = f"# How it works: wash at night\n\nOne night. Nothing to approve.\n\n{MAP}\n\n" + "\n\n".join(f"## The machine turns, {i}\n\nIt turns.\n\n{{{{washer.py:{i}-{i + 1}}}}}" for i in range(1, 8)) + "\n"
    got = blocks(h.write(draft, title="How it works"))
    assert len(got) == 7, f"{len(got)} blocks"
    for i, block in enumerate(got, 1):
        holds(block, "washer.py", i, i + 1, rows(AFTER, i, i + 1))


CHECKS = [version, letters, fences, counting, changed, removed, own_settings, several, not_there, no_commit, nothing_changed, strange_marks, five, proof, how_it_works]

if __name__ == "__main__":
    names = [check.__name__ for check in CHECKS]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    with tempfile.TemporaryDirectory(prefix="real-lines-") as folder, ThreadPoolExecutor(8) as pool:
        TOP = Path(folder).resolve()
        good = list(pool.map(judge, [check for check in CHECKS if not sys.argv[1:] or check.__name__ in sys.argv[1:]]))
    sys.exit(not all(good))
