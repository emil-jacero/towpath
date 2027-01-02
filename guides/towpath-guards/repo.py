#!/usr/bin/env python3
"""What a repo says about Towpath in its file towpath.toml, and the way of finished work to its main branch.

  repo.py settings [--thread <name>] [--kind <name>] [<folder>]
                                                  the values that count, then each line that was not understood
  repo.py settings --file <path> [--kind <name>]  what a file would say, once it stands on the main branch
  repo.py settings --phase <idea|build|verify|ship> [--thread <name>] [--kind <name>] [<folder>]
                                                  opens a thread for a phase: what follows from the values, in sentences.
                                                  With no name it takes the only thread that is open. Idea needs none yet
  repo.py settings --phase setup [<folder>]       looks at a repo, or at a folder that holds several, before its settings are set
                                                  up: what counts, what the repo shows, and which settings are new
  repo.py start --name <name in words> [--thread <folder>] [<folder of the project>]
                                                  makes a thread: its folder, and the journal with its head
  repo.py override --thread <name> [--kind <name>] <field>=<value> ... | --drop <field>
                                                  what this thread wants to be different, or no longer wants
  repo.py allow --thread <name> [--kind <name>] <fingerprint> [<folder>]
                                                  the person's press on the card that the two above print
  repo.py close --thread <name>                   the thread is at its end, and so is what was pressed for it
  repo.py note approved|verified --thread <name> [--kind <name>] <commit>
                                                  notes that this version may go out, and lists what goes out with it
  repo.py ship <commit>                           pushes a noted version to the main branch
  repo.py ship <number>                           merges a pull request, in the version that is noted

Only the file on the main branch counts. No file, a mistake in it and an answer that is missing all end in the careful
way: the person ships. pre-push.py asks here too, so a push that the agent writes by itself is held to the same rules.

A thread can differ from the file. What it wants stands in its folder, in thread.toml. A value that is stricter than the
file counts at once. A looser one counts only once the person has pressed, and only their press writes that down, outside of
the thread folder. So a wish is never a permission.
"""
import contextlib
import fcntl
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import tomllib
import unicodedata
from pathlib import Path
from urllib.parse import quote, unquote

import forgejo

FILE, NOTES = "towpath.toml", "refs/towpath/notes"
# Where the values of a field stand in a row, they go from the careful one to the loose one: `looser` relies on that.
WHO, LIST, PLACE, NUMBER, WHERE = ("person", "agent"), "a list of texts", "a path in the repo", "a number from 1 on", "a place"
ASK = ["irreversible", "spending", "decided", "security", "breaking", "dependency"]   # a list: any of them, or none
SESSION = ("CLAUDE_CODE_SESSION_ID", "ANTIGRAVITY_ROOT_CONVERSATION_ID", "ANTIGRAVITY_CONVERSATION_ID")   # the first that is there names the session
MODEL = {"model": ("opus", "sonnet", "haiku", "fable", "session"), "effort": ("low", "medium", "high", "xhigh", "max", "session")}   # "session" names none, and takes the place of one that is named further out
FIELDS = {
    "<kind>": {"autonomy": ("phases", "gates", "design", "full"), "ask": ASK, "helpers": ("none", "checks", "build", "pieces"), "archive": ("ask", "yes", "no")},   # these stand in [default] or a kind of work itself
    "build": MODEL | {"openspec": ("none", "write", "approve"), "tests": ("separate", "first", "free")},
    "verify": MODEL | {"tests_and_docs": ("helper", "none")},
    "ship": {"review": ("guided", "approval", "automated"), "shipped_by": WHO, "way": ("pull-request", "push")},
    "ship.release": {"dedicated": WHO, "unified": WHO, "branches": LIST, "titles": LIST},
    "design": {"decisions": PLACE, "words": PLACE},
    "workspace": {"questions": ("main", "parts"), "at_once": NUMBER, "list": ("file", "issue", "store"), "place": WHERE},
}
# What a thread can have different from the file. [workspace] is not among it: it belongs to the folder that holds the repos.
ALL = {("" if table == "<kind>" else table + ".") + field: good for table, fields in FIELDS.items() if table != "workspace" for field, good in fields.items()}
WORKSPACE = {"questions": "main", "at_once": 2, "list": "file"}
PLACES = {"issue": (r"([\w.-]+(:\d+)?/)?[\w.-]+/[\w.-]+", "owner/repo, or host/owner/repo on a Forgejo"), "store": (r"\w[\w.-]*", "the name of a store")}
CAREFUL = {"ship.review": "guided", "ship.shipped_by": "person", "ship.release.dedicated": "person", "ship.release.unified": "person"}
DEFAULTS = {"autonomy": "gates", "ask": ASK, "helpers": "checks", "archive": "ask", "build.openspec": "none", "build.tests": "separate", "verify.tests_and_docs": "helper"} | CAREFUL | {"ship.way": "pull-request", "ship.release.branches": [], "ship.release.titles": []}
SLOW = {"autonomy": "phases", "ask": ASK}   # counts when one of the two, or what may have been meant as it, was not understood
WRONG = {"build.openspec": "approve"}   # what a value that was not understood counts as, where the default would take a yes away from the person
EMPTY = "the server does not say which branch is its main one, as when it is still empty"
NOT_A_KIND = ("idea", "build", "verify", "ship", "release")   # somebody forgot what stands before it


class Stop(Exception):
    """Why something does not go out. `person`: they can do it with a button; else there is something to put right first"""

    def __init__(self, why, person=False):
        super().__init__(why)
        self.person = person


# ---- the file

def holds_slow(value):
    """Whether somebody wrote `autonomy` or `ask` in this table or in one below it"""
    return isinstance(value, dict) and (any(field in value for field in SLOW) or any(map(holds_slow, value.values())))


def fits(good, value):
    """Whether a value is one that the field can have"""
    if isinstance(good, tuple):
        return isinstance(value, str) and value in good
    if isinstance(good, list):
        return isinstance(value, list) and all(isinstance(v, str) and v in good for v in value)
    if good is LIST:
        return isinstance(value, list) and all(isinstance(v, str) and v.strip() for v in value)
    if good is NUMBER:
        return type(value) is int and value > 0
    if good is WHERE:
        return isinstance(value, str) and bool(value.strip())
    return isinstance(value, str) and bool(value.strip()) and not value.startswith(("/", "~")) and ".." not in value.split("/")


def wanted(good):
    """The values that a field can have, in words"""
    names = [f'"{g}"' for g in good]
    return " or ".join(names) if isinstance(good, tuple) else "a list of " + ", ".join(names) if isinstance(good, list) else good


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
        # A field at the top, or one of SLOW in a table that is no kind of work: it may have been meant for all work.
        if any(not isinstance(table, dict) or (name not in self.kinds or name != "default" and "when" not in self.kinds[name]) and holds_slow(table) for name, table in data.items()):
            self.kinds["default"] = SLOW | self.kinds["default"]

    def mistake(self, where, why, careful=None):
        self.wrong.append(f"{where}: {why}")
        if careful:
            self.careful.add(careful)

    def kind(self, name, table):
        out, slow = {}, {}
        for field, value in table.items():
            if field in ("build", "verify", "ship"):
                slow = SLOW if holds_slow(value) else slow   # they count for a whole thread, and was not understood here
                out |= {f"{field}.{k}": v for k, v in self.fields(f"{name}.{field}", field, value, name if field == "ship" else None).items()}
            elif field in FIELDS["<kind>"]:
                out |= self.fields(name, "<kind>", {field: value}) or {field: (DEFAULTS | SLOW)[field]}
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
            elif fits(good, value):
                out[field] = value
            else:
                if f"{table}.{field}" in WRONG:
                    out[field] = WRONG[f"{table}.{field}"]
                self.mistake(f"{where}.{field}", f"{json.dumps(value, ensure_ascii=False, default=str)} is not " + wanted(good), careful)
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
        raise Stop(f"{os.path.basename(words[0])} {words[1]} failed: {(done.stderr or done.stdout).strip()}")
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
        tell = [f"Not up to date, because the server could not be asked: {old}"] if old else []
    else:
        path = os.path.join(folder, FILE)
        text = open(path, "rb").read() if os.path.isfile(path) else None
        file, tell = Settings(text), []
        if code and (file.design or file.careful or len(file.kinds) > 1 or file.kinds["default"]):
            tell.append(f"Only [workspace] counts in {path}, because the folder is no git repo. The rest belongs into each repo")
    return file.workspace, tell + [f"Not understood: {line}" for line in file.wrong if line.startswith(("workspace", "the whole file"))]


# ---- what one thread wants to be different

