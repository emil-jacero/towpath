#!/usr/bin/env python3
"""The parts of a large piece of work: the list that says where each one stands, and what the person sees of it.

  parts.py --thread <main thread> show                 prints the list as it stands now
  parts.py --thread <main thread> make <file> approved=<message> [questions=main|parts]
                                                       begins the list with the text that the person approved. <message> is
                                                       the id of their yes in the Inbox, or their words when it is off.
                                                       For a list on a server, call it once without approved= before you
                                                       ask: it prints the text, and says who can read it there
  parts.py --thread <main thread> set <n> [state=...] [needs=...] [pull=...] [questions=...] [why=...]
                                                       changes one part, in the list and in the overview
  parts.py --thread <main thread> add "<repo>: <what is there afterwards>" [needs=...] why="..."
                                                       a part that comes on the way
  parts.py --thread <main thread> take <n> <thread> [branch=...] [closed=yes|no]
                                                       a thread that exists already becomes this part, with its journal, plan
                                                       and branch as they are. Before its agent is started. `closed` when its
                                                       journal does not say it rightly. `take <n> not` gives it back
  parts.py --thread <main thread> agree <from> <to> "<text>" [why="..."]
                                                       writes what passes between parts, and says who has to be told
  parts.py --thread <main thread> start <n> [agent=...] [model=...] [effort=...]
                                                       starts the agent of a part, in a worktree and a thread of its own
                                                       A work begun since Towpath starts them itself needs /swarm of the person first
  parts.py --thread <main thread> join                 the first call of each part: takes its name in the swarm, and prints what
                                                       was said to it before
  parts.py --thread <main thread> alone <n,n or all> [autonomy=design|full] [ask=...] [kind=...]
                                                       these parts decide by themselves, as `autonomy` says. Nothing said: as
                                                       before, and `full` the first time. A repo with several kinds of work needs
                                                       `kind`. Writes the card for the person's one press, when it needs one.
                                                       With `alone <n,n or all> not` they ask again
  parts.py --thread <main thread> allow <n,n> <fingerprint>
                                                       the person's press on that card
  parts.py --thread <main thread> tell <n or main> "<text>"
                                                       writes to the agent of a part, or from a part to the main agent
  parts.py --thread <main thread> read <message>       prints a message of the person in the main thread, and what it answers
  parts.py --thread <main thread> look                 says of each part what its agent does, and where it asks
  parts.py --thread <main thread> check                lays the versions of all parts beside each other, to try the whole
  parts.py --thread <main thread> button               prints the command for the person's button, for the parts that they ship.
                                                       It brings nothing out. After the press it looks at what arrived
  parts.py --thread <main thread> out approved=<message>
                                                       brings out the parts that are ready and that the agent ships, each by the
                                                       rules of its repo
  parts.py --thread <main thread> out <n> why="..."    the same for one part before the rest, where the plan says so. `button <n>
                                                       why="..."` where the person ships. A part that decided by itself takes
                                                       approved=<message> here too
  parts.py --thread <main thread> end [approved=...]   stops the agents and the watcher, removes the worktrees, and closes the
                                                       issue or brings the entry onto the main branch of its store. That takes
                                                       the yes to the whole, when `out` did not get one

<main thread> is the name of its thread folder, or the path. Several numbers are written 2,3, and none is `needs=nothing`.
The states: designing, "waits for you: <what>", can start, building, checking, ready, out, "stopped: <why>", "dropped: <why>".
"You" is the person. A part whose plan is approved gets `can start`, and the program itself says what it still waits for.
"""
import fcntl
import hashlib
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import agent as program  # noqa: E402
import permission  # noqa: E402
import repo  # noqa: E402
from repo import Stop  # noqa: E402

THREADS = Path(os.environ.get("TOWPATH_THREADS") or Path.home() / ".towpath/threads")   # a trial has its own
STATES = {   # each state, and how the checklist of the Inbox shows it
    r"designing": "doing", r"waits for you: .+": "waiting", r"waits for \d+(, \d+)*": "todo", r"can start": "todo",
    r"building|checking": "doing", r"ready": "doing", r"out": "done", r"stopped: .+": "waiting", r"dropped: .+": "dropped"}
WORKS, THERE, APPROVED = ("building", "checking"), ("ready", "out"), r"can start|waits for \d.*"
BETWEEN, CHANGED = "## What passes between the parts", "## Changed on the way"
ALONE = ("design", "full")   # the steps of `autonomy` at which a part can decide by itself
LINES, LETTERS = 12, 80   # what a checklist of the Inbox holds
EACH = "build.openspec"   # a part that decides by itself does not wait for the person's yes to each change either
PRESS = "waits for you: your press on the card"   # the state of a part that is to decide by itself, until it may
ASKS = {   # the critical decisions of `ask`, as the card says them
    "irreversible": "what cannot be undone or what others see", "spending": "money", "decided": "a change of what you decided", "security": "access and what is stored about people",
    "breaking": "what stops working for users", "dependency": "a new library or service"}
CLOSED = r"\b(the|this) thread( `?{name}`?)? (is|was|has been)( now)? closed\b(?!-)|^\W*(\*\*Next:\*\*\W*)?(\d{{4}}-\d\d-\d\d\W+)?(thread )?closed\b(?=\s*(on\b|\d|[.,;:!*_)]|$))"
NOT_YET = re.compile(r"\bnot (yet )?closed\b|\bbe closed\b|\bclosed (yet|when|once|as soon as)\b|\b(when|until|before|once)\b.*\bclosed\b", re.I)
PART_OF = "part-of.md"   # in the folder of a thread that was there before it became a part
FORM = Path(__file__).resolve().parent.parent / "towpath-forms/parts.md"
EVERY, QUIET, WAKES = [float(x) for x in os.environ.get("TOWPATH_WATCH", "10 60 40").split()]   # seconds: the watcher looks, calls an agent quiet, and how long a stopped agent has to come back


# ---- the list

def numbers(text):
    text = text.strip().lower()
    if text in ("nothing", "none", ""):
        return []
    if not re.fullmatch(r"\d+(\s*(,|and|\s)\s*\d+)*", text):
        raise Stop(f'"{text}" is no list of parts. Write 2,3 or nothing')
    return sorted({int(n) for n in re.findall(r"\d+", text)})


def said(ns):
    ns = [str(n) for n in ns]
    return " and ".join([", ".join(ns[:-1]), ns[-1]] if len(ns) > 1 else ns) or "nothing"


class Part:
    def __init__(self, at, n, name):
        self.at, self.n, self.name, self.detail, self.state, self.needs, self.pull, self.box = at, n, name, None, "", [], "", " "


class List:
    """The text of the list. Only the lines that change are written anew, so what a person added by hand stays"""

    def __init__(self, text):
        self.lines, self.parts, self.wrong, inside = text.replace("\r\n", "\n").rstrip().split("\n"), {}, [], False
        part = None
        for i, line in enumerate(self.lines):
            if line.startswith("## "):
                inside, part = line.strip() == "## Parts", None
            elif inside and re.match(r"[-*] (\[|\**\d+\.)", line):
                head = re.fullmatch(r"[-*] (?:\[([ xX])\] )?\**(\d+)\.\**\s+(.+)", line)
                part = head and Part(i, int(head[2]), head[3].strip())
                if not part:
                    self.wrong.append(f'"{line}" is no part. The form is: - [ ] 1. <repo>: <what is there afterwards>')
                elif part.n in self.parts:
                    self.wrong.append(f"part {part.n} stands there twice")
                else:
                    part.box = head[1]
                    self.parts[part.n] = part
            elif part and part.detail is None and (found := re.fullmatch(r"\s+[-*] ((?:State|Needs):.*)", line)):
                part.detail = i
                for piece in filter(None, map(str.strip, found[1].split(" · "))):
                    if piece.startswith("State:"):
                        part.state = piece[6:].strip()
                    elif piece.startswith("Needs:"):
                        try:
                            part.needs = numbers(piece[6:])
                        except Stop as e:
                            self.wrong.append(f"part {part.n}: {e}")
                    else:
                        part.pull = " · ".join(filter(None, [part.pull, piece]))
        if not self.parts:
            self.wrong.append("no part stands under ## Parts")
        for p in self.parts.values():
            if status(p.state) is None:
                self.wrong.append(f'part {p.n}: "{p.state}" is no state' if p.state else f"part {p.n} has no state")
            elif p.box is None and not p.state.startswith("dropped"):
                self.wrong.append(f"part {p.n} has no box, and its state is {p.state}")
            elif (p.box in ("x", "X")) != (p.state == "out"):
                self.wrong.append(f"part {p.n} is {'ticked' if p.box in ('x', 'X') else 'not ticked'}, and its state is {p.state}")
            for need in p.needs:
                if need not in self.parts or need == p.n:
                    self.wrong.append(f"part {p.n} needs {need}, " + ("which is itself" if need == p.n else "and there is no such part"))
        if self.order() is None:
            self.wrong.append("some parts need each other in a circle, so none of them could begin")

    def order(self):
        """The parts so that each comes after what it needs, or None when that cannot be"""
        out, left = [], dict(self.parts)
        while left:
            free = [n for n, p in left.items() if not any(need in left for need in p.needs)]
            if not free:
                return None
            out += sorted(free)
            for n in free:
                del left[n]
        return out

    def part(self, n):
        if n not in self.parts:
            raise Stop(f"there is no part {n}. The list has {said(self.parts)}")
        return self.parts[n]

    def missing(self, p):
        return [n for n in p.needs if n in self.parts and self.parts[n].state not in THERE]

    def settle(self):
        """Says of each approved part whether it can start. Gives back those that just could"""
        free = []
        for p in self.parts.values():
            if re.fullmatch(APPROVED, p.state):
                new = "waits for " + ", ".join(map(str, self.missing(p))) if self.missing(p) else "can start"
                if new != p.state:
                    free += [p.n] if new == "can start" else []
                    p.state = new
                    self.put(p)
        return free

    def put(self, p):
        box = "" if p.state.startswith("dropped") else "[x] " if p.state == "out" else "[ ] "   # GitHub and OpenSpec count the boxes, and what is dropped would stay open there for ever
        self.lines[p.at] = f"- {box}{p.n}. {p.name}"
        line = "  - " + " · ".join(filter(None, [f"State: {p.state}", f"Needs: {', '.join(map(str, p.needs)) or 'nothing'}", p.pull]))
        if p.detail is None:
            self.lines.insert(p.at + 1, line)
            self.__init__(self.text())
        else:
            self.lines[p.detail] = line

    def section(self, title):
        """Where the lines of a section begin and end. It is made when it is not there"""
        heads = [i for i, line in enumerate(self.lines) if line.strip() == title]
        if not heads:
            before = next((i for i, line in enumerate(self.lines) if line.strip() == CHANGED), None) if title == BETWEEN else None
            if before is None:
                self.lines += ["", title]
                return len(self.lines), len(self.lines)
            self.lines[before:before] = [title, ""]
            self.__init__(self.text())
            return self.section(title)
        begin = heads[0] + 1
        end = next((i for i in range(begin, len(self.lines)) if self.lines[i].startswith("## ")), len(self.lines))
        while end > begin and not self.lines[end - 1].strip():
            end -= 1
        return begin, end

    def add(self, title, line):
        at = self.section(title)[1]
        self.lines.insert(at, line)
        self.__init__(self.text())

    def text(self):
        return "\n".join(self.lines).rstrip() + "\n"


def status(state):
    return next((shown for form, shown in STATES.items() if re.fullmatch(form, state)), None)


# ---- what the person sees

def cut(text):
    text = " ".join(text.replace("`", "").replace("**", "").split())
    return text if len(text) <= LETTERS else text[:LETTERS - 1].rstrip() + "…"


def overview(parts):
    """One line for each part. With too many: those that wait for the person or are at work, and one line for the rest"""
    line = lambda p: {"step": cut(f"{p.n}. {p.name}"), "status": status(p.state) or "todo", "note": cut(p.state or "no state")}
    all = list(parts.values())
    if len(all) <= LINES:
        return [line(p) for p in all]
    first = ("waiting", "doing", "todo", "done", "dropped")
    chosen = {p.n for p in sorted(all, key=lambda p: (first.index(line(p)["status"]), p.n))[:LINES - 1]}
    rest = [line(p)["status"] for p in all if p.n not in chosen]
    words = {"waiting": "wait for you", "doing": "at work", "todo": "to do", "done": "done", "dropped": "dropped"}
    held = "waiting" if "waiting" in rest else "doing" if "doing" in rest else "todo" if "todo" in rest else "done"
    return [line(p) for p in all if p.n in chosen] + [{"step": f"and {len(rest)} more: " + ", ".join(f"{rest.count(s)} {words[s]}" for s in first if s in rest), "status": held}]


# ---- the thread, and where its list stands

class File:
    def __init__(self, thread):
        self.at = thread.folder / "parts.md"

    def read(self):
        return self.at.read_text() if self.at.exists() else None

    def write(self, text):
        fresh = self.at.with_suffix(".new")
        fresh.write_text(text)
        fresh.replace(self.at)

    make = write

    def __str__(self):
        return str(self.at)


class Away:
    """A list that stands on a server. What it said last is kept in parts.json, so that the work goes on when the server does
    not answer, and is written there with the next change"""

    def __init__(self, thread):
        self.thread, self.kept = thread, thread.kept.setdefault("away", {})

    def read(self):
        if not self.kept.get("at"):
            return None
        try:
            text = self.fetch().replace("\r\n", "\n")
        except (Stop, subprocess.TimeoutExpired) as e:
            print(f"{self} DOES NOT ANSWER: {' '.join(str(e).split())}. The list goes on in the thread folder, and is written there with the next change")
            return self.kept["text"]
        if self.kept.get("late"):
            if print_of(text) == self.kept["there"]:
                return self.kept["text"]
            self.not_written(self.kept["text"])
            self.kept.pop("late")
        self.kept |= {"text": text, "there": print_of(text)}
        return text

    def write(self, text):
        """Looks once more before it writes, because between the reading and now somebody can have changed it, or the reading failed"""
        try:
            now = self.fetch().replace("\r\n", "\n")
        except (Stop, subprocess.TimeoutExpired) as e:
            self.kept |= {"text": text, "late": True}
            print(f"{self} IS OLDER THAN THE LIST: {' '.join(str(e).split())}. The next change writes it there")
            return
        if print_of(now) != self.kept["there"]:
            if self.kept.pop("late", None):
                self.not_written(self.kept["text"])
            self.kept |= {"text": now, "there": print_of(now)}
            self.thread.keep()
            raise Stop(f"Not changed: somebody changed {self} by hand meanwhile. Look at it with show, take over what it says, and then do this again")
        self.kept["text"] = text
        try:
            self.send(text)
            self.kept["there"] = print_of(text)
            self.kept.pop("late", None)
        except (Stop, subprocess.TimeoutExpired) as e:
            self.kept["late"] = True
            print(f"{self} IS OLDER THAN THE LIST: {' '.join(str(e).split())}. The next change writes it there")

    def not_written(self, text):
        ours = self.thread.folder / "parts-not-written.md"
        ours.write_text(text)
        print(f"Somebody changed {self} while it did not answer. What it says there counts. What this thread changed meanwhile stands in {ours}: say it again with set and agree")

    def make(self, text):
        self.kept["at"] = self.create(text)
        self.kept |= {"text": text, "there": print_of(text)}
        self.thread.keep()

    def title(self):
        return (self.thread.folder / "journal.md").read_text().splitlines()[0].lstrip("# ").strip()


class Issue(Away):
    """The text of an issue on GitHub or on a Forgejo. `at` is its number"""

    def gh(self, *words):
        where = self.thread.kept["where"]
        return repo.ask_server(where, [*words, "-R", where], self.thread.folder)

    def fetch(self):
        return json.loads(self.gh("issue", "view", self.kept["at"], "--json", "body"))["body"]

    def send(self, text):
        self.gh("issue", "edit", self.kept["at"], "--body", text)

    def create(self, text):
        return re.findall(r"/issues/(\d+)", self.gh("issue", "create", "--title", self.title(), "--body", text))[-1]

    def close(self):
        self.gh("issue", "close", self.kept["at"])
        return "is closed"

    def leave(self):
        pass

    def readers(self):
        seen = json.loads(repo.ask_server(self.thread.kept["where"], ["repo", "view", self.thread.kept["where"], "--json", "visibility"], self.thread.folder))["visibility"].lower()
        return f'a new issue in {self.thread.kept["where"]}, with the title "{self.title()}". That repo is {seen}' + (", so everybody can read it" if seen == "public" else "")

    def __str__(self):
        return f"issue {self.thread.kept['where']}#{self.kept.get('at', '?')}"


