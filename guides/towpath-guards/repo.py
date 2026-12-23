#!/usr/bin/env python3
"""What a repo says about Towpath in its file towpath.toml, and the way of finished work to its main branch.

  repo.py settings [--kind <name>] [<folder>]     the values that count, then each line that was not understood
  repo.py note approved|verified --thread <name> [--kind <name>] <commit>
                                                  notes that this version may go out, and lists what goes out with it
  repo.py ship <commit>                           pushes a noted version to the main branch
  repo.py ship <number>                           merges a pull request, in the version that is noted

Only the file on the main branch counts. No file, a mistake in it and an answer that is missing all end in the careful
way: the person ships. pre-push.py asks here too, so a push that the agent writes by itself is held to the same rules.
"""
import json
import os
import re
import subprocess
import sys
import time
import tomllib
from pathlib import Path
from urllib.parse import quote, unquote

FILE, NOTES = "towpath.toml", "refs/towpath/notes"
WHO, LIST = ("person", "agent"), "a list of texts"
MODEL = {"model": ("opus", "sonnet", "haiku", "fable"), "effort": ("low", "medium", "high", "xhigh", "max")}
FIELDS = {
    "<kind>": {"autonomy": ("phases", "gates", "design", "full")},   # these stand in [default] or a kind of work itself
    "build": MODEL,
    "verify": MODEL,
    "ship": {"review": ("guided", "approval", "automated"), "shipped_by": WHO, "way": ("pull-request", "push")},
    "ship.release": {"dedicated": WHO, "unified": WHO, "branches": LIST, "titles": LIST},
    "design": {"decisions": "a path in the repo", "words": "a path in the repo"},
    "workspace": {"questions": ("main", "parts"), "at_once": "a number from 1 on", "list": ("file", "issue", "store"), "place": "a place"},
}
WORKSPACE = {"questions": "main", "at_once": 2, "list": "file"}
PLACES = {"issue": (r"[\w.-]+/[\w.-]+", "owner/repo"), "store": (r"\w[\w.-]*", "the name of a store")}
CAREFUL = {"ship.review": "guided", "ship.shipped_by": "person", "ship.release.dedicated": "person", "ship.release.unified": "person"}
DEFAULTS = {"autonomy": "gates"} | CAREFUL | {"ship.way": "pull-request", "ship.release.branches": [], "ship.release.titles": []}
SLOW = {"autonomy": "phases"}   # counts when autonomy, or what may have been meant as it, was not understood
EMPTY = "the server does not say which branch is its main one, as when it is still empty"
NOT_A_KIND = ("idea", "build", "verify", "ship", "release")   # somebody forgot what stands before it


class Stop(Exception):
    """Why something does not go out. `person`: they can do it with a button; else there is something to put right first"""

    def __init__(self, why, person=False):
        super().__init__(why)
        self.person = person


# ---- the file

def holds_autonomy(value):
    """Whether somebody wrote `autonomy` in this table or in one below it"""
    return isinstance(value, dict) and ("autonomy" in value or any(map(holds_autonomy, value.values())))