ROOT = Path(os.path.realpath(Path.home() / ".towpath"))
SAYS = {   # for the card: what a field is about, and what a value means to the person
    "autonomy": "How far the agent goes by itself", "ask": "What it always asks you", "build.openspec": "Your yes to each OpenSpec change", "ship.review": "Your look at the result", "ship.shipped_by": "Who brings it out", "ship.way": "How it goes out",
    "ship.release.dedicated": "Who makes a release", "ship.release.unified": "Who ships work that makes a release", "ship.release.branches": "Branch names that mark a release", "ship.release.titles": "Titles that mark a release",
    ("autonomy", "phases"): "you decide what a user notices, approve the plan and start each phase", ("autonomy", "gates"): "you decide what a user notices, and approve the plan",
    ("autonomy", "design"): "you decide the outline and approve a short plan, the agent decides the rest", ("autonomy", "full"): "the agent decides, and does not wait for your yes to the plan",
    ("build.openspec", "approve"): "you approve each change before it is built", ("build.openspec", "write"): "the changes are written, and nobody asks you", ("build.openspec", "none"): "no changes are written",
    ("ship.review", "guided"): "you go through the changes", ("ship.review", "approval"): "you read a summary and say yes", ("ship.review", "automated"): "nobody looks before it is out",
    ("ship.way", "push"): "straight to the main branch, where no checks are waited for", ("ship.way", "pull-request"): "by a pull request",
}


def in_words(value, nothing="not set"):
    return nothing if value is None else ", ".join(value) or "none" if isinstance(value, list) else value


def looser(name, before, now):
    """Whether the agent gets more freedom by a value than it had before"""
    good = ALL[name]
    if name == "ask":
        return bool(set(before) - set(now))
    if name == "ship.release.titles":
        return bool(set(before) - set(now))   # work with such a title went to the person
    if name == "ship.release.branches":
        return set(before) != set(now)   # one less is no release any more, and one more needs no review where the agent makes releases
    if name == "build.openspec":
        return before == "approve" != now   # whether changes are written at all gives nobody more freedom
    return name in SAYS and good.index(now) > good.index(before)