class Store(Away):
    """An entry in an OpenSpec store: `tasks.md` of a change, on a branch with a draft pull request. OpenSpec counts its boxes.
    The checkout of the person is never touched. `at` is the branch, and `pull` the number of the pull request"""

    def __init__(self, thread):
        super().__init__(thread)
        self.name = thread.folder.name
        self.tasks = f"openspec/changes/{self.name}/tasks.md"

    def root(self):
        if not self.kept.get("root"):
            there = json.loads(repo.run(["openspec", "store", "list", "--json"], self.thread.folder)[1])["stores"]
            found = [s["root"] for s in there if s["id"] == self.thread.kept["where"]]
            if not found:
                raise Stop(f"OpenSpec knows no store {self.thread.kept['where']} on this computer. It knows: {', '.join(s['id'] for s in there) or 'none'}")
            self.kept["root"] = found[0]
        return Path(self.kept["root"])

    def tree(self):
        return Path(self.thread.project).expanduser().resolve() / ".towpath" / self.name / "store"

    def last(self):
        """The branch as it was fetched last, or as it is here when the store has no server"""
        remote = repo.the_remote(self.root())
        return f"refs/remotes/{remote}/{self.kept['at']}" if remote else f"refs/heads/{self.kept['at']}"

    def fetch(self):
        if remote := repo.the_remote(self.root()):
            repo.git(self.root(), "fetch", "--quiet", "--no-tags", remote, f"+refs/heads/{self.kept['at']}:{self.last()}", timeout=60)
        return repo.git(self.root(), "show", f"{self.last()}:{self.tasks}") + "\n"

    def push(self):
        if remote := repo.the_remote(self.root()):
            repo.git(self.tree(), "push", "--quiet", remote, f"HEAD:refs/heads/{self.kept['at']}", timeout=60)

    def send(self, text):
        newest, tree = self.last(), self.tree()   # not fetched anew: what came there after `write` looked, the server holds against the push
        if tree.exists():
            repo.git(tree, "reset", "--quiet", "--hard", newest)   # only this program writes here, and `text` holds all that it has to say
        else:
            repo.git(self.root(), "worktree", "add", "--quiet", "--force", "-B", self.kept["at"], str(tree), newest)
        (tree / self.tasks).write_text(text)
        if repo.git(tree, "status", "--porcelain"):
            repo.git(tree, "commit", "--quiet", "--message", f"docs({self.name}): bring the list of the parts up to date", "--", self.tasks)
            self.push()

    def create(self, text):
        root, tree = self.root(), self.tree()
        begin = repo.newest(root)[0]
        if not begin:
            raise Stop(f"the store {root} has no main branch yet")
        if repo.git(root, "ls-tree", begin, "--", f"openspec/changes/{self.name}"):
            raise Stop(f"the store has an entry {self.name} already")
        tree.parent.mkdir(parents=True, exist_ok=True)
        (tree.parents[1] / ".gitignore").write_text("*\n")
        repo.git(root, "worktree", "add", "--quiet", "--no-track", "-b", self.name, str(tree), begin)
        self.kept["at"] = self.name
        try:
            repo.run(["openspec", "new", "change", self.name], tree)
            (tree / self.tasks).write_text(text)
            (tree / self.tasks).with_name("proposal.md").write_text(self.proposal(text))
            repo.git(tree, "add", f"openspec/changes/{self.name}")
            repo.git(tree, "commit", "--quiet", "--message", f"docs({self.name}): begin the entry")
            self.push()
        except (Stop, subprocess.TimeoutExpired):   # so that the next try can begin anew
            self.leave()
            repo.git(root, "branch", "-D", self.name)
            raise
        try:
            main = repo.server(root, repo.the_remote(root))[0]
            said = repo.gh(root, "pr", "create", "--draft", "--head", self.name, "--base", main, "--title", f"docs({self.name}): {self.title()}", "--body", self.proposal(text))
            self.kept["pull"] = re.findall(r"/pulls?/(\d+)", said)[-1]
        except (Stop, subprocess.TimeoutExpired) as e:
            print(f"The entry has no pull request: {' '.join(str(e).split())}. It stands on the branch {self.name} of the store")
        return self.name

    def proposal(self, text):
        return f"# {self.title()}\n\n## Why\n\n{text.partition('## ')[0].strip()}\n\n## What Changes\n\n- The parts, what passes between them and what changed on the way stand in `tasks.md`.\n"

    def close(self):
        """Brings the entry onto the main branch, by the rules of the repo of the store"""
        root, tree, pull = self.root(), self.tree(), self.kept.get("pull")
        if self.kept.get("late") or not tree.exists():
            self.write(self.kept["text"])
            if self.kept.get("late"):
                raise Stop("the list there is older than the one here")
        if pull and repo.forge_of(root) and (branch := json.loads(repo.gh(root, "pr", "view", pull, "--json", "headRefName"))["headRefName"]) != self.kept["at"]:   # after it was set back to a backup, a forge gives out its numbers again
            own = [p["number"] for p in json.loads(repo.gh(root, "pr", "list", "--state", "open", "--json", "number,headRefName")) if p["headRefName"] == self.kept["at"]]
            if not own:
                where = repo.repo_of(root)
                raise Stop(f"pull request {pull} of the store is of the branch {branch} now, and {self.kept['at']} has none. Open one: {shlex.join(repo.program(where))} pr create -R {where} --head {self.kept['at']} --title <title> --body <text>")
            pull = self.kept["pull"] = str(own[0])
        if pull and json.loads(repo.gh(root, "pr", "view", pull, "--json", "state"))["state"] == "MERGED":
            return "is merged"
        begin = repo.newest(root)[0]
        if not repo.contains(tree, "HEAD", begin):
            repo.git(tree, "merge", "--quiet", "--no-edit", begin)
            self.push()
        head = repo.git(tree, "rev-parse", "HEAD")
        other = [f for f in repo.git(tree, "diff", "--name-only", f"{begin}...{head}").split("\n") if not f.startswith(f"openspec/changes/{self.name}/")]
        if other:
            raise Stop(f"its branch holds more than the entry: {', '.join(other)}. The person decides about that")
        if pull:
            repo.gh(root, "pr", "ready", pull)
        if self.thread.kept.get("yes") and not repo.notes(root, head):   # the yes to the whole, whose summary named the list
            repo.note(root, "approved", str(self.thread.folder), "default", head)
        who, what = way_of(root, head, pull, by_file=True)
        if who == "agent":
            repo.ship(root, what)
            return "is on the main branch of the store"
        return f"waits for the person, who brings it onto the main branch. Give them a button with exactly this command:\n\n{what}\n"

    def leave(self):
        if self.tree().exists():
            repo.git(self.root(), "worktree", "remove", "--force", str(self.tree()))

    def readers(self):
        root = self.root()
        try:
            seen = json.loads(repo.gh_repo(root, "visibility"))["visibility"].lower()
            who = f"in a draft pull request to {repo.repo_of(root)}. That repo is {seen}" + (", so everybody can read it" if seen == "public" else "")
        except (Stop, subprocess.TimeoutExpired):
            who = "on a branch of its own, without a pull request, because no server of the store that is known here takes one"
        return f'a new entry "{self.name}" in the store {self.thread.kept["where"]}, {who}'

    def __str__(self):
        return f"the entry {self.name} in the store {self.thread.kept['where']}"


PLACES = {"file": File, "issue": Issue, "store": Store}


def own_tag():
    """The name under which Plannotator knows who writes, as <program>:<session>, or None for nobody"""
    if tag := os.environ.get("PLANNOTATOR_SESSION_TAG"):
        return tag
    if not (session := repo.session()):
        return None
    return ("claude-code:" if os.environ.get("CLAUDE_CODE_SESSION_ID") else "antigravity:") + session


class Thread:
    """The folder of the main thread. parts.json in it holds what the list does not show, and only this program writes it"""

    def __init__(self, name):
        path = Path(name).expanduser()
        found = [path] if path.is_absolute() else [f for f in THREADS.glob(f"*/{name}" if "/" not in name else name) if f.is_dir()]
        if len(found) != 1 or not (found[0] / "journal.md").is_file():
            raise Stop(f"there is no thread {name}" if not found else f"{found[0]} has no journal.md" if len(found) == 1 else f"several threads have this name, so write <project>/{name}: {', '.join(f.parent.name for f in found)}")
        self.folder = found[0]
        head = (self.folder / "journal.md").read_text().split("\n## ")[0]
        self.inbox = (re.findall(r"\*\*Messages:\*\*.*?\b(msg_\w+)", head) or [None])[0]
        self.project = (re.findall(r"\*\*Project:\*\* `?([~/][^`·\n]*)", head) or [""])[0].strip()
        self.lock = open(self.folder / "parts.lock", "w")
        fcntl.flock(self.lock, fcntl.LOCK_EX)
        kept = self.folder / "parts.json"
        self.kept = json.loads(kept.read_text()) if kept.exists() else {"parts": {}}
        self.me = self.who()
        tag = own_tag()
        if tag and self.me == "main":
            self.kept["leader"] = tag   # the Inbox takes a checklist only under the name of a session, and the watcher has none

    def who(self):
        """The number of the part whose agent calls, or "main". The session tells it, so that no agent has to say it. Where an
        agent hands on no session, it is the place that they call from: the worktree or the folder of a part"""
        session = (own_tag() or "").rpartition(":")[2]
        here = Path.cwd().resolve()
        by_place = next((n for n, p in self.kept["parts"].items() if any(p.get(k) and here.is_relative_to(Path(p[k]).resolve()) for k in ("tree", "folder"))), "main")
        if not session:
            return by_place
        if not self.kept["parts"]:
            return "main"
        known = self.kept.setdefault("sessions", {})
        if session not in known:
            try:
                id = json.loads(inbox("agents", "show", session, "--json"))["agent"]["id"]
            except (Stop, subprocess.TimeoutExpired) as e:
                if "agent_not_found" not in str(e):
                    return by_place
                id = session
            known[session] = next((n for n, p in self.kept["parts"].items() if id in p.get("agents", [])), "main")
            self.keep()
        return known[session]

    def only_main(self):
        if self.me != "main":
            raise Stop(f'only the main agent does that, and you are the agent of part {self.me}. Tell it: tell main "..."')

    def of(self, n):
        return self.kept["parts"].setdefault(str(n), {})

    def questions(self, n):
        """Where the questions of a part come: main or parts"""
        return self.of(n).get("questions") or self.kept.get("questions") or self.settings()[0]["questions"]

    def keep(self):
        fresh = self.folder / "parts.new"
        fresh.write_text(json.dumps(self.kept, indent=1, ensure_ascii=False) + "\n")
        fresh.replace(self.folder / "parts.json")

    def settings(self):
        folder = Path(self.project).expanduser()
        if not self.project or not folder.is_dir():
            raise Stop("the head of journal.md does not name the workspace folder with its whole path, after **Project:**")
        values, tell = repo.workspace(folder)
        return repo.WORKSPACE | (values or {}), tell

    def place(self):
        return PLACES[self.kept.get("list", "file")](self)

    def read(self, unseen=False):
        """The list as it stands in its place. `unseen`: also when somebody changed it since it was last shown"""
        text = self.place().read()
        if text is None:
            raise Stop("this thread has no list yet. Begin it with make")
        if not unseen and print_of(text) != self.kept.get("seen"):
            raise Stop("somebody changed the list by hand. Look at it with show, take over what it says, and then do this again")
        return List(text)

    def write(self, parts):
        """The list and the overview in one act, so that both say the same"""
        self.place().write(parts.text())
        self.seen(parts)

    def seen(self, parts):
        self.kept["seen"] = print_of(parts.text())
        self.kept["states"] = {str(n): p.state for n, p in parts.parts.items()}   # the watcher reads them here
        self.kept["over"] = {str(n): self.kept.get("over", {}).get(str(n)) or time.time() for n, p in parts.parts.items() if status(p.state) in ("done", "dropped")}
        for n, p in parts.parts.items():   # here, because the person can drop a part by hand too
            if self.of(n).get("taken") and p.state.startswith("dropped") != bool(self.of(n).get("released")):
                release(self, n) if p.state.startswith("dropped") else back_in(self, n)
        for n, p in parts.parts.items():   # whether the plan of a part is approved, also while its state says something else
            if re.fullmatch(APPROVED, p.state) or p.state in WORKS + THERE:
                self.of(n)["plan"] = True
            elif re.fullmatch(r"designing|waits for you: (?!.*\bresult\b).*\bplan\b.*", p.state, re.I):
                self.of(n).pop("plan", None)
        self.keep()
        self.show_person(parts)

    def show_person(self, parts):
        why = None
        if not self.inbox:
            why = "the head of journal.md names no thread of the Inbox after **Messages:**"
        else:
            try:
                inbox("call", "steps", json.dumps({"thread_id": self.inbox, "steps": overview(parts.parts)}), **({"PLANNOTATOR_SESSION_TAG": self.kept["leader"]} if self.kept.get("leader") else {}))
            except (Stop, subprocess.TimeoutExpired) as e:
                why = " ".join(str(e).split())
        if why:
            print(f"THE OVERVIEW OF THE PERSON WAS NOT SET, so it is older than the list: {why}. The next change tries it again")


def inbox(*words, **more):
    return repo.run(["plannotator", "inbox", *map(str, words)], Path.home(), **more)[1]


def print_of(text):
    return hashlib.sha256(text.replace("\r\n", "\n").rstrip().encode()).hexdigest()


# ---- the list, as it is typed

def show(thread):
    parts = thread.read(unseen=True)
    print(parts.text())
    print(f"It stands in {thread.place()}")
    if print_of(parts.text()) != thread.kept.get("seen"):
        print("Somebody changed it by hand since the last time. What it says now counts")
    for line in parts.wrong:
        print(f"Put this right: {line}")
    if thread.me == "main" and not sys.stdout.isatty():   # what a part has read, or the person in a terminal, the main agent has not
        thread.seen(parts)


def approval(thread, message, after=None):
    """Looks whether the message that is named as the yes is one of the person's, in this thread. `after`: when it was checked what the yes is for"""
    if not re.fullmatch(r"msg_\w+", message):
        try:
            if not thread.inbox:
                return
            inbox("call", "read_thread", json.dumps({"thread_id": thread.inbox, "limit": 1}))
        except (Stop, subprocess.TimeoutExpired):
            return
        raise Stop(f'"{message}" is no id of a message. The Inbox is on, so name the message in which the person said yes: approved=msg_...')
    try:
        at = words_of_person(thread, message)[0].get("created_at")
    except Stop as e:
        raise Stop(f"the yes could not be looked at: {e}. When the Inbox is off, write the words of the person: approved=\"...\"") from e
    if after and at and datetime.fromisoformat(at.replace("Z", "+00:00")) <= datetime.fromisoformat(after):
        raise Stop(f"{message} is older than the check of the whole, so it is a yes to something else. Send the summary, and name the yes that answers it")


def words_of_person(thread, message):
    """A message of the person in the main thread, and the one that it answers"""
    said = {m["id"]: m for m in json.loads(inbox("call", "read_thread", json.dumps({"thread_id": thread.inbox, "format": "full", "limit": 100})))["thread"]["messages"]}
    if message not in said or said[message]["author"]["kind"] == "agent":
        raise Stop(f"{message} is no message of the person in the main thread, {thread.inbox}")
    return said[message], said.get(said[message].get("reply_to"))


def read(thread, message):
    """So a part sees the words themselves, and to what they were said"""
    words, before = words_of_person(thread, message)
    print(f"The person wrote this in the main thread, {words.get('created_at', '')}:\n\n{words['body']}")
    if before:
        print(f"\n---- It answers this message:\n\n{before['body']}")


def begun(text):
    """The list as it begins, from the text of the plan"""
    parts = List(text)
    for n in list(parts.parts):
        if not parts.parts[n].state:
            parts.parts[n].state = "designing"
            parts.put(parts.parts[n])
    parts = List(parts.text())
    if parts.wrong:
        raise Stop("Not made: " + "; ".join(parts.wrong))
    return parts


def make(thread, file, approved=None, questions=None):
    values, tell = thread.settings()
    if thread.place().read() is not None:
        raise Stop(f"there is a list already, in {thread.place()}")
    text = Path(file).read_text()
    thread.kept |= {"list": values["list"], "where": values.get("place")}
    if values["list"] != "file" and not approved:
        parts = begun(text)
        thread.kept["shown"] = print_of(parts.text())
        print(f"Nothing is made yet. The list would be {thread.place().readers()}.\nTell the person that, and show them this text with the plan:\n\n{parts.text()}")
        thread.keep()
        return
    if not approved:
        raise Stop("the list is made when the person has approved the plan of the whole. Name their yes: approved=<the id of their message>")
    if questions not in (None, "main", "parts"):
        raise Stop("questions=main or questions=parts")
    approval(thread, approved)
    parts = begun(text)
    if values["list"] != "file" and thread.kept.get("shown") != print_of(parts.text()):
        raise Stop(f"the list goes to {values['place']}, and the person has to see its text before. Call make without approved= first: it prints the text and says who can read it there")
    thread.kept |= {"approved": approved, "questions": questions or values["questions"], "way": "own"}
    thread.place().make(parts.text())
    thread.seen(parts)
    print("".join(line + "\n" for line in tell) + f"The list stands in {thread.place()}, with {len(parts.parts)} parts")


