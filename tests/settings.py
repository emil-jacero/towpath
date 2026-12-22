#!/usr/bin/env python3
"""Tries how towpath.toml is read.   python3 tests/settings.py

Each text of a file is put on the main branch of a throwaway repo and read by the program, as a guide does it.
"""
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/repo.py"
DEFAULTS = {
    "ship.review": "guided", "ship.shipped_by": "person", "ship.way": "pull-request", "ship.release.dedicated": "person", "ship.release.unified": "person",
    "ship.release.branches": "none", "ship.release.titles": "none", "design.decisions": "the place in use, else docs/decisions.md", "design.words": "the place in use, else docs/words.md",
} | {f"{phase}.{field}": "that of the session" for phase in ("build", "verify") for field in ("model", "effort")}
LOOSE = '[default.ship]\nreview = "automated"\nshipped_by = "agent"\nway = "push"\n[default.ship.release]\ndedicated = "agent"\nunified = "agent"\n'
IS_LOOSE = {"ship.review": "automated", "ship.shipped_by": "agent", "ship.way": "push", "ship.release.dedicated": "agent", "ship.release.unified": "agent"}
DOCS = '[docs]\nwhen = "only documents change"\n'
CAREFUL = {"ship.review": "guided", "ship.shipped_by": "person", "ship.release.dedicated": "person", "ship.release.unified": "person"}
EVERY = """
[default.build]
model = "sonnet"
effort = "high"
[default.verify]
model = "opus"
effort = "max"
[default.ship]
review = "approval"
shipped_by = "agent"
way = "push"
[default.ship.release]
dedicated = "agent"
unified = "person"
branches = ["release-please--*"]
titles = ["feat*", "fix*"]
[docs]
when = "only documents change"
[docs.build]
model = "haiku"
[docs.ship]
review = "automated"
[design]
decisions = "docs/adr/"
words = "GLOSSARY.md"
"""
IS_EVERY = {"build.model": "sonnet", "build.effort": "high", "verify.model": "opus", "verify.effort": "max", "ship.review": "approval", "ship.shipped_by": "agent", "ship.way": "push",
            "ship.release.dedicated": "agent", "ship.release.unified": "person", "ship.release.branches": "release-please--*", "ship.release.titles": "feat*, fix*", "design.decisions": "docs/adr/", "design.words": "GLOSSARY.md"}

# what it is, the text, the kind that is asked for, what differs from a repo without a file, what is named as not understood
CASES = [
    ("no file", None, "default", {}, []),
    ("an empty file", "", "default", {}, []),
    ("every field", EVERY, "default", IS_EVERY, []),
    ("a kind changes only what it names", EVERY, "docs", IS_EVERY | {"build.model": "haiku", "ship.review": "automated"}, []),
    ("a loose file", LOOSE, "default", IS_LOOSE, []),
    ("a mark at the front of the file", "\ufeff" + LOOSE, "default", IS_LOOSE, []),
    ("no TOML", "[default.ship\nshipped_by = agent", "default", {}, ["the whole file"]),
    ("a field twice", LOOSE + '[default.ship]\nway = "push"\n', "default", {}, ["the whole file"]),
    ("a value with a capital", LOOSE.replace('"agent"\nway', '"Person"\nway'), "default", IS_LOOSE | CAREFUL, ["default.ship.shipped_by"]),
    ("a value that is wrong", LOOSE.replace('"automated"', '"aproval"'), "default", IS_LOOSE | CAREFUL, ["default.ship.review"]),
    ("a way that is wrong", LOOSE.replace('"push"', '"pr"'), "default", IS_LOOSE | CAREFUL | {"ship.way": "pull-request"}, ["default.ship.way"]),
    ("a field that is wrong", LOOSE + '[docs]\nwhen = "x"\n[docs.ship]\nshipped-by = "person"\n', "docs", IS_LOOSE | CAREFUL, ["docs.ship.shipped-by"]),
    ("a mistake in a kind leaves the other work alone", LOOSE + '[docs]\nwhen = "x"\n[docs.ship]\nshipped-by = "person"\n', "default", IS_LOOSE, ["docs.ship.shipped-by"]),
    ("a mistake in the default reaches every kind", LOOSE.replace('"push"', "1") + DOCS, "docs", IS_LOOSE | CAREFUL | {"ship.way": "pull-request"}, ["default.ship.way"]),
    ("a field of ship beside it", LOOSE + '[infra]\nwhen = "servers"\nshipped_by = "person"\n', "infra", IS_LOOSE | CAREFUL, ["infra.shipped_by"]),
    ("the same in the default", '[default]\nshipped_by = "person"\n' + LOOSE, "default", IS_LOOSE | CAREFUL, ["default.shipped_by"]),
    ("a kind without `when`", LOOSE + '[infra.ship]\nshipped_by = "person"\n', "infra", IS_LOOSE | CAREFUL, ["infra: a kind of work needs `when`"]),
    ("`when` as a list", LOOSE + '[infra]\nwhen = ["servers"]\n', "infra", IS_LOOSE | CAREFUL, ["infra: a kind of work needs `when`"]),
    ("titles as a text", LOOSE + 'titles = "Release *"\n', "default", IS_LOOSE | CAREFUL, ["default.ship.release.titles"]),
    ("branches with a number", LOOSE + "branches = [1]\n", "default", IS_LOOSE | CAREFUL, ["default.ship.release.branches"]),
    ("release in the wrong place", LOOSE + '[default.release]\ndedicated = "person"\n', "default", IS_LOOSE | CAREFUL, ["default.release"]),
    ("ship without a kind", LOOSE + '[ship]\nshipped_by = "person"\n', "default", IS_LOOSE | CAREFUL, ["ship: it does not belong at the top"]),
    ("a field at the top", 'shipped_by = "person"\n' + LOOSE, "default", IS_LOOSE | CAREFUL, ["shipped_by: it does not belong at the top"]),
    ("ship is no table", LOOSE + '[docs]\nwhen = "x"\nship = "agent"\n', "docs", IS_LOOSE | CAREFUL, ["docs.ship: it has to be a table"]),
    ("release is no table", '[default.ship]\nshipped_by = "agent"\nrelease = "agent"\n', "default", {}, ["default.ship.release: it has to be a table"]),
    ("a model that does not exist loosens and tightens nothing", LOOSE + '[default.build]\nmodel = "gpt"\neffort = "low"\n', "default", IS_LOOSE | {"build.effort": "low"}, ["default.build.model"]),
    ("a path out of the repo", '[design]\nwords = "../words.md"\ndecisions = "/etc"\nplans = "x"\n', "default", {}, ["design.words", "design.decisions", "design.plans"]),
    ("a kind with signs in its name", LOOSE + '["ui/ux v.2"]\nwhen = "the page changes"\n["ui/ux v.2".ship]\nway = "pull-request"\n', "ui/ux v.2", IS_LOOSE | {"ship.way": "pull-request"}, []),
    ("a kind that does not exist", LOOSE + DOCS, "dcos", CAREFUL | {"ship.way": "pull-request"}, ['names no kind of work "dcos"']),
]


