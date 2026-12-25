#!/usr/bin/env python3
"""Tries how towpath.toml is read.   python3 tests/settings.py

Each text of a file is put on the main branch of a throwaway repo and read by the program, as a guide does it.
The reference, docs/configuration.md, is held against the program, field by field.
"""
import importlib.util
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/repo.py"
SIX = "irreversible, spending, decided, security, breaking, dependency"
DEFAULTS = {
    "autonomy": "gates", "ask": SIX, "helpers": "checks", "archive": "ask",
    "build.openspec": "none", "build.tests": "separate", "verify.tests_and_docs": "helper",
    "ship.review": "guided", "ship.shipped_by": "person", "ship.way": "pull-request", "ship.release.dedicated": "person", "ship.release.unified": "person",
    "ship.release.branches": "none", "ship.release.titles": "none", "design.decisions": "the place in use, else docs/decisions.md", "design.words": "the place in use, else docs/words.md",
} | {f"{phase}.{field}": "that of the session" for phase in ("build", "verify") for field in ("model", "effort")}
LOOSE = '[default.ship]\nreview = "automated"\nshipped_by = "agent"\nway = "push"\n[default.ship.release]\ndedicated = "agent"\nunified = "agent"\n'
IS_LOOSE = {"ship.review": "automated", "ship.shipped_by": "agent", "ship.way": "push", "ship.release.dedicated": "agent", "ship.release.unified": "agent"}
DOCS = '[docs]\nwhen = "only documents change"\n'
SLOW = {"autonomy": "phases", "ask": SIX}   # what counts when one of the two, or what may have been meant as it, is not understood
CAREFUL = {"ship.review": "guided", "ship.shipped_by": "person", "ship.release.dedicated": "person", "ship.release.unified": "person"}
EVERY = """
[default]
autonomy = "design"
ask = ["dependency", "spending"]
helpers = "build"
[default.build]
model = "sonnet"
effort = "high"
openspec = "write"
tests = "first"
[default.verify]
model = "opus"
effort = "max"
tests_and_docs = "none"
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
autonomy = "full"
[docs.build]
model = "haiku"
[docs.ship]
review = "automated"
[design]
decisions = "docs/adr/"
words = "GLOSSARY.md"
"""
IS_WORKSPACE = {"workspace.questions": "main", "workspace.at_once": "2", "workspace.list": "file"}
IS_EVERY = {"autonomy": "design", "ask": "dependency, spending", "helpers": "build", "build.model": "sonnet", "build.effort": "high", "verify.model": "opus", "verify.effort": "max", "build.openspec": "write", "build.tests": "first", "verify.tests_and_docs": "none", "ship.review": "approval", "ship.shipped_by": "agent", "ship.way": "push",
            "ship.release.dedicated": "agent", "ship.release.unified": "person", "ship.release.branches": "release-please--*", "ship.release.titles": "feat*, fix*", "design.decisions": "docs/adr/", "design.words": "GLOSSARY.md"}