def main_folder(folder):
    """The main folder of the project, also from a worktree. Its name is that of the project among the threads"""
    with contextlib.suppress(Stop):
        inside = Path(git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir"))
        return inside.parent if inside.name == ".git" else Path(git(folder, "rev-parse", "--path-format=absolute", "--show-toplevel"))
    return Path(folder).resolve()


def replace(path, text):
    """Writes a file whole or not at all"""
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_name(f".{path.name}.{os.getpid()}")
    new.write_text(text)
    new.replace(path)


class Thread:
    """What a thread wants to be different from the file, and what the person allowed it. Broken files count as empty"""

    def __init__(self, folder, name):
        usual = ROOT / "threads" / main_folder(folder).name
        self.at = Path(os.path.realpath(Path(name).expanduser())) if "/" in (name or "").strip("./") else usual / (name or "")
        if not name or not re.fullmatch(r"\w[\w-]*", self.at.name) or ".." in Path(name).parts:
            raise Stop("--thread takes the name of the thread, in letters, digits and hyphens")
        self.wrong, self.short = [], self.at.name if self.at.parent == usual else str(self.at)
        self.file, self.record, self.id = self.at / "thread.toml", ROOT / "allowed" / self.at.parent.name / f"{self.at.name}.json", f"{self.at.parent.name}/{self.at.name}"
        if self.at.parent.parent != ROOT / "threads":   # in another place, two threads can have the same last names
            self.id = str(self.at)
            self.record = self.record.with_name(f"{self.at.name}.{hashlib.sha256(self.id.encode()).hexdigest()[:12]}.json")
        self.wants, self.allowed, self.pressed = self.wishes(), {}, []
        with contextlib.suppress(FileNotFoundError):
            try:
                record = json.loads(self.record.read_text())
                self.allowed = {kind: {name: value for name, value in values.items() if name in ALL and fits(ALL[name], value)} for kind, values in record["values"].items()}
                self.pressed = list(record["pressed"])
            except (ValueError, KeyError, TypeError, AttributeError, OSError) as e:
                if isinstance(e, FileNotFoundError):
                    raise
                self.wrong.append(f"what the person allowed this thread, because {self.record} cannot be read. It counts as not allowed")

    def wishes(self):
        try:
            data = tomllib.loads(self.file.read_text())
        except FileNotFoundError:
            return {}
        except (ValueError, OSError) as e:
            self.wrong.append(f"thread.toml of this thread, because it cannot be read: {e}. The values of the repo count")
            return {}
        flat, out = {}, {}

        def flatten(table, before):
            for name, value in table.items():
                if isinstance(value, dict):
                    flatten(value, f"{before}{name}.")
                else:
                    flat[before + name] = value
        flatten(data, "")
        for name, value in flat.items():
            if name in ALL and fits(ALL[name], value):
                out[name] = value
            else:
                self.wrong.append(f"{name} in thread.toml of this thread: " + (f"it is not {wanted(ALL[name])}" if name in ALL else "there is no such field") + ". The value of the repo counts")
        return out

    def over(self, base, kind):
        """The values of the repo for a kind of work with those of the thread laid over them, then what differs and counts, then what waits for the press"""
        values, counts, waits, allowed = dict(base), {}, {}, self.allowed.get(kind, {})
        for name, value in self.wants.items():
            if value == base.get(name):
                continue
            free = not looser(name, base.get(name), value) or name in allowed and not looser(name, allowed[name], value)
            (counts if free else waits)[name] = (base.get(name), value)
            if free:
                values[name] = value
            elif name in ("ask", "ship.release.titles"):   # what the thread adds to the list is more careful, and waits for nothing
                every = [*base[name], *value]
                values[name] = [v for v in ASK if v in every] if name == "ask" else list(dict.fromkeys(every))
        return values, counts, waits

    def save(self):
        lines = "".join(f"{name} = {json.dumps(value, ensure_ascii=False)}\n" for name, value in self.wants.items())
        replace(self.file, f"# What this thread wants to be different from {FILE} of its repo. `repo.py override` writes it.\n" + lines)

    def less(self, name, value=None):
        """Takes back what was allowed for a field, as far as the thread wants less now or something else. More needs a new press"""
        for allowed in self.allowed.values():
            if name in allowed and value is not None and not looser(name, allowed[name], value):
                allowed[name] = value
            elif name in allowed and (value is None or looser(name, value, allowed[name])):   # another list: neither less nor more
                del allowed[name]

    def save_record(self):
        if self.pressed:   # also when nothing of it counts any more: the thread keeps what was pressed
            replace(self.record, json.dumps({"thread": self.id, "values": self.allowed, "pressed": self.pressed}, indent=1, ensure_ascii=False) + "\n")
        elif self.record.exists():
            self.record.unlink()


def values_of(file, kind, thread=None):
    """The values that count for a kind of work, in a thread or without one"""
    base = file.of(kind) | {f"design.{field}": value for field, value in file.design.items()}
    return thread.over(base, kind)[0] if thread else base


def session():
    """What the agent that runs this is known by: the session of Claude Code, else the conversation of agy, for a helper of agy
    that of its main conversation"""
    return os.path.basename(next((v for name in SESSION if (v := os.environ.get(name))), ""))


def session_thread(folder, session_named=None):
    """The thread that a session worked on last in this project"""
    sessions = Path(os.environ.get("TOWPATH_SESSIONS") or ROOT / "sessions")
    name = os.path.basename(session_named or session())
    with contextlib.suppress(OSError, Stop):
        for line in reversed((sessions / name).read_text().splitlines() if name else []):
            at, _, project = line.partition("\t")
            if project == str(main_folder(folder)):
                return Thread(folder, at)
    return None


def note_session(folder, thread):
    """Notes for this session which thread it works on, and in which project. The newest stands last"""
    name = session()
    if name:
        path = Path(os.environ.get("TOWPATH_SESSIONS") or ROOT / "sessions") / name
        old = path.read_text().splitlines() if path.exists() else []
        new = f"{thread.at}\t{main_folder(folder)}"
        if old[-1:] != [new]:
            replace(path, "\n".join([line for line in old if line != new] + [new]) + "\n")


def fingerprint(cards):
    """Stands for what a press allows: for each thread its name, the kind of work, and each value with the one of the repo"""
    whole = [[name, kind, sorted([field, before, now] for field, (before, now) in waits.items())] for name, kind, waits in cards]
    return hashlib.sha256(json.dumps(whole, sort_keys=True).encode()).hexdigest()[:16]


def cell(name, value, before=None):
    gone = [v for v in before or [] if v not in value] if isinstance(value, list) else []
    means = SAYS.get((name, value)) if isinstance(value, str) else gone and f"no longer {in_words(gone)}"
    return f"`{in_words(value)}`" + (f": {means}" if means else "")


def table(waits):
    rows = [f"| {SAYS[name]} | {cell(name, before)} | {cell(name, now, before)} |" for name, (before, now) in waits.items()]
    return "\n".join(["| | The repo | This thread, after your press |", "| --- | --- | --- |", *rows])


def card(folder, thread, kind, waits, kinds):
    words = [str(Path(__file__).resolve()), "allow", "--thread", thread.short]
    words += (["--kind", kind] if kind != "default" else []) + [fingerprint([(thread.id, kind, waits)]), str(main_folder(folder))]
    short = "; ".join(f"{name} = {in_words(now)}" for name, (_, now) in waits.items())
    return "\n".join([   # the Inbox draws no table inside of a button
        table(waits), "", ":::run", f"Let the thread {thread.at.name} go further than the repo says",
        f"Allows {short}." + (f" It holds for {'work of the kind ' + kind if kind != 'default' else 'work that fits none of the kinds in ' + FILE}." if kinds else "") + " It ends with this thread. The repo and other threads stay as they are. To take it back, say so: that needs no press.", "",
        "```sh", shlex.join(words), "```", ":::"])


def hand():
    """How the person runs this by their own hand: by a button of the Inbox, or in a terminal. Else it raises Stop"""
    no = "this is the person's own hand. Send them the card that `repo.py settings --thread` prints, and go on with what counts without it"
    if os.environ.get("ANTIGRAVITY_CONVERSATION_ID"):   # in agy's sandbox the line of parents does not reach agy
        raise Stop(f"Not allowed: {no}")
    try:
        pid = "self"
        while pid not in ("0", "1"):
            process = Path("/proc") / pid
            status = dict(line.split(":\t", 1) for line in (process / "status").read_text().splitlines() if ":\t" in line)
            program = ""
            with contextlib.suppress(OSError):   # that of another user cannot be read
                program = os.readlink(process / "exe")
            if status["Name"].strip() in ("claude", "agy", "towpath-agy") or re.search(r"/claude(-code)?(/|$)|/(towpath-)?agy( \(deleted\))?$", program):
                raise Stop(f"Not allowed: {no}")
            pid = status["PPid"].strip()
        unit = Path("/proc/self/cgroup").read_text().strip().rsplit("/", 1)[-1]
    except (OSError, KeyError) as e:
        raise Stop(f"Not allowed: it cannot be seen here who runs this ({e})") from e
    if re.fullmatch(r"plannotator-\d+-ends-[0-9a-f-]+\.service", unit):
        return "button"
    if os.isatty(0) and not re.fullmatch(r"run-.*\.service", unit):   # systemd-run can make a terminal too, for anybody
        return "terminal"
    raise Stop(f"Not allowed: {no}")


@contextlib.contextmanager
def alone(folder, name):
    """The thread, while no other session changes what it wants or was allowed"""
    at = Thread(folder, name).at
    if not at.is_dir():
        raise Stop(f"there is no folder {at}. The thread needs one first")
    held = os.open(at, os.O_RDONLY)
    try:
        with contextlib.suppress(OSError):   # some file systems know no locks
            fcntl.flock(held, fcntl.LOCK_EX)
        yield Thread(folder, name)
    finally:
        os.close(held)


def override(folder, name, kind, pairs, drops):
    with alone(folder, name) as thread:
        change(thread, pairs, drops)
    note_session(folder, thread)
    show(folder, kind, thread)


def change(thread, pairs, drops):
    new = {}
    if thread.file.exists() and any("cannot be read" in line for line in thread.wrong if line.startswith("thread.toml")):
        raise Stop(f"{thread.file} cannot be read. Put it right, or take it away")
    if not pairs and not drops or not all("=" in pair for pair in pairs):
        raise Stop("override takes <field>=<value>, such as autonomy=design ask=spending,security, or --drop <field>")
    for field, value in [pair.split("=", 1) for pair in pairs] + [(field, None) for field in drops]:
        if field not in ALL:
            raise Stop(f"{field}: there is no such field. There is: {', '.join(ALL)}")
        good = ALL[field]
        if value is not None:
            new[field] = value if isinstance(good, tuple) or good is PLACE else [] if value in ("", "none") else [v.strip() for v in value.split(",")]
            if not fits(good, new[field]):
                raise Stop(f"{field}: {value} is not {wanted(good)}")
    if not thread.file.exists():   # what was pressed belongs to an earlier thread of this name
        thread.allowed, thread.pressed = {}, []
    for field in drops:
        thread.wants.pop(field, None)
        thread.less(field)
    for field, value in new.items():
        thread.wants[field] = value
        thread.less(field, value)
    thread.save_record()
    thread.save()


def allow(asked, seen):
    """The press of the person. `asked`: each thread of the card, as (folder of the project, thread, kind of work). All of them get it, or none"""
    by = hand()
    with contextlib.ExitStack() as held:   # always in the same order, so that two presses never wait for each other
        threads = [(held.enter_context(alone(folder, name)), folder, kind) for folder, name, kind in sorted(asked, key=lambda one: Thread(one[0], one[1]).id)]
        pressed(threads, seen, by)


def waiting(folder, thread, kind):
    """What a thread wants and only a press of the person gives it"""
    return thread.over(read(folder, kind)[1], kind)[2]


def pressed(threads, seen, by):
    cards = [(thread, kind, waiting(folder, thread, kind)) for thread, folder, kind in threads]
    if not all(waits for _, _, waits in cards):
        raise Stop(f"Not allowed: nothing of {'this thread' if len(cards) == 1 else 'one of these threads'} waits for a press. Its values have changed since the card was sent, or were allowed already, or the thread has ended")
    if fingerprint([(thread.id, kind, waits) for thread, kind, waits in cards]) != seen:
        raise Stop("Not allowed: the values have changed since the card was sent. Ask the agent for a new one")
    for thread, kind, waits in cards:
        thread.allowed.setdefault(kind, {}).update({field: now for field, (_, now) in waits.items()})
        thread.pressed.append({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "by": by, "kind": kind, "card": seen, "values": waits})
        thread.save_record()
        print(f"Allowed for the thread {thread.at.name}, until it ends:\n" + "\n".join(f"  {name} = {in_words(now)}   (the repo says {in_words(before)})" for name, (before, now) in waits.items()))


def close(folder, name):
    with alone(folder, name) as thread:
        had = [path for path in (thread.record, thread.file) if path.exists()]
        for path in had:
            saved = thread.at / "saved" / ("allowed.json" if path == thread.record else path.name)
            while saved.exists():   # the thread was opened again after its end
                saved = saved.with_name(f"{saved.stem}-again{saved.suffix}")
            replace(saved, path.read_text())
            path.unlink()
        print(f"The values of this thread have ended, and what the person allowed it too. They are kept in {thread.at / 'saved'}" if had else "This thread had no values of its own")


# ---- may this version go out

def notes(folder, commit):
    """The notes on a version, each as (kind, approved or verified, name of the note)"""
    out = []
    for ref in git(folder, "for-each-ref", "--format=%(refname)", f"--points-at={commit}", NOTES).split():
        *_, state, kind, _ = ref.removeprefix(NOTES + "/").split("/")
        out.append((unquote(kind), state, ref))
    return out


def threads_of(folder, noted):
    """The threads whose own values count for a version: those that noted it, else the one that this session works on"""
    names = sorted({ref.removeprefix(NOTES + "/").rsplit("/", 3)[0] for _, _, ref in noted})
    return [Thread(folder, "/" + unquote(name) if "/" in name else name) for name in names] or [session_thread(folder)]   # one of more parts is a path


def changes_settings(folder, commit, now):
    """Whether the version brings another settings file than it began with"""
    began = git(folder, "merge-base", "--all", now, commit).split()
    return any(entry(folder, b) != entry(folder, commit) for b in began)


def releases(values, titles):
    """Whether work with these titles makes a release that is the person's"""
    return values["ship.release.unified"] != "agent" and any(matches(t, values["ship.release.titles"]) for t in titles)


def may_go_out(folder, commit, now, way, titles=(), later=False):
    """Raises Stop when this version may not go to the main branch. `now` is what the server has there at this moment. `later`: the yes of the person is still to come, and only the rest is looked at"""
    if not is_here(folder, now):
        raise Stop("the main branch has moved on the server, so fetch first")
    file, noted = settings_in(folder, now), notes(folder, commit)
    kinds, threads = {kind for kind, _, _ in noted}, threads_of(folder, noted)
    # What no kind allows is the person's act. It is said before anything else, so that nobody notes a version for nothing.
    if all(values_of(file, k, t)["ship.shipped_by"] == "person" for k in file.kinds for t in threads):
        raise Stop("it goes to the main branch", person=True)
    if not noted:
        raise Stop("it goes to the main branch, and nobody has noted this version as approved")
    if len(kinds) > 1:
        raise Stop(f"this version is noted under two kinds of work. Take the wrong one away with git update-ref -d: {', '.join(ref for _, _, ref in noted)}")
    kind, states = kinds.pop(), {state for _, state, _ in noted}
    s, *others = [{name: value for name, value in values_of(file, kind, t).items() if name.startswith("ship.")} for t in threads]
    if any(other != s for other in others):
        raise Stop(f"this version is noted under two threads that ship in different ways. Take the wrong one away with git update-ref -d: {', '.join(ref for _, _, ref in noted)}")
    if s["ship.shipped_by"] != "agent":
        raise Stop("it goes to the main branch, and the person ships this kind of work", person=True)
    if s["ship.way"] != way:
        raise Stop("this repo merges pull requests, and nobody pushes to its main branch" if way == "push" else "this repo pushes to its main branch, and nothing is merged")
    if "approved" not in states and s["ship.review"] != "automated" and not later:
        raise Stop("this version is noted as verified, and the person has to approve it")
    if "approved" not in states and not later and changes_settings(folder, commit, now):
        raise Stop(f"it changes {FILE}, and that always needs the approval of the person")
    titles = [*titles, *git(folder, "log", "--format=%s", f"{now}..{commit}").splitlines()]
    if releases(s, titles):
        raise Stop("it makes a release, and the person ships that", person=True)


def may_tag(folder, commit, was, now):
    """Raises Stop when a tag may not go to the server. `was`: what the server has under its name"""
    if not is_here(folder, now):
        raise Stop("the main branch has moved on the server, so fetch first")
    if values_of(settings_in(folder, now), "default", session_thread(folder))["ship.release.dedicated"] != "agent":
        raise Stop("it changes a tag on the server, and a tag can be a release", person=True)
    if was.strip("0"):
        raise Stop("it changes a tag that the server has already", person=True)
    if not contains(folder, now, commit):
        raise Stop("the tag is on work that the main branch does not have")


def address_of(folder):
    """The address of the remote without a login that stands in it, or an empty text"""
    remote = the_remote(folder)
    return re.sub(r"^(https?://)[^/]*@", r"\1", run(["git", "config", "--get", f"remote.{remote}.url"], folder, good=(0, 1))[1]) if remote else ""


def forge_of(folder):
    """The repo of the remote as <host>/<owner>/<repo>, when it is on a Forgejo that this computer knows, else None"""
    try:
        there = forgejo.home(address_of(folder))
    except forgejo.Wrong as e:
        raise Stop(str(e)) from e
    return "/".join(there) if there else None


def repo_of(folder):
    """The repo of the remote, as gh and forgejo.py take it. gh by itself could choose another one, such as the original of a fork"""
    if there := forge_of(folder):
        return there
    address = address_of(folder)
    found = re.search(r"(?:^|//|@)([^/@:]+)(?::\d+)?[:/]+([^/:]+/[^/]+?)(?:\.git)?/?$", address)
    if not found:
        raise Stop(f"{address or 'this repo'} is no address on GitHub")
    return (found[1] + "/" if "." in found[1] else "") + found[2]   # a name without a dot stands for a host in the settings of ssh


def program(where):
    """The program that speaks to the server of a repo: gh, or for a Forgejo the one beside this, which takes the same words"""
    there = forgejo.place(where)
    try:
        return [os.path.abspath(forgejo.__file__)] if there and there[0] != "github.com" and there[0] in forgejo.logins() else ["gh"]
    except forgejo.Wrong as e:
        raise Stop(str(e)) from e


def stranger(where, folder):
    """What to do when nobody here knows the server of a repo. Empty when it is GitHub, a Forgejo with a login, or one that gh knows.
    `where`: the address of a remote, or <host>/<owner>/<repo>"""
    there = forgejo.place(where)
    if not there or there[0] in forgejo.GITHUB:
        return ""
    host, by_web = there[0], bool(re.match(r"https?://", where)) or "@" not in where and "://" not in where and where.count("/") == 2
    if not by_web and forgejo.names_of(host) & forgejo.GITHUB or program("/".join(there)) != ["gh"]:
        return ""
    try:
        run(["gh", "auth", "token", "--hostname", host], folder)   # it asks nobody, and what it prints goes nowhere
        return ""
    except (Stop, subprocess.TimeoutExpired):
        return f"No program here has a login for {host}. When that is a Forgejo, the person connects this computer to it once: `towpath login {host if by_web else '<the host of its page>'}`"


def ask_server(where, words, folder, address=None):
    """What the server of a repo answers. `address`: that of the remote, which can say more than `where`"""
    speaks = program(where)
    try:
        return run([*speaks, *words], folder, timeout=60 if speaks == ["gh"] else 180)[1]   # forgejo.py gives up by itself, and says what it knows then
    except Stop as e:
        raise Stop(f"{str(e).rstrip('.')}. {more}" if (more := stranger(address or where, folder)) else str(e)) from e


def gh(folder, *words):
    where = repo_of(folder)
    return ask_server(where, [*words, "-R", where], folder, None if forge_of(folder) else address_of(folder))


def name_of_server(folder):
    return (forge_of(folder) or "GitHub").split("/")[0]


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


def may_merge(folder, number, later=False):
    """Raises Stop when a pull request may not be merged. Gives back what its server says about it. `later` as in may_go_out"""
    server_name = name_of_server(folder)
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
    file, noted = settings_in(folder, now), notes(folder, head)
    kinds, threads = {"default", *{kind for kind, _, _ in noted} & set(file.kinds)}, threads_of(folder, noted)
    release = [s for s in (values_of(file, k, t) for k in kinds for t in threads) if matches(pull["headRefName"], s["ship.release.branches"])]
    if not release:
        may_go_out(folder, head, now, "pull-request", [pull["title"]], later)
    elif any(s["ship.release.dedicated"] != "agent" for s in release):
        raise Stop("it is a release, and the person ships that", person=True)
    elif any(values_of(file, "default", t)["ship.way"] != "pull-request" for t in threads):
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
            raise Stop(f"it is a release, and {server_name} does not call it ready to merge ({pull['mergeStateStatus'].lower()})")
    if pull["isDraft"]:
        raise Stop("it is still a draft")
    bad = checks_of(pull)
    if bad:
        raise Stop(f"these checks did not end well: {', '.join(bad)}")
    if pull["mergeStateStatus"] not in ("CLEAN", "UNSTABLE", "HAS_HOOKS"):
        raise Stop(f"{server_name} does not let it be merged now ({pull['mergeStateStatus'].lower()})")
    return pull


# ---- what is typed

def in_git(folder):
    return any((above / ".git").exists() for above in (Path(folder).resolve(), *Path(folder).resolve().parents))


def read(folder, kind):
    """The file, the values of the repo for a kind of work, and the lines that say where they come from"""
    where, place, old, failed = None, None, None, None
    try:
        where, place, old = newest(folder)
        file = settings_in(folder, where) if where else Settings(None)
    except Stop as e:
        file, failed = Settings(None), " ".join(str(e).split())
    try:
        values, unknown = values_of(file, kind), None
    except Stop as e:
        values, unknown = DEFAULTS | CAREFUL | SLOW, f"{e}. Until the kind is right, the person reviews and ships"
    # There may be a file that says `phases`, and it was not seen. A folder without git, and a repo with nothing in it, have none.
    unseen = failed and in_git(folder) or not failed and not where and old != EMPTY and git(folder, "remote").strip()
    if unseen:
        values = values | SLOW
        file.wrong.append(f"whether this repo has a {FILE}, because its main branch could not be read. Until it can, the person starts each phase")
    if unknown:
        file.wrong.append(unknown)
    place = place or ("this computer" if old else "this repo, which has no main branch yet")
    head = [f"{FILE} on {place}" + (f", for work of the kind {kind}" if kind != "default" else "") if file.there else f"This folder is no git repo. So the defaults count here, and of a {FILE} in it only [workspace]" if failed and not in_git(folder) else f"No {FILE} could be read here, so the defaults count: {failed}" if failed else f"No {FILE} on {place}, so the defaults count"]
    if old:
        head.append(f"Not up to date, because the server could not be asked. It counts as it was last fetched. The error: {old}")
    return file, values, head


def draft(path, kind):
    """The same for a file that is not on the main branch yet"""
    try:
        file = Settings(Path(path).read_bytes())
    except OSError as e:
        raise Stop(f"{path} cannot be read: {e.strerror}") from e
    more = ["As the file of this folder, which is no git repo, only its [workspace] would count"] if not in_git(".") else []
    return file, values_of(file, kind), [f"What {path} would say on the main branch" + (f", for work of the kind {kind}" if kind != "default" else "") + ". Now it does not count", *more]


def show(folder, kind, thread=None, path=None):
    file, base, head = draft(path, kind) if path else read(folder, kind)
    values, counts, waits = thread.over(base, kind) if thread else (base, {}, {})
    print("\n".join(head))
    print("\n".join(f"{name} = {in_words(v)}" for name, v in values.items() if name != "when" and v != "session" and not name.startswith("design.")))
    print("\n".join([f"{phase}.{field} = that of the session" for phase in ("build", "verify") for field in MODEL if values.get(f"{phase}.{field}", "session") == "session"]))
    print("\n".join(f"design.{field} = {values.get(f'design.{field}', 'the place in use, else docs/' + field + '.md')}" for field in FIELDS["design"]))
    for name, own in file.kinds.items():
        if name != "default":
            print(f"kind {name}: {own.get('when', 'no `when`')}")
    for phase, alone in (("build", ("none", "checks")), ("verify", ("none",))):   # where the session would do the phase itself
        named = [f"{phase}.{field}" for field in MODEL if values.get(f"{phase}.{field}", "session") != "session"]
        if named and values["helpers"] in alone:
            print(f"Helpers do {phase.capitalize()} all the same, because {' and '.join(named)} is set. The value `session` there changes that")
    for name, (before, now) in counts.items():
        print(f"Only in this thread: {name} = {in_words(now)}. The repo says: {in_words(before)}" + (". The person allowed it" if looser(name, before, now) else ""))
    for name, (before, now) in waits.items():
        print(f"Waits for the person's press: {name} = {in_words(now)}. Until then {in_words(values.get(name))} counts")
    for line in [*file.wrong, *(thread.wrong if thread else [])]:
        print(f"Not understood: {line}")
    try:
        across, tell = (file.workspace, []) if path or file.there and the_remote(folder) else workspace(folder)   # without a server it is read from the disk
    except Stop:   # git is damaged, and that stands in the first line already
        across, tell = None, []
    if across is not None:
        print("\n".join(f"workspace.{name} = {value}" for name, value in (WORKSPACE | across).items()))
    print("".join(line + "\n" for line in tell), end="")
    if {"default", kind} & file.careful and all(values[name] == value for name, value in CAREFUL.items()):   # the person can allow a thread more all the same
        print("Because of that the person reviews and ships this work")
    if line := about_server(folder):
        print(line)
    say_card(folder, thread, kind, waits, file)


def about_server(folder):
    """What an agent has to know about the server of this repo when it is not GitHub, or nothing"""
    try:
        if in_git(folder) and (there := forge_of(folder)):
            return f"This repo is on a Forgejo, {there.split('/')[0]}. Where a guide says `gh`, write {program(there)[0]}: it takes the same words"
        return in_git(folder) and stranger(address_of(folder), folder)
    except Stop as e:
        return f"Whether this repo is on a Forgejo is not known: {e}"


def say_card(folder, thread, kind, waits, file):
    if waits:
        print(f"The card for the press. Send all of it as it stands, the table too:\n\n{card(folder, thread, kind, waits, len(file.kinds) > 1)}")


# ---- a phase: what follows from the values, so that no guide has to say "where the settings say"

PHASES = ("idea", "build", "verify", "ship")
GUIDES = Path(__file__).resolve().parent.parent
LETTERS = {"ø": "o", "æ": "ae", "œ": "oe", "ß": "ss", "ł": "l", "đ": "d", "ð": "d", "þ": "th", "ı": "i"}   # those that are no plain letter with a mark
BEFORE = {"irreversible": "cannot be undone, or that others see", "spending": "costs money", "decided": "changes what they or the project decided",
          "security": "changes who gets access, or what is stored about people", "breaking": "breaks something that somebody uses today", "dependency": "brings in a library or a service"}


def kind_in_plan(thread):
    """The kind of work that plan.md names, or nothing"""
    plan = thread.at / "plan.md"
    found = re.search(r"^\*\*Kind of work:\*\*[ \t]*`?([\w-]+)", plan.read_text(), re.M) if plan.exists() else None
    return found and found[1]


def kind_of(folder, thread):
    """The kind of work for a command that names none: that of the plan, when the repo lists it. So a press is never for another kind than the one that counts"""
    found = kind_in_plan(thread)
    return found if found and found in read(folder, "default")[0].kinds else "default"


def open_threads(folder):
    """The threads of this project that are not closed"""
    at = ROOT / "threads" / main_folder(folder).name
    return [j.parent.name for j in sorted(at.glob("*/journal.md")) if not re.search(r"^\s*The thread is closed\.", j.read_text(errors="replace"), re.M)]


def elsewhere(name):
    """The folders of the projects that have a thread of this name, for a session that stands in another folder"""
    found = []
    for journal in sorted((ROOT / "threads").glob("*/*/journal.md")):
        if journal.parent.name == name and (at := re.search(r"^\*\*Project:\*\* *`?(.+?)`?(?: ·.*)?$", journal.read_text(errors="replace"), re.M)) and Path(at[1]).is_dir():
            found.append(at[1])
    return found


def the_model(values, phase):
    """With which model and effort a helper of a phase starts, in words"""
    named = [f"the {field} `{values[f'{phase}.{field}']}`" for field in MODEL if values.get(f"{phase}.{field}", "session") != "session"]
    return "with " + " and ".join(named) if named else "with no model named"


def who_settles(values):
    """Who says which side holds when two things contradict each other that the person said or approved"""
    far, theirs = values["autonomy"], "decided" in values["ask"]
    alone = "decide yourself which one holds, correct the plan, and name it in what the person reads"
    if far in ("phases", "gates") or far == "full" and theirs:
        return "A contradiction, which is two things that the person said or approved and that cannot both be kept: ask the person which one holds, and do not choose yourself"
    if far == "design" and theirs:
        return f"A contradiction between two things that the person said or approved: ask them when it is about the outline, which is for whom it is, what it does and what must never happen. In a detail, {alone}"
    return f"A contradiction between two things that the person said or approved: {alone}"


def asks_before(values, when):
    """The line about the critical decisions, or none"""
    return [f"{when} " + "; that ".join(BEFORE[name] for name in values["ask"])] if values["ask"] else []


def at_the_end(values, guide, name):
    return (f"At the end, tell the person to type `/towpath-{guide} {name}`, and stop" if values["autonomy"] == "phases"
            else f"At the end, open the guide `towpath-{guide}` with the Skill tool, with `{name}`, and go on without being asked")


def helped(values, phase, alone):
    """Whether a helper does the phase: `helpers` says it, or a model or an effort is named for it"""
    return values["helpers"] not in alone or the_model(values, phase) != "with no model named"


def holds_in_idea(values, name, own, there):
    """`own` are the fields that this thread has different from the repo, and `there` those that the file of the repo names"""
    far = values["autonomy"]
    yield {"design": "Ask the person only about the outline: for whom it is, what it does, and what must never happen. Decide the rest yourself", "full": "Ask nothing" + (", but for what the next line names" if values["ask"] else "") + ". Decide the rest yourself"}.get(
        far, "Ask the person everything that somebody who uses the result would notice. Decide the rest yourself")
    yield from asks_before(values, "Whatever else holds, ask the person before you decide on something that")
    yield {"full": "The plan is sent, and you go on without waiting. The message says that, and how they can stop you", "design": "Send a short plan, which names what it leaves to you. It waits for their approval, and nothing is built before it"}.get(
        far, "The plan waits for the person's approval, and nothing is built before it")
    if values["helpers"] == "pieces":
        yield f"A helper of the type `towpath-worker` makes each larger search, {the_model(values, 'build')}"
    who = {field: "this thread" if field in own else FILE if field in there else "the default" for field in ("autonomy", "ask")}
    yield (f"Your first message says how far you go by yourself: `autonomy` is `{far}` ({who['autonomy']}), which means: {SAYS[('autonomy', far)]}. "
           f"`ask` is {in_words(values['ask'])} ({who['ask']}): " + ("these decisions always come to them" if values["ask"] else "no kind of decision comes to them beyond that"))
    review = {"guided": "they get a summary, and documents where they are needed", "approval": "they get a summary", "automated": "nobody looks when the checks leave no fault" if values["ship.shipped_by"] == "agent" else "they get a summary"}[values["ship.review"]]   # who presses the button looks
    out = {"person": "the person brings it out with a button", "agent": "you bring it out"}[values["ship.shipped_by"]]
    yield f"For the plan, who reviews and who brings it out: {review}, and {out}, {'by a pull request' if values['ship.way'] == 'pull-request' else 'by a push to the main branch'}"
    yield at_the_end(values, "build", name)


def where_it_opens(values, folder):
    """The line that says in which repo the draft opens, and with which program, so that nobody weighs that. None where it cannot be said"""
    if values["ship.way"] == "pull-request":
        with contextlib.suppress(Stop):
            if in_git(folder) and the_remote(folder) and not stranger(address_of(folder), folder):
                yield f"The draft opens in the repo {repo_of(folder)}, with `{program(repo_of(folder))[0]}`. That is settled, also where `git remote -v` shows another address, such as a folder"


def holds_in_build(values, thread):
    yield ("You build, piece by piece" if not helped(values, "build", ("none", "checks"))
           else f"A helper of the type `towpath-worker` builds each piece, one after the other, {the_model(values, 'build')}" if values["helpers"] == "pieces"
           else f"One helper of the type `towpath-worker` builds all pieces, {the_model(values, 'build')}")
    yield ("Write the tests as you see fit" if values["build.tests"] == "free"
           else "Another helper of the type `towpath-worker` writes the tests of each piece before its code, as `tests.md` says" if values["build.tests"] == "separate" and values["helpers"] != "none"
           else "Whoever builds writes the tests of each piece before its code, as `tests.md` says")
    yield "The plan turns out wrong: " + {"design": "ask the person when the outline changes, which is for whom it is, what it does and what must never happen. Else decide, correct the plan, and say so"
                                          + ("" if "decided" in values["ask"] else ". Only for a contradiction, the next line counts"), "full": "decide, correct the plan, and say so"}.get(
        values["autonomy"], "ask the person when they would get something else than they approved")
    yield who_settles(values)
    yield from asks_before(values, "Whatever else holds, ask the person before you decide on something that")
    yield ("Bring the branch to the server after each piece, with a draft pull request from the first piece on" if values["ship.way"] == "pull-request"
           else "There is no pull request, and nothing goes to the server. Commit each piece")
    yield at_the_end(values, "verify", thread.short)


def holds_in_verify(values, thread):
    named = any(values.get(f"verify.{field}", "session") != "session" for field in MODEL)
    checks = ["`rules.md`", "`use.md`"] + ["`tests-and-docs.md`"] * (values["verify.tests_and_docs"] != "none")
    yield (f"Do the checks yourself, one after the other: {', '.join(checks)}. The report begins with: \"Nobody looked with fresh eyes.\"" if values["helpers"] == "none" and not named
           else f"Start a helper of the type `towpath-worker` for each check, {the_model(values, 'verify')}: {', '.join(checks)}")
    yield (f"A helper of the type `towpath-worker` makes the repairs, {the_model(values, 'build')}" if helped(values, "build", ("none", "checks"))
           else "You make the repairs yourself")
    yield who_settles(values)
    yield "Commit each repair, and push the branch to the server after each repair" if values["ship.way"] == "pull-request" else "Commit each repair, and bring nothing to the server"
    yield from asks_before(values, "Ask the person before a repair that")
    yield at_the_end(values, "ship", thread.short)


def holds_in_ship(values, thread):
    yield {"guided": "Make the documents of the review. They go to the person with the summary", "approval": "Make no documents. The summary goes to the person alone",
           "automated": "Nobody has to look at the result, when all is true that `by-yourself.md` asks for. Read that page first"}["approval" if values["ship.review"] == "automated" and values["ship.shipped_by"] == "person" else values["ship.review"]]
    yield ("There is no second agent. The summary says: \"Nobody else looked.\"" if not helped(values, "verify", ("none",))
           else "There is no second agent, because there are no documents. The summary says who checked the work in Verify" if values["ship.review"] != "guided"
           else f"A second agent looks, of the type `towpath-worker`, {the_model(values, 'verify')}" + (". So it has the model of your own session: name that one in the summary" if the_model(values, "verify") == "with no model named" else ""))
    yield who_settles(values)
    yield ("The person brings the work out, with the button that `message.py` adds. You bring nothing out: no merge, and no push to the main branch" if values["ship.shipped_by"] == "person"
           else "The work is yours to bring out: you bring it out after their yes" + (", or at once where nobody has to look" if values["ship.review"] == "automated" else "") + ", as `by-yourself.md` says"
           + (f". A commit or a pull request with a title such as {in_words(values['ship.release.titles'])} makes a release, and that is the person's: `message.py` adds the button then" if values["ship.release.titles"] and values["ship.release.unified"] != "agent" else ""))
    yield "The work goes out by the pull request" if values["ship.way"] == "pull-request" else "There is no pull request: the commits go to the main branch themselves. Until then push nothing"
    yield "A repair that would change what the person gets: " + {"design": "ask them first when the outline changes, which is for whom it is, what it does and what must never happen. Else decide yourself, correct the plan, and say so in the summary",
        "full": "decide yourself, correct the plan, and say so in the summary"}.get(values["autonomy"], "ask them first") + ". When you cannot repair a fault, ask"
    yield "Decisions are kept in {}, and words in {}".format(*(values.get(f"design.{field}", f"the place in use, else docs/{field}.md") for field in FIELDS["design"]))
    if values["autonomy"] in ("design", "full"):
        yield "The summary names the choices of yours that somebody would notice, and where to change each"
    yield {"ask": "The card of the end: send it after their yes. `--archive ask`", "yes": "At the end the conversation is archived without a question, so send no card. `--archive yes`",
           "no": "At the end the conversation stays, so send no card. `--archive no`"}[values["archive"]]


def asked_of_towpath(what):
    """What `towpath check` says: with --short, that a tool has moved away from the version that Towpath was tried with, and with --newer, that there is a newer Towpath"""
    if not shutil.which("towpath"):
        return []
    with contextlib.suppress(OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return [line for line in subprocess.run(["towpath", "check", what], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=20).stdout.splitlines() if line.strip()]
    return []


def open_also(pages):
    """Names the pages that are needed here: each with why, and whether it is"""
    if wanted := [f"- {GUIDES / there}: {why}" for there, why, needed in pages if needed]:
        print("\nOpen also:\n" + "\n".join(wanted))


def tell_the_person(lines):
    if lines:
        print("\nTell the person:\n" + "\n".join(f"- {line}" for line in lines))


def open_phase(folder, phase, name, kind):
    if phase not in PHASES:
        raise Stop(f"--phase takes {' or '.join(PHASES)}, or setup, and not {phase!r}")
    alone, new = name is None, name is None and phase == "idea"
    if alone and not new:
        there = open_threads(folder)
        if not there:
            raise Stop("This project has no open thread, so there is nothing to do here. Say so in one line, and that `/towpath-idea` starts one. Make no folder, and change nothing")
        if len(there) > 1:
            raise Stop(f"This project has {len(there)} open threads: {', '.join(there)}. Ask the person which one they mean, and run this again with --thread")
        name = there[0]
    thread = None if new else Thread(folder, name)
    if thread and not thread.at.is_dir():
        if there := elsewhere(name):
            raise Stop(f"the thread {name} belongs to another folder than this one: {' or '.join(there)}. "
                       + ("Go there with `cd`, and run this again. All else of this thread is done there too" if len(there) == 1 else "Ask the person which one they mean"))
        raise Stop(f"there is no folder {thread.at}. The open threads of this project: {', '.join(open_threads(folder)) or 'none'}")
    if thread:
        note_session(folder, thread)
    pick = {}   # the kinds that Idea has to choose from
    if kind is None:
        kind, kinds = "default", read(folder, "default")[0].kinds
        if len(kinds) > 1:
            kind = thread and kind_in_plan(thread)
            if kind not in kinds and phase == "idea":
                kind, pick = "default", kinds
            elif kind not in kinds:
                raise Stop(f"this repo lists kinds of work, and plan.md names none of them after `**Kind of work:**`. Say with --kind which one this is: {', '.join(kinds)}")
    file, base, head = read(folder, kind)
    values, counts, waits = thread.over(base, kind) if thread else (base, {}, {})
    journal = (thread.at / "journal.md").read_text() if thread and (thread.at / "journal.md").exists() else ""
    if new:
        print(f"This is for a new thread. It is made with `{Path(__file__).resolve()} start --name \"<its name in words>\"`.")
        if there := open_threads(folder):
            print(f"These threads of the project are open: {', '.join(there)}.")
    else:
        print(("This is the only open thread of the project. " if alone else "") + f"The folder of the thread is {thread.at}. Read `journal.md` in it from the top, then `plan.md`." if (thread.at / "plan.md").exists() or phase != "idea" else f"The folder of the thread is {thread.at}. Read `journal.md` in it from the top. There is no plan yet.")
    print(f"\nWhat holds in {phase.capitalize()}:")
    lines = list(holds_in_idea(values, thread.short if thread else "<thread>", counts, {**file.kinds["default"], **file.kinds.get(kind, {})}) if phase == "idea" else {"build": holds_in_build, "verify": holds_in_verify, "ship": holds_in_ship}[phase](values, thread))
    if phase == "build":
        lines[-1:-1] = where_it_opens(values, folder)
    if pick:
        lines.append("This repo lists kinds of work: " + "; ".join(f"`{name}`" + (f", when {own['when']}" if "when" in own else ", when no other fits") for name, own in sorted(pick.items(), key=lambda kind: kind[0] == "default"))
                     + ". Write the right one into the plan, after `**Kind of work:**`, and run this again with `--kind` as soon as you know it")
    print("\n".join(f"- {line}." if line[-1] not in '."' else f"- {line}" for line in lines))
    open_also([
        ("towpath-forms/parts.md", "this thread is a part of a larger work, and there some things are done in another way", "**Part of:**" in journal.split("\n## ")[0] or thread and (thread.at / "part-of.md").exists()),
        ("towpath-forms/agy.md", "some things have another name in Antigravity", any(os.environ.get(name) for name in SESSION[1:])),
        ("towpath-forms/openspec.md", "this repo writes its changes down with OpenSpec", values["build.openspec"] != "none"),
        ("towpath-build/with-a-helper.md", "a helper builds, and you talk with the person", phase == "build" and helped(values, "build", ("none", "checks"))),
        ("towpath-ship/by-yourself.md", "a part of bringing it out is yours", phase == "ship" and values["ship.shipped_by"] == "agent")])
    tell_the_person([line for line in head if line.startswith("Not up to date")] + [f"Not understood in {FILE}: {line}" for line in [*file.wrong, *(thread.wrong if thread else [])]] + asked_of_towpath("--short"))
    if line := about_server(folder):
        print(f"\n{line}")
    say_card(folder, thread, kind, waits, file)
    if thread:
        join_the_inbox()


# ---- the settings of a repo: what the guide of Setup has to know before it asks

RELEASES = r"release-please-config\.json|\.release-please-manifest\.json|\.releaserc(\..+)?|release\.config\..+|\.changeset|\.goreleaser\.ya?ml|cliff\.toml"
HALF_WAY = "towpath-settings"   # the branch that the guide of Setup makes


def repos_below(folder):
    """The names of the git repos directly below a folder. A worktree or a submodule is none, when its repo is this folder or a neighbour"""
    here, found = Path(folder).resolve(), []
    for at in sorted(here.iterdir()):
        mark = at / ".git"
        if at.is_symlink() or not mark.exists():
            continue
        if mark.is_file():
            there = re.search(r"^gitdir: (.+)$", mark.read_text(errors="replace"), re.M)
            if there and (at / there[1].strip()).resolve().is_relative_to(here):
                continue
        found.append(at.name)
    return found


def by_pull_request(line):
    """Whether a commit of the main branch came by a pull request. `line`: its id and those of its parents, a tab, and its title"""
    commits, title = line.split("\t", 1)
    return len(commits.split()) > 2 and title.startswith(("Merge pull request ", "Merge branch ")) or bool(re.search(r" \(#\d+\)$", title))


def signs(folder, version):
    """What the main branch of a repo shows about how work is done there"""
    came = git(folder, "log", "--first-parent", "-50", "--format=%H %P%x09%s", version).split("\n")
    yield f"{sum(map(by_pull_request, came))} of the last {len(came)} commits on the main branch came by a pull request"
    files = git(folder, "ls-tree", "-r", "--full-tree", "--name-only", version).splitlines()
    tops = {file.split("/")[0] for file in files}
    tools = sorted(name for name in tops if re.fullmatch(RELEASES, name))
    tag = run(["git", "describe", "--tags", "--abbrev=0", version], folder, good=(0, 128))[1] or git(folder, "for-each-ref", "--sort=-creatordate", "--count=1", "--format=%(refname:short)", "refs/tags")
    yield "Releases: " + "; ".join([f"the files {', '.join(tools)}"] * bool(tools) + [f"the newest tag is {tag}"] * bool(tag)) if tools or tag else "There is no sign of releases"
    places = {"decisions": set(), "words": set()}
    for file in files:
        *folders, name = file.split("/")
        for i, part in enumerate(folders):
            if part.casefold() in ("decisions", "adr", "adrs"):
                places["decisions"].add("/".join(folders[:i + 1]) + "/")
                break
        if found := re.fullmatch(r"(decisions|adrs?)|(glossary|words|context)", name.casefold().removesuffix(".md")) if name.casefold().endswith(".md") else None:
            places["decisions" if found[1] else "words"].add(file)
    for what, there in places.items():
        if there:
            yield f"Places of {what}: {', '.join(sorted(there))}"
    if not any(places.values()):
        yield "There is no place for decisions or words"
    if "openspec" in tops:
        yield (f"There is a folder openspec/. Its last commit is of {git(folder, 'log', '-1', '--format=%as', version, '--', ':(top)openspec')}, and this computer has "
               + ("the program `openspec`" if shutil.which("openspec") else "no program `openspec`"))
    if "i2c.yaml" in tops:
        yield "There is an i2c.yaml, which belongs to Idea to Code"
    there = [name for name in git(folder, "for-each-ref", "--format=%(refname:short)", "refs/heads", "refs/remotes").splitlines() if name == HALF_WAY or name.endswith("/" + HALF_WAY)]
    of = lambda at: run(["git", "rev-parse", "--verify", "--quiet", f"{at}:{FILE}"], folder, good=(0, 1, 128))[1]
    there = [name for name in there if not of(name) or of(name) != of(version)]   # one that says what counts already is at its end
    if there:
        yield f"A setup was left half way: the branch {' and '.join(there)} is there. Go on with it, and with its pull request and its conversation, and begin no second one"


def the_way_out(folder, version, pushes):
    """How the file of Setup gets to the main branch of this repo. `pushes`: the repo says so itself, in the file that it has"""
    if not the_remote(folder):
        return "on this computer, because the repo has no server"
    address = address_of(folder)
    titles = git(folder, "log", "--first-parent", "-50", "--format=%H %P%x09%s", version).split("\n")
    if pushes or len(titles) >= 5 and not any(by_pull_request(line) for line in titles):
        return "by a push to the main branch, because work goes there without pull requests"
    try:
        if stranger(address, folder):
            return f"by a push to the main branch, because no program here has a login for its server, {address}"
        return f"by a pull request, with `{program(repo_of(folder))[0]}`, in the repo {repo_of(folder)}"
    except Stop:   # an address such as a folder or a share
        return f"by a push to the main branch, because its server, {address}, has no pull requests"


def rows_of_settings():
    """The list of settings: [the cell of the field, its values, what it changes, the newest day]"""
    rows = re.findall(r"^\| (`.+?) \| (.*?) \| (.*) \| (\d{4}-\d\d-\d\d.*?) \|$", (GUIDES / "towpath-setup/settings.md").read_text(), re.M)
    return [[field, values, changes, max(re.findall(r"\d{4}-\d\d-\d\d", since))] for field, values, changes, since in rows]


def said_by(name, value, there):
    return f"`{name}` is {in_words(value, 'not set')} ({f'it stands in {FILE}' if there else 'the default'})"


def look_for_setup(folder):
    """Prints all that can be looked up before the person is asked. Changes nothing"""
    below, git_here = repos_below(folder), in_git(folder)
    several = below if len(below) > 1 else []
    if not git_here and not several:
        raise Stop(f"This folder is no git repo. The only one in it is {Path(folder).resolve() / below[0]}: go there, and run this again" if below
                   else "This folder is no git repo, and holds none. A setup is for a repo, or for the folder that holds several repos. Ask the person which one they mean")
    version, text, tell, made = None, None, [], None
    file, _, head = read(folder, "default")
    tell += [line for line in head if line.startswith("Not up to date") or line.startswith("No ") and "could be read here" in line]
    if git_here:
        with contextlib.suppress(Stop):
            version = newest(folder)[0]
        version = version or run(["git", "rev-parse", "--verify", "--quiet", "HEAD^{commit}"], folder, good=(0, 1, 128))[1] or None
        if version and entry(folder, version):
            text = git(folder, "cat-file", "-p", f"{version}:{FILE}")
            made = git(folder, "log", "--diff-filter=A", "--format=%as", version, "--", f":(top){FILE}").splitlines()
    if several:
        across, words = workspace(folder)
        on_disk = Path(folder) / FILE
        if text is None and on_disk.is_file():
            text, made = on_disk.read_text(errors="replace"), [time.strftime("%Y-%m-%d", time.localtime(on_disk.stat().st_mtime))]
        tell += [line for line in words if line not in tell and not line.startswith("Not up to date")]
        print(f"This folder holds several repos: {', '.join(several)}")
        print("\nWhat counts now:\n" + "\n".join(f"- {said_by('workspace.' + name, value, name in (across or {}))}" for name, value in (WORKSPACE | {"place": None} | (across or {})).items()))
    else:
        unseen = next((line for line in file.wrong if line.startswith(f"whether this repo has a {FILE}")), None)
        print(f"Whether this repo has a {FILE} is not known. Write none until it is: a second file could take the place of the first" if unseen else "This repo has no commit yet" if not version else f"This repo has a {FILE} on its main branch" if text is not None else f"This repo has no {FILE}")
        values, own = values_of(file, "default"), file.kinds["default"]
        first = ["autonomy", "ask", "ship.review", "ship.shipped_by"]
        lines = [said_by(name, values[name], name in own) for name in first + [name for name in own if name not in first and name in values]]
        lines += [said_by(f"design.{name}", value, True) for name, value in file.design.items()]
        lines += [f"`{name}`, a kind of work of its own, when {its.get('when', 'nothing says when')}: {', '.join(f'`{field}` is {in_words(value)}' for field, value in its.items() if field != 'when') or 'nothing is different'}" for name, its in file.kinds.items() if name != "default"]
        print("\nWhat counts now:\n" + "\n".join(f"- {line}" for line in lines))
        if version:
            print("\nWhat this repo shows:\n" + "\n".join(f"- {line}" for line in signs(folder, version)))
    if version:
        print(f"\nThe file goes out {the_way_out(folder, version, file.kinds['default'].get('ship.way') == 'push')}.")
    rows = rows_of_settings()
    if text is not None:
        known = re.search(r"knew the settings up to (\d{4}-\d\d-\d\d)", text)
        day = known[1] if known else (made or ["2026-12-22"])[-1]
        there = {f"workspace.{name}" for name in file.workspace or {}} | {f"design.{name}" for name in file.design} | set(file.kinds["default"])
        if several:
            there |= {f"workspace.{name}" for name in across or {}}
        new = [row for row in rows if row[0].startswith("`workspace.") == bool(several) and (row[3] > day or not known and row[3] == day) and not set(re.findall(r"`([\w.]+)`", row[0])) <= there]
        print(f"\nNew since {day}:\n" + "\n".join(f"- {field}: {values}. {changes}" for field, values, changes, _ in new) if new else f"\nNothing is new since {day}.")
    print(f"\nThe day for the comment of the file: {max(row[3] for row in rows)}")
    tops = git(folder, "ls-tree", "--full-tree", "--name-only", version).splitlines() if version else []
    open_also([("towpath-setup/a-file-is-there.md", f"there is a {FILE} already", text is not None),
               ("towpath-setup/several-repos.md", "this folder holds several repos", several),
               ("towpath-setup/openspec-or-i2c.md", "the repo has a folder openspec/ or an i2c.yaml", {"openspec", "i2c.yaml"} & set(tops)),
               ("towpath-forms/agy.md", "some things have another name in Antigravity", any(os.environ.get(name) for name in SESSION[1:]))])
    if not several or text is not None and version:
        tell += [f"Not understood in {FILE}: {line}" for line in file.wrong if not several or f"Not understood: {line}" not in tell]
    tell_the_person(tell + asked_of_towpath("--short") + asked_of_towpath("--newer"))
    if line := about_server(folder):
        print(f"\n{line}")


def begin(folder, name, short):
    """Makes the folder of a new thread, and its journal with the head. No agent types what programs look for"""
    name = " ".join(name.split())
    if not re.search(r"[^\W_]", name):
        raise Stop("--name takes the name of the thread in words, such as \"Swap a booking\"")
    plain = "".join(c for c in unicodedata.normalize("NFKD", name.lower().translate(str.maketrans(LETTERS))) if not unicodedata.combining(c))
    if short == "":
        raise Stop("--thread takes the name of the folder, in letters, digits and hyphens")
    short = short or re.sub(r"[^a-z0-9]+", "-", plain).strip("-")
    if not short:
        raise Stop(f"no folder can be made of the name {name!r}. Give one with --thread, in small letters, digits and hyphens")
    thread, project = Thread(folder, short), main_folder(folder)
    if thread.at.exists():
        how = "closed" if (thread.at / "journal.md").exists() and short not in open_threads(folder) else "open"
        raise Stop(f"there is a thread {short} already, and it is {how}: {thread.at}. Nothing was written into it. Ask the person for another name, or go on with that thread")
    replace(thread.at / "journal.md", f"# {name}\n\n**Name:** {name}\n**Project:** {project} · **Branch:** none yet · **Pull request:** none yet · **Messages:** none yet\n"
            "**Next:** Idea: write the idea below in the words of the person, look at the project, then the first questions\n\n## Idea\n")
    print(f"The thread is made: {thread.at}\n")
    open_phase(folder, "idea", short if "/" not in short else str(thread.at), None)
    with contextlib.suppress(OSError, subprocess.SubprocessError, UnicodeDecodeError):
        said = subprocess.run([sys.executable, str(Path(__file__).with_name("archive.py")), "--waiting"], cwd=folder, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120)
        if words := (said.stdout + said.stderr).strip():
            print(f"\nAbout threads that are finished:\n{words}")


def note(folder, state, thread, kind, version):
    thread = Thread(folder, thread)
    if not thread.at.is_dir():
        raise Stop(f"there is no folder {thread.at}, so nobody knows what counts for this thread. A thread in another place is named by its path")
    code, commit = run(["git", "rev-parse", "--quiet", "--verify", "--end-of-options", version + "^{commit}"], folder, good=(0, 1, 128))
    if code:
        raise Stop(f"there is no commit {version}")
    where = newest(folder)[0]
    file = settings_in(folder, where) if where else Settings(None)
    if kind is None and len(file.kinds) > 1:
        raise Stop(f"{FILE} names kinds of work, so say with --kind which one the plan names: {', '.join(file.kinds)}")
    kind = kind or "default"
    file.of(kind)
    in_ref = lambda text: quote(text, safe="/").replace(".", "%2E")
    git(folder, "update-ref", f"{NOTES}/{in_ref(thread.short.strip('/'))}/{state}/{in_ref(kind).replace('/', '%2F')}/{commit}", commit)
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
            raise Stop(f"{name_of_server(folder)} took the merge, and has not done it yet: the pull request is {after['state'].lower()}. Look again")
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
    where = repo_of(folder)
    return ask_server(where, ["repo", "view", where, "--json", field], folder, None if forge_of(folder) else address_of(folder))


def join_the_inbox():
    """Lets the person's replies start a turn in an agy that runs in a terminal. Each start of agy needs this once. The result of
    a message asks agy for it, but only when it sent that as a tool, and not with `plannotator inbox call`. So it is done here."""
    of = os.environ.get
    here = of("ANTIGRAVITY_CONVERSATION_ID")
    if not here or not of("ANTIGRAVITY_LS_ADDRESS") or here != of("ANTIGRAVITY_ROOT_CONVERSATION_ID", here):   # no agy, or a helper of one
        return
    if of("PLANNOTATOR_ANTIGRAVITY_SESSION") or not shutil.which("plannotator"):   # Plannotator holds this one itself, or is not here
        return
    try:
        if subprocess.run(["plannotator", "inbox", "antigravity"], capture_output=True, stdin=subprocess.DEVNULL, timeout=20).returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    print("\nThe Inbox cannot wake this session yet. Run `plannotator inbox antigravity` outside the sandbox, or the person's replies do not start a turn here.")


def main(words):
    named, drops, rest = {}, [], []
    words = list(words)
    while words:
        word = words.pop(0)
        name, is_there, value = word.partition("=")
        if name not in ("--kind", "--thread", "--drop", "--file", "--phase", "--name") or not is_there and not words:
            if word in ("--kind", "--thread", "--drop", "--file", "--phase", "--name"):
                sys.exit(f"{word} needs a value")
            rest.append(word)
            continue
        value = value if is_there else words.pop(0)
        if name == "--drop":
            drops.append(value)
        else:
            named[name] = value
    (does, *rest), kind, name = rest or [""], named.get("--kind", "default"), named.get("--thread")
    if "--phase" in named:
        if does != "settings" or len(rest) > 1 or drops or "--file" in named:
            raise Stop(f"--phase goes with `settings` alone, and takes {' or '.join(PHASES)}, or setup. --file does not go with it")
        if named["--phase"] != "setup":
            open_phase(rest[0] if rest else ".", named["--phase"], name, named.get("--kind"))
        elif set(named) != {"--phase"}:
            raise Stop(f"{' and '.join(sorted(set(named) - {'--phase'}))} does not go with --phase setup, which looks at a whole repo")
        else:
            look_for_setup(rest[0] if rest else ".")
    elif "--name" in named:
        if does != "start" or len(rest) > 1 or drops or set(named) - {"--name", "--thread"}:
            sys.exit(__doc__)
        if not rest and not in_git(".") and len(only := repos_below(".")) == 1:   # a session often stands one folder above, and its thread would lie under the wrong project, without its settings
            raise Stop(f"this folder is no repo, and there is one repo in it. Nothing was made yet. Run `cd {shlex.quote(str(Path(only[0]).resolve()))}`, then the same command, and stay in that folder for the other commands of Towpath. "
                       "Only when the work is about this folder itself, add ` .` at the end of the command")
        begin(rest[0] if rest else ".", named["--name"], name)
    elif "--file" in named:
        if does != "settings" or rest or drops or "--thread" in named:
            sys.exit(__doc__)
        if not named["--file"]:
            raise Stop("--file needs the path of a file")
        show(".", kind, path=named["--file"])
    elif does == "settings" and len(rest) < 2 and not drops:
        folder = rest[0] if rest else "."
        thread = Thread(folder, name) if name is not None else None
        if thread and not thread.at.is_dir():
            raise Stop(f"there is no folder {thread.at}. The thread needs one first")
        if thread:
            note_session(folder, thread)
            kind = named.get("--kind") or kind_of(folder, thread)
        show(folder, kind, thread)
        if thread:
            join_the_inbox()
    elif does == "override" and name is not None:
        override(".", name, named.get("--kind") or kind_of(".", Thread(".", name)), rest, drops)
    elif does == "allow" and name is not None and len(rest) in (1, 2) and not drops:
        allow([(rest[1] if len(rest) == 2 else ".", name, kind)], rest[0])
    elif does == "close" and name is not None and not rest and not drops and "--kind" not in named:
        close(".", name)
    elif does == "note" and len(rest) == 2 and rest[0] in ("approved", "verified") and not drops:
        note(".", rest[0], name, named.get("--kind"), rest[1])
    elif does == "ship" and len(rest) == 1 and not named and not drops:
        ship(".", rest[0])
    else:
        sys.exit(__doc__)


def start(words):
    try:
        main(words)
    except Stop as e:
        sys.exit(f"{e}" + (". This is the person's own act: give them the command on a button" if e.person else ""))
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time. Look whether something went out")


if __name__ == "__main__":
    start(sys.argv[1:])