class Settings:
    """The file as it was understood. A line that was not counts as not written, and stands in `wrong`"""

    def __init__(self, text):
        self.wrong, self.careful, self.kinds, self.design, self.workspace, self.there = [], set(), {"default": {}}, {}, None, text is not None
        try:
            data = tomllib.loads((text or b"").decode("utf-8-sig"))
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as e:
            self.wrong.append(f"the whole file, because it cannot be read: {e}")
            self.kinds["default"] = dict(SLOW)
            return
        for name, table in data.items():
            if name == "design":
                self.design = self.fields("design", "design", table)
            elif name == "workspace":
                self.workspace = self.of_workspace(table)
            elif name in NOT_A_KIND or not isinstance(table, dict):
                self.mistake(name, "it does not belong at the top. Settings for all work stand under [default] or [default.…]", "default")
            else:
                self.kinds[name] = self.kind(name, table)
        # A field at the top, or autonomy in a table that is no kind of work: it may have been meant for all work.
        if any(not isinstance(table, dict) or (name not in self.kinds or name != "default" and "when" not in self.kinds[name]) and holds_autonomy(table) for name, table in data.items()):
            self.kinds["default"] = SLOW | self.kinds["default"]

    def mistake(self, where, why, careful=None):
        self.wrong.append(f"{where}: {why}")
        if careful:
            self.careful.add(careful)

    def kind(self, name, table):
        out, slow = {}, {}
        for field, value in table.items():
            if field in ("build", "verify", "ship"):
                slow = SLOW if holds_autonomy(value) else slow   # it counts for a whole thread, and was not understood here
                out |= {f"{field}.{k}": v for k, v in self.fields(f"{name}.{field}", field, value, name if field == "ship" else None).items()}
            elif field in FIELDS["<kind>"]:
                out |= self.fields(name, "<kind>", {field: value}) or SLOW
            elif field != "when" or name == "default":
                self.mistake(f"{name}.{field}", "there is no such field here", name)
                slow = SLOW
        when = table.get("when")
        if name != "default":
            if isinstance(when, str) and when.strip():
                out["when"] = " ".join(when.split())
            else:
                self.mistake(name, "a kind of work needs `when`, one sentence that says which work belongs to it", name)
        return slow | out

    def of_workspace(self, table):
        out = self.fields("workspace", "workspace", table)
        sort, place = out.get("list"), out.get("place")
        if sort in PLACES and not (place and re.fullmatch(PLACES[sort][0], place)):
            self.mistake("workspace.list", f'"{sort}" needs `place`, {PLACES[sort][1]}. Until then the list is a file')
            del out["list"]
        return out

    def fields(self, where, table, values, careful=None):
        """The fields of one table. A mistake in it makes the kind `careful`"""
        out = {}
        if not isinstance(values, dict):
            self.mistake(where, "it has to be a table", careful)
            return out
        for field, value in values.items():
            good = FIELDS[table].get(field)
            if table == "ship" and field == "release":
                out |= {f"release.{k}": v for k, v in self.fields(f"{where}.release", "ship.release", value, careful).items()}
            elif good is None:
                self.mistake(f"{where}.{field}", "there is no such field here", careful)
            elif good is LIST and isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value):
                out[field] = value
            elif table == "design" and isinstance(value, str) and value.strip() and not value.startswith(("/", "~")) and ".." not in value.split("/"):
                out[field] = value
            elif isinstance(good, tuple) and isinstance(value, str) and value in good:
                out[field] = value
            elif field == "at_once" and type(value) is int and value > 0 or field == "place" and isinstance(value, str) and value.strip():
                out[field] = value
            else:
                self.mistake(f"{where}.{field}", f"{json.dumps(value, ensure_ascii=False, default=str)} is not " + (" or ".join(f'"{g}"' for g in good) if isinstance(good, tuple) else good), careful)
        return out

    def of(self, kind="default"):
        """The values that count for a kind of work"""
        if kind not in self.kinds:
            raise Stop(f'{FILE} names no kind of work "{kind}". There is: {", ".join(self.kinds)}')
        out = DEFAULTS | self.kinds["default"] | self.kinds[kind]
        return out | CAREFUL if {"default", kind} & self.careful else out


def matches(text, patterns):
    """Whether the text is one of the patterns, in which * stands for any text. The case of the letters does not matter"""
    plain = lambda t: " ".join(t.split()).casefold()
    return any(re.fullmatch(".*".join(re.escape(part) for part in plain(p).split("*")), plain(text), re.S) for p in patterns)


# ---- git and GitHub. An error is an error, and never an empty answer

def run(words, folder, good=(0,), timeout=60, **more):
    # `git replace` could show another file than the one that goes out.
    try:
        done = subprocess.run(words, cwd=folder, capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL, env=os.environ | {"GIT_NO_REPLACE_OBJECTS": "1"} | more)
    except OSError as e:
        raise Stop(f"{words[0]} could not be started: {e.strerror}: {e.filename}") from e
    if done.returncode not in good:
        raise Stop(f"{words[0]} {words[1]} failed: {(done.stderr or done.stdout).strip()}")
    return done.returncode, done.stdout.strip()


def git(folder, *words, **more):
    return run(["git", *words], folder, **more)[1]


def is_here(folder, commit):
    # A partial clone would fetch a missing commit when it is asked for it, and then it would count as seen.
    return not run(["git", "cat-file", "-e", commit + "^{commit}"], folder, good=(0, 1, 128), GIT_NO_LAZY_FETCH="1")[0]


def contains(folder, commit, older):
    code = run(["git", "merge-base", "--is-ancestor", older, commit], folder, good=(0, 1, 128), GIT_NO_LAZY_FETCH="1")[0]
    return code == 0


def the_remote(folder):
    """origin, or the only one that there is"""
    names = git(folder, "remote").split()
    return "origin" if "origin" in names else names[0] if len(names) == 1 else None


