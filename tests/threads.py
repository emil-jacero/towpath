#!/usr/bin/env python3
"""Tries what one thread changes about the settings of its repo.   python3 tests/threads.py

Each case is a towpath.toml on the main branch of a throwaway repo, then steps: what the agent types, and P, the person's
press on the card that is there at that moment. Everything lies in a throwaway home. The press itself is played here by
taking the place of the question who runs the program. That question is asked for real at the end, and says no to a test.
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
REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/repo.py"
PRESS = f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(PROGRAM.parent)!r}); import repo; repo.hand = lambda: 'button'; repo.start(sys.argv[1:])"
SIX = "irreversible, spending, decided, security, breaking, dependency"
AGENT = '[default.ship]\nshipped_by = "agent"\n[default.ship.release]\ndedicated = "agent"\nunified = "agent"\nbranches = ["rel-*"]\ntitles = ["feat*"]\n'
FULL = '[default]\nautonomy = "full"\nask = []\n'
DOCS = '[docs]\nwhen = "only documents change"\nautonomy = "design"\n'
PATTERNS = {"ship.release.branches": "rel-*", "ship.release.titles": "feat*"}
O, P = "override ", "press"

# what it is, the file, the steps, what counts then, what waits for the press
CASES = [
    ("nothing", None, [], {"autonomy": "gates", "ask": SIX, "ship.shipped_by": "person"}, set()),
    # looser: only after the press
    *((f"looser: {field}", file, [O + pair], {field: before}, {field}) for field, pair, before, file in (
        ("autonomy", "autonomy=design", "gates", None), ("ask", "ask=spending", SIX, None), ("ask", "ask=none", SIX, None),
        ("ship.review", "ship.review=approval", "guided", None), ("ship.shipped_by", "ship.shipped_by=agent", "person", None), ("ship.way", "ship.way=push", "pull-request", None),
        ("ship.release.dedicated", "ship.release.dedicated=agent", "person", None), ("ship.release.unified", "ship.release.unified=agent", "person", None),
        ("ship.release.titles", "ship.release.titles=none", "feat*", AGENT), ("ship.release.branches", "ship.release.branches=none", "rel-*", AGENT), ("ship.release.branches", "ship.release.branches=rel-*,x*", "rel-*", AGENT))),
    *((f"pressed: {field}", file, [O + pair, P], {field: after}, set()) for field, pair, after, file in (
        ("autonomy", "autonomy=design", "design", None), ("ask", "ask=spending", "spending", None), ("ask", "ask=none", "none", None),
        ("ship.review", "ship.review=automated", "automated", None), ("ship.shipped_by", "ship.shipped_by=agent", "agent", None), ("ship.way", "ship.way=push", "push", None),
        ("ship.release.dedicated", "ship.release.dedicated=agent", "agent", None), ("ship.release.unified", "ship.release.unified=agent", "agent", None),
        ("ship.release.titles", "ship.release.titles=none", "none", AGENT), ("ship.release.branches", "ship.release.branches=rel-*,x*", "rel-*, x*", AGENT))),
    # stricter, or neither: at once
    *((f"at once: {pair}", FULL + AGENT, [O + pair], {pair.split("=")[0]: pair.split("=")[1].replace(",", ", ")}, set()) for pair in (
        "autonomy=phases", "ask=spending,security", "ship.shipped_by=person", "ship.release.dedicated=person", "ship.release.unified=person", "ship.release.titles=feat*,fix*",
        "helpers=none", "helpers=pieces", "archive=yes", "archive=no", "build.model=haiku", "build.effort=low", "verify.model=fable", "verify.effort=max", "design.decisions=docs/adr/", "design.words=WORDS.md")),
    # a yes to each change of OpenSpec: only leaving it is looser
    *((f"openspec, {before} to {now}: waits", f'[default.build]\nopenspec = "{before}"\n', [O + f"build.openspec={now}"], {"build.openspec": before}, {"build.openspec"}) for before, now in (("approve", "write"), ("approve", "none"))),
    *((f"openspec, {before} to {now}: at once", f'[default.build]\nopenspec = "{before}"\n', [O + f"build.openspec={now}"], {"build.openspec": now}, set()) for before, now in (("none", "write"), ("none", "approve"), ("write", "none"), ("write", "approve"))),
    ("openspec, pressed", '[default.build]\nopenspec = "approve"\n', [O + "build.openspec=write", P], {"build.openspec": "write"}, set()),
    *((f"at once: {pair}", None, [O + pair], {pair.split("=")[0]: pair.split("=")[1]}, set()) for pair in ("build.tests=first", "build.tests=free", "verify.tests_and_docs=none")),
    ("no helpers, where the repo names a model", '[default.build]\nmodel = "sonnet"\n[default.verify]\neffort = "high"\n', [O + "helpers=none build.model=session verify.effort=session"], {"helpers": "none", "build.model": "that of the session", "verify.effort": "that of the session"}, set()),
    ("another list of the same length is looser", '[default]\nask = ["spending"]\n', [O + "ask=security"], {"ask": "spending, security"}, {"ask"}),
    ("the same value as the repo waits for nothing", None, [O + "autonomy=gates ask=" + SIX.replace(" ", "")], {"autonomy": "gates", "ask": SIX}, set()),
    # what a press covers
    ("one press for two", None, [O + "autonomy=full ask=none", P], {"autonomy": "full", "ask": "none", "ship.shipped_by": "person"}, set()),
    ("some at once, some wait", '[default]\nautonomy = "design"\n', [O + "autonomy=phases ask=none"], {"autonomy": "phases", "ask": SIX}, {"ask"}),
    ("one more after the press", None, [O + "autonomy=full", P, O + "ask=none"], {"autonomy": "full", "ask": SIX}, {"ask"}),
    ("looser than what was pressed", None, [O + "autonomy=design", P, O + "autonomy=full"], {"autonomy": "gates"}, {"autonomy"}),
    ("stricter than what was pressed", None, [O + "autonomy=full", P, O + "autonomy=design"], {"autonomy": "design"}, set()),
    ("stricter, and back again", None, [O + "autonomy=full", P, O + "autonomy=design", O + "autonomy=full"], {"autonomy": "gates"}, {"autonomy"}),
    ("a longer list, and back again", None, [O + "ask=none", P, O + "ask=spending", O + "ask=none"], {"ask": SIX}, {"ask"}),
    # a list that is neither longer nor shorter than the pressed one was never seen by the person
    ("another list than the pressed one", None, [O + "ask=spending", P, O + "ask=security"], {"ask": SIX}, {"ask"}),
    ("another list, and back to the pressed one", None, [O + "ask=spending", P, O + "ask=security", O + "ask=spending"], {"ask": SIX}, {"ask"}),
    ("other titles than the pressed ones", AGENT.replace('"feat*"', '"feat*", "fix*", "rel*"'), [O + "ship.release.titles=feat*,fix*", P, O + "ship.release.titles=other*"], {"ship.release.titles": "feat*, fix*, rel*, other*"}, {"ship.release.titles"}),
    ("other branches than the pressed ones", AGENT, [O + "ship.release.branches=rel-*,x*", P, O + "ship.release.branches=never"], {"ship.release.branches": "rel-*"}, {"ship.release.branches"}),
    ("a shorter list than the pressed one, and back again", None, [O + "ask=spending", P, O + "ask=none", O + "ask=spending"], {"ask": "spending"}, set()),
    ("dropped", None, [O + "autonomy=full", P, O + "--drop autonomy"], {"autonomy": "gates"}, set()),
    ("dropped, and wanted again", None, [O + "autonomy=full", P, O + "--drop autonomy", O + "autonomy=full"], {"autonomy": "gates"}, {"autonomy"}),
    ("dropped one of two", None, [O + "autonomy=full ask=none", P, O + "--drop=ask"], {"autonomy": "full", "ask": SIX}, set()),
    ("closed", None, [O + "autonomy=full", P, "close"], {"autonomy": "gates"}, set()),
    ("closed twice", None, [O + "autonomy=full", P, "close", "close"], {"autonomy": "gates"}, set()),
    ("closed, and wanted again", None, [O + "autonomy=full", P, "close", O + "autonomy=full"], {"autonomy": "gates"}, {"autonomy"}),
    ("its folder was thrown away, and a new thread has the same name", None, [O + "autonomy=full", P, "new", O + "autonomy=full"], {"autonomy": "gates"}, {"autonomy"}),
    # a list that is stricter in one name and looser in another: the stricter part counts at once
    ("stricter and looser in one list", '[default]\nask = ["spending", "breaking"]\n', [O + "ask=spending,security"], {"ask": "spending, security, breaking"}, {"ask"}),
    ("the same with titles", AGENT, [O + "ship.release.titles=fix*"], {"ship.release.titles": "feat*, fix*"}, {"ship.release.titles"}),
    # the file changes meanwhile
    ("the repo becomes stricter after the press", FULL, [O + "ship.shipped_by=agent", P, "file " + '[default]\nautonomy = "phases"\n'], {"autonomy": "phases", "ship.shipped_by": "agent"}, set()),
    ("the repo becomes stricter than the thread wants", FULL, [O + "autonomy=design", "file " + '[default]\nautonomy = "phases"\n'], {"autonomy": "phases"}, {"autonomy"}),
    # kinds of work
    ("a kind, looser than its own value", DOCS, [O + "--kind docs autonomy=full"], {"autonomy": "design"}, {"autonomy"}),
    ("a kind, pressed", DOCS, [O + "--kind docs autonomy=full", "press --kind docs"], {"autonomy": "full"}, set()),
    ("pressed for all other work, and it is of a kind", DOCS, [O + "autonomy=full", P, O + "--kind docs ship.way=pull-request"], {"autonomy": "design"}, {"autonomy"}),
    ("a kind, stricter than its own value", DOCS, [O + "--kind docs autonomy=gates"], {"autonomy": "gates"}, set()),
    # files that are broken
    ("thread.toml is broken", None, [O + "autonomy=full", P, "write thread.toml autonomy = "], {"autonomy": "gates"}, set()),
    ("a wrong value in thread.toml", FULL, ['write thread.toml autonomy = "phases"\nask = ["spendin"]'], {"autonomy": "phases", "ask": "none"}, set()),
    ("an unknown field in thread.toml", FULL, ['write thread.toml plan.length = "x"'], {"autonomy": "full"}, set()),
    ("the record of the press is broken", None, [O + "autonomy=full", P, "break"], {"autonomy": "gates"}, {"autonomy"}),
    ("the record is a list", None, [O + "autonomy=full", P, "break []"], {"autonomy": "gates"}, {"autonomy"}),
    ("a file of the repo that is broken", "[default", [O + "autonomy=gates"], {"autonomy": "phases"}, {"autonomy"}),
]
REFUSED = [  # what `override` does not take, and what it says
    ("autonomy=ful", '"phases" or "gates"'), ("ask=spending,securty", '"spending"'), ("plan=x", "no such field"), ("when=x", "no such field"), ("autonomy", "<field>=<value>"),
    ("design.words=/etc/x", "a path in the repo"), ("--drop plan", "no such field"), ("", "<field>=<value>"),
]


def sh(folder, text):
    env = {"PATH": os.environ["PATH"], "HOME": str(folder), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost"}
    done = subprocess.run(["bash", "-ec", text], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 0, (text, done)
    return done.stdout.strip()


class House:
    """A home with one repo, its server, and one thread"""

    def __init__(self, at, text):
        at.mkdir()
        self.at, self.thread = at, at / ".towpath/threads/laundry/swap"
        sh(at, "git init -q --bare -b trunk far; git clone -q far laundry 2>/dev/null; cd laundry; git switch -q -c trunk; mkdir sub; echo a > sub/a; git add .; git commit -qm a; git push -q origin trunk; git remote set-head origin -a")
        self.thread.mkdir(parents=True)
        if text is not None:
            self.file(text)

    def file(self, text):
        (self.at / "laundry/towpath.toml").write_text(text)
        sh(self.at / "laundry", "git add .; git commit -qm settings; git push -q origin HEAD:trunk")

    def call(self, *words, press=False, folder="laundry", session="s1", **more):
        env = {"PATH": os.environ["PATH"], "HOME": str(self.at), "LANG": "C.UTF-8", "CLAUDE_CODE_SESSION_ID": session} | more
        program = [sys.executable, "-c", PRESS] if press else [str(PROGRAM)]
        done = subprocess.run([*program, *words], cwd=self.at / folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        assert "Traceback" not in done.stderr, (words, done.stderr)
        return done.returncode, done.stdout + done.stderr

    def card(self, said):
        """The words after repo.py in the command on the card"""
        found = re.findall(r"^(\S+/repo\.py allow .+)$", said, re.M)
        assert len(found) == 1, said
        return subprocess.run(["bash", "-c", f"printf '%s\\n' {found[0]}"], capture_output=True, text=True).stdout.splitlines()[1:]

    def settings(self, *more, **how):
        code, said = self.call("settings", "--thread", "swap", *more, **how)
        assert code == 0, said
        lines = said.splitlines()
        return dict(l.split(" = ", 1) for l in lines if re.match(r"[a-z._]+ = ", l)), {re.search(r": (\S+) = ", l)[1] for l in lines if l.startswith("Waits for the person's press: ")}, said

    def step(self, step):
        does, _, rest = step.partition(" ")
        if does == "override":
            code, said = self.call("override", "--thread", "swap", *rest.split())
        elif does == P:
            code, said = self.call(*self.card(self.settings(*rest.split())[2]), press=True, folder=".")
        elif does == "close":
            code, said = self.call("close", "--thread", "swap")
        elif does == "new":
            shutil.rmtree(self.thread)
            code, said = 0, self.thread.mkdir()
        elif does == "file":
            code, said = 0, self.file(rest)
        elif does == "write":
            name, _, text = rest.partition(" ")
            code, said = 0, (self.thread / name).write_text(text)
        elif does == "break":
            code, said = 0, (self.at / ".towpath/allowed/laundry/swap.json").write_text(rest or "{")
        assert code == 0, (step, said)


def one(top, i, case):
    name, text, steps, counts, waits = case
    house = House(top / str(i), text)
    for step in steps:
        house.step(step)
    kind = ["--kind", "docs"] if any("--kind docs" in s for s in steps) else []
    values, waiting, said = house.settings(*kind)
    out = [f"{name}: {field} = {values.get(field)}" for field, value in counts.items() if values.get(field) != value]
    if waiting != waits:
        out.append(f"{name}: waits: {waiting}")
    broken = "broken" in name or "in thread.toml" in name or "is a list" in name
    if broken != ("Not understood" in said):
        out.append(f"{name}: {said}")
    return out


def refused(top):
    house, wrong = House(top / "refused", None), []
    for words, says in REFUSED:
        code, said = house.call("override", "--thread", "swap", *words.split())
        if not code or says not in said or (house.thread / "thread.toml").exists():
            wrong.append(f"override {words}: {code} {said}")
    for thread, says in (("none", "no folder"), ("../x", "name of the thread"), ("a b", "name of the thread")):
        code, said = house.call("override", "--thread", thread, "autonomy=full")
        if not code or says not in said:
            wrong.append(f"override in the thread {thread}: {code} {said}")
    return wrong


def presses(top):
    """What a press covers, and who can press"""
    house, wrong = House(top / "presses", None), []

    def expect(name, good, fine):
        if not fine:
            wrong.append(f"{name}: {good}")

    house.step(O + "autonomy=full ask=none")
    said = house.settings()[2]
    card, old = said[said.index("| | The repo"):], house.card(said)
    expect("the card names both values and what the repo says", card, all(w in card for w in ("gates", "full", "spending", "swap", "The repo", "no longer", "ends with this thread")) and "|" not in card[card.index(":::run"):] and card.count("```") == 2 and card.rstrip().endswith(":::"))
    expect("the first words of settings and of override are the same card", "", card in house.call("override", "--thread", "swap", "ask=none")[1])
    code, out = house.call(*old)
    expect("the agent presses by itself", out, code and "the person's own hand" in out and house.settings()[1] == {"autonomy", "ask"})
    code, out = house.call("settings", "--thread", "swap", press=True)
    expect("a look is no press", out, not (house.at / ".towpath/allowed").exists())
    house.step(O + "ask=spending")
    code, out = house.call(*old, press=True)
    expect("the values changed after the card", out, code and "changed since" in out and house.settings()[1] == {"autonomy", "ask"})
    house.file('[default]\nautonomy = "phases"\n')
    newer = house.card(house.settings()[2])
    house.file('[default]\nautonomy = "design"\n')
    code, out = house.call(*newer, press=True)
    expect("the repo changed after the card", out, code and "changed since" in out)
    code, out = house.call(*house.card(house.settings()[2]), press=True, folder=".")
    expect("the press says what it allowed", out, not code and "Allowed" in out and "full" in out and "spending" in out)
    record = json.loads((house.at / ".towpath/allowed/laundry/swap.json").read_text())
    expect("the record", record, record["values"] == {"default": {"autonomy": "full", "ask": ["spending"]}} and record["pressed"][0]["by"] == "button" and len(record["pressed"]) == 1)
    code, out = house.call(*house.card(said), press=True)
    expect("an old card after the press", out, bool(code))
    # two sessions at the same moment
    with ThreadPoolExecutor(8) as at_once:
        list(at_once.map(lambda pair: house.call("override", "--thread", "swap", pair), ("build.model=haiku", "build.effort=low", "verify.model=fable", "verify.effort=max")))
    values = house.settings()[0]
    expect("four wishes at once", values, [values[f] for f in ("build.model", "build.effort", "verify.model", "verify.effort", "autonomy")] == ["haiku", "low", "fable", "max", "full"])
    # a named model means a helper, also where nobody would expect one, and the program says so
    models = House(top / "models", '[default]\nhelpers = "none"\n[default.build]\nmodel = "sonnet"\n[default.verify]\neffort = "high"\n')
    for step, good in ((None, ["Build", "Verify"]), ("helpers=checks", ["Build"]), ("helpers=build", []), ("helpers=none build.model=session", ["Verify"]), ("verify.effort=session", [])):
        if step:
            models.step(O + step)
        told = re.findall(r"^Helpers do (\w+) all the same", models.settings()[2], re.M)
        expect(f"which phases still have a helper after {step}", told, told == good)
    # another thread, another session, another folder, a worktree
    (house.at / ".towpath/threads/laundry/other").mkdir()
    code, out = house.call("settings", "--thread", "other")
    expect("another thread", out, "autonomy = design" in out and f"ask = {SIX}" in out)
    expect("without a thread", "", "autonomy = design" in house.call("settings")[1])
    sh(house.at / "laundry", "git worktree add -q ../elsewhere/tree")
    for folder in ("laundry/sub", "elsewhere/tree"):
        expect(f"from {folder}", "", house.settings(folder=folder, session="s2")[0]["autonomy"] == "full")
    expect("by the path of the thread", "", "autonomy = full" in house.call("settings", "--thread", str(house.thread), folder="laundry")[1])
    # which thread a session works on
    note = house.at / ".towpath/sessions/s1"
    noted = lambda: [line.split("\t") for line in note.read_text().splitlines()]
    main = str(house.at / "laundry")
    expect("the session knows its last thread", noted(), noted() == [[str(house.thread.parent / "other"), main], [str(house.thread), main]])
    house.call("settings", "--thread", "other")
    expect("and the newer one after it", noted(), noted()[-1][0].endswith("/other") and len(noted()) == 2)
    # a thread folder with the same two names in another place is another thread
    twin = house.at / "copy/laundry/swap"
    twin.mkdir(parents=True)
    code, out = house.call("override", "--thread", str(twin), "autonomy=full")
    expect("the same names in another place", out, "autonomy = design" in out and "Waits" in out)
    code, out = house.call(*house.card(out), press=True)
    expect("a press for it", out, not code and "autonomy = full" in house.call("settings", "--thread", str(twin))[1])
    # its own folder, from another clone of the project
    sh(house.at, "git clone -q far second")
    code, out = house.call("override", "--thread", str(house.thread.parent / "other"), "autonomy=full", folder="second")
    code, out = house.call(*house.card(out), press=True, folder=".")
    expect("a press from another clone", out, not code)
    # the end
    last = house.card(house.call("override", "--thread", "swap", "ship.way=push")[1])
    house.step(O + "--drop autonomy --drop ask")
    record = json.loads((house.at / ".towpath/allowed/laundry/swap.json").read_text())
    expect("what was pressed stays known after it was taken back", record, record["values"] == {"default": {}} and len(record["pressed"]) == 1)
    house.step("close")
    code, out = house.call(*last, press=True)
    expect("an old card after the end", out, code and "Not allowed" in out)
    expect("the record moves into the thread", "", (house.thread / "saved/allowed.json").exists() and not (house.at / ".towpath/allowed/laundry/swap.json").exists())
    # without git
    (house.at / "letters").mkdir()
    (house.at / ".towpath/threads/letters/invite").mkdir(parents=True)
    code, out = house.call("override", "--thread", "invite", "autonomy=phases", folder="letters")
    expect("a project without git", out, not code and "autonomy = phases" in out)
    return wrong


def who(top):
    """The question who runs it, asked for real. Neither a button nor a terminal: the answer has to be no"""
    house = House(top / "who", None)
    house.step(O + "autonomy=full")
    code, out = house.call(*house.card(house.settings()[2]))
    return [] if code and "the person's own hand" in out else [f"a test could press: {out}"]


# The button of the Inbox as `hand()` sees it, played: the unit of this process is that of a button, and the line of parents ends
# at this test, so that the Claude Code that may run it is not seen. What stands between is asked for real.
BUTTON = f"""import os, pathlib, re, sys
sys.dont_write_bytecode = True
sys.path.insert(0, {str(PROGRAM.parent)!r})
top, real = os.environ["TOP"], pathlib.Path.read_text
def read(path, *a, **k):
    if str(path) == "/proc/self/cgroup":
        return "0::/user.slice/app.slice/plannotator-12-ends-0f3a-9c.service\\n"
    text = real(path, *a, **k)
    return re.sub(r"(?m)^PPid:\\t\\d+", "PPid:\\t0", text) if str(path) == f"/proc/{{top}}/status" else text
