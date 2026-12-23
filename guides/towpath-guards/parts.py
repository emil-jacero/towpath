#!/usr/bin/env python3
"""The parts of a large piece of work: the list that says where each one stands, and what the person sees of it.

  parts.py --thread <main thread> show                 prints the list as it stands now
  parts.py --thread <main thread> make <file>          begins the list with the text that the person approved
  parts.py --thread <main thread> set <n> [state=...] [needs=...] [pull=...] [why=...]
                                                       changes one part, in the list and in the overview
  parts.py --thread <main thread> agree <from> <to> "<text>" [why="..."]
                                                       writes what passes between parts, and says who has to be told

<main thread> is the name of its thread folder, or the path. Several numbers are written 2,3, and none is `needs=nothing`.
The states: designing, "waits for you: <what>", can start, building, checking, ready, out, "stopped: <why>", "dropped: <why>".
"You" is the person. A part whose plan is approved gets `can start`, and the program itself says what it still waits for.
"""
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import repo  # noqa: E402
from repo import Stop  # noqa: E402

THREADS = Path.home() / ".towpath/threads"
STATES = {   # each state, and how the checklist of the Inbox shows it
    r"designing": "doing", r"waits for you: .+": "waiting", r"waits for \d+(, \d+)*": "todo", r"can start": "todo",
    r"building|checking": "doing", r"ready": "doing", r"out": "done", r"stopped: .+": "waiting", r"dropped: .+": "dropped"}
WORKS, THERE, APPROVED = ("building", "checking"), ("ready", "out"), r"can start|waits for \d.*"
BETWEEN, CHANGED = "## What passes between the parts", "## Changed on the way"
LINES, LETTERS = 12, 80   # what a checklist of the Inbox holds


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
        self.at, self.n, self.name, self.detail, self.state, self.needs, self.pull, self.ticked = at, n, name, None, "", [], "", False


class List:
    """The text of the list. Only the lines that change are written anew, so what a person added by hand stays"""

    def __init__(self, text):
        self.lines, self.parts, self.wrong, inside = text.replace("\r\n", "\n").rstrip().split("\n"), {}, [], False
        part = None
        for i, line in enumerate(self.lines):
            if line.startswith("## "):
                inside, part = line.strip() == "## Parts", None
            elif inside and re.match(r"[-*] \[", line):
                head = re.fullmatch(r"[-*] \[([ xX])\] \**(\d+)\.\**\s+(.+)", line)
                part = head and Part(i, int(head[2]), head[3].strip())
                if not part:
                    self.wrong.append(f'"{line}" is no part. The form is: - [ ] 1. <repo>: <what is there afterwards>')
                elif part.n in self.parts:
                    self.wrong.append(f"part {part.n} stands there twice")
                else:
                    part.ticked = head[1] != " "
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
            elif p.ticked != (p.state == "out"):
                self.wrong.append(f"part {p.n} is {'' if p.ticked else 'not '}ticked, and its state is {p.state}")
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
        self.lines[p.at] = f"- [{'x' if p.state == 'out' else ' '}] {p.n}. {p.name}"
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


PLACES = {"file": File}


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
        self.keep()
        self.show_person(parts)

    def show_person(self, parts):
        why = None
        if not self.inbox:
            why = "the head of journal.md names no thread of the Inbox after **Messages:**"
        else:
            try:
                repo.run(["plannotator", "inbox", "call", "steps", json.dumps({"thread_id": self.inbox, "steps": overview(parts.parts)})], self.folder)
            except (Stop, subprocess.TimeoutExpired) as e:
                why = " ".join(str(e).split())
        if why:
            print(f"THE OVERVIEW OF THE PERSON WAS NOT SET, so it is older than the list: {why}. The next change tries it again")


def print_of(text):
    return hashlib.sha256(text.replace("\r\n", "\n").rstrip().encode()).hexdigest()


# ---- what is typed

def show(thread):
    parts = thread.read(unseen=True)
    print(parts.text())
    print(f"It stands in {thread.place()}")
    if print_of(parts.text()) != thread.kept.get("seen"):
        print("Somebody changed it by hand since the last time. What it says now counts")
    for line in parts.wrong:
        print(f"Put this right: {line}")
    thread.seen(parts)


def make(thread, file):
    values, tell = thread.settings()
    if thread.place().read() is not None:
        raise Stop(f"there is a list already, in {thread.place()}")
    parts = List(Path(file).read_text())
    for n in list(parts.parts):
        if not parts.parts[n].state:
            parts.parts[n].state = "designing"
            parts.put(parts.parts[n])
    parts = List(parts.text())
    if parts.wrong:
        raise Stop("Not made: " + "; ".join(parts.wrong))
    thread.kept["list"] = values["list"]
    thread.place().make(parts.text())
    thread.seen(parts)
    print("".join(line + "\n" for line in tell) + f"The list stands in {thread.place()}, with {len(parts.parts)} parts")


def change(thread, n, **new):
    parts = thread.read()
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
        if state in WORKS and p.state not in WORKS:
            if p.state == "designing":
                raise Stop(f'the plan of part {n} is not approved yet. When the person has approved it, say state="can start"')
            if parts.missing(p):
                raise Stop(f"part {n} needs {said(parts.missing(p))}, which is not ready yet")
            limit, busy = thread.settings()[0]["at_once"], [q.n for q in parts.parts.values() if q.state in WORKS]
            if len(busy) >= limit:
                raise Stop(f"{said(busy)} build or check already, and the workspace allows {limit} at the same time. Say state=\"can start\", and begin when one of them is done")
        if state.startswith("dropped") and not old.startswith("dropped"):
            parts.add(CHANGED, f"- {time.strftime('%Y-%m-%d')}: part {n} is dropped: {state.partition(': ')[2]}")
            p = parts.part(n)
        p.state = state
        parts.put(p)
    free = parts.settle()
    parts = List(parts.text())
    fresh = [w for w in parts.wrong if w not in before]
    if fresh:
        raise Stop("Not changed: " + "; ".join(fresh))
    thread.write(parts)
    p = parts.part(n)
    print(f"Part {n}: {p.state}. It needs {said(p.needs)}")
    for m in free:
        if m != n:
            print(f"Part {m} can start now")
    if p.state.startswith("dropped"):
        for q in parts.parts.values():
            if n in q.needs and status(q.state) not in ("done", "dropped"):
                print(f"Part {q.n} still needs it. Change that with needs=")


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


def main(words):
    if words[:1] != ["--thread"] or len(words) < 3:
        sys.exit(__doc__)
    does, rest = words[2], words[3:]
    named = dict(w.split("=", 1) for w in rest if re.match(r"(state|needs|pull|why)=", w))
    plain = [w for w in rest if not re.match(r"(state|needs|pull|why)=", w)]
    thread = Thread(words[1])
    if does == "show" and not rest:
        show(thread)
    elif does == "make" and len(plain) == 1 and not named:
        make(thread, plain[0])
    elif does == "set" and len(plain) == 1 and plain[0].isdigit() and set(named) - {"why"}:
        change(thread, int(plain[0]), **named)
    elif does == "agree" and len(plain) == 3 and set(named) <= {"why"}:
        agree(thread, *plain, **named)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(str(e))
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time")