def server(folder, address):
    """The main branch of the server and its commit, as they are now"""
    said = git(folder, "ls-remote", "--symref", address, "HEAD", timeout=30)
    if not said.strip():
        raise Stop(EMPTY, person=True)
    branch, commit = re.search(r"^ref: refs/heads/(.+)\tHEAD$", said, re.M), re.search(r"^([0-9a-f]{40,64})\tHEAD$", said, re.M)
    if not branch or not commit:
        raise Stop("the server does not say which branch is its main one", person=True)
    return branch[1], commit[1]


def entry(folder, commit):
    """The settings file in a version: its mode and content by name, or nothing. Counted from the top of the repo"""
    return git(folder, "ls-tree", "--full-tree", commit, "--", FILE)


def settings_in(folder, commit):
    there = entry(folder, commit)
    if not there:
        return Settings(None)
    if there.split()[1] != "blob":
        file = Settings(None)
        file.mistake("the whole file", f"{FILE} is a folder and not a file")
        file.kinds["default"] = dict(SLOW)
        return file
    done = subprocess.run(["git", "cat-file", "blob", there.split()[2]], cwd=folder, capture_output=True, timeout=60, stdin=subprocess.DEVNULL, env=os.environ | {"GIT_NO_REPLACE_OBJECTS": "1"})
    if done.returncode:
        raise Stop(f"{FILE} could not be read out of git: {done.stderr.decode(errors='replace').strip()}")
    return Settings(done.stdout)


def last_known(folder):
    """The main branch as this computer last fetched it, by a name that git understands"""
    remote = the_remote(folder)
    if remote:   # without this note nobody knows which branch it is, and a guess could read the file of another one
        code, known = run(["git", "symbolic-ref", "--quiet", f"refs/remotes/{remote}/HEAD"], folder, good=(0, 1, 128))
    for name in ([known] if code == 0 else []) if remote else ["refs/heads/main", "refs/heads/master"]:
        if not run(["git", "show-ref", "--verify", "--quiet", name], folder, good=(0, 1))[0]:
            return name
    return None


def newest(folder):
    """The main branch as the server has it now: the commit, its name, and why it is only the last known one, if it is.

    Work can be old by days when a phase begins, and somebody can have changed the file on GitHub meanwhile."""
    remote = the_remote(folder)
    try:
        if remote:
            main, now = server(folder, remote)
            if not is_here(folder, now):
                git(folder, "fetch", "--quiet", "--no-tags", "--no-write-fetch-head", remote, f"+refs/heads/{main}:refs/remotes/{remote}/{main}", timeout=300)
            return now, f"{remote}/{main}", None
        why = None
    except (Stop, subprocess.TimeoutExpired) as e:
        why = " ".join(str(e).split())
    known = last_known(folder)
    return known, known and known.split("/", 2)[2], why


def workspace(folder):
    """What the folder that holds the repos says about work across them: its values, or None, and what to tell the person.

    Such a folder is often no git repo. Then the file on the disk counts, and nothing in it but this table."""
    code, top = run(["git", "rev-parse", "--show-toplevel"], folder, good=(0, 128))
    if code == 0 and os.path.samefile(top, folder) and the_remote(folder):
        where, _, old = newest(folder)
        file = settings_in(folder, where) if where else Settings(None)
        tell = [f"Not up to date, because the server did not answer: {old}"] if old else []
    else:
        path = os.path.join(folder, FILE)
        text = open(path, "rb").read() if os.path.isfile(path) else None
        file, tell = Settings(text), []
        if code and (file.design or file.careful or len(file.kinds) > 1 or file.kinds["default"]):
            tell.append(f"Only [workspace] counts in {path}, because the folder is no git repo. The rest belongs into each repo")
    return file.workspace, tell + [f"Not understood: {line}" for line in file.wrong if line.startswith(("workspace", "the whole file"))]


# ---- may this version go out

def notes(folder, commit):
    """The notes on a version, each as (kind, approved or verified, name of the note)"""
    out = []
    for ref in git(folder, "for-each-ref", "--format=%(refname)", f"--points-at={commit}", NOTES).split():
        _, state, kind, _ = ref.removeprefix(NOTES + "/").split("/")
        out.append((unquote(kind), state, ref))
    return out


def changes_settings(folder, commit, now):
    """Whether the version brings another settings file than it began with"""
    began = git(folder, "merge-base", "--all", now, commit).split()
    return any(entry(folder, b) != entry(folder, commit) for b in began)