def change(thread, n, **new):
    parts = thread.read()
    if new.get("questions", "main") not in ("main", "parts"):
        raise Stop("questions=main or questions=parts")
    p, before = parts.part(n), list(parts.wrong)
    old = p.state
    if "needs" in new:
        needs = numbers(new["needs"])
        if needs != p.needs:
            if not new.get("why"):
                raise Stop("a changed need takes a reason: why=\"...\"")
            log = f"part {n} needs {said(needs)}, before it was {said(p.needs)}: {new['why']}"
            p.needs = needs
            parts.put(p)
            parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: {log}")
            p = parts.part(n)
    if "pull" in new:
        p.pull = new["pull"].replace(" · ", " ")
        parts.put(p)
    if "state" in new:
        state = " ".join(new["state"].replace("·", "-").split())
        if state in ("stopped", "dropped") and new.get("why"):
            state += f": {new['why']}"
        if status(state) is None:
            raise Stop(f'"{state}" is no state. See --help' if state not in ("stopped", "dropped", "waits for you") else f'"{state}" has to say why: state="{state}: ..."')
        if state in (*WORKS, "ready") and not thread.of(n).get("plan"):
            raise Stop(f'the plan of part {n} is not approved yet. When the person has approved it, say state="can start"')
        if state in WORKS and p.state not in WORKS:
            if parts.missing(p):
                raise Stop(f"part {n} needs {said(parts.missing(p))}, which is not ready yet")
            limit, busy = thread.settings()[0]["at_once"], [q.n for q in parts.parts.values() if q.state in WORKS]
            if len(busy) >= limit:
                raise Stop(f"{said(busy)} build or check already, and the workspace allows {limit} at the same time. Say state=\"can start\", and begin when one of them is done")
        if state.startswith("dropped") and not old.startswith("dropped"):
            parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: part {n} is dropped: {state.partition(': ')[2]}")
            p = parts.part(n)
        if state == "ready":
            head = head_of(thread, n)
            if p.state != "ready" or head != thread.of(n).get("ready_as"):
                thread.of(n).update(ready=datetime.now().astimezone().isoformat(), ready_as=head)   # a yes to its result is newer than this, and for this version
        p.state = state
        parts.put(p)
    free = parts.settle()
    parts = List(parts.text())
    fresh = [w for w in parts.wrong if w not in before]
    if fresh:
        raise Stop("Not changed: " + "; ".join(fresh))
    if "questions" in new:
        thread.of(n)["questions"] = new["questions"]
    thread.write(parts)
    p = parts.part(n)
    print(f"Part {n}: {p.state}. It needs {said(p.needs)}")
    if "questions" in new:
        print(f"Its questions come in {'its own' if new['questions'] == 'parts' else 'the main'} thread. Tell it this: {where_to_ask(thread, n)}")
    if p.state == "building" and old not in WORKS:
        for need in p.needs:
            if thread.of(need).get("repo") == thread.of(n).get("repo") and thread.of(need).get("branch") and parts.parts[need].state != "out":
                print(f"Part {need} is in the same repo and not out yet. Tell part {n} to take in its branch first: {thread.of(need)['branch']}")
    for m in free:
        if m != n:
            print(f"Part {m} can start now")
    if p.state.startswith("dropped"):
        if (mine := thread.of(n)).get("taken") and mine.get("tree") and not mine.get("theirs"):
            print(f"Its work lies on the branch {mine['branch']}, in the worktree {mine['tree']}. That stays until the end of the whole. Who goes on with the thread before that does it there")
        if thread.of(n).get("agents") and not old.startswith("dropped"):
            print(f"Tell part {n} that it is dropped: it stops its work, " + ("writes into its journal how far it is, and says CLOSED. Its thread was there before, so it stays open for the person" if thread.of(n).get("taken") else "closes its thread and says CLOSED"))
        for q in parts.parts.values():
            if n in q.needs and status(q.state) not in ("done", "dropped"):
                print(f"Part {q.n} still needs it. Change that with needs=")


def add(thread, name, needs="nothing", why=None):
    """A part that nobody thought of at the beginning"""
    parts, name = thread.read(), " ".join(name.split())
    if not why:
        raise Stop("a new part takes a reason: why=\"...\"")
    n = max(parts.parts) + 1
    last = max(parts.parts.values(), key=lambda p: p.at)
    end = last.at + 1
    while end < len(parts.lines) and re.match(r"\s+\S", parts.lines[end]):
        end += 1
    parts.lines[end:end] = [f"- [ ] {n}. {name}", f"  - State: designing · Needs: {', '.join(map(str, numbers(needs))) or 'nothing'}"]
    before = parts.wrong
    parts = List(parts.text())
    if fresh := [w for w in parts.wrong if w not in before]:
        raise Stop("Not added: " + "; ".join(fresh))
    git_folder(thread, parts.part(n))
    if lost := [need for need in parts.part(n).needs if parts.parts[need].state.startswith("dropped")]:
        raise Stop(f"Not added: it would wait for part {said(lost)} for ever, which is dropped")
    parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: part {n} is new: {why}")
    thread.write(parts)
    print(f"Part {n} stands in the list. Write down with agree what passes between it and the others, and then start it")


def agree(thread, giver, takers, text, why=None):
    parts, giver, takers = thread.read(), numbers(giver), numbers(takers)
    if len(giver) != 1 or not takers or giver[0] in takers:
        raise Stop("write: agree <the part that gives> <the parts that use it> \"<what they agreed on>\"")
    for n in giver + takers:
        parts.part(n)
    text = " ".join(text.split())
    begin, end = parts.section(BETWEEN)
    old = []
    for i in range(begin, end):
        found = re.match(r"[-*] (\d+) to ([\d, and]+): (.*)", parts.lines[i])
        if found and int(found[1]) == giver[0] and set(numbers(found[2])) & set(takers):
            if not set(numbers(found[2])) <= set(takers):
                raise Stop(f"part {giver[0]} has one agreement with {said(numbers(found[2]))}. Name all of them, so that one line holds what counts")
            old.append(i)
    if old and not why:
        raise Stop("this replaces an agreement, and that takes a reason: why=\"...\"")
    line = f"- {giver[0]} to {said(takers)}: {text}"
    if old:
        parts.lines[old[0]] = line
        for i in reversed(old[1:]):
            del parts.lines[i]
        parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: what passes from {giver[0]} to {said(takers)}: {why}")
    else:
        parts.add(BETWEEN, line)
    thread.write(parts)
    told = [n for n in giver + takers if not parts.parts[n].state.startswith("dropped")]
    print(f"It stands in the list. Tell part {said(told)}")
    for n in told:
        if old and (parts.parts[n].state in THERE or parts.parts[n].state.startswith("waits for you")):
            print(f"Part {n} is {parts.parts[n].state}. What the person saw of it is old: when it changes, it asks them again")


# ---- the agents of the parts

def itself(kept):
    """Whether Towpath starts the agents of this work itself. Before, the Inbox did it, and each part had a thread there. Such a work goes on like that to its end"""
    return kept.get("way") == "own"


def agents(kept):
    """All agents, in the words of the Inbox. It does not know those that Towpath started"""
    there = {a["id"]: a for a in json.loads(inbox("agents", "list", "--all", "--json"))["agents"]}
    if itself(kept):
        used = {program.program_of(id) for mine in kept.get("parts", {}).values() for id in mine.get("agents", [])}
        states = {id: now for kind in sorted(used) for id, now in program.of(kind).states().items()}
        there |= {id: {"id": id, "state": "idle" if now in ("stopped", "waiting") else now, "run": "stopped" if now == "stopped" else None, "blocked": now == "waiting"} for id, now in states.items()}
    return there


def does(agent):
    """What an agent does now, in one word or a few"""
    if not agent or agent["state"] == "ended":
        return "gone"
    if agent.get("run") == "stopped":
        return "stopped"
    if agent.get("run") == "failed" and agent["state"] == "idle":
        return "broken off by an error, which stands in its thread"
    return "asks in its own window" if agent.get("blocked") else agent["state"]


def asked_permission(said):
    """The questions of permission.py that are open: (the part, the message)"""
    return [(found[1], m) for m in said or [] if m["author"]["kind"] == "agent" and not m["author"].get("session") for q in m.get("questions") or []
            if q.get("state") in ("open", "picked") and (found := re.match(r"May part (\d+) .*\(question \d+\)$", q.get("prompt") or ""))]


def asks_permission(n, said):
    """Whether permission.py has put a question of this part before the person. Its agent waits then, and nothing is wrong"""
    return any(part == str(n) for part, _ in asked_permission(said))


def quiet_for(agent):
    if not agent or not agent.get("last_seen_at"):
        return ""
    s = max(0, int(time.time() - datetime.fromisoformat(agent["last_seen_at"]).timestamp()))
    return f" for {s // 3600} h" if s >= 7200 else f" for {s // 60} min" if s >= 120 else f" for {s} s"


def folder_of(p):
    """The folder of its repo, as the part names it before its colon"""
    return p.name.partition(":")[0].strip(" `*")


def head_of(thread, n):
    mine = thread.of(n)
    if mine.get("repo") and mine.get("branch"):
        code, head = repo.run(["git", "rev-parse", "--verify", "--quiet", f"refs/heads/{mine['branch']}"], Path(mine["repo"]), good=(0, 1))
        return head if code == 0 else None


def git_folder(thread, p):
    """The checkout of the repo of a part. It can be a link in the workspace"""
    space, name = Path(thread.project).expanduser().resolve(), folder_of(p)
    folder = Path(os.path.normpath(space / name))
    if not name or space not in folder.parents or not (folder / ".git").exists():
        raise Stop(f'part {p.n} begins with "{name}", and {folder} is no checkout of a repo. A part begins with the folder of its repo in {space}')
    return folder.resolve()


def worktree(thread, parts, p):
    """The worktree of a part. It lies in the workspace folder, because an agent is refused in a repo that the person never opened"""
    mine, project = thread.of(p.n), git_folder(thread, p)
    if mine.get("theirs") and Path(mine["tree"]).exists():
        return
    name = mine["branch"] if mine.get("taken") else f"{thread.folder.name}-{p.n}"
    at = Path(thread.project).expanduser().resolve() / ".towpath" / thread.folder.name / str(p.n) / project.name
    if not at.exists():
        top = at.parents[2]
        top.mkdir(exist_ok=True)
        (top / ".gitignore").write_text("*\n")
        at.parent.mkdir(parents=True, exist_ok=True)
        before = [thread.of(n)["branch"] for n in p.needs if thread.of(n).get("repo") == str(project) and parts.parts[n].state != "out" and thread.of(n).get("branch")]
        code, _ = repo.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{name}"], project, good=(0, 1))
        if code == 0:
            repo.git(project, "worktree", "add", "--quiet", str(at), name)
        else:
            commit, place, old = repo.newest(project)
            if not commit:
                raise Stop(f"{project} has no main branch yet")
            if old:
                print(f"The server of {project.name} did not answer, so part {p.n} begins from what was last fetched: {old}")
            repo.git(project, "worktree", "add", "--quiet", "--no-track", "-b", name, str(at), before[-1] if before else commit)
    mine |= {"repo": str(project), "branch": name, "tree": str(at), "theirs": False}


def part_folder(thread, p):
    """The thread folder of a part, as every thread has one. Its journal says of what it is a part"""
    mine = thread.of(p.n)
    if mine.get("taken"):
        return
    folder = THREADS / Path(mine["repo"]).name / f"{thread.folder.name}-{p.n}"
    if not (folder / "journal.md").exists():
        folder.mkdir(parents=True, exist_ok=True)
        what = p.name.partition(":")[2].strip() or p.name
        (folder / "journal.md").write_text(
            f"# {what}\n\n**Project:** {mine['repo']} · **Branch:** {mine['branch']}, in the worktree {mine['tree']} · **Pull request:** none yet · **Messages:** Plannotator Inbox, not known yet\n"
            f"**Part of:** part {p.n} of the main thread {thread.folder}. What is different for a part stands in {FORM}\n"
            f"**Next:** Idea: read the list of the parts, then design this one as {FORM.parent.parent}/towpath-idea/SKILL.md says\n\n## Idea\n{what}\n")
    mine["folder"] = str(folder)


# ---- parts that decide by themselves

def own_way(thread, n):
    """What counts for the thread of a part, and what waits for the person's press"""
    return counts_for(thread.of(n))


def counts_for(mine):
    project, kind = Path(mine["repo"]), mine.get("kind") or "default"
    values, _, waits = repo.Thread(project, mine["folder"]).over(repo.read(project, kind)[1], kind)
    return values, waits


def decides(thread, n):
    """How far a part goes by itself, "design" or "full", or None when it asks. It takes both: the person chose it for this part, and what
    counts for its thread allows it"""
    if not thread.of(n).get("alone") or not thread.of(n).get("folder"):
        return None
    how = own_way(thread, n)[0]["autonomy"]
    return how if how in ALONE else None


def how_far(thread, n):
    """What the plan of a part waits for, in the words for its agent"""
    how = decides(thread, n)
    if not how:
        return "The yes to your plan does not start the build: tell the main agent APPROVED: PLAN, end your turn, and build when it says so, because it counts who is at work."
    kind = thread.of(n).get("kind") or "default"
    of_kind = f" This holds for work of the kind {kind} only: note your version with --kind {kind}. When your work turns out to be of another kind, tell the main agent." if len(kinds_of(thread, n)) > 1 else ""
    return (f'You decide by yourself, at autonomy = {how}. {FORM} says under "When you decide by yourself" what that means. Neither your plan nor your result waits for a yes.{of_kind} '
            "When the plan stands, tell the main agent PLANNED, end your turn, and build when it says so, because it counts who is at work.")


def kinds_of(thread, n):
    return repo.read(Path(thread.of(n)["repo"]), "default")[0].kinds


def ask_again(thread, n):
    """Takes back that a part decides by itself, and what was pressed for it. What its thread wanted before that counts again"""
    mine = thread.of(n)
    if mine.pop("alone", None):
        before = mine.pop("before", {"autonomy": [None, False], "ask": [None, False]})
        with repo.alone(Path(mine["repo"]), mine["folder"]) as own:
            if drops := [field for field, (_, pressed) in before.items() if field in own.wants and not pressed]:   # else a wish that nobody pressed for would count by the press for the part
                repo.change(own, [], drops)
            if back := [f"{field}={','.join(value) or 'none' if isinstance(value, list) else value}" for field, (value, _) in before.items() if value is not None]:
                repo.change(own, back, [])
    mine.pop("kind", None)


def set_state(thread, new):
    """Several parts at once, where the program itself knows what is true"""
    parts = thread.read()
    for n, state in new.items():
        p = parts.part(n)
        p.state = state
        parts.put(p)
    parts.settle()
    thread.write(List(parts.text()))


def unhold(thread, ns):
    """A part that waited for the press goes back to where it was"""
    states = {n: thread.of(n).pop("held") for n in ns if thread.of(n).get("held")}
    now = thread.read().parts
    if states := {n: "can start" if re.fullmatch(APPROVED, state) else state for n, state in states.items() if now[n].state == PRESS}:
        set_state(thread, states)


def named_thread(thread, p):
    """Raises Stop when the list names an existing thread for this part, and nobody has taken it yet"""
    there = re.search(r"\(the thread `?([\w./-]+)`?\)", p.name)
    if there and not thread.of(p.n).get("folder"):
        raise Stop(f"part {p.n} is to be the thread {there[1]}. Take it first: take {p.n} {there[1]}")


def alone(thread, which, back=False, autonomy=None, ask=None, kind=None):
    parts = thread.read()
    live = [n for n in parts.order() or parts.parts if status(parts.parts[n].state) not in ("done", "dropped") and not thread.of(n).get("closed")]
    ns = live if which == "all" else numbers(which)
    if not ns:
        raise Stop("write the numbers of the parts, such as 2,3, or all")
    if gone := [n for n in ns if parts.part(n).n not in live]:
        raise Stop(f"part {said(gone)} is out, dropped or a closed thread")
    if back:
        for n in ns:
            ask_again(thread, n)
        thread.keep()
        unhold(thread, ns)
        print(f"Part {said(ns)} asks the person again, about its plan and its result too. Tell it, when it is at work already")
        return
    if autonomy not in (None, *ALONE):
        raise Stop(f"autonomy={' or autonomy='.join(ALONE)}. At the other steps a part asks")
    of_kind = {}
    for n in ns:   # all of them are looked at before anything is written
        named_thread(thread, parts.parts[n])
        project = git_folder(thread, parts.parts[n])
        kinds = repo.read(project, "default")[0].kinds
        of_kind[n] = kind or thread.of(n).get("kind") if len(kinds) > 1 or kind and len(ns) == 1 else "default"
        if of_kind[n] not in kinds:
            raise Stop(f"{project.name} has {'no kind of work ' + kind if kind else 'several kinds of work, and what the person allows holds for one of them'}. Say of which kind part {n} is, with kind=. It has: {', '.join(kinds)}. Nothing was changed")
    if ask is not None and (odd := [a for a in ask.split(",") if a.strip() not in (*ASKS, "", "none")]):
        raise Stop(f"ask={ask}: there is no {', '.join(odd)}. There is: {', '.join(ASKS)}")
    ended = []
    for n in ns:
        mine = thread.of(n)
        worktree(thread, parts, parts.parts[n])
        part_folder(thread, parts.parts[n])
        had = decides(thread, n)
        mine["kind"] = of_kind[n]
        with repo.alone(Path(mine["repo"]), mine["folder"]) as own:
            step = autonomy or (mine.get("alone") and own.wants.get("autonomy")) or "full"   # what nobody names stays as it is
            new = {"autonomy": step} | ({"ask": ask} if ask is not None else {})
            if repo.read(Path(mine["repo"]), of_kind[n])[1][EACH] == "approve" and own.wants.get(EACH, "approve") == "approve":
                new[EACH] = "write"
            before = mine.setdefault("before", {})
            for field in new:
                allowed = own.allowed.get(of_kind[n], {})
                before.setdefault(field, [own.wants.get(field), field in own.wants and field in allowed and not repo.looser(field, allowed[field], own.wants[field])])
            repo.change(own, [f"{field}={value}" for field, value in new.items()], [])
        mine["alone"] = True
        if had and not decides(thread, n):
            ended.append(n)
    thread.keep()
    waits = {n: w for n in ns if (w := own_way(thread, n)[1])}
    unhold(thread, [n for n in ns if n not in waits])
    if free := [n for n in ns if n not in waits]:
        print(f"Part {said(free)} may decide by itself already ({', '.join(dict.fromkeys(str(decides(thread, n)) for n in free))}), by the file of its repo or by an earlier press. Tell it, when it is at work already")
    if waits:
        working = [n for n in waits if thread.of(n).get("agents")]
        states = {n: parts.parts[n].state for n in waits if n not in working and parts.parts[n].state != PRESS}
        for n, state in states.items():
            thread.of(n)["held"] = state
        if states:
            set_state(thread, dict.fromkeys(states, PRESS))
        file, text = thread.folder / f"card-{'-'.join(map(str, waits))}.md", card(thread, parts, waits)
        file.write_text(text + "\n")   # agents cut the card out of what is printed here, and lost the parts or the button
        first = [n for n in waits if n not in working]
        print(f"Part {said(waits)} wait{'s' if len(waits) == 1 else ''} for the person's press. The card stands in {file}. Put your own words above it in that file and send the whole file, with every part, the table and the button."
              + (f" Start part {said(first)} after the press." if first else "") + (f" Part {said(working)} is at work already: tell it when the press has come." if working else "")
              + (f" Until then part {said(ended)} asks again, because more freedom than before ends what was pressed earlier. Tell it, when it is at work already." if ended else "") + f" The card:\n\n{text}")