pathlib.Path.read_text = read
import repo
repo.start(sys.argv[1:])"""


def agy_presses(top):
    """An agent of agy does not press for itself, also on a path that looks like a button"""
    wrong = []

    def below(house, name, linked=False):
        """A program of that name, that runs what it gets as its child. `linked`: started by another name, so only its path says it"""
        folder = house.at / "programs"
        folder.mkdir()
        if linked:
            shutil.copy(os.path.realpath("/bin/sh"), folder / name)
            (folder / "started").symlink_to(name)
            return [str(folder / "started"), "-c", '"$@"; exit $?', "sh"]
        (folder / name).write_text('#!/bin/sh\n"$@"\nexit $?\n')
        (folder / name).chmod(0o755)
        return [str(folder / name)]

    for i, (name, linked, goes) in enumerate((("agy", False, False), ("towpath-agy", False, False), ("agy", True, False), ("another", False, True))):
        house = House(top / f"press-agy-{i}", None)
        house.step(O + "autonomy=full")
        words = house.card(house.settings()[2])
        env = {"PATH": os.environ["PATH"], "HOME": str(house.at), "LANG": "C.UTF-8", "TOP": str(os.getpid())}
        done = subprocess.run([*below(house, name, linked), sys.executable, "-c", BUTTON, *words], cwd=house.at, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        said, pressed = done.stdout + done.stderr, (house.at / ".towpath/allowed/laundry/swap.json").exists()
        if goes and not (done.returncode == 0 and pressed):
            wrong.append(f"a button below another program did not press: {said}")
        if not goes and (done.returncode == 0 or pressed or "the person's own hand" not in said):
            wrong.append(f"pressed below {name}{' (by its path)' if linked else ''}: {said[-300:]}")
    house = House(top / "press-agy-sandbox", None)   # no parent to be seen, only what agy sets for its commands
    house.step(O + "autonomy=full")
    env = {"PATH": os.environ["PATH"], "HOME": str(house.at), "LANG": "C.UTF-8", "TOP": str(os.getpid()), "ANTIGRAVITY_CONVERSATION_ID": "c1"}
    done = subprocess.run([sys.executable, "-c", BUTTON, *house.card(house.settings()[2])], cwd=house.at, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    if done.returncode == 0 or "the person's own hand" not in done.stdout + done.stderr:
        wrong.append(f"pressed with agy's variable set: {done.stdout + done.stderr}"[:400])
    return wrong


def agy_sessions(top):
    """A session of agy is known by its conversation, a helper by that of its main conversation, and Claude Code comes first"""
    house, wrong = House(top / "agy", None), []

    def noted():
        return sorted(p.name for p in (house.at / ".towpath/sessions").glob("*"))

    def expect(name, good, fine):
        if not fine:
            wrong.append(f"agy, {name}: {good}")

    def found(**who):
        """The thread that the programs of Towpath take for that of this session"""
        env = {"PATH": os.environ["PATH"], "HOME": str(house.at), "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(PROGRAM.parent)} | who
        done = subprocess.run([sys.executable, "-c", "import repo; t = repo.session_thread('.'); print(t.at if t else '')"], cwd=house.at / "laundry", env=env, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, done.stderr
        return done.stdout.strip()

    for f in (house.at / ".towpath/sessions").glob("*"):
        f.unlink()
    house.settings(session="")
    expect("a call by nobody is not noted", noted(), noted() == [])
    house.settings(session="", ANTIGRAVITY_CONVERSATION_ID="main-1")
    expect("the conversation is noted", noted(), noted() == ["main-1"])
    mine = found(ANTIGRAVITY_CONVERSATION_ID="main-1")
    expect("its own thread is found again", mine, mine == str(house.thread))
    helper = found(ANTIGRAVITY_CONVERSATION_ID="helper-1", ANTIGRAVITY_ROOT_CONVERSATION_ID="main-1")
    expect("a helper has the thread of its main conversation", helper, helper == str(house.thread))
    other = found(ANTIGRAVITY_CONVERSATION_ID="other-1")
    expect("another conversation has no thread", other, other == "")
    house.settings(session="", ANTIGRAVITY_CONVERSATION_ID="helper-2", ANTIGRAVITY_ROOT_CONVERSATION_ID="main-2")
    expect("a helper notes its main conversation", noted(), noted() == ["main-1", "main-2"])
    house.settings(session="claude-1", ANTIGRAVITY_CONVERSATION_ID="inherited", ANTIGRAVITY_ROOT_CONVERSATION_ID="inherited-root")
    expect("Claude Code comes first", noted(), noted() == ["claude-1", "main-1", "main-2"])
    return wrong


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    top = Path(temp).resolve()
    wrong = [w for job in [pool.submit(one, top, i, case) for i, case in enumerate(CASES)] + [pool.submit(f, top) for f in (refused, presses, who, agy_presses, agy_sessions)] for w in job.result()]
print("\n".join(wrong) or f"All right: {len(CASES)} threads got what counts for them, looser values waited for the press, {len(REFUSED)} wrong ones were refused, and nobody but the person can press")
sys.exit(bool(wrong))