def may_go_out(folder, commit, now, way, titles=()):
    """Raises Stop when this version may not go to the main branch. `now` is what the server has there at this moment"""
    if not is_here(folder, now):
        raise Stop("the main branch has moved on the server, so fetch first")
    file, noted = settings_in(folder, now), notes(folder, commit)
    kinds = {kind for kind, _, _ in noted}
    # What no kind allows is the person's act. It is said before anything else, so that nobody notes a version for nothing.
    if all(file.of(k)["ship.shipped_by"] == "person" for k in file.kinds):
        raise Stop("it goes to the main branch", person=True)
    if not noted:
        raise Stop("it goes to the main branch, and nobody has noted this version as approved")
    if len(kinds) > 1:
        raise Stop(f"this version is noted under two kinds of work. Take the wrong one away with git update-ref -d: {', '.join(ref for _, _, ref in noted)}")
    s, states = file.of(kinds.pop()), {state for _, state, _ in noted}
    if s["ship.shipped_by"] != "agent":
        raise Stop("it goes to the main branch, and the person ships this kind of work", person=True)
    if s["ship.way"] != way:
        raise Stop("this repo merges pull requests, and nobody pushes to its main branch" if way == "push" else "this repo pushes to its main branch, and nothing is merged")
    if "approved" not in states and s["ship.review"] != "automated":
        raise Stop("this version is noted as verified, and the person has to approve it")
    if "approved" not in states and changes_settings(folder, commit, now):
        raise Stop(f"it changes {FILE}, and that always needs the approval of the person")
    titles = [*titles, *git(folder, "log", "--format=%s", f"{now}..{commit}").splitlines()]
    if s["ship.release.unified"] != "agent" and any(matches(t, s["ship.release.titles"]) for t in titles):
        raise Stop("it makes a release, and the person ships that", person=True)


def may_tag(folder, commit, was, now):
    """Raises Stop when a tag may not go to the server. `was`: what the server has under its name"""
    if not is_here(folder, now):
        raise Stop("the main branch has moved on the server, so fetch first")
    if settings_in(folder, now).of()["ship.release.dedicated"] != "agent":
        raise Stop("it changes a tag on the server, and a tag can be a release", person=True)
    if was.strip("0"):
        raise Stop("it changes a tag that the server has already", person=True)
    if not contains(folder, now, commit):
        raise Stop("the tag is on work that the main branch does not have")


def on_github(folder):
    """The repo of the remote, as gh takes it. gh by itself could choose another one, such as the original of a fork"""
    remote = the_remote(folder)
    address = git(folder, "config", "--get", f"remote.{remote}.url") if remote else ""
    found = re.search(r"(?:^|//|@)([^/@:]+)(?::\d+)?[:/]+([^/:]+/[^/]+?)(?:\.git)?/?$", address)
    if not found:
        raise Stop(f"{address or 'this repo'} is no address on GitHub")
    return (found[1] + "/" if "." in found[1] else "") + found[2]   # a name without a dot stands for a host in the settings of ssh


def gh(folder, *words):
    return run(["gh", *words, "-R", on_github(folder)], folder)[1]


def checks_of(pull):
    """The checks of a pull request that did not end well, each with its state"""
    out, checks = [], pull.get("statusCheckRollup") or []
    state_of = lambda check: (check.get("conclusion") or check.get("state") or check.get("status") or "").upper()
    name_of = lambda check: (check.get("workflowName"), check.get("name") or check.get("context"))
    passed = {name_of(check) for check in checks if state_of(check) == "SUCCESS"}
    for check in checks:
        state = state_of(check)
        # A newer run of the same check often cancels the older one. A cancelled check that never passed proves nothing.
        if state not in ("SUCCESS", "NEUTRAL", "SKIPPED") and not (state == "CANCELLED" and name_of(check) in passed):
            out.append(f"{check.get('name') or check.get('context')} ({state.lower() or 'no answer'})")
    return out