def still_asks(thread, n):
    """What a part asks the person about once the card is pressed, in words"""
    values = own_way(thread, n)[0]
    wants = repo.Thread(Path(thread.of(n)["repo"]), thread.of(n)["folder"]).wants
    ask = list(wants.get("ask", values["ask"]))
    if wants.get("autonomy") == "design" and "decided" not in ask:
        ask.append("decided")
    each = ["each OpenSpec change before it is built, as you wanted for this part"] if wants.get(EACH, values[EACH]) == "approve" else []
    return "; ".join([ASKS[a] for a in ASKS if a in ask] + each) or "nothing"


def card(thread, parts, waits):
    """One press for several parts. It names each of them, what each may do then, and what it still asks"""
    same = {}   # parts that get the same stand together: with ten of them the card would else be as long as ten
    for n, fields in waits.items():
        same.setdefault(json.dumps([fields, still_asks(thread, n)]), []).append(n)
    shown = lambda fields: repo.table(fields).replace(repo.SAYS["autonomy", "design"], "the plan of the whole stays yours, the agent decides the rest of its part")   # its own plan waits for no yes
    tables = [line for ns in same.values() for line in (
        *(f"- **{n}.** {parts.parts[n].name}" for n in ns), "",
        shown(waits[ns[0]]).replace("| The repo | This thread,", f"| {'Its repo' if len(ns) == 1 else 'Their repos'} | {'This part' if len(ns) == 1 else 'These parts'},"), "",
        f"**You are still asked about:** {still_asks(thread, ns[0])}.", "")]
    kinds = {}
    for n in waits:
        if len(kinds_of(thread, n)) > 1:
            kinds.setdefault(thread.of(n)["kind"], []).append(n)
    words = [str(Path(__file__).resolve()), "--thread", str(thread.folder), "allow", ",".join(map(str, waits)), print_for(thread, waits)]
    return "\n".join([
        *tables, ":::run",
        f"Let part {said(waits)} decide by {'itself' if len(waits) == 1 else 'themselves'}",
        f"{'It asks' if len(waits) == 1 else 'They ask'} you only what stands above. You see the result{'' if len(waits) == 1 else 's'} at the end, when all parts are checked together, and nothing goes out before your yes to that."
        + "".join(f" For part {said(ns)} it holds for work of the kind {kind}." for kind, ns in kinds.items())
        + " No other part gets this. It ends with the part. To take it back, say so: that needs no press.", "", "```sh", shlex.join(words), "```", ":::"])


def print_for(thread, waits):
    """Stands for the card: `repo.allow` makes the same out of what waits then"""
    cards = [(repo.Thread(Path(thread.of(n)["repo"]), thread.of(n)["folder"]), n) for n in waits]
    whole = [(own, n, repo.waiting(Path(thread.of(n)["repo"]), own, thread.of(n)["kind"])) for own, n in cards]
    return repo.fingerprint([(own.id, thread.of(n)["kind"], w) for own, n, w in sorted(whole, key=lambda one: one[0].id)])


def allow(thread, which, seen):
    """The person's press. repo.py looks who runs this"""
    ns = numbers(which)
    if not ns or any(not thread.of(n).get("alone") for n in ns):
        raise Stop("Not allowed: these parts do not wait for a press any more. Ask the agent for a new card")
    repo.allow([(thread.of(n)["repo"], thread.of(n)["folder"], thread.of(n)["kind"]) for n in ns], seen)


# ---- threads that exist already

def closed(text, name):
    """The line of a journal that says that its thread is at its end, or None. Only its last line and its Next can say it"""
    lines = text.strip().splitlines()
    said = [lines[-1], *re.findall(r"^\*\*Next:\*\*.*", text.split("\n## ")[0], re.M)]
    return next((line for line in said if re.search(CLOSED.format(name=re.escape(name)), line, re.I) and not NOT_YET.search(line)), None)


def at_work(thread, folder):
    """What the sessions do now whose last work was on a thread, as the Inbox knows it: (session, state) of each that has not ended. The main agent is none of them, also when that thread was its own once"""
    main = {repo.session(), *(s for s, n in thread.kept.get("sessions", {}).items() if n == "main")}
    out, asked = [], False
    for note in sorted((Path(os.environ.get("TOWPATH_SESSIONS") or repo.ROOT / "sessions")).glob("*")):
        lines = [line for line in note.read_text().splitlines() if "\t" in line]
        if note.name not in main and lines and os.path.realpath(lines[-1].partition("\t")[0]) == str(folder):   # the newest stands last
            if not asked:
                try:
                    agents({})   # else an Inbox that is off would look like one that does not know the session
                except (Stop, subprocess.TimeoutExpired, ValueError, KeyError) as e:
                    raise Stop(f"the Inbox does not answer, so nobody knows whether a session is at work on {folder.name}: {' '.join(str(e).split())}") from e
                asked = True
            try:
                state = json.loads(inbox("agents", "show", note.name, "--json"))["agent"]["state"]
            except (Stop, subprocess.TimeoutExpired, ValueError, KeyError):
                continue   # the Inbox does not know it, or not any more
            if state != "ended":
                out.append((note.name, state))
    return out


def give_back(thread, n):
    """Undoes `take`, as long as no agent has worked on it as a part"""
    mine = thread.of(n)
    if not mine.get("taken"):
        raise Stop(f"part {n} is no thread that was there before")
    if mine.get("agents"):
        raise Stop(f"part {n} had an agent already. Drop the part, and the thread goes on alone")
    if mine.get("tree") and not mine.get("theirs") and Path(mine["tree"]).exists():
        repo.git(Path(mine["repo"]), "worktree", "remove", mine["tree"])   # git refuses when something in it is not committed
        Path(mine["tree"]).parent.rmdir()
    release(thread, n)
    unhold(thread, [n])
    name, project = Path(mine["folder"]).name, Path(mine["repo"])
    if mine.get("fresh") and (head := head_of(thread, n)) and repo.contains(project, repo.newest(project)[0], head):
        repo.git(project, "branch", "--quiet", "-D", mine["branch"])   # `take` made it, and it holds nothing
    thread.kept["parts"][str(n)] = {k: v for k, v in mine.items() if k in ("questions", "how")}
    thread.keep()
    set_state(thread, {n: "designing"})   # what was approved in that thread says nothing about another one
    print(f"The thread {name} is no part any more, and is as it was. Part {n} has no thread now, and is designing again")


def release(thread, n):
    """A thread that was there before goes on alone"""
    mine = thread.of(n)
    (Path(mine["folder"]) / PART_OF).unlink(missing_ok=True)
    ask_again(thread, n)
    mine["released"] = True
    thread.keep()


def back_in(thread, n):
    mine = thread.of(n)
    mine.pop("released", None)
    if not mine.get("closed"):
        write_part_of(thread, n)
    thread.keep()


def take(thread, n, name, branch=None, says=None):
    """Nothing is written into the journal and the plan. That it is a part stands in a file beside them"""
    parts = thread.read()
    p, mine, project = parts.part(n), thread.of(n), git_folder(thread, parts.part(n))
    if mine.get("folder"):
        raise Stop(f"part {n} has a thread already: {mine['folder']}" + (f". To give it back: take {n} not" if mine.get("taken") else ""))
    folder = Path(name).expanduser() if "/" in name and not (THREADS / name).is_dir() else THREADS / name if "/" in name else THREADS / project.name / name
    folder = Path(os.path.realpath(folder))
    if not (folder / "journal.md").is_file():
        raise Stop(f"there is no thread in {folder}")
    text = (folder / "journal.md").read_text()
    head = text.split("\n## ")[0]
    if (folder / "parts.json").exists():
        raise Stop(f"{folder.name} is a main thread itself, and a part has no parts of its own")
    if "**Part of:**" in head or (folder / PART_OF).exists() or any(q.get("folder") == str(folder) for q in thread.kept["parts"].values()):
        raise Stop(f"{folder.name} is a part of a larger work already")
    there = re.search(r"\*\*Project:\*\* `?([~/][^`·\n]*)", head)
    if there and os.path.realpath(repo.main_folder(Path(there[1].strip()).expanduser())) != os.path.realpath(repo.main_folder(project)) or not there and folder.parent.name != project.name:
        raise Stop(f"{folder.name} is a thread of {there[1].strip() if there else folder.parent.name}, and part {n} is in {project}")
    named = branch or (re.findall(r"\*\*Branch:\*\* `?([\w./-]*\w)", head) or [""])[0]
    line = closed(text, folder.name)
    over, busy = says == "yes" or says is None and bool(line), at_work(thread, folder)
    if now := [state for _, state in busy if state in ("working", "waiting")]:
        raise Stop(f"a session is at work on {folder.name} (it is {now[0]}), and two agents must not share a thread. When it is done, the person closes it. Then take the thread")
    fresh = not over and named.lower() in ("", "none", "no", "not") and not branch and not (folder / "reports/build.md").exists()   # as in Idea, before anything is built
    if fresh:
        named = folder.name
        if not repo.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{named}"], project, good=(0, 1))[0]:
            raise Stop(f"the head of its journal names no branch, and there is one called {named}. Say which one holds the work: branch=...")
    elif not named or repo.run(["git", "show-ref", "--verify", "--quiet", f"refs/heads/{named}"], project, good=(0, 1))[0]:
        raise Stop(f"the repo has no branch {named or 'that the head of its journal names'}. Say which one holds the work: branch=...")
    if other := [int(m) for m, q in thread.kept["parts"].items() if q.get("branch") == named and q.get("repo") == str(project)]:
        raise Stop(f"part {said(other)} is on the branch {named} already")
    trees = {b.partition("branch refs/heads/")[2].split("\n")[0]: b.split("\n")[0].removeprefix("worktree ") for b in repo.git(project, "worktree", "list", "--porcelain").split("\n\n") if "branch refs/heads/" in b}
    if not over and named == (repo.newest(project)[1] or "").rpartition("/")[2]:
        raise Stop(f"the work of {folder.name} stands on {named}, the main branch, and a part has a branch of its own. Give it one first, and name it with branch=...")
    if not over and named in trees and os.path.realpath(trees[named]) == os.path.realpath(repo.main_folder(project)):
        raise Stop(f"the branch {named} is open in {trees[named]}, the person's own checkout, and an agent must not work there. When they have switched it to another branch, take the thread again: it gets a worktree of its own")
    if not over and named in trees and not Path(trees[named]).is_dir():
        raise Stop(f"git still knows a worktree of {named} in {trees[named]}, and that folder is gone. Run git worktree prune in {project}, and take the thread again")
    mine |= {"fresh": fresh, "taken": True, "folder": str(folder), "repo": str(project), "branch": named} | ({"tree": trees[named], "theirs": True} if named in trees and not over else {}) | ({"closed": True} if over else {})
    if not over:
        worktree(thread, parts, p)
        write_part_of(thread, n)
    thread.keep()
    print(f"The thread {folder.name} is part {n} now. Its folder is {folder}, its branch {named}" + ("" if over else f", its worktree {mine['tree']}" + (", which was there before and stays at the end" if mine["theirs"] else "")))
    tip = repo.git(project, "rev-parse", f"refs/heads/{named}")
    begins, place, _ = repo.newest(project)
    if over:
        print(f"It is closed{', as you say' if says else f', by its line {json.dumps(line.strip(), ensure_ascii=False)}'}, so it gets no agent. When that is wrong: take {n} not, and then take it with closed=no. {'Its work is on ' + place if repo.contains(project, begins, tip) else 'Its branch is not on ' + str(place) + ' as it stands: a squash looks like that, and work that went elsewhere or never went out too. Look at its pull request'}. When it is out, say so: set {n} state=out")
        return
    last = text.strip().splitlines()[-1]
    if not says and re.search(r"\bclosed\b", last, re.I):
        print(f"It is taken as open, although its journal ends with {json.dumps(last, ensure_ascii=False)}. When that says that the thread is closed: take {n} not, and then take it with closed=yes")
    if repo.git(Path(mine["tree"]), "status", "--porcelain"):
        print("Its worktree holds work that is not committed. The agent that comes finds it there")
    if busy:
        print("A session of it is still open, and does nothing now. The person closes it before you start this part, so that not two agents work on the same files")
    there = [f for f in ("plan.md", "reports/build.md", "reports/verify.md") if (folder / f).exists()]
    print(f"It has {', '.join(there) or 'no plan yet'}. {len(repo.git(project, 'rev-list', f'{begins}..{tip}').split())} commits are not on {place}, and the newest is {'noted as ' + repo.notes(project, tip)[0][1] if repo.notes(project, tip) else 'not noted as approved'}. "
          f"Read its journal, and say in the list how far it is: `can start` when the person approved its plan there and the plan of the whole changes nothing in it, else `designing`")


def write_part_of(thread, n):
    mine = thread.of(n)
    (Path(mine["folder"]) / PART_OF).write_text(
        f"# This thread is a part of a larger work\n\n**Part of:** part {n} of the main thread {thread.folder}. What is different for a part stands in {FORM}\n"
        f"**Messages:** {in_main(thread) if itself(thread.kept) else 'Plannotator Inbox, ' + (mine.get('inbox') or 'not known yet')}. The conversation that the journal names is the one from before\n"
        f"**Branch:** {mine['branch']}, in the worktree {mine['tree']}\n\nWritten by parts.py. The journal and the plan stand as they were, and the work goes on in them.\n")


def where_to_ask(thread, n):
    """Plannotator tells each agent that it starts to ask the person in that thread. So a part hears it plainly when that does not hold"""
    call = f"{Path(__file__).resolve()} --thread {thread.folder} tell main"
    if itself(thread.kept):
        alone = "You have no thread in the Inbox. Set no checklist, also when Plannotator says so. When a command of yours needs a permission, the question goes to the person by itself, and you wait. A no comes back with their words."
        if thread.questions(n) == "parts":
            return (f'Where you ask: write to the person in the main thread yourself. Give {thread.inbox} as reply_to with every message, begin it with "**Part {n}:**", and give no name for a thread. '
                    f'Tell the main agent each time that you wait for them: {call} "ASK: ...". {alone}')
        return f'Where you ask: only through the main agent, with {call} "ASK: <the whole text>". Never write to the person with the Inbox yourself. {alone}'
    if thread.questions(n) == "parts":
        return f'Where you ask: write to the person in your own thread, the one that this message stands in. Its id stands under Messages in {PART_OF if thread.of(n).get('taken') else 'your journal'}: give it as reply_to with every message, the first one too, and give no name for a thread. Tell the main agent each time that you wait for them: {call} "ASK: ..."'
    return (f'Where you ask: only through the main agent, with {call} "ASK: <the whole text>". The person does not read your own thread, so never write to them with the Inbox, '
            "and set no checklist there. The note of Plannotator says that questions go to the person in this thread. For this work that does not hold, whatever a later note says.")


