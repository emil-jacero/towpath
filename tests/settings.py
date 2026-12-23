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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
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
IS_WORKSPACE = {"workspace.questions": "main", "workspace.at_once": "2", "workspace.list": "file"}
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
    ("a workspace with nothing in it", "[workspace]\n", "default", IS_WORKSPACE, []),
    ("every field of a workspace", LOOSE + '[workspace]\nquestions = "parts"\nat_once = 5\nlist = "issue"\nplace = "house/plans"\n', "default", IS_LOOSE | {"workspace.questions": "parts", "workspace.at_once": "5", "workspace.list": "issue", "workspace.place": "house/plans"}, []),
    ("mistakes in a workspace loosen and tighten nothing", LOOSE + '[workspace]\nquestions = "both"\nat_once = 0\nlist = "jira"\nautonomy = "full"\n', "default", IS_LOOSE | IS_WORKSPACE, ["workspace.questions", "workspace.at_once", "workspace.list", "workspace.autonomy"]),
    ("true is no number", "[workspace]\nat_once = true\n", "default", IS_WORKSPACE, ["workspace.at_once"]),
    ("an issue without a place", '[workspace]\nlist = "issue"\n', "default", IS_WORKSPACE, ['"issue" needs `place`']),
    ("a store in the form of a repo", '[workspace]\nlist = "store"\nplace = "house/plans"\n', "default", IS_WORKSPACE | {"workspace.place": "house/plans"}, ['"store" needs `place`']),
    ("workspace is no table", "workspace = 1\n" + LOOSE, "default", IS_LOOSE | IS_WORKSPACE, ["workspace: it has to be a table"]),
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
    (top / "plain").mkdir()
    expect("a folder without git", "person", folder=top / "plain")
    (top / "plain/towpath.toml").write_text(LOOSE + '[workspace]\nat_once = 3\n')
    first, values, named = read(top / "plain")
    if values != DEFAULTS | IS_WORKSPACE | {"workspace.at_once": "3"} or "Only [workspace] counts" not in subprocess.run([PROGRAM, "settings"], cwd=top / "plain", capture_output=True, text=True).stdout:
        wrong.append(f"a workspace that is no git repo: {first} {values} {named}")
    held = put(top / "held", "[workspace]\nat_once = 3\n")
    (held / "towpath.toml").write_text("[workspace]\nat_once = 9\n")
    if read(held)[1].get("workspace.at_once") != "3":
        wrong.append("a workspace in a git repo is read from the disk and not from the server")
    folder = put(top / "folder", None)
    sh(folder, "git switch -q trunk; mkdir towpath.toml; echo x > towpath.toml/x; git add .; git commit -qm f; git push -q origin trunk")
    if read(folder)[1] != DEFAULTS or "is a folder" not in str(read(folder)[2]):
        wrong.append(f"towpath.toml is a folder: {read(folder)}")
    alone = top / "alone"
    alone.mkdir()
    sh(alone, f"git init -q -b main; printf '%s' '{LOOSE}' > towpath.toml; git add .; git commit -qm a; git switch -q -c work; git rm -q towpath.toml; git commit -qm b")
    expect("a repo without a server", "agent", folder=alone)
    new = top / "new"
    new.mkdir()
    sh(new, "git init -q")
    expect("a repo without a commit", "person", folder=new)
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
    kinds = {"a list of texts": "list of patterns", "a path in the repo": "path in the repo", "a number from 1 on": "number from 1 on", "a place": "text"}
    program = {table: {f: list(v) if isinstance(v, tuple) else [kinds[v]] for f, v in fields.items()} for table, fields in repo.FIELDS.items()}
    if named.pop("<kind>", None) != {"when": ["text"]} or named != program:
        wrong.append(f"the reference names {named}, and the program {program}")
    of_workspace = {f"workspace.{name}": str(value) for name, value in (repo.WORKSPACE | {"place": "none"}).items()}
    if defaults.pop("<kind>.when", None) != "required" or defaults != DEFAULTS | of_workspace:
        wrong.append(f"the defaults of the reference: {dict(set(defaults.items()) ^ set((DEFAULTS | of_workspace).items()))}")
    if set(re.findall(r"`(\w+)`", re.search(r"\*\*Names:\*\* not possible: (.*?)\. ", text)[1])) != {"default", "design", "workspace", *repo.NOT_A_KIND}:
        wrong.append("the reference names other words that cannot be a kind")
    whole, example = re.findall(r"```toml\n(.*?)```", text, re.S)
    shown = repo.Settings(whole.encode())
    fields = {f"{table}.{field}" for table in repo.FIELDS for field in repo.FIELDS[table]}
    if shown.wrong or {*shown.kinds["default"], *(f"design.{f}" for f in shown.design), *(f"workspace.{f}" for f in shown.workspace)} != fields or len(shown.kinds) != 2:
        wrong.append(f"the list of every setting: {shown.wrong} {fields ^ {*shown.kinds['default'], *(f'design.{f}' for f in shown.design)}}")
    if any(shown.kinds["default"].get(name) != value for name, value in repo.DEFAULTS.items()) or any(shown.workspace.get(name) != value for name, value in repo.WORKSPACE.items()):
        wrong.append("the list of every setting shows a default that the program does not have")
    _, values, mistakes = read(put(top / "example", example), "--kind", "docs")
    if mistakes or values["ship.review"] != "automated" or values["ship.release.titles"] != "feat*, fix*":
        wrong.append(f"the example of the reference: {mistakes} {values}")
    return wrong


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    top = Path(temp).resolve()
    wrong = [w for job in [pool.submit(one, top, i, case) for i, case in enumerate(CASES)] + [pool.submit(places, top), pool.submit(reference, top)] for w in job.result()]
print("\n".join(wrong) or f"All right: {len(CASES)} files were read as they should, only the one on the main branch counts, and the reference names what the program knows")
sys.exit(bool(wrong))