def sh(folder, text):
    env = {"PATH": os.environ["PATH"], "HOME": str(folder), "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@localhost", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@localhost"}
    return subprocess.run(["bash", "-ec", text], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)


def put(at, text):
    """A server whose main branch is `trunk` and holds the file, and a clone of it that stands on another branch"""
    at.mkdir()
    assert sh(at, "git init -q --bare -b trunk far; git clone -q far project; cd project; git switch -q -c trunk; mkdir sub; echo a > sub/a; git add .; git commit -qm a").returncode == 0
    if text is not None:
        (at / "project/towpath.toml").write_bytes(text.encode())
        assert sh(at / "project", "git add .; git commit -qm settings").returncode == 0
    done = sh(at / "project", "git push -q origin trunk; git remote set-head origin -a; git switch -q -c work")
    assert done.returncode == 0, done.stderr
    return at / "project"


def read(folder, *words):
    done = subprocess.run([PROGRAM, "settings", *words], cwd=folder, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 0 and not done.stderr, (words, done)
    lines = done.stdout.splitlines()
    return lines[0], dict(line.split(" = ", 1) for line in lines if " = " in line and not line.startswith("Not understood")), [line.removeprefix("Not understood: ") for line in lines if line.startswith("Not understood")]


def one(top, i, case):
    name, text, kind, differs, wrong = case
    _, values, named = read(put(top / str(i), text), "--kind", kind)
    out = []
    if values != DEFAULTS | differs:
        out.append(f"{name}: {dict(set(values.items()) ^ set((DEFAULTS | differs).items()))}")
    if len(named) != len(wrong) or not all(any(w in n for n in named) for w in wrong):
        out.append(f"{name}: named as not understood: {named}")
    return out


def places(top):
    """Which file is read"""
    wrong, project = [], put(top / "places", LOOSE)

    def expect(name, value, *words, folder=project):
        got = read(folder, *words)[1]["ship.shipped_by"]
        if got != value:
            wrong.append(f"{name}: {got}")

    expect("the main branch is named trunk", "agent")
    (project / "towpath.toml").write_text(LOOSE.replace('"agent"', '"person"'))
    expect("a change that is not committed", "agent")
    sh(project, "git commit -qam tighter; git push -q origin work")
    expect("a change on another branch", "agent")
    expect("from a folder in the repo", "agent", folder=project / "sub")
    expect("from elsewhere", "agent", str(project), folder=top)
    sh(project, "git remote set-head origin -d")
    expect("the name of the main branch is not known here", "agent")
    sh(project, "git remote rename origin upstream")
    expect("a server with another name", "agent")
    sh(project, "git push -q upstream work:trunk")
    expect("the change, once it is on the main branch", "person")
    alone = top / "alone"
    alone.mkdir()
    sh(alone, f"git init -q -b main; printf '%s' '{LOOSE}' > towpath.toml; git add .; git commit -qm a; git switch -q -c work; git rm -q towpath.toml; git commit -qm b")
    expect("a repo without a server", "agent", folder=alone)
    new = top / "new"
    new.mkdir()
    sh(new, "git init -q")
    expect("a repo without a commit", "person", folder=new)
    return wrong


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    top = Path(temp).resolve()
    wrong = [w for job in [pool.submit(one, top, i, case) for i, case in enumerate(CASES)] + [pool.submit(places, top)] for w in job.result()]
print("\n".join(wrong) or f"All right: {len(CASES)} files were read as they should, and only the one on the main branch counts")
sys.exit(bool(wrong))