def may_merge(folder, number):
    """Raises Stop when a pull request may not be merged. Gives back what GitHub says about it"""
    for _ in range(6):
        pull = json.loads(gh(folder, "pr", "view", number, "--json", "number,state,headRefOid,headRefName,title,baseRefName,author,isDraft,commits,mergeStateStatus,statusCheckRollup"))
        if pull["state"] != "OPEN" or pull["mergeStateStatus"] != "UNKNOWN":   # GitHub works it out when it is first asked
            break
        time.sleep(2)
    remote = the_remote(folder)
    main, now = server(folder, remote)
    head = pull["headRefOid"]
    if pull["state"] != "OPEN":
        raise Stop(f"it is {pull['state'].lower()}")
    if pull["baseRefName"] != main:
        raise Stop(f"it does not go to the main branch, {main}")
    if not is_here(folder, now):
        raise Stop("the main branch has moved on the server, so fetch first")
    git(folder, "fetch", "--quiet", remote, f"refs/pull/{pull['number']}/head")
    if not is_here(folder, head):
        raise Stop("its version could not be fetched")
    file = settings_in(folder, now)
    kinds = ["default", *{kind for kind, _, _ in notes(folder, head)} & set(file.kinds)]
    release = [s for s in map(file.of, kinds) if matches(pull["headRefName"], s["ship.release.branches"])]
    if not release:
        may_go_out(folder, head, now, "pull-request", [pull["title"]])
    elif any(s["ship.release.dedicated"] != "agent" for s in release):
        raise Stop("it is a release, and the person ships that", person=True)
    elif file.of()["ship.way"] != "pull-request":
        raise Stop("this repo pushes to its main branch, and nothing is merged")
    else:
        # GitHub names the same tool `app/<name>` as the author of a pull request, and `<name>[bot]` as the author of a commit.
        tool = lambda who: (who.get("login") or "").removeprefix("app/").removesuffix("[bot]")
        commits, count = pull["commits"], int(git(folder, "rev-list", "--count", f"{now}..{head}"))
        if not pull["author"].get("is_bot") or not tool(pull["author"]) or len(commits) != count or not count \
                or any(not c.get("authors") or any(tool(a) != tool(pull["author"]) for a in c["authors"]) for c in commits):
            raise Stop("it is a release, and somebody else than the release tool has work in it", person=True)
        if changes_settings(folder, head, now):
            raise Stop(f"it changes {FILE}, and that always needs the approval of the person", person=True)
        if pull["mergeStateStatus"] != "CLEAN":
            raise Stop(f"it is a release, and GitHub does not call it ready to merge ({pull['mergeStateStatus'].lower()})")
    if pull["isDraft"]:
        raise Stop("it is still a draft")
    bad = checks_of(pull)
    if bad:
        raise Stop(f"these checks did not end well: {', '.join(bad)}")
    if pull["mergeStateStatus"] not in ("CLEAN", "UNSTABLE", "HAS_HOOKS"):
        raise Stop(f"GitHub does not let it be merged now ({pull['mergeStateStatus'].lower()})")
    return pull


# ---- what is typed

def show(folder, kind):
    where, place, old, failed = None, None, None, None
    try:
        where, place, old = newest(folder)
        file = settings_in(folder, where) if where else Settings(None)
    except Stop as e:
        file, failed = Settings(None), " ".join(str(e).split())
    try:
        values, unknown = file.of(kind), None
    except Stop as e:
        values, unknown = DEFAULTS | CAREFUL | SLOW, f"{e}. Until the kind is right, the person reviews and ships"
    # There may be a file that says `phases`, and it was not seen. A folder without git, and a repo with nothing in it, have none.
    unseen = failed and any((above / ".git").exists() for above in (Path(folder).resolve(), *Path(folder).resolve().parents)) or not failed and not where and old != EMPTY and git(folder, "remote").strip()
    if unseen:
        values = values | SLOW
        file.wrong.append(f"whether this repo has a {FILE}, because its main branch could not be read. Until it can, the person starts each phase")
    place = place or ("this computer" if old else "this repo, which has no main branch yet")
    print(f"{FILE} on {place}" + (f", for work of the kind {kind}" if kind != "default" else "") if file.there else f"No {FILE} could be read here, so the defaults count: {failed}" if failed else f"No {FILE} on {place}, so the defaults count")
    if old:
        print(f"Not up to date, because the server did not answer. It counts as it was last fetched. The error: {old}")
    print("\n".join(f"{name} = {', '.join(v) or 'none' if isinstance(v, list) else v}" for name, v in values.items() if name != "when"))
    print("\n".join([f"{phase}.{field} = that of the session" for phase in ("build", "verify") for field in MODEL if f"{phase}.{field}" not in values]))
    print("\n".join(f"design.{field} = {file.design.get(field, 'the place in use, else docs/' + field + '.md')}" for field in FIELDS["design"]))
    for name, table in file.kinds.items():
        if name != "default":
            print(f"kind {name}: {table.get('when', 'no `when`')}")
    for line in [*file.wrong, *([unknown] if unknown else [])]:
        print(f"Not understood: {line}")
    try:
        across, tell = (file.workspace, []) if file.there else workspace(folder)   # a folder that is no git repo has it on the disk
    except Stop:   # git is damaged, and that stands in the first line already
        across, tell = None, []
    if across is not None:
        print("\n".join(f"workspace.{name} = {value}" for name, value in (WORKSPACE | across).items()))
    print("".join(line + "\n" for line in tell), end="")
    if {"default", kind} & file.careful:
        print("Because of that the person reviews and ships this work")