def start(thread, n, **how):
    parts = thread.read()
    p, mine = parts.part(n), thread.of(n)
    if status(p.state) in ("done", "dropped"):
        raise Stop(f"part {n} is {p.state}")
    if not thread.inbox:
        raise Stop("the head of journal.md names no thread of the Inbox, and the parts are started through it")
    now = does(agents(thread.kept).get((mine.get("agents") or [None])[-1]))
    lost = now == "idle" and itself(thread.kept) and str(n) not in thread.kept.get("names", {})   # it was stopped before its first call, and nobody can reach it
    if now not in ("gone", "stopped") and "error" not in now and not lost:
        raise Stop(f'part {n} has an agent: it is {now}. Write to it with tell {n} "..."')
    if itself(thread.kept):
        program.of((mine.get("how", {}) | how).get("agent")).ready()
        try:
            join(thread, again=True)
        except Stop as e:
            why = no_swarm(e)
            raise Stop(f"NOT STARTED, because {why}. The parts talk through it, and only the person can begin it. Tell them once: " + ("switch on Swarm in Plannotator under Settings, Capabilities, and then send /swarm as a reply in this thread of the Inbox" if "swarms are off" in why else "send /swarm as a reply in this thread of the Inbox, and the parts start") + ". Then end your turn. Their message wakes you") from e
    named_thread(thread, p)
    if mine.get("closed"):
        raise Stop(f"part {n} is a thread that is closed, so it gets no agent. When its work goes on, give it back and take it as an open one: take {n} not, and then take {n} {Path(mine['folder']).name} closed=no")
    if mine.get("taken") and (now := [state for _, state in at_work(thread, Path(mine["folder"])) if state in ("working", "waiting")]):
        raise Stop(f"a session is at work on {Path(mine['folder']).name} (it is {now[0]}), and two agents must not share a thread. When it is done, the person closes it. Then start the part")
    worktree(thread, parts, p)
    part_folder(thread, p)
    if mine.get("alone") and not mine.get("agents") and {"autonomy", "ask", EACH} & set(own_way(thread, n)[1]):
        raise Stop(f"part {n} is to decide by itself, and the person has not pressed the card for it. Start it after the press. When they would rather be asked: alone {n} not")
    unhold(thread, [n])
    p = thread.read().part(n)
    mine["how"] = mine.get("how", {}) | how
    thread.keep()
    space = str(Path(thread.project).expanduser().resolve())
    known = [x["id"] for x in json.loads(inbox("projects", "list", "--json"))["projects"] if os.path.realpath(x["root"]) == space]
    if not known and not itself(thread.kept):
        raise Stop(f"the Inbox does not know {space} as a project. Send the messages of the main thread with project_path set to it")
    again = " Another agent worked on it before you. Go on from what the journal says, and do nothing twice." if mine.get("agents") else ""
    if mine.get("taken"):
        again += (f" This thread was there before the large work, and {PART_OF} in its folder says that it is a part now. Its journal and its plan stay: go on in them, and rewrite nothing that stands there. A yes of the person in it holds for what it named, "
                  f"as far as the plan of the whole changes nothing in that. The list says of your part now: {p.state}.")
    words = (f"You do part {n} of a large piece of work: {p.name}. Your thread folder is {mine['folder']}. Read its journal.md first, then {FORM}, and go on at Next.{again} "
             f"Do all work in {mine['tree']}, and read the rules of that repo there first, such as AGENTS.md and CLAUDE.md. It is a worktree of your own already: go there with cd, and use no tool that makes or enters one, because that asks the person for a permission. Call parts.py from there too: it can know you by that place. {how_far(thread, n)}\n\n{where_to_ask(thread, n)}")
    options = {k: mine["how"][k] for k in ("model", "effort") if mine["how"].get(k)}
    if mine["how"].get("agent") == "antigravity":
        words += f" You are an agent of agy: read {FORM.parent}/agy.md before your first command."
    if itself(thread.kept):
        launch(thread, p, words, space, options)
    else:
        launch_in_the_inbox(thread, p, words, known[0], options)
    thread.kept.pop("ended", None)
    thread.keep()
    print(f"The agent of part {n} is started. {'It has no thread of its own. ' if itself(thread.kept) else f'Its thread in the Inbox is {mine['inbox']}. '}Its folder is {mine['folder']}, its worktree {mine['tree']}")


def launch(thread, p, words, space, options):
    """Towpath starts the agent itself, so that it has no row in the list of the person"""
    n, mine, kind = p.n, thread.of(p.n), program.of(thread.of(p.n)["how"].get("agent"))
    for before in mine.get("agents", []):
        program.holder(before).stop(before)   # else two could write in one place
    journal = Path(mine["folder"]) / "journal.md"
    if mine.get("taken"):
        write_part_of(thread, n)
    else:
        journal.write_text(re.sub(r"(\*\*Messages:\*\* )Plannotator Inbox, not known yet", lambda m: m[1] + in_main(thread), journal.read_text(), count=1))
    words = f"{words}\n\nCall this before anything else: {Path(__file__).resolve()} --thread {thread.folder} join"
    left = program.left_over(thread.folder, n) if mine["how"].get("agent") != "antigravity" else []   # agy takes them from its queue itself
    try:
        id, session = kind.start(cut(f"{thread.folder.name} {n}. {p.name}"), space, "\n\n".join([words, *left]), thread.folder, n, **options)
    except Stop:
        for one in left:
            program.put(thread.folder, n, one)
        raise
    mine["agents"] = [*mine.get("agents", []), id]
    for name in filter(None, (session, kind.known_as(id))):
        thread.kept.setdefault("sessions", {})[name] = str(n)
    thread.kept.get("names", {}).pop(str(n), None)   # the agent before it had that name in the swarm


def in_main(thread):
    return f"in the main thread, {thread.inbox}, which is not yours: never archive it"


def launch_in_the_inbox(thread, p, words, project, options):
    """The way of the works that began before Towpath started the agents itself"""
    n, mine = p.n, thread.of(p.n)
    # An open thread holds its name in the Inbox, so the one of the agent before is archived, and the new one gets a number.
    count = len(mine.get("agents", []))
    name = cut(f"{n}. {p.name}") if not count else cut(f"{n}. ({count + 1}) {p.name}")
    if count:
        try:
            inbox("call", "resolve_message", json.dumps({"message_id": mine["inbox"]}))
        except Stop as e:
            print(f"The thread of the agent before could not be archived: {e}")
    options = [w for name, value in options.items() for w in (f"--{name}", value)]
    out = json.loads(inbox("agents", "start", words, "--project", project, "--agent", mine["how"].get("agent", "claude-code"), *options,
                           "--name", name, "--key", f"{thread.folder}-{n}-{count}-{print_of(str(mine.get('agents')))[:8]}", "--json"))
    mine["agents"], mine["inbox"] = [*mine.get("agents", []), out["launch"]["id"]], out["thread"]["id"]
    journal = Path(mine["folder"]) / "journal.md"
    if mine.get("taken"):
        write_part_of(thread, n)
    else:
        journal.write_text(re.sub(r"(\*\*Messages:\*\* Plannotator Inbox, )(not known yet|msg_\w+)", lambda m: m[1] + mine["inbox"], journal.read_text(), count=1))
    thread.kept.get("names", {}).pop(str(n), None)   # the agent before it had that name in the swarm


def tell(thread, whom, text):
    """Through the ghost thread of the swarm when there is one, else into the thread of the other agent"""
    if whom != "main":
        there = thread.of(int(whom)) if whom in thread.kept["parts"] else {}
        if not there.get("agents"):
            raise Stop(f"part {whom} has no agent yet")
        place, now = there.get("inbox"), does(agents(thread.kept).get(there["agents"][-1]))
        if now == "gone":
            raise Stop(f"the agent of part {whom} is gone, so nobody would read that. Give the part a new one: start {whom}")
        if itself(thread.kept) and program.program_of(there["agents"][-1]) == "antigravity":   # no swarm wakes it, so the words wait in its queue
            program.put(thread.folder, whom, f"The main agent says: {text}" if thread.me == "main" else text)
            print(f"Said to part {whom}. It reads it when its turn has ended")
            if now == "stopped":
                now = program.holder(there["agents"][-1]).wake(there["agents"][-1], WAKES)
                print(f"It had stopped, and now it is {now}." + ("" if now in ("working", "waiting", "idle") else f" It does not start again, so give the part a new agent: start {whom}"))
            return
    elif thread.me == "main":
        raise Stop("you are the main agent")
    else:
        n = int(thread.me)
        if re.match(r"\W*PLANNED\b", text) and not decides(thread, n):
            raise Stop("NOT SENT: you do not decide by yourself, so your plan waits for the yes of the person. Ask for it: ASK: PLAN ...")
        if re.match(r"\W*ASK\b", text) and (how := decides(thread, n)):
            may = list(dict.fromkeys([*own_way(thread, n)[0]["ask"], *(["decided"] if how == "design" else [])]))   # there the plan of the whole is the person's in any case
            if not re.match(rf"\W*ASK\W+({'|'.join(may) or '$^'})\b", text):
                raise Stop("NOT SENT: you decide by yourself, and the person hears only the critical decisions that `ask` names. " + (f"When it is one, begin with its name, such as ASK: {may[0]}: ... It can be: {', '.join(may)}. " if may else "It names none. ")
                           + "Else decide it, go on, and name it in reports/summary.md. When you cannot go on at all, it is BLOCKED: ...")
        if re.match(r"\W*READY\b", text):   # else it shows only at the check of the whole, when this agent does something else
            try:
                version(thread, SimpleNamespace(n=n))
            except Stop as e:
                raise Stop(f"NOT SENT, and the main agent does not know that you are ready: {e}. When the person said yes to exactly this version, you note it, and nobody else: "
                           f"{Path(__file__).resolve().parent}/repo.py note approved --thread {thread.of(int(thread.me))['folder']} <commit>, in your worktree. Where nobody is asked, because you decide by yourself or ship.review is automated, it is note verified. Then say READY again") from e
            report = Path(thread.of(n)["folder"]) / "reports/verify.md"
            if not report.is_file():
                raise Stop(f"NOT SENT, and the main agent does not know that you are ready: there is no {report}. No phase is left out, also when the part is small. Do {FORM.parent.parent}/towpath-verify/SKILL.md, and say READY again")
            if decides(thread, n) and not (report := report.with_name("summary.md")).is_file():
                raise Stop(f"NOT SENT, and the main agent does not know that you are ready: there is no {report}. The person has seen nothing of your part yet, so it says what you decided for them. {FORM} names what stands in it. Then say READY again")
        place, text = thread.inbox, f"Part {thread.me}: {text}"
    why = through_swarm(thread, whom, text)
    if why == NOT_IN and itself(thread.kept) and whom != "main":
        thread.kept.setdefault("held", {}).setdefault(whom, []).append(text)
        thread.keep()
        print(f"Kept for part {whom}, which has not joined the swarm yet. It reads this when it does")
        if now in ("stopped", "idle"):
            print(f"But its agent is {now}, and began nothing. Give the part a new one, which reads this: start {whom}")
        return
    elif why and itself(thread.kept):
        raise Stop(f"NOT SENT, because {why}")
    elif why is None:
        print(f"Said to {'the main agent' if whom == 'main' else f'part {whom}'}, behind the ghost of the main thread")
    else:
        got = json.loads(inbox("agents", "start", text, "--thread", place, "--json"))["delivery"]["state"]
        print(f"Written into {'the main thread' if whom == 'main' else f'the thread of part {whom}'}, where the person sees it too, because {why}. It is {got}")
    if whom == "main" and itself(thread.kept):
        wake_the_lead(thread.kept, thread.inbox)
    if whom != "main" and now == "stopped":   # a message starts it again, but not when its session was removed
        if itself(thread.kept):   # nobody else starts it. What was said waits for it in the swarm
            try:
                now = program.holder(there["agents"][-1]).wake(there["agents"][-1], WAKES)
            except Stop as e:
                print(e)
        else:
            for _ in range(int(WAKES)):
                time.sleep(1)
                if (now := does(agents(thread.kept).get(there["agents"][-1]))) in ("working", "waiting", "idle"):
                    break
        print(f"It had stopped, and now it is {now}." + ("" if now in ("working", "waiting", "idle") else f" It does not start again, so give the part a new agent: start {whom}"))


def begin(thread):
    """The first call of a part: from now on it is reached through the swarm"""
    join(thread)
    print(f"You are {thread.kept['names'][thread.me]['name']} in the swarm")
    if words := thread.kept.get("held", {}).pop(thread.me, []):
        thread.keep()
        print("The main agent said to you before you were there:\n\n" + "\n\n".join(words))


def join(thread, again=False):
    """Gives this session its name in the swarm, when it has none yet. `again` asks the Inbox in any case, because a swarm can have ended"""
    names, session = thread.kept.setdefault("names", {}), own_tag()
    if names.get(thread.me, {}).get("session") == session:
        if again:
            inbox("swarm", "join", thread.inbox, "--as", names[thread.me]["name"])
        return
    name = "Main" if thread.me == "main" else f"Part {thread.me}"
    for count in range(1, 9):
        try:
            inbox("swarm", "join", thread.inbox, "--as", name + (f" ({count})" if count > 1 else ""))
            break
        except Stop as e:   # an agent that is gone keeps its name in the swarm
            if "name_taken" not in str(e):
                raise
    names[thread.me] = {"session": session, "name": name + (f" ({count})" if count > 1 else "")}
    thread.keep()


NOT_IN = "that agent is not in the swarm yet"


def no_swarm(e):
    return "the main thread is no swarm" if "not_a_swarm" in str(e) else "swarms are off in Plannotator (Settings, Capabilities)" if "swarm_off" in str(e) else NOT_IN if "member_not_found" in str(e) else f"the swarm refused it ({e})"


def through_swarm(thread, whom, text):
    """None when it is said there, else why it is not"""
    names = thread.kept.setdefault("names", {})
    try:
        join(thread)
        if whom not in names:
            return NOT_IN
        inbox("swarm", "say", text, "--to", names[whom]["name"], "--thread", thread.inbox)
    except Stop as e:
        return no_swarm(e)


def by_itself(thread, n):
    if not thread.of(n).get("alone") or status(thread.kept.get("states", {}).get(str(n), "")) in ("done", "dropped"):
        return ""
    how = decides(thread, n)
    return f" · decides by itself ({how})" if how else " · is to decide by itself, and waits for the person's press"


def look(thread):
    parts, there = thread.read(unseen=True), agents(thread.kept)
    for n, p in parts.parts.items():
        mine = thread.of(n)
        agent = there.get((mine.get("agents") or [None])[-1])
        now = does(agent) if mine.get("agents") else "not started"
        if itself(thread.kept) and now == "asks in its own window" and asks_permission(n, messages(thread.inbox)):
            now = "waits for the person, who is asked for a permission in the main thread"
        print(f"{n}. {cut(p.name)}\n   list: {p.state} · agent: {now}{quiet_for(agent) if now not in ('working', 'not started') else ''} · asks {'through the main agent' if thread.questions(n) == 'main' and itself(thread.kept) else 'by itself in the main thread' if itself(thread.kept) else 'in the main thread' if thread.questions(n) == 'main' else 'in the thread of the part'}{by_itself(thread, n)}"
              + (f" {f" · Inbox: {mine['inbox']}" if mine.get('inbox') else ""} · folder: {mine['folder']} · worktree: {mine['tree']}" if mine.get("agents") else ""))


def not_closed(folder):
    """What a thread lacks at its end, or nothing"""
    last = (folder / "journal.md").read_text().strip().splitlines()[-1]
    if not re.search(r"\bclosed\b", last, re.I) or NOT_YET.search(last):
        return "the last line of its journal does not say that it is closed"
    if not any(f.is_file() for f in (folder / "saved").rglob("*")):
        return "its folder saved/ holds no copy of the messages and sessions"


def end(thread, approved=None):
    parts = thread.read()
    if approved:
        approval(thread, approved, (thread.kept.get("checked") or {}).get("at"))
        thread.kept["yes"] = approved
    left = [n for n, p in parts.parts.items() if status(p.state) not in ("done", "dropped")]
    if left:
        raise Stop(f"part {said(left)} is not out and not dropped. Say first what becomes of it")
    trees = {n: Path(thread.of(n)["tree"]) for n in parts.parts if thread.of(n).get("tree") and Path(thread.of(n)["tree"]).exists()}
    dirty = [n for n, at in trees.items() if repo.git(at, "status", "--porcelain")]
    dirty = [n for n in dirty if not thread.of(n).get("theirs") and not thread.of(n).get("released")]   # what was there before stays, with all that is in it
    if dirty:
        raise Stop(f"the worktree of part {said(dirty)} holds work that is not committed: {', '.join(str(trees[n]) for n in dirty)}")
    apart = lambda n: thread.of(n).get("closed") or thread.of(n).get("released")   # a thread that ended before, or goes on alone
    open = {n: why for n in parts.parts if thread.of(n).get("folder") and not apart(n) and (why := not_closed(Path(thread.of(n)["folder"])))}
    if open:
        raise Stop("; ".join(f"part {said(n for n in open if open[n] == why)} has not closed its thread: {why}" for why in dict.fromkeys(open.values())) + f". {FORM.parent.parent}/towpath-ship/after-their-answer.md says how, under \"Close the thread\". Tell it that it is out, and when its agent is gone, close the thread yourself: {', '.join(thread.of(n)['folder'] for n in open)}")
    for n in parts.parts:   # what the person allowed a part ends with it, also when its agent did not come to that
        own = thread.of(n).get("folder") and not apart(n) and repo.Thread(thread.of(n)["repo"], thread.of(n)["folder"])
        if own and (own.file.exists() or own.record.exists()):
            repo.close(thread.of(n)["repo"], thread.of(n)["folder"])
    agents(thread.kept)   # when nobody can say what they do, the work is not ended: the watcher would go, and they would stay
    thread.kept["ended"] = True
    thread.keep()
    ours = [id for mine in thread.kept["parts"].values() for id in mine.get("agents", [])]
    for _ in range(6):   # an agent that has only just begun goes on after the first stop
        there = agents(thread.kept)
        alive = [id for id in ours if does(there.get(id)) not in ("gone", "stopped")]
        for id in alive:
            program.holder(id).stop(id) if itself(thread.kept) else inbox("agents", "stop", id)
        if not alive:
            break
        time.sleep(EVERY / 5)
    else:
        print(f"These agents do not stop: {', '.join(alive)}")
    trees = {n: at for n, at in trees.items() if not thread.of(n).get("theirs")}
    for n in [n for n in trees if thread.of(n).get("released")]:   # it goes on alone, and somebody can be at it already
        if repo.git(trees[n], "status", "--porcelain") or at_work(thread, Path(thread.of(n)["folder"])):
            print(f"The worktree of part {n}, which was dropped, stays: {trees.pop(n)}. Somebody works on its thread, or something in it is not committed")
    for n, at in trees.items():
        repo.git(Path(thread.of(n)["repo"]), "worktree", "remove", str(at))
        at.parent.rmdir()
    whole = Path(thread.project).expanduser().resolve() / ".towpath" / thread.folder.name / "whole"
    for project, at in {thread.of(p.n)["repo"]: whole / folder_of(p) for p in parts.parts.values() if thread.of(p.n).get("repo")}.items():
        if at.exists():
            repo.git(Path(project), "worktree", "remove", "--force", str(at))   # `check` made it, and it holds nobody's work
            while at != whole and not any(at.parent.iterdir()):
                at = at.parent
                at.rmdir()
    if hasattr(thread.place(), "close"):
        try:
            print(f"{thread.place()} {thread.place().close()}")
        except (Stop, subprocess.TimeoutExpired) as e:
            print(f"{thread.place()} IS NOT CLOSED: {' '.join(str(e).split())}. Put that right, and call end again")
        thread.place().leave()
        thread.keep()
    top = Path(thread.project).expanduser().resolve() / ".towpath"
    for folder in (top / thread.folder.name, top):
        if folder.is_dir() and not [f for f in folder.iterdir() if f.name != ".gitignore"]:
            (folder / ".gitignore").unlink(missing_ok=True)
            folder.rmdir()
    print(f"{len(trees)} worktrees are removed, and the agents and the watcher are stopped. The branches and the thread folders stay")
    away = (thread.folder / "put-away").read_text().split() if (thread.folder / "put-away").exists() else []
    if there := [p for p in map(thread.of, parts.parts) if p.get("folder") and p.get("inbox") and not p.get("released") and p["inbox"] not in away]:
        print("The conversations of these parts are still in the person's list. When yours has left it, by its card or by the settings of your thread, it took them with it. For one that is still there, these take them off too:")
        for p in there:
            print("  " + shlex.join([str(Path(__file__).resolve().parent / "archive.py"), "--thread", p["folder"], "--messages", p["inbox"], "--archive", "yes"]))