# what it is, the text, the kind that is asked for, what differs from a repo without a file, what is named as not understood
CASES = [
    ("no file", None, "default", {}, []),
    ("an empty file", "", "default", {}, []),
    ("every field", EVERY, "default", IS_EVERY, []),
    ("a kind changes only what it names", EVERY, "docs", IS_EVERY | {"autonomy": "full", "build.model": "haiku", "ship.review": "automated"}, []),
    ("a loose file", LOOSE, "default", IS_LOOSE, []),
    ("a mark at the front of the file", "\ufeff" + LOOSE, "default", IS_LOOSE, []),
    ("no TOML", "[default.ship\nshipped_by = agent", "default", SLOW, ["the whole file"]),
    ("a field twice", LOOSE + '[default.ship]\nway = "push"\n', "default", SLOW, ["the whole file"]),
    ("a value with a capital", LOOSE.replace('"agent"\nway', '"Person"\nway'), "default", IS_LOOSE | CAREFUL, ["default.ship.shipped_by"]),
    ("a value that is wrong", LOOSE.replace('"automated"', '"aproval"'), "default", IS_LOOSE | CAREFUL, ["default.ship.review"]),
    ("a way that is wrong", LOOSE.replace('"push"', '"pr"'), "default", IS_LOOSE | CAREFUL | {"ship.way": "pull-request"}, ["default.ship.way"]),
    ("a field that is wrong", LOOSE + '[docs]\nwhen = "x"\n[docs.ship]\nshipped-by = "person"\n', "docs", IS_LOOSE | CAREFUL, ["docs.ship.shipped-by"]),
    ("a mistake in a kind leaves the other work alone", LOOSE + '[docs]\nwhen = "x"\n[docs.ship]\nshipped-by = "person"\n', "default", IS_LOOSE, ["docs.ship.shipped-by"]),
    ("a mistake in the default reaches every kind", LOOSE.replace('"push"', "1") + DOCS, "docs", IS_LOOSE | CAREFUL | {"ship.way": "pull-request"}, ["default.ship.way"]),
    ("a field of ship beside it", LOOSE + '[infra]\nwhen = "servers"\nshipped_by = "person"\n', "infra", IS_LOOSE | CAREFUL | SLOW, ["infra.shipped_by"]),
    ("the same in the default", '[default]\nshipped_by = "person"\n' + LOOSE, "default", IS_LOOSE | CAREFUL | SLOW, ["default.shipped_by"]),
    ("a kind without `when`", LOOSE + '[infra.ship]\nshipped_by = "person"\n', "infra", IS_LOOSE | CAREFUL, ["infra: a kind of work needs `when`"]),
    ("`when` as a list", LOOSE + '[infra]\nwhen = ["servers"]\n', "infra", IS_LOOSE | CAREFUL, ["infra: a kind of work needs `when`"]),
    ("titles as a text", LOOSE + 'titles = "Release *"\n', "default", IS_LOOSE | CAREFUL, ["default.ship.release.titles"]),
    ("branches with a number", LOOSE + "branches = [1]\n", "default", IS_LOOSE | CAREFUL, ["default.ship.release.branches"]),
    ("release in the wrong place", LOOSE + '[default.release]\ndedicated = "person"\n', "default", IS_LOOSE | CAREFUL | SLOW, ["default.release"]),
    ("ship without a kind", LOOSE + '[ship]\nshipped_by = "person"\n', "default", IS_LOOSE | CAREFUL, ["ship: it does not belong at the top"]),
    ("a field at the top", 'shipped_by = "person"\n' + LOOSE, "default", IS_LOOSE | CAREFUL | SLOW, ["shipped_by: it does not belong at the top"]),
    ("ship is no table", LOOSE + '[docs]\nwhen = "x"\nship = "agent"\n', "docs", IS_LOOSE | CAREFUL, ["docs.ship: it has to be a table"]),
    ("release is no table", '[default.ship]\nshipped_by = "agent"\nrelease = "agent"\n', "default", {}, ["default.ship.release: it has to be a table"]),
    ("a model that does not exist loosens and tightens nothing", LOOSE + '[default.build]\nmodel = "gpt"\neffort = "low"\n', "default", IS_LOOSE | {"build.effort": "low"}, ["default.build.model"]),
    ("a path out of the repo", '[design]\nwords = "../words.md"\ndecisions = "/etc"\nplans = "x"\n', "default", {}, ["design.words", "design.decisions", "design.plans"]),
    ("a kind with signs in its name", LOOSE + '["ui/ux v.2"]\nwhen = "the page changes"\n["ui/ux v.2".ship]\nway = "pull-request"\n', "ui/ux v.2", IS_LOOSE | {"ship.way": "pull-request"}, []),
    ("a workspace with nothing in it", "[workspace]\n", "default", IS_WORKSPACE, []),
    ("every field of a workspace", LOOSE + '[workspace]\nquestions = "parts"\nat_once = 5\nlist = "issue"\nplace = "house/plans"\n', "default", IS_LOOSE | {"workspace.questions": "parts", "workspace.at_once": "5", "workspace.list": "issue", "workspace.place": "house/plans"}, []),
    ("mistakes in a workspace, and autonomy in the wrong place", LOOSE + '[workspace]\nquestions = "both"\nat_once = 0\nlist = "jira"\nautonomy = "full"\n', "default", IS_LOOSE | SLOW | IS_WORKSPACE, ["workspace.questions", "workspace.at_once", "workspace.list", "workspace.autonomy"]),
    ("true is no number", "[workspace]\nat_once = true\n", "default", IS_WORKSPACE, ["workspace.at_once"]),
    ("an issue without a place", '[workspace]\nlist = "issue"\n', "default", IS_WORKSPACE, ['"issue" needs `place`']),
    ("a store in the form of a repo", '[workspace]\nlist = "store"\nplace = "house/plans"\n', "default", IS_WORKSPACE | {"workspace.place": "house/plans"}, ['"store" needs `place`']),
    ("workspace is no table", "workspace = 1\n" + LOOSE, "default", IS_LOOSE | SLOW | IS_WORKSPACE, ["workspace: it has to be a table"]),
    ("a command for the cluster", LOOSE + '[cluster]\nsetup = "mise install"\n', "default", IS_LOOSE | {"cluster.setup": "mise install"}, []),
    ("a cluster with nothing in it", "[cluster]\n", "default", {}, []),
    ("mistakes in a cluster leave all else alone", LOOSE + '[cluster]\nsetup = ["mise", "install"]\nimage = "x"\n', "default", IS_LOOSE, ["cluster.setup", "cluster.image"]),
    ("an empty command", '[cluster]\nsetup = " "\n', "default", {}, ["cluster.setup"]),
    ("autonomy in a cluster", LOOSE + '[cluster]\nautonomy = "full"\n', "default", IS_LOOSE | SLOW, ["cluster.autonomy"]),
    ("cluster is no table", 'cluster = "mise install"\n' + LOOSE, "default", IS_LOOSE | SLOW, ["cluster: it has to be a table"]),
    ("a kind that does not exist", LOOSE + DOCS, "dcos", CAREFUL | SLOW | {"ship.way": "pull-request"}, ['names no kind of work "dcos"']),
    *((f"autonomy = {v}", f'[default]\nautonomy = "{v}"\n' + LOOSE, "default", IS_LOOSE | {"autonomy": v}, []) for v in ("phases", "gates", "design", "full")),
    ("a kind takes autonomy from the default", '[default]\nautonomy = "full"\n' + DOCS, "docs", {"autonomy": "full"}, []),
    ("autonomy with a wrong letter leaves shipping alone", '[default]\nautonomy = "ful"\n' + LOOSE, "default", IS_LOOSE | SLOW, ["default.autonomy"]),
    ("autonomy as a number", "[default]\nautonomy = 4\n", "default", SLOW, ["default.autonomy"]),
    ("a wrong letter in one kind", '[default]\nautonomy = "full"\n' + DOCS + 'autonomy = "Full"\n', "docs", SLOW, ["docs.autonomy"]),
    ("a wrong letter in another kind", '[default]\nautonomy = "full"\n' + DOCS + 'autonomy = "Full"\n', "default", {"autonomy": "full"}, ["docs.autonomy"]),
    ("a wrong letter in the default, and a kind that says it right", '[default]\nautonomy = "Full"\n' + DOCS + 'autonomy = "full"\n', "docs", {"autonomy": "full"}, ["default.autonomy"]),
    ("autonomy written wrong", '[default]\nautonmy = "phases"\n', "default", SLOW, ["default.autonmy"]),
    ("autonomy at the top", 'autonomy = "phases"\n', "default", SLOW, ["autonomy: it does not belong at the top"]),
    ("ask, two of them", '[default]\nask = ["spending", "security"]\n', "default", {"ask": "spending, security"}, []),
    ("ask, none", '[default]\nask = []\n' + LOOSE, "default", IS_LOOSE | {"ask": "none"}, []),
    ("a kind takes ask from the default", '[default]\nask = []\n' + DOCS, "docs", {"ask": "none"}, []),
    ("a kind has an ask of its own", '[default]\nask = []\n' + DOCS + 'ask = ["decided"]\n', "docs", {"ask": "decided"}, []),
    *((f"ask = {value}", f'[default]\nautonomy = "full"\nask = {value}\n' + LOOSE, "default", IS_LOOSE | {"autonomy": "full"}, ["default.ask"])
      for value in ('["spending", "securty"]', '"spending"', '"none"', "true", '[["spending"]]', '["Spending"]')),
    ("a mistake in ask in one kind", '[default]\nask = []\n' + DOCS + 'ask = ["x"]\n', "docs", {}, ["docs.ask"]),
    ("the same leaves the other work alone", '[default]\nask = []\n' + DOCS + 'ask = ["x"]\n', "default", {"ask": "none"}, ["docs.ask"]),
    ("a wrong letter in autonomy leaves ask alone", '[default]\nautonomy = "ful"\nask = []\n', "default", {"autonomy": "phases", "ask": "none"}, ["default.autonomy"]),
    ("ask written wrong in a kind", '[default]\nautonomy = "full"\nask = []\n' + DOCS + 'asks = ["spending"]\n', "docs", SLOW, ["docs.asks"]),
    *((f"helpers = {value}", f'[default]\nhelpers = "{value}"\n' + LOOSE, "default", IS_LOOSE | {"helpers": value}, []) for value in ("none", "checks", "build", "pieces")),
    ("a kind has helpers of its own", '[default]\nhelpers = "none"\n' + DOCS + 'helpers = "pieces"\n', "docs", {"helpers": "pieces"}, []),
    ("a kind takes helpers from the default", '[default]\nhelpers = "none"\n' + DOCS, "docs", {"helpers": "none"}, []),
    ("a wrong letter in helpers leaves all else alone", '[default]\nautonomy = "full"\nask = []\nhelpers = "piece"\n' + LOOSE, "default", IS_LOOSE | {"autonomy": "full", "ask": "none"}, ["default.helpers"]),
    ("helpers as a number", '[default]\nhelpers = 0\n', "default", {}, ["default.helpers"]),
    ("a mistake in helpers in one kind", '[default]\nhelpers = "none"\n' + DOCS + 'helpers = true\n', "docs", {}, ["docs.helpers"]),
    ("a kind takes the model of the repo away", '[default.build]\nmodel = "sonnet"\neffort = "low"\n' + DOCS + '[docs.build]\nmodel = "session"\n', "docs", {"build.effort": "low"}, []),
    *((f"archive = {value}", f'[default]\narchive = "{value}"\n' + LOOSE, "default", IS_LOOSE | {"archive": value}, []) for value in ("ask", "yes", "no")),
    ("a wrong value of archive in one kind", '[default]\narchive = "yes"\n' + DOCS + 'archive = true\n', "docs", {}, ["docs.archive"]),
    *((f"{field} = {value}", f'[default.{field.split(".")[0]}]\n{field.split(".")[1]} = "{value}"\n' + LOOSE, "default", IS_LOOSE | {field: value}, [])
      for field, good in (("build.openspec", ("none", "write", "approve")), ("build.tests", ("separate", "first", "free")), ("verify.tests_and_docs", ("helper", "none"))) for value in good),
    # a wrong letter must not take a yes away from the person
    *((f"openspec = {value}", f'[default.build]\nopenspec = {value}\n' + LOOSE, "default", IS_LOOSE | {"build.openspec": "approve"}, ["default.build.openspec"]) for value in ('"aprove"', '"Approve"', "true", '["approve"]')),
    ("a wrong letter in openspec in one kind", '[default.build]\nopenspec = "write"\n' + DOCS + '[docs.build]\nopenspec = "nothing"\n', "docs", {"build.openspec": "approve"}, ["docs.build.openspec"]),
    ("the same leaves the other work alone", '[default.build]\nopenspec = "write"\n' + DOCS + '[docs.build]\nopenspec = "nothing"\n', "default", {"build.openspec": "write"}, ["docs.build.openspec"]),
    ("a kind without changes of OpenSpec", '[default.build]\nopenspec = "approve"\n' + DOCS + '[docs.build]\nopenspec = "none"\n', "docs", {}, []),
    ("a kind takes openspec from the default", '[default.build]\nopenspec = "approve"\n' + DOCS, "docs", {"build.openspec": "approve"}, []),
    ("a wrong letter in tests and in the third job", '[default.build]\ntests = "seperate"\n[default.verify]\ntests_and_docs = "yes"\n', "default", {}, ["default.build.tests", "default.verify.tests_and_docs"]),
    ("tests_and_docs in the wrong phase", '[default.build]\ntests_and_docs = "none"\n', "default", {}, ["default.build.tests_and_docs"]),
    ("helpers in [default.build]", '[default]\nautonomy = "full"\n[default.build]\nhelpers = "none"\n', "default", {"autonomy": "full"}, ["default.build.helpers"]),
    ("ask in [default.ship]", '[default.ship]\nask = ["spending"]\n', "default", SLOW, ["default.ship.ask"]),
    *((f"autonomy in [{table}]", f'[{table}]\nautonomy = "phases"\n', "default", SLOW, [name]) for table, name in
      (("default.build", "default.build.autonomy"), ("default.ship", "default.ship.autonomy"), ("default.ship.release", "default.ship.release.autonomy"), ("build", "build: "), ("design", "design.autonomy"), ("Default", "Default: "))),
    ("autonomy for one phase, and for all work", '[default]\nautonomy = "full"\n[default.build]\nautonomy = "gates"\n', "default", {"autonomy": "full"}, ["default.build.autonomy"]),
    ("autonomy for one phase of a kind", DOCS + '[docs.verify]\nautonomy = "full"\n', "docs", SLOW, ["docs.verify.autonomy"]),
    ("the same leaves the other work alone", DOCS + '[docs.verify]\nautonomy = "full"\n', "default", {}, ["docs.verify.autonomy"]),
    ("a wrong name of a table without autonomy", LOOSE + '[Default.build]\nmodel = "opus"\n', "default", IS_LOOSE, ["Default: a kind of work needs"]),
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

    def goes(name, value, folder):
        _, values, named = read(folder)
        if values["autonomy"] != value or bool(named) != (value == "phases"):
            wrong.append(f"{name}: autonomy = {values['autonomy']}, named as not understood: {named}")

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
    # somebody changes things on the server, and nobody fetches here
    other = 'cd ..; rm -rf other; git clone -q far other; cd other; '
    sh(project, other + f"printf '%s' '{LOOSE}' > towpath.toml; git commit -qam looser; git push -q origin trunk")
    expect("a change on the server that was not fetched", "agent")
    sh(project, other + "git -C ../far branch -m trunk newmain; git fetch -q; git switch -q -c n origin/newmain; git rm -q towpath.toml; git commit -qm none; git push -q origin n:newmain")
    expect("another name for the main branch on the server", "person")
    sh(project, "git remote set-url upstream ../gone")
    said = subprocess.run([PROGRAM, "settings"], cwd=project, capture_output=True, text=True, timeout=60).stdout
    if "Not up to date" not in said:
        wrong.append(f"the server does not answer, and nothing says so: {said}")
    sh(project, f"git remote set-head upstream -d; git switch -q --orphan guess; printf '%s' '{LOOSE}' > towpath.toml; git add .; git commit -qm x; git update-ref refs/remotes/upstream/main HEAD")
    expect("the server does not answer, and nobody knows which branch is the main one", "person")
    goes("the same", "phases", project)
    (top / "plain").mkdir()
    expect("a folder without git", "person", folder=top / "plain")
    (top / "plain/towpath.toml").write_text(LOOSE + '[workspace]\nat_once = 3\n')
    first, values, named = read(top / "plain")
    if values != DEFAULTS | IS_WORKSPACE | {"workspace.at_once": "3"} or "Only [workspace] counts" not in subprocess.run([PROGRAM, "settings"], cwd=top / "plain", capture_output=True, text=True).stdout:
        wrong.append(f"a workspace that is no git repo: {first} {values} {named}")
    for words, says in ((["settings"], "This folder is no git repo"), (["settings", "--file", "towpath.toml"], "only its [workspace] would count")):
        said = subprocess.run([PROGRAM, *words], cwd=top / "plain", capture_output=True, text=True).stdout
        if says not in said or "could be read" in said:
            wrong.append(f"a workspace that is no git repo, {words}: {said}")
    held = put(top / "held", "[workspace]\nat_once = 3\n")
    (held / "towpath.toml").write_text("[workspace]\nat_once = 9\n")
    if read(held)[1].get("workspace.at_once") != "3":
        wrong.append("a workspace in a git repo is read from the disk and not from the server")
    alone = top / "no-server"
    alone.mkdir()
    sh(alone, "git init -q -b main; printf '[workspace]\\nat_once = 3\\n' > towpath.toml; git add .; git commit -qm a; printf '[workspace]\\nat_once = 9\\n' > towpath.toml")
    if read(alone)[1].get("workspace.at_once") != "9":
        wrong.append("a workspace in a git repo without a server is not read from the disk")
    goes("a folder without git", "gates", top / "plain")
    lost = put(top / "lost", LOOSE)
    sh(lost, "f=$(git rev-parse origin/trunk:towpath.toml); rm -f .git/objects/${f:0:2}/${f:2}")
    goes("a file that git cannot read", "phases", lost)
    two = put(top / "two", LOOSE)
    sh(two, "git remote rename origin a; git remote add b ../far; git branch -D trunk")
    goes("two servers, and nobody knows which one counts", "phases", two)
    fresh = top / "fresh"
    fresh.mkdir()
    sh(fresh, "git init -q --bare far; git init -q project; cd project; git remote add origin ../far")
    goes("a server that is still empty", "gates", fresh / "project")
    folder = put(top / "folder", None)
    sh(folder, "git switch -q trunk; mkdir towpath.toml; echo x > towpath.toml/x; git add .; git commit -qm f; git push -q origin trunk")
    if read(folder)[1] != DEFAULTS | SLOW or "is a folder" not in str(read(folder)[2]):
        wrong.append(f"towpath.toml is a folder: {read(folder)}")
    alone = top / "alone"
    alone.mkdir()
    sh(alone, f"git init -q -b main; printf '%s' '{LOOSE}' > towpath.toml; git add .; git commit -qm a; git switch -q -c work; git rm -q towpath.toml; git commit -qm b")
    expect("a repo without a server", "agent", folder=alone)
    new = top / "new"
    new.mkdir()
    sh(new, "git init -q")
    expect("a repo without a commit", "person", folder=new)
    goes("a repo without a commit", "gates", new)
    return wrong


def drafts(top):
    """A file that is not on the main branch yet is read in the same way, from anywhere, and changes nothing"""
    wrong, file = [], top / "a draft.toml"
    for name, text, kind, differs, named in [c for c in CASES if c[1] is not None]:
        file.write_bytes(text.encode())
        done = subprocess.run([PROGRAM, "settings", "--file", str(file), "--kind", kind], cwd=top, capture_output=True, text=True, timeout=60)
        if "names no kind of work" in done.stderr:   # on the main branch the careful values count then. Here somebody is still writing
            continue
        said = done.stdout.splitlines()
        values = dict(line.split(" = ", 1) for line in said if " = " in line)
        if done.returncode or "Now it does not count" not in said[0] or any(values.get(k) != v for k, v in differs.items()) or bool(named) != ("Not understood" in done.stdout):
            wrong.append(f"as a draft: {name}: {done.stdout}{done.stderr}")
    for words in (["--file"], ["--kind"], ["--file", ""], ["--file", str(top / "nothing")], ["--file", str(file), "--thread", "x"], ["--file", str(file), "."], ["--file", str(file), "--kind", "nobody"]):
        done = subprocess.run([PROGRAM, "settings", *words], cwd=top, capture_output=True, text=True, timeout=60)
        if not done.returncode or "Traceback" in done.stderr or done.stdout:
            wrong.append(f"as a draft: {words}: {done.stdout}{done.stderr}")
    return wrong


def commands(top):
    """The command for a cluster is printed as it stands on the main branch, because a program runs it"""
    wrong = []
    for name, text, says in (
        ("one line", '[cluster]\nsetup = "mise install"\n', "mise install\n"),
        ("several lines", "[cluster]\nsetup = \"\"\"\nset -e\necho 'a  b'\n\"\"\"\n", "set -e\necho 'a  b'\n"),
        ("no file", None, ""),
        ("no command", LOOSE, ""),
        ("a mistake elsewhere", '[default]\nautonomy = "x"\n[cluster]\nsetup = "true"\n', "true\n"),
        ("no text", "[cluster]\nsetup = 1\n", None),
        ("another name", '[cluster]\nset-up = "true"\n', None),
        ("no TOML", '[cluster\nsetup = "true"\n', None),
    ):
        project = put(top / f"command {name}", text)
        (project / "towpath.toml").write_text('[cluster]\nsetup = "from this branch"\n')
        done = subprocess.run([PROGRAM, "setup"], cwd=project, capture_output=True, text=True, timeout=60)
        if done.stdout != (says or "") or bool(done.returncode) != (says is None) or says is None and "Not understood" not in done.stderr or says is not None and done.stderr:
            wrong.append(f"a command for a cluster: {name}: {done}")
    return wrong


def reference(top):
    """Whether docs/configuration.md names each field, value and default of the program, and no other"""
    spec = importlib.util.spec_from_file_location("repo", PROGRAM)
    repo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(repo)
    text, named, defaults, wrong = (REPO / "docs/configuration.md").read_text(), {}, {}, []
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        head, field = part.splitlines()[0], None
        tables = [t.replace("<kind>.", "") for t in re.findall(r"`\[([^\]]+)\]`", head)]
        for row in re.findall(r"^\| (.*) \|$", part, re.M) if tables else []:
            if len(re.findall(r" ?\| ", row)) < 3:   # a table of examples
                continue
            name, values, default, _ = [cell.strip() for cell in re.split(r" ?\| ", row, maxsplit=3)]
            if name in ("Field", "---"):
                continue
            field = name.strip("`") or field
            for table in tables:
                named.setdefault(table, {}).setdefault(field, []).extend(re.findall(r'`"([^"]+)"`', values) or [values])
                if default and default != "yes" or values == default:
                    defaults[f"{table}.{field}"] = default.replace("`", "").strip('"').replace("[]", "none")
                elif default == "yes":
                    defaults[f"{table}.{field}"] = values.strip('`"')
    kinds = {"a list of texts": "list of patterns", "a path in the repo": "path in the repo", "a number from 1 on": "number from 1 on", "a place": "text", "a command": "text"}
    program = {table: {f: list(v) if isinstance(v, (tuple, list)) else [kinds[v]] for f, v in fields.items()} for table, fields in repo.FIELDS.items()}
    program["<kind>"]["when"] = ["text"]
    if named != program:
        wrong.append(f"the reference names {named}, and the program {program}")
    if defaults.get("<kind>.ask") == "all six":
        defaults["<kind>.ask"] = SIX
    of_workspace = {f"workspace.{name}": str(value) for name, value in (repo.WORKSPACE | {"place": "none"}).items()} | {"cluster.setup": "none"}
    if defaults.pop("<kind>.when", None) != "required" or {name.removeprefix("<kind>."): v for name, v in defaults.items()} != DEFAULTS | of_workspace:
        wrong.append(f"the defaults of the reference: {dict(set(defaults.items()) ^ set((DEFAULTS | of_workspace).items()))}")
    if set(re.findall(r"`(\w+)`", re.search(r"\*\*Names:\*\* not possible: (.*?)\. ", text)[1])) != {"default", "design", "workspace", "cluster", *repo.NOT_A_KIND}:
        wrong.append("the reference names other words that cannot be a kind")
    # what is looser for a thread, held against the program: the rows name each field that has a loose side, and no other
    part = text.split("## For one thread", 1)[1].split("\n## ", 1)[0]
    rows = [(re.findall(r"`([a-z._]+)`", names), says) for names, says in re.findall(r"^\| (`[a-z._]+`(?:, `[a-z._]+`)*) \| (.*) \|$", part, re.M)]
    loose = {name for name, good in repo.ALL.items() if name in repo.SAYS}
    if {name for names, _ in rows for name in names} != loose or set(re.findall(r"`([a-z._]+)`", re.search(r"^(.*) are never looser\.$", part, re.M)[1])) != set(repo.ALL) - loose:
        wrong.append("the reference names other fields that can be looser")
    for names, says in rows:
        for name in names:
            good, ends = repo.ALL[name], re.findall(r'`"([^"]+)"`', says)
            if name == "build.openspec":
                if set(ends) != set(good) or any(repo.looser(name, a, b) != (a == "approve" != b) for a in good for b in good):
                    wrong.append(f"the reference is wrong about what is looser: {name}: {says}")
                continue
            if isinstance(good, tuple) and (len(ends) != 2 or not repo.looser(name, *(ends if says.startswith("a step") else ends[::-1])) or repo.looser(name, *(ends[::-1] if says.startswith("a step") else ends))):
                wrong.append(f"the reference is wrong about what is looser: {name}: {says}")
            if not isinstance(good, tuple) and (not repo.looser(name, ["a", "b"], ["a"]) or repo.looser(name, ["a"], ["a", "b"]) != ("any other" in says)):
                wrong.append(f"the reference is wrong about what is looser: {name}: {says}")
    for field in ("helpers", "archive"):
        if f'| A value of `{field}` that is not known | `"{repo.DEFAULTS[field]}"` for that kind |' not in text:
            wrong.append(f"the reference is wrong about a mistake in {field}")
    if '| A value of `openspec` that is not known | `"approve"` for that kind |' not in text:
        wrong.append("the reference is wrong about a mistake in openspec")
    # the list of the setup guide: each field with its values, its default in bold, and the day on which it came
    rows = re.findall(r"^\| ((?:`[a-z._]+`(?:, )?)+) \| (.*?) \| .* \| (\d{4}-\d\d-\d\d)(?:, `\w+` \d{4}-\d\d-\d\d)? \|$", (REPO / "guides/towpath-setup/settings.md").read_text(), re.M)
    listed = {name: values for names, values, _ in rows for name in re.findall(r"`([a-z._]+)`", names)}
    every = repo.ALL | {f"workspace.{name}": good for name, good in repo.FIELDS["workspace"].items()} | {f"cluster.{name}": good for name, good in repo.FIELDS["cluster"].items()}
    if set(listed) != set(every):
        wrong.append(f"the list of the setup guide names other fields: {set(listed) ^ set(every)}")
    if any(not "2026-12-22" <= day <= time.strftime("%Y-%m-%d") for *_, day in rows) or "**All six**" not in listed.get("ask", ""):
        wrong.append("the list of the setup guide has a day that cannot be, or another default of ask")
    for name, good in every.items():
        says, default = listed.get(name, ""), (repo.DEFAULTS | {f"workspace.{field}": str(value) for field, value in repo.WORKSPACE.items()}).get(name)
        if isinstance(good, (tuple, list)) and set(re.findall(r"`([^`]+)`", says)) != set(good) or isinstance(default, str) and re.findall(r"\*\*`(.*?)`\*\*", says) != [default]:
            wrong.append(f"the list of the setup guide is wrong about {name}: {says}")
    whole, example = re.findall(r"```toml\n(.*?)```", text, re.S)
    shown = repo.Settings(whole.encode())
    fields = {f"{table}.{field}".removeprefix("<kind>.") for table in repo.FIELDS for field in repo.FIELDS[table]}
    if shown.wrong or {*shown.kinds["default"], *(f"design.{f}" for f in shown.design), *(f"workspace.{f}" for f in shown.workspace), *(f"cluster.{f}" for f in shown.cluster)} != fields or len(shown.kinds) != 2:
        wrong.append(f"the list of every setting: {shown.wrong} {fields ^ {*shown.kinds['default'], *(f'design.{f}' for f in shown.design)}}")
    if any(shown.kinds["default"].get(name) != value for name, value in repo.DEFAULTS.items()) or any(shown.workspace.get(name) != value for name, value in repo.WORKSPACE.items()):
        wrong.append("the list of every setting shows a default that the program does not have")
    _, values, mistakes = read(put(top / "example", example), "--kind", "docs")
    if mistakes or values["ship.review"] != "automated" or values["ship.release.titles"] != "feat*, fix*":
        wrong.append(f"the example of the reference: {mistakes} {values}")
    return wrong


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    top = Path(temp).resolve()
    wrong = [w for job in [pool.submit(one, top, i, case) for i, case in enumerate(CASES)] + [pool.submit(places, top), pool.submit(commands, top), pool.submit(reference, top), pool.submit(drafts, top)] for w in job.result()]
print("\n".join(wrong) or f"All right: {len(CASES)} files were read as they should, only the one on the main branch counts, and the reference names what the program knows")
sys.exit(bool(wrong))