def note(folder, state, thread, kind, version):
    if not re.fullmatch(r"\w[\w-]*", thread or ""):
        raise Stop("--thread takes the name of the thread, in letters, digits and hyphens")
    code, commit = run(["git", "rev-parse", "--quiet", "--verify", "--end-of-options", version + "^{commit}"], folder, good=(0, 1, 128))
    if code:
        raise Stop(f"there is no commit {version}")
    where = newest(folder)[0]
    file = settings_in(folder, where) if where else Settings(None)
    if kind is None and len(file.kinds) > 1:
        raise Stop(f"{FILE} names kinds of work, so say with --kind which one the plan names: {', '.join(file.kinds)}")
    kind = kind or "default"
    file.of(kind)
    git(folder, "update-ref", f"{NOTES}/{thread}/{state}/{quote(kind, safe='').replace('.', '%2E')}/{commit}", commit)
    print(f"{commit} is noted as {state}, as work of the kind {kind}. The note covers all of this:")
    print(git(folder, "log", "--format=  %h %s", *([f"{where}..{commit}"] if where else [commit])) or "  nothing that the main branch does not have")


def ship(folder, what):
    if re.fullmatch(r"\d{1,6}", what):   # a commit has at least seven signs
        try:
            pull = may_merge(folder, what)
        except Stop as e:
            raise Stop(f"Not merged: {e}", e.person) from e
        how = json.loads(gh_repo(folder, "viewerDefaultMergeMethod"))["viewerDefaultMergeMethod"].lower()
        gh(folder, "pr", "merge", what, f"--{how}", "--match-head-commit", pull["headRefOid"])
        after = json.loads(gh(folder, "pr", "view", what, "--json", "state,mergeCommit"))
        if after["state"] != "MERGED":
            raise Stop(f"GitHub took the merge, and has not done it yet: the pull request is {after['state'].lower()}. Look again")
        print(f"Merged: pull request {what} in the version {pull['headRefOid']}, as {(after.get('mergeCommit') or {}).get('oid', 'an unnamed commit')}")
        return
    try:
        code, commit = run(["git", "rev-parse", "--quiet", "--verify", "--end-of-options", what + "^{commit}"], folder, good=(0, 1, 128))
        if code:
            raise Stop(f"there is no commit {what}")
        remote = the_remote(folder)
        if not remote:
            raise Stop("this repo has no server")
        main, now = server(folder, remote)
        if commit == now:
            raise Stop("the main branch stands there already")
        may_go_out(folder, commit, now, "push")
        if not contains(folder, commit, now):
            raise Stop("the main branch has work that this version does not have. Take it in, check it again, and have it approved again")
    except Stop as e:
        raise Stop(f"Not pushed: {e}", e.person) from e
    git(folder, "push", remote, f"{commit}:refs/heads/{main}", timeout=600)
    if server(folder, remote)[1] != commit:
        raise Stop("the push went out, and the server names another version. Look again")
    print(f"Pushed: {main} stands on {commit}")


def gh_repo(folder, field):
    return run(["gh", "repo", "view", on_github(folder), "--json", field], folder)[1]


def main(words):
    named = {}
    for name in ("--kind", "--thread"):
        for i, word in enumerate(words):
            if word == name and i + 1 < len(words):
                named[name] = words[i + 1]
                words = words[:i] + words[i + 2:]
                break
            if word.startswith(name + "="):
                named[name] = word.partition("=")[2]
                words = words[:i] + words[i + 1:]
                break
    does, rest = (words + [""])[0], words[1:]
    if does == "settings" and len(rest) < 2 and "--thread" not in named:
        show(rest[0] if rest else ".", named.get("--kind", "default"))
    elif does == "note" and len(rest) == 2 and rest[0] in ("approved", "verified"):
        note(".", rest[0], named.get("--thread"), named.get("--kind"), rest[1])
    elif does == "ship" and len(rest) == 1 and not named:
        ship(".", rest[0])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(f"{e}" + (". This is the person's own act: give them the command on a button" if e.person else ""))
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time. Look whether something went out")