# ---- the check of the whole, and the way out

def held(thread, parts):
    """The parts that are ready, in the order of what they need"""
    return [parts.parts[n] for n in parts.order() or parts.parts if parts.parts[n].state == "ready"]


def version(thread, p):
    """The version of a part that is ready: its commit. Raises Stop when it is not the one that the person knows"""
    mine = thread.of(p.n)
    if not mine.get("tree"):
        raise Stop(f"part {p.n} has no worktree, so nobody knows its version")
    project, tree = Path(mine["repo"]), Path(mine["tree"])
    if tree.exists() and repo.git(tree, "status", "--porcelain"):
        raise Stop(f"part {p.n} has work in {tree} that is not committed")
    head = repo.git(project, "rev-parse", f"refs/heads/{mine['branch']}")
    if not repo.notes(project, head):
        raise Stop(f"nobody has noted {head[:12]}, the version of part {p.n}, as approved. The part asks the person for it, and then notes it")
    kinds = {kind for kind, _, _ in repo.notes(project, head)}
    if not yes_to(project, head) and decides(thread, p.n) and kinds != {mine.get("kind") or "default"}:
        raise Stop(f"{head[:12]}, the version of part {p.n}, is noted for the kind of work {said_words(kinds)}, and the part decides by itself for the kind {mine.get('kind') or 'default'} only. Another kind takes a press of its own: the main agent asks for it with alone {p.n} kind=...")
    if not yes_to(project, head) and rules(project, head)[1]["ship.review"] != "automated" and not decides(thread, p.n):
        raise Stop(f"{head[:12]}, the version of part {p.n}, is noted as verified only, and the person has not said that it is right. The part asks them, and then notes it as approved")
    return head


def said_words(words):
    return " and ".join(sorted(words))


def yes_to(project, head):
    """Whether somebody noted the person's own yes to this version"""
    return any(state == "approved" for _, state, _ in repo.notes(project, head))


def unseen(thread, versions):
    """The parts that decided by themselves, and whose versions the person has not said yes to. The yes to the whole is the one for them"""
    return [n for n, head in versions.items() if thread.of(n).get("alone") and not yes_to(Path(thread.of(n)["repo"]), head)]


def new_rules(thread, versions):
    """Says which of these parts, whose result the person has not seen, change the rules of their repo"""
    return "\n".join(f"PART {n} CHANGES {repo.FILE}, the rules of its repo, and nobody has said yes to that. Name it first in your summary, with what will be different"
                     for n, head in versions.items() if repo.changes_settings(Path(thread.of(n)["repo"]), head, repo.newest(Path(thread.of(n)["repo"]))[0]))


def carries(project, head, others):
    """Which of the other versions, each a part of the same repo, this one holds already"""
    return [n for n, other in others.items() if other != head and repo.contains(project, head, other)]


def left_out(thread, parts, project, versions, main):
    """Raises Stop when a version holds the work of a part that was dropped"""
    gone = [f"^refs/heads/{thread.of(n)['branch']}" for n, p in parts.parts.items() if p.state == "out" and thread.of(n).get("repo") == project]   # a squash leaves other commits on the main branch
    for p in parts.parts.values():
        mine = thread.of(p.n)
        if not p.state.startswith("dropped") or mine.get("repo") != project or not mine.get("branch"):
            continue
        before = [versions[n] for n in p.needs if n in versions and thread.of(n).get("repo") == project]
        own = repo.git(Path(project), "rev-list", f"refs/heads/{mine['branch']}", f"^{main}", *(f"^{v}" for v in before), *gone).split()
        for n, version in versions.items():
            if thread.of(n)["repo"] == project and any(repo.contains(Path(project), version, commit) for commit in own):
                raise Stop(f"part {n} holds work of part {p.n}, which is dropped. Tell part {n} to take that out, or ask the person whether part {p.n} shall go out after all")


def check(thread):
    parts = thread.read()
    left = [n for n, p in parts.parts.items() if p.state not in THERE and not p.state.startswith("dropped")]
    if left:
        raise Stop(f"part {said(left)} is not ready yet")
    top = Path(thread.project).expanduser().resolve() / ".towpath" / thread.folder.name / "whole"
    there = [p for p in parts.parts.values() if p.state in THERE and thread.of(p.n).get("repo")]
    versions, mains = {p.n: version(thread, p) for p in held(thread, parts)}, {}
    for project in sorted({thread.of(p.n)["repo"] for p in there}):
        commit, place, old = repo.newest(project)
        if old:
            raise Stop(f"the server of {Path(project).name} does not answer: {old}")
        mains[project], at = commit, top / next(folder_of(p) for p in there if thread.of(p.n)["repo"] == project)
        if at.exists():
            repo.git(Path(project), "worktree", "remove", "--force", str(at))   # made here, and nobody's work
        at.parent.mkdir(parents=True, exist_ok=True)
        repo.git(Path(project), "worktree", "add", "--quiet", "--detach", str(at), commit)
        left_out(thread, parts, project, versions, commit)
        for p in held(thread, parts):
            if thread.of(p.n)["repo"] == project:
                try:
                    repo.git(at, "-c", "user.name=Towpath", "-c", "user.email=towpath@localhost", "merge", "--quiet", "--no-edit", versions[p.n])
                except Stop as e:
                    repo.git(at, "merge", "--abort", good=(0, 128))
                    raise Stop(f"part {p.n} does not fit onto what is there and the parts before it: {e}. It has to take that in, and then ask again") from e
        print(f"{Path(project).name}: {place} at {commit[:12]}" + "".join(f", with part {p.n} at {versions[p.n][:12]}" for p in held(thread, parts) if thread.of(p.n)["repo"] == project))
    before, new = thread.kept.get("checked") or {}, {str(n): v for n, v in versions.items()}
    had = before.get("versions") or {}
    same = new and new.items() <= had.items() and all(parts.parts[int(n)].state == "out" for n in had if n not in new)
    since = before.get("at") if same else None   # a yes to the same versions holds, also when it was checked again
    thread.kept["checked"] = {"versions": new, "mains": mains, "at": since or datetime.now().astimezone().isoformat()}
    thread.keep()
    print(f"They lie beside each other in {top}. Try the whole there. `out` brings out only these versions")
    if fresh := unseen(thread, versions):
        whole = b""
        for project in sorted({thread.of(n)["repo"] for n in fresh}):
            name = folder_of(next(p for p in there if thread.of(p.n)["repo"] == project))
            whole += subprocess.run(["git", "diff", "--no-color", "--no-ext-diff", f"--src-prefix=a/{name}/", f"--dst-prefix=b/{name}/", mains[project], "HEAD"], cwd=top / name, check=True, capture_output=True, timeout=60).stdout
        (thread.folder / "evidence").mkdir(exist_ok=True)
        (thread.folder / "evidence/whole.patch").write_bytes(whole)
        if changed := new_rules(thread, {n: versions[n] for n in fresh}):
            print(changed)
        guided = [n for n in fresh if rules(Path(thread.of(n)["repo"]), versions[n])[1]["ship.review"] == "guided"]
        print(f"The person has seen nothing of part {said(fresh)}, which decided by {'itself' if len(fresh) == 1 else 'themselves'}. Your summary takes in what these say: {', '.join(thread.of(n)['folder'] + '/reports/summary.md' for n in fresh)}"
              + (f"\nThe repo of part {said(guided)} wants the documents of the review, {FORM.parent / 'review.md'}. They are about part {said(guided)} only. What changed stands in {thread.folder / 'evidence/whole.patch'}. "
                 f"The program of its step 4 takes the repos in this way:\n\n{FORM.parent.parent}/towpath-guards/real_lines.py \"<draft>\" \"<document>\" " + " ".join(f"{name}={shlex.quote(str(top / name))} {mains[project]} HEAD" for project, name in sorted({(thread.of(n)["repo"], folder_of(next(p for p in there if thread.of(p.n)["repo"] == thread.of(n)["repo"]))) for n in guided})) if guided else ""))


def one_out(thread, n, how):
    """Writes into the list that a part is out"""
    parts = thread.read()
    p = parts.part(n)
    p.state = "out"
    parts.put(p)
    free = parts.settle()
    thread.write(List(parts.text()))
    print(f"Part {n} is out: {how}" + "".join(f". Part {m} can start now" for m in free))


def pull_of(p):
    found = re.search(r"(?:#|/pulls?/)(\d+)$", p.pull)
    return found and found[1]


def is_out(thread, p, head):
    """Whether the server has this version already, as after the press of a button. Remembers the commit that it became there"""
    project = Path(thread.of(p.n)["repo"])
    if pull_of(p):
        pull = json.loads(repo.gh(project, "pr", "view", pull_of(p), "--json", "state,headRefOid,mergeCommit"))
        if pull["state"] == "MERGED" and pull["headRefOid"] != head:
            raise Stop(f"the pull request of part {p.n} was merged in the version {pull['headRefOid'][:12]}, and checked was {head[:12]}. Look at what went out")
        if pull["state"] == "MERGED":
            thread.kept.setdefault("ours", []).append((pull.get("mergeCommit") or {}).get("oid"))
            thread.keep()
        if pull["state"] != "OPEN":
            return pull["state"] == "MERGED"
    return repo.contains(project, repo.newest(project)[0], head)


def rules(project, head):
    """What counts for a version: the values of the repo, and the same with those of the thread that noted it"""
    file, noted = repo.settings_in(project, repo.newest(project)[0]), repo.notes(project, head)
    kinds = {kind for kind, _, _ in noted}
    kind = next(iter(kinds)) if len(kinds) == 1 and kinds <= set(file.kinds) else "default"
    return file.of(kind), repo.values_of(file, kind, repo.threads_of(project, noted)[0])


def way_of(project, head, number, by_file=False, person=False, later=False):
    """How a version goes out, `number` is that of its pull request: ("agent", what to give to repo.ship) or ("person", the command of the button). Raises Stop when it may not.

    `by_file`: what the person allowed the thread does not count, because the press named another repo than this one.
    `person`: this version holds another part, which the person ships. `later`: the yes to the whole is still to come"""
    remote = repo.the_remote(project)
    main_branch, now = repo.server(project, remote)
    values = rules(project, head)[0 if by_file else 1]
    push = values["ship.way"] == "push"
    if not push and not number:
        raise Stop("the list names no pull request for it. Give it with pull=<owner/repo#number>, or with its address")
    try:
        if push:
            repo.may_go_out(project, head, now, "push", later=later)
        elif (pull := repo.may_merge(project, number, later))["headRefOid"] != head:
            raise Stop(f"its pull request stands at {pull['headRefOid'][:12]}, and {head[:12]} was checked")
        if person or by_file and values["ship.shipped_by"] == "person":
            raise Stop("the person ships in this repo", person=True)
        return "agent", head if push else number
    except Stop as e:
        if not e.person:
            raise
    if push:
        return "person", f"env -u GIT_CONFIG_COUNT git -C {shlex.quote(str(project))} push {remote} {head}:{main_branch}"
    how = json.loads(repo.gh_repo(project, "viewerDefaultMergeMethod"))["viewerDefaultMergeMethod"].lower()
    pull = json.loads(repo.gh(project, "pr", "view", number, "--json", "headRefOid,isDraft"))
    if pull["headRefOid"] != head or pull["isDraft"]:
        raise Stop("its pull request is still a draft" if pull["isDraft"] else f"its pull request stands at {pull['headRefOid'][:12]}, and {head[:12]} was checked")
    where = repo.repo_of(project)
    return "person", f"{shlex.join(repo.program(where))} pr merge {number} -R {where} --{how} --match-head-commit {head}"


def bring_out(thread, only=None, approved=None, why=None, ship=True):
    """`ship`: False only looks at what arrived, and prints the command of the button for what the person ships"""
    parts = thread.read()
    if only is not None:
        if not why:
            raise Stop('a part goes out before the check of the whole only where the approved plan says so. Name its words: why="..."')
        if parts.part(only).state != "ready":
            raise Stop(f"part {only} is {parts.part(only).state}, and not ready")
        going, versions = [parts.part(only)], {only: version(thread, parts.part(only))}
        project = thread.of(only)["repo"]
        if unseen(thread, versions) and thread.of(only).get("ready_as") not in (None, versions[only]):
            raise Stop(f"part {only} has another version than the one that was ready, {thread.of(only)['ready_as'][:12]}. Say ready again: set {only} state=ready. Then show the person this version, and ask for a new yes")
        left_out(thread, parts, project, versions, repo.newest(project)[0])
        if [n for n in parts.part(only).needs if parts.parts[n].state != "out"]:
            raise Stop(f"part {only} needs {said(parts.part(only).needs)}, and that is not out")
    else:
        checked = thread.kept.get("checked")
        if not checked:
            raise Stop("nobody has checked the whole. Begin with check")
        left = [n for n, p in parts.parts.items() if p.state not in THERE and not p.state.startswith("dropped")]
        if left:
            raise Stop(f"part {said(left)} is not ready any more, so what was checked is not what would go out")
        going, versions = held(thread, parts), {p.n: version(thread, p) for p in held(thread, parts)}
        missing = [int(n) for n in checked["versions"] if parts.parts[int(n)].state not in THERE]
        if missing:
            raise Stop(f"part {said(missing)} was checked with the others and does not go out any more, so the rest was never tried without it. Run check again, and try the whole")
        other = [n for n, v in versions.items() if checked["versions"].get(str(n)) != v]
        if other:
            raise Stop(f"part {said(other)} has another version than the one that was checked. Run check again, and try the whole")
    if not going:
        print("Every part is out already")
        return None
    # What the person's button did meanwhile
    for p in reversed(list(going)):   # a later part can have brought an earlier one of the same repo with it
        if p in going and is_out(thread, p, versions[p.n]):
            inside = carries(thread.of(p.n)["repo"], versions[p.n], {q.n: versions[q.n] for q in going if thread.of(q.n)["repo"] == thread.of(p.n)["repo"]})
            for q in [q for q in going if q is p or q.n in inside]:
                one_out(thread, q.n, "its version is on the main branch" + (f", within part {p.n}" if q is not p else ""))
                going.remove(q)
    parts = thread.read()
    if only is None and going:
        ours = {*thread.kept.get("ours", []), *checked["versions"].values()}
        moved = [Path(project).name for project in sorted({thread.of(p.n)["repo"] for p in going})
                 if set(repo.git(project, "rev-list", "--first-parent", f"{checked['mains'][project]}..{repo.newest(project)[0]}").split()) - ours]
        if moved:
            raise Stop(f"the main branch of {', '.join(moved)} has moved since the check. Run check again, and try the whole")
    # A later part of the same repo often stands on the branch of the one before it. Then its version holds both, and goes out once.
    within = {}
    for p in going:
        same = {q.n: versions[q.n] for q in going if q is not p and thread.of(q.n)["repo"] == thread.of(p.n)["repo"]}
        for n in carries(thread.of(p.n)["repo"], versions[p.n], same):
            within[n] = p.n
    alone = unseen(thread, {p.n: versions[p.n] for p in going})
    if only is not None and alone and not ship and (changed := new_rules(thread, versions)):
        print(changed)
    ways, refused = {}, []
    for p in going:
        if p.n not in within:
            try:
                project = Path(thread.of(p.n)["repo"])
                ways[p.n] = way_of(project, versions[p.n], pull_of(p), person=any(last_of(within, n) == p.n and rules(project, versions[n])[1]["ship.shipped_by"] == "person" for n in within), later=p.n in alone)
            except Stop as e:
                refused.append(f"part {p.n}: {e}")
    if refused:
        raise Stop("Nothing went out. " + "; ".join(refused))
    if ship and (only is None or alone) and any(who == "agent" for who, _ in ways.values()):
        if not approved:
            raise Stop("the whole goes out with the yes of the person to it: approved=<the id of their message>" if only is None else
                       f"part {only} decided by itself, so the person has seen nothing of it. Show them its result as Ship says, and name their yes: approved=<the id of their message>. {new_rules(thread, versions)}".rstrip())
        approval(thread, approved, checked.get("at") if only is None else thread.of(only).get("ready"))
        if only is None:
            thread.kept["yes"] = approved
            thread.keep()
        for n in alone:   # it is the yes to them too: nobody asked for one before, and the summary said so
            project = Path(thread.of(n)["repo"])
            for kind in {kind for kind, _, _ in repo.notes(project, versions[n])}:
                repo.note(project, "approved", thread.of(n)["folder"], kind, versions[n])
    if only is not None:
        line = f"part {only} goes out before the rest: {why}"
        if line not in parts.text():   # it is called again after the press
            parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: {line}")
            thread.write(parts)
    button, waiting, gone = [], [], [n for n, p in parts.parts.items() if p.state == "out"]
    for p in going:
        if p.n in within:
            continue
        who, what = ways[p.n]
        brings = [p.n] + [n for n in within if last_of(within, n) == p.n]
        needs = {need for n in brings for need in parts.parts[n].needs} - set(brings) - set(gone)
        if who == "person" and needs <= {n for n, _ in button}:
            button += [(n, None) for n in brings[1:]] + [(p.n, what)]
        elif who == "agent" and not ship:
            print(f"Part {said(sorted(brings))} is brought out by you: out {f'{only} why=...' + (' approved=<the id of their yes>' if alone else '') if only is not None else 'approved=<the id of their yes>'}")
        elif who == "agent" and not needs:
            try:
                repo.ship(Path(thread.of(p.n)["repo"]), what)
            except (Stop, subprocess.TimeoutExpired) as e:
                rest = [q.n for q in going if q.n not in gone]
                raise Stop(f"STOPPED. Out: {said(sorted(gone))}. Not out: {said(rest)}. Part {p.n} was refused: {e}") from e
            is_out(thread, p, versions[p.n])
            for n in brings:
                one_out(thread, n, "by the agent" if n == p.n else f"within part {p.n}")
                gone.append(n)
                if n != p.n and pull_of(parts.parts[n]):
                    print(f"When {repo.name_of_server(Path(thread.of(n)['repo']))} shows its pull request {parts.parts[n].pull} as open still, close it with a word that it went out within part {p.n}")
        else:
            waiting.append(p.n)
    if button:
        print(f"The person brings out part {said(sorted(n for n, _ in button))}, with one button. Exactly this command:\n\n" + " && \\\n".join(what for _, what in button if what))
        print("\nIt stops at the first one that is refused. After the press, call button again: it looks at what arrived" + (f". Then part {said(waiting)} can go out too" if waiting else ""))
    elif waiting and ship:
        raise Stop(f"part {said(waiting)} still waits for something that is not out")
    return SimpleNamespace(versions={p.n: versions[p.n] for p in going}, person=sorted(n for n, _ in button), button=" && \\\n".join(what for _, what in button if what),
                           agent=sorted(n for n, (who, _) in ways.items() if who == "agent"))   # what message.py puts into the message about the whole


def last_of(within, n):
    while n in within:
        n = within[n]
    return n


# ---- the watcher: a program that looks after agents that have stopped, because nothing else wakes the main agent then

def watched(thread):
    """Whether the watcher runs. It holds this lock as long as it does"""
    with open(thread.folder / "watch.lock", "a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


def code():
    """The programs as they stand here. A watcher goes on with those that it began with"""
    return hashlib.sha256(b"".join(f.read_bytes() for f in sorted(Path(__file__).resolve().parent.glob("*.py")))).hexdigest()[:16]


def end_old_watch(thread):
    """A watcher that began before Towpath was updated makes way for a new one"""
    pid, *its = (thread.folder / "watch.lock").read_text().split() or [""]
    if its[:1] == [code()] or not pid.isdigit():
        return
    try:
        runs = subprocess.run(["ps", "-ww", "-o", "args=", "-p", pid], capture_output=True, text=True).stdout
    except OSError:
        return
    of = re.search(r" --thread (.+) watch$", runs.strip())   # the number can belong to something else by now
    if of and Path(of[1]).resolve() == thread.folder.resolve():   # one folder can have two names, such as /home and /var/home
        os.kill(int(pid), signal.SIGTERM)
        for _ in range(20):
            if not watched(thread):
                break
            time.sleep(0.1)


def pace(thread):
    """TOWPATH_WATCH of the last watcher, when it had one. Somebody set it for this work, and whoever calls next does not know of it"""
    try:
        pid, _, *its = (thread.folder / "watch.lock").read_text().split() + [""]
        if not any(its) and pid.isdigit() and watched(thread):   # one from before it stood in this file
            its = [v[14:] for v in Path(f"/proc/{pid}/environ").read_text().split("\0") if v.startswith("TOWPATH_WATCH=")]
        return {"TOWPATH_WATCH": " ".join(its).strip()} if any(its) else {}
    except (OSError, ValueError):
        return {}


def keep_watch(thread):
    """Starts the watcher when none runs and the work has agents, until its end. Passes on what it could not say"""
    kept = pace(thread)   # before the old one is ended
    if thread.kept.get("ended"):
        pass
    elif watched(thread):
        end_old_watch(thread)
    if any(p.get("agents") for p in thread.kept["parts"].values()) and not thread.kept.get("ended") and not watched(thread):
        # Without the name of this session: with it the watcher would write to the main agent as the main agent.
        nobody = kept | {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTIGRAVITY", "PLANNOTATOR_SESSION", "PLANNOTATOR_ANTIGRAVITY"))}
        with open(thread.folder / "watch.log", "a") as log:
            subprocess.Popen([sys.executable, __file__, "--thread", str(thread.folder), "watch"], cwd=thread.folder, env=nobody, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
    trouble = thread.folder / "watch.trouble"
    if trouble.exists():
        print(f"THE WATCHER COULD NOT REACH THE MAIN AGENT: {trouble.read_text().strip()}")
        if thread.me == "main":
            trouble.unlink()


def heard_before(folder):
    """When the first watcher of this work began, and the answers that the main agent has heard of. A watcher that comes after a break finds here what came meanwhile"""
    file = folder / "watch.passed"
    try:
        began, *passed = file.read_text().split()
        return datetime.fromisoformat(began), set(passed)
    except (OSError, ValueError):   # it is the first one, or the file is damaged
        now = datetime.now().astimezone()
        repo.replace(file, now.isoformat() + "\n")
        return now, set()


def watch(folder):
    lock = open(folder / "watch.lock", "a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return
    lock.truncate(0)
    print(os.getpid(), code(), os.environ.get("TOWPATH_WATCH", ""), file=lock, flush=True)
    main_inbox = re.findall(r"\*\*Messages:\*\*.*?\b(msg_\w+)", (folder / "journal.md").read_text())[0]
    since, fine, asked, tried, late, left, looked, hand, last = {}, {}, {}, {}, {}, {}, 0, {}, time.time()
    began, passed = heard_before(folder)
    log = lambda text: print(time.strftime("%Y-%m-%d %H:%M:%S"), text, flush=True)
    log("begins")
    while (folder / "parts.json").exists():
        kept, now = json.loads((folder / "parts.json").read_text()), time.time()
        if kept.get("ended"):
            break
        if now - last > QUIET:   # the computer slept, and nobody could do anything meanwhile
            since.clear()
        last = now
        try:
            there = agents(kept)
        except (Stop, subprocess.TimeoutExpired, ValueError) as e:
            log(f"the Inbox does not answer: {e}")
            time.sleep(EVERY)
            continue
        said = astray(folder, main_inbox, kept, there, passed, late, began, log)
        if itself(kept):
            left_cards(kept, there, main_inbox, said, left, log)
            wake_for_answer(folder, kept, there, said, now, log)
        else:
            put_away(folder, kept, there, tried, log)
        due = now - looked >= QUIET   # a server is not asked at every round
        if due or kept.get("list", "file") == "file":
            by_hand(folder, main_inbox, hand, due, log)
            looked = now if due else looked
        still = standing(kept, there, main_inbox, said)
        for who in [w for w in since if w not in still]:
            del since[who]
        for who in [w for w in asked if w not in still]:   # work of a few seconds is no end of it: an agent at its limit begins and breaks off again and again
            if now - fine.setdefault(who, now) >= QUIET:
                del asked[who]
        for who, (about, what, help) in still.items():
            fine.pop(who, None)
            if asked.get(who, (0, 0, about))[2] != about:   # another case than the one that was told
                asked.pop(who)
                since[who] = now
            first = since.setdefault(who, now)
            count, told, _ = asked.get(who, (0, now, about))
            if now - first < QUIET or count > 2 or count and (now - told < 2 * QUIET * count or main_works(kept, there, main_inbox)):
                continue
            name = "The main agent" if who == "main" else f"Part {who}"
            what = what.replace("{seconds}", str(int(now - first)))
            if who == "main" and count == 2 and heard(kept, there, main_inbox, told):   # it was awake since, and has a reason, such as a person who said "not yet"
                asked[who] = (3, told, about)
                continue
            asked[who] = (count + 1, told, about)
            if count == 2 or not to_main(folder, main_inbox, (f"By the list {what}. {help}" if not count else f"{name} still stands still: by the list {what}. {'When a word to it did not help, give it a new agent with' if who != 'main' else ''}{f' `start {who}`, or correct the list.' if who != 'main' else help}"), log):
                asked[who] = (3, told, about)   # the person hears it once, and then it is quiet until something changes
                if not to_person(main_inbox, f"**{name} stands still{'' if who == 'main' else ', and the main agent has not brought it back'}.** By the list {what}. Write here what shall happen. When the main agent does not answer, type `/towpath-lead {folder.name}` in a new session in the folder of the workspace.", log):
                    del asked[who]   # nobody heard it, so it begins again
                    since[who] = now
        time.sleep(EVERY)
    log("ends")


def put_away(folder, kept, there, tried, log):
    """The row of a part that is finished leaves the list of the person: it is out or dropped, its agent has closed its thread, and rests. archive.py
    copies it first, and leaves it where it is while something in it waits for the person. Then it is tried again later. It is done once: a row
    that the person took back stays"""
    done = folder / "put-away"
    before = done.read_text().split() if done.exists() else []
    for n, mine in kept["parts"].items():
        id, agent = mine.get("inbox"), there.get((mine.get("agents") or [None])[-1])
        if not id or id in before or mine.get("released") or mine.get("closed") or status(kept.get("states", {}).get(n, "")) not in ("done", "dropped") or time.time() - tried.get(n, 0) < 10 * QUIET:
            continue
        try:
            if does(agent) in ("working", "starting", "waiting", "asks in its own window") or helped(id) or not_closed(Path(mine["folder"])) or counts_for(mine)[0]["archive"] == "no":
                continue
            tried[n] = time.time()
            said = repo.run([Path(__file__).resolve().parent / "archive.py", "--thread", mine["folder"], "--messages", id, "--archive", "yes", "--row"], mine["repo"], timeout=300)[1]
            if not re.search(r"^The conversation is archived", said, re.M):
                log(f"the conversation of part {n} stays for now: {said[-300:]}")
                continue
            with open(done, "a") as f:
                print(id, file=f)
            log(f"part {n} is finished, and its conversation has left the list")
            if does(agent) not in ("gone", "stopped"):   # when it writes once more, the row comes back
                inbox("agents", "stop", agent["id"])
        except (Stop, OSError, subprocess.TimeoutExpired, ValueError, KeyError) as e:
            tried[n] = time.time()
            log(f"the conversation of part {n} could not be archived: {' '.join(str(e).split())[:300]}")


def wake_for_answer(folder, kept, there, said, now, log):
    """The person answered a message of a part that has stopped. The Inbox starts only the agents that it started itself. An agent
    of agy gets no answer by itself, also when it runs, so it is told here"""
    by = {m["id"]: m["author"].get("session") for m in said or []}
    for m in said or []:
        n = kept.get("sessions", {}).get(by.get(m.get("reply_to")))
        if m["author"]["kind"] != "agent" and not m.get("delivery") and n not in (None, "main") and status(kept.get("states", {}).get(n, "")) not in ("done", "dropped"):
            agent = (kept["parts"].get(n, {}).get("agents") or [None])[-1]
            recent = now - datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).timestamp() < 86400
            told = folder / "agents" / f"{n}.told"
            if recent and agent and program.program_of(agent) == "antigravity" and does(there.get(agent)) != "gone":
                if m["id"] not in (told.read_text().split() if told.exists() else []):
                    program.put(folder, n, f"The person wrote {m['id']} in the main thread, in reply to a message of yours:\n\n{m.get('body') or ''}")
                    with open(told, "a") as file:
                        print(m["id"], file=file)
                    log(f"the person wrote {m['id']} to part {n}, and it is told")
                else:
                    continue
            if does(there.get(agent)) == "stopped" and recent:
                try:
                    log(f"the person wrote {m['id']} to part {n}, which had stopped. It is started again: {program.holder(agent).wake(agent, 5)}")
                except Stop as e:
                    log(f"part {n} could not be started again: {e}")


def leads(kept, there, main_inbox):
    """The main agent among all agents. Where Towpath starts the parts, it is known by its session. Else, and when the Inbox started it
    and names it otherwise, by its thread. A part that wrote in the main thread stands there with the same thread"""
    session = kept.get("names", {}).get("main", {}).get("session", "").rpartition(":")[2]
    if itself(kept) and session in there:
        return [there[session]]
    return [a for a in there.values() if (a.get("thread") or {}).get("id") == main_inbox and kept.get("sessions", {}).get(a["id"], "main") == "main"]


def wake_the_lead(kept, main_inbox):
    """Starts the main agent again when it is stopped, so that it hears what was said to it. The overview of a VM stops one that
    has rested for long, and there wakes it only for the person. One of agy in a terminal can be started by the overview alone,
    which does it for a word that waits in the thread. The Inbox then gives it what was said in the swarm too"""
    kind, _, session = kept.get("names", {}).get("main", {}).get("session", "").rpartition(":")
    try:
        if kind == "antigravity":
            if any(one["status"] is None and session in one["sessions"] for one in program.terminals().values()):
                there = json.loads(inbox("call", "read_thread", json.dumps({"thread_id": main_inbox, "format": "full"})))["thread"]["messages"]
                if not any((m.get("to") or {}).get("session") == session and not m.get("delivery") for m in there):   # one such word is enough
                    inbox("agents", "message", session, "To the main agent, from Towpath, which is a program: you had stopped, and what the parts said to you waits. Go on with it.")
            return
        for id, one in program.of().all().items():
            if session and one.get("sessionId") == session and one.get("kind") != "interactive" and one.get("status") is None and not program.of().unchecked(id):
                program.of().wake(id, 5)
    except (Stop, OSError, ValueError, KeyError, subprocess.TimeoutExpired) as e:
        print(f"The main agent could not be woken: {e}")


def to_the_main_agent(kept, main_inbox, text):
    """The word of the watcher for the main agent, and how it went. Where there is a swarm, it goes there, to the main agent by its name.
    What is written only to the thread goes to the agent that wrote there last, and that can be a part. What is written only to the
    session goes into any thread of that session, or into a new one"""
    if itself(kept) and (name := kept.get("names", {}).get("main", {}).get("name")):
        me = ["--session", f"towpath-watcher-{main_inbox}"]
        inbox("swarm", "join", main_inbox, "--as", "Watcher", *me)   # safe to say again
        inbox("swarm", "say", text, "--to", name, "--thread", main_inbox, *me)
        wake_the_lead(kept, main_inbox)
        return "said in the swarm"
    return (json.loads(inbox("agents", "start", text, "--thread", main_inbox, "--json")).get("delivery") or {}).get("state", "waiting")


def left_cards(kept, there, main_inbox, said, left, log):
    """The question of a part for a permission is taken back by the program that asked it. When that was killed, or the computer went off,
    it is done here. The question that a part had open when it was dropped goes at once: its agent waits for it, and hears nothing else.
    One that it asks afterwards stays, because that is about closing its thread"""
    for n, m in asked_permission(said):
        if status(kept.get("states", {}).get(n, "")) in ("done", "dropped") and datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")).timestamp() <= kept.get("over", {}).get(n, time.time()):
            log(f"part {n} is {kept['states'][n]}, so its question {m['id']} is taken back")
            permission.take_back(main_inbox, m["id"], f"Part {n} is {status(kept['states'][n]).replace('done', 'out')}, so this question is closed. Nothing ran.")
        elif does(there.get((kept["parts"].get(n, {}).get("agents") or [None])[-1])) not in ("stopped", "gone"):
            left.pop(m["id"], None)
        elif time.time() - left.setdefault(m["id"], time.time()) > QUIET / 4:
            log(f"part {n} does not run any more, so its question {m['id']} is taken back")
            permission.take_back(main_inbox, m["id"], f"Part {n} does not run any more, so this question is closed. Nothing ran.")


def main_works(kept, there, main_inbox):
    return any(a["state"] == "working" for a in leads(kept, there, main_inbox))


def heard(kept, there, main_inbox, told):
    """Whether the main agent did something after it was told"""
    seen = [a["last_seen_at"] for a in leads(kept, there, main_inbox) if a.get("last_seen_at") and does(a) == "idle"]
    return any(datetime.fromisoformat(at.replace("Z", "+00:00")).timestamp() > told + 1 for at in seen)


def helped(thread_id):
    """Whether a helper of an agent is at work. The Inbox calls the agent idle meanwhile"""
    try:
        return any(h["state"] in ("working", "waiting") for h in json.loads(inbox("subagents", "list", thread_id, "--json"))["subagents"])
    except (Stop, subprocess.TimeoutExpired, ValueError, KeyError):
        return False   # some versions of the Inbox do not show them


def standing(kept, there, main_inbox, said):
    """Who stands still although it is their turn: for each part, and for the main agent, (what tells one case from another, what is wrong, what helps)"""
    out, states = {}, kept.get("states", {})
    live = {n: s for n, s in states.items() if status(s) not in ("done", "dropped")}
    leader = next(iter(leads(kept, there, main_inbox)), None)
    for n, state in live.items():
        mine = kept["parts"].get(n, {})
        if not mine.get("agents"):
            continue
        agent = there.get(mine["agents"][-1])
        doing, own = does(agent), (mine.get("questions") or kept.get("questions")) == "parts"
        asker, waits = agent if own else leader, state.startswith("waits for you")
        if doing == "asks in its own window" and itself(kept) and asks_permission(n, said):
            continue
        if doing == "asks in its own window":
            what = "its agent asks for something in its own window, where nobody sees it"
        elif waits and own and doing == "gone":   # a stopped one is started by the answer
            what = "its agent is gone, so nobody reads what the person answers it"
        elif waits and doing == "idle" and does(asker) not in ("working", "starting", "waiting", "asks in its own window") and not (open_for_part(kept, said, n) if itself(kept) else open_for_person(messages(mine["inbox"]) if own else said)):   # an agent whose question is open is "waiting"
            what = f"nothing is open for the person in {'its' if own and not itself(kept) else 'the main'} thread: they may have answered already, or nobody has asked them"
        elif not (state == "designing" or state in WORKS) or doing in ("working", "starting") or doing == "idle" and not itself(kept) and helped(mine["inbox"]):   # Claude Code itself says "working" then
            continue
        else:
            what = "its agent has a question to the person open, which the list does not say" if doing == "waiting" else f"its agent has done nothing for {{seconds}} seconds (it is {doing})"
        out[n] = f"{state} {doing}", f"part {n} is {state}, and {what}", f"Look at it with `look` and in its folder. Then tell it to go on, start a new agent with `start {n}`, or correct the list."
    # What only the main agent can do next. Nobody else would wake it.
    busy = [n for n, p in kept["parts"].items() if p.get("agents") and does(there.get(p["agents"][-1])) in ("working", "starting")]
    can = [n for n, state in live.items() if state == "can start" and n not in busy]
    if can and not any(state in WORKS for state in live.values()):
        turn = f"part {said_of(can)} can start, and nobody builds", "Say `building` for it, and tell it."
    elif busy:
        return out
    elif live and all(state == "ready" for state in live.values()):
        turn = "all parts are ready, and nothing goes on", "Check the whole, or ask the person for their yes to it. When they gave it, bring it out."
    elif states and not live:
        turn = "every part is out or dropped, and the work is not ended", "Tell each part that has not closed its thread to do so, and then call `end`. A part whose agent does not answer: close its thread yourself."
    else:
        return out
    if does(leader) not in ("working", "starting", "waiting", "asks in its own window") and not (open_for_part(kept, said, "main") if itself(kept) else open_for_person(said)) and not (does(leader) == "idle" and helped(main_inbox)):
        out["main"] = json.dumps(states), *turn
    return out


def said_of(ns):
    return said([int(n) for n in ns])


def messages(thread_id, most=20):
    """The newest messages of a thread, or None when they cannot be read"""
    try:
        return json.loads(inbox("call", "read_thread", json.dumps({"thread_id": thread_id, "format": "full", "limit": most})))["thread"]["messages"]
    except (Stop, subprocess.TimeoutExpired, ValueError, KeyError):
        return None


def open_for_person(found):
    """Whether something in a thread waits for the person: a question, a guided review, or a button. The Inbox calls the agent idle
    while a review or a button is open. After any later word of the person a button counts as left alone"""
    for m in reversed(found or []):
        if m["author"]["kind"] != "agent":
            break
        if ":::run" in (m.get("body") or ""):
            return True
    return bool(waits_for_verdict(found)) or any(q.get("state") == "open" for m in found or [] if m["author"]["kind"] == "agent" for q in m.get("questions") or [])


def waits_for_yes(said):
    """The messages with a file that the person was asked to approve, and there is no verdict and no newer version"""
    asked = [(i, m, f) for i, m in enumerate(said) if m["author"]["kind"] == "agent" for f in m.get("attachments") or [] if f.get("needs_approval")]
    asked = [(i, m, f) for i, m, f in asked if not any(m["id"] in (x.get("supersedes") or []) for x in said[i + 1:])]   # taken back by a newer message
    return {m["id"] for i, m, f in asked if not any((x.get("attachment_verdict") or {}).get("attachment_id") == f["id"] or x["author"]["kind"] == "agent" and any(a.get("needs_approval") and a.get("path") == f.get("path") for a in x.get("attachments") or []) for x in said[i + 1:])}


def titled(m):
    """What the title of a guided review says by the form, `<thread> (round 2): <what it changes>, code`: the thread, the round and the kind"""
    found = re.fullmatch(r"(.*?)(?: \(round (\d+)\))?: .*?(?:, (code|tests|documentation))?", (m.get("guide") or {}).get("title") or "", re.S)
    return (found[1], int(found[2] or 1), found[3]) if found else (None, 1, None)


def waits_for_verdict(said):
    """The guided reviews that the person was asked to judge, and there is no verdict, no press of the button in the same message, which is
    a yes too, and no newer round. The Inbox does not link two rounds, so they are known by their title, and its words change with each"""
    review = lambda m: m["author"]["kind"] == "agent" and (m.get("guide") or {}).get("review") is True
    title = lambda m: m["guide"].get("title") or m["id"]
    def newer(x, m):
        (thread, nth, kind), (its, later, same) = titled(m), titled(x)
        return title(x) == title(m) or thread is not None and (thread, kind) == (its, same) and later > nth
    settles = lambda x, m: (x.get("review_verdict") or {}).get("of") == m["id"] or bool(x.get("run_note")) and x.get("reply_to") == m["id"]
    return {m["id"] for i, m in enumerate(said or []) if review(m) and not any(settles(x, m) or review(x) and newer(x, m) for x in said[i + 1:])}


def open_for_part(kept, said, who):
    """Whether something of this part, or of the main agent, waits for the person in the main thread, which all of them share. After words of
    the person to it that nobody has answered yet, no question before them counts: they can be the answer, and its card stays open. A guided
    review waits until its verdict, whatever they write meanwhile, and a verdict on one is no word on anything else"""
    said, of, folder = said or [], kept.get("sessions", {}), Path(kept.get("parts", {}).get(who, {}).get("folder") or "").name
    def its(m):
        if m["author"]["kind"] != "agent":
            return False
        writer = of.get(m["author"].get("session"), "main" if m["author"].get("session") else None)
        about = "\n".join([m.get("body") or "", (m.get("guide") or {}).get("title") or "", *(q.get("prompt") or "" for q in m.get("questions") or [])])
        named = re.search(rf"\b[Pp]arts? {who}\b", about) or folder and titled(m)[0] == folder
        return writer in (who, "main") if who == "main" else writer == who or writer in (None, "main") and named
    mine, picks, files = {m["id"] for m in said if its(m)}, {q.get("sent_reply_id") for m in said for q in m.get("questions") or []}, waits_for_yes(said)
    out = False
    for i, m in enumerate(said):
        if m["id"] in mine:
            button = ":::run" in (m.get("body") or "") and not any(x["author"]["kind"] != "agent" for x in said[i + 1:])
            out = out or button or m["id"] in files or any(q.get("state") == "open" for q in m.get("questions") or [])
        elif m["author"]["kind"] != "agent" and not m.get("review_verdict") and m.get("reply_to") in mine and m["id"] not in picks and not any(x["id"] in mine for x in said[i + 1:]):
            out = False
    return out or bool(waits_for_verdict(said) & mine)


def astray(folder, main_inbox, kept, there, passed, late, began, log):
    """A reply of the person goes to the agent whose message they answered. When that was a part, the main agent hears of it here, also
    when no agent got it, because that one was replaced or its part is finished. Gives back the messages"""
    of = {s: n for s, n in kept.get("sessions", {}).items() if n != "main"}   # each part is noted there at its first call. A message that is not delivered yet names no session
    said = messages(main_inbox, 100 if itself(kept) else 20)   # there all parts write into it
    if said is None:
        log("the main thread could not be read")
        return None
    new = [m for m in said if m["author"]["kind"] != "agent" and m["id"] not in passed and datetime.fromisoformat(m["created_at"].replace("Z", "+00:00")) > began]
    if any(not m.get("delivery") and m.get("reply_to") not in [None, *(x["id"] for x in said)] for m in new):   # they answered something from long ago
        said = messages(main_inbox, 100) or said
    by = {m["id"]: m["author"].get("session") for m in said}
    for m in new:
        n, writer = of.get((m.get("delivery") or {}).get("session")), by.get(m.get("reply_to"))
        what = f"Plannotator gave it to the agent of part {n}, because it answers a message of that part"
        if not m.get("delivery") and (n := of.get(writer)):
            agent = there.get((kept["parts"].get(n, {}).get("agents") or [None])[-1])
            if itself(kept) and agent and program.program_of(agent["id"]) == "antigravity" and writer == program.holder(agent["id"]).known_as(agent["id"]):
                continue   # wake_for_answer gives it to that agent
            its = kept.get("names", {}).get(n, {}).get("session", "").rpartition(":")[2] == writer
            if its and does(agent) not in ("idle", "stopped", "gone") or time.time() - late.setdefault(m["id"], time.time()) < QUIET:
                continue   # it gets the message when it has done what it does now, or is just being started
            what = f"no agent has got it: it answers a message of part {n}, and the agent that wrote that {'does not take it' if its else 'was replaced by another one'}. What the part has to know of it, tell it yourself"
        if n and (to_main(folder, main_inbox, f"The person wrote {m['id']} in the main thread, and {what}. Look at it with `read {m['id']}`, and act on it as on every message to you.", log)
                  or to_person(main_inbox, f"**The main agent has not got your message \"{cut(m.get('body') or '')}\".** It answers a message of part {n}, and the main agent could not be told. Open the session of the main agent, or write to it again here.", log)):
            passed.add(m["id"])
            with open(folder / "watch.passed", "a") as file:
                print(m["id"], file=file)
    return said


def by_hand(folder, main_inbox, hand, due, log):
    """Nobody is woken when the person changes the list by hand. So the overview is set by it here, and the main agent hears of it once
    the text has stood still for a while: some editors save at each word. When it is due, the overview is set again in any case,
    because an agent can have written a checklist of its own over it. `hand` keeps what was seen, since when, and what was told"""
    thread = Thread(str(folder))
    try:
        text = thread.place().read()
        if not text:
            return
        new, parts, known = print_of(text), List(text), thread.kept.get("seen")
        fresh = new not in (known, hand.get("seen"))
        if fresh:
            hand |= {"seen": new, "since": time.time()}
        if (due or fresh) and not parts.wrong:
            thread.show_person(parts)
    except (Stop, subprocess.TimeoutExpired, ValueError) as e:
        return log(f"the list could not be read: {e}")
    finally:
        thread.lock.close()   # nobody else can call while it is held
    if new in (known, hand.get("told")) or time.time() - hand["since"] < QUIET / 2:
        return
    if to_main(folder, main_inbox, "Somebody changed the list by hand. Look at it with `show`, carry out what they meant, and tell the parts that it changes something for.", log) \
            or to_person(main_inbox, "**You changed the list by hand, and the main agent could not be told.** Your change stands there, and nothing overwrites it. Open the session of the main agent, so that it acts on it.", log):
        hand["told"] = new


def to_main(folder, main_inbox, text, log):
    """Wakes the main agent with a message into its thread. Says whether it went out"""
    log(text)
    try:
        kept = json.loads((folder / "parts.json").read_text())   # the main agent can have a new session by now
        log(f"the message is {to_the_main_agent(kept, main_inbox, f'For the main agent, from the watcher, which is a program: {text}')}")
        return True
    except (Stop, subprocess.TimeoutExpired, ValueError) as e:
        log(f"refused: {e}")
        (folder / "watch.trouble").write_text(f"{text} The message was refused: {e}\n")
        return False


def to_person(main_inbox, text, log):
    """The last way: when the main agent cannot be woken, or does not help, the person reads it in the main thread"""
    try:
        inbox("call", "send_message", json.dumps({"reply_to": main_inbox, "body": f"{text}\n\nThis comes from the watcher of Towpath, a program."}))
        log("told the person")
        return True
    except (Stop, subprocess.TimeoutExpired) as e:
        log(f"the person could not be told: {e}")
        return False


# ---- what is typed

def main(words):
    if words[:1] != ["--thread"] or len(words) < 3:
        sys.exit(__doc__)
    what, rest = words[2], words[3:]
    if what == "watch":
        return watch(Path(words[1]))
    form = r"(state|needs|pull|why|questions|approved|agent|model|effort|autonomy|ask|kind|branch|closed)="
    named, plain = dict(w.split("=", 1) for w in rest if re.match(form, w)), [w for w in rest if not re.match(form, w)]
    if what == "tell" and len(rest) == 2:   # its text can begin with such a word
        named, plain = {}, rest
    note_session()
    thread = Thread(words[1])
    if mine := thread.me != "main" and thread.of(int(thread.me)):   # else nothing of its session would be copied at the end
        if mine.get("folder") and mine.get("repo"):
            repo.note_session(mine["repo"], repo.Thread(mine["repo"], mine["folder"]))
    if thread.me == "main" and thread.kept.get("names", {}).get("main"):   # a new session of the main agent: from now on the parts reach this one
        try:
            join(thread)
        except (Stop, subprocess.TimeoutExpired):
            pass   # `tell` says why, when it matters
    number = len(plain) == 1 and plain[0].isdigit()
    if what in ("make", "set", "add", "take", "agree", "start", "alone", "check", "button", "out", "end"):
        thread.only_main()
    if what == "show" and not rest:
        show(thread)
    elif what == "make" and len(plain) == 1 and set(named) <= {"approved", "questions"}:
        make(thread, plain[0], **named)
    elif what == "set" and number and set(named) - {"why"} and set(named) <= {"state", "needs", "pull", "questions", "why"}:
        change(thread, int(plain[0]), **named)
    elif what == "add" and len(plain) == 1 and set(named) <= {"needs", "why"}:
        add(thread, plain[0], **named)
    elif what == "take" and len(plain) == 2 and plain[0].isdigit() and plain[1] == "not" and not named:
        give_back(thread, int(plain[0]))
    elif what == "take" and len(plain) == 2 and plain[0].isdigit() and set(named) <= {"branch", "closed"} and named.get("closed", "no") in ("yes", "no"):
        take(thread, int(plain[0]), plain[1], named.get("branch"), named.get("closed"))
    elif what == "agree" and len(plain) == 3 and set(named) <= {"why"}:
        agree(thread, *plain, **named)
    elif what == "start" and number and set(named) <= {"agent", "model", "effort"}:
        start(thread, int(plain[0]), **named)
    elif what == "alone" and (len(plain) == 1 and set(named) <= {"autonomy", "ask", "kind"} or plain[1:] == ["not"] and not named):
        alone(thread, plain[0], back=len(plain) == 2, **named)
    elif what == "allow" and len(plain) == 2 and not named:
        allow(thread, *plain)
    elif what == "join" and not rest:
        begin(thread)
    elif what == "tell" and len(plain) == 2:
        tell(thread, *plain)
    elif what == "read" and len(plain) == 1:
        read(thread, plain[0])
    elif what == "look" and not rest:
        look(thread)
    elif what == "check" and not rest:
        check(thread)
    elif what in ("button", "out") and (not plain and set(named) <= {"approved"} or number and set(named) <= {"why", "approved"}) and (what == "out" or "approved" not in named):
        bring_out(thread, int(plain[0]) if plain else None, ship=what == "out", **named)
    elif what == "end" and not plain and set(named) <= {"approved"}:
        end(thread, **named)
    else:
        sys.exit(__doc__)
    keep_watch(thread)


def note_session():
    """The guards work in the sessions that are noted here. A part never typed the command of a guide, so this notes it"""
    session = repo.session()
    if session and re.fullmatch(r"[\w-]+", session):
        folder = Path(os.environ.get("TOWPATH_SESSIONS") or Path.home() / ".towpath/sessions")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / session).touch()


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(str(e))
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time")
