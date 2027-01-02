#!/usr/bin/env python3
"""Brings everything about a finished thread into its folder, and takes its conversation off the person's list.

  archive.py --thread <name> [--messages <id of the conversation>] [--archive ask|yes|no]
        copies the sessions, the messages and their files into saved/ of the thread, compares each copy with its original,
        and ends what the person allowed this thread. It can run again at any time. Then --archive counts:
        yes   archives the conversation, also with its last message unread, and takes the agents of the thread off the list.
              While the person has something else to answer in it, it is marked for later
        ask   the person is asked. "Archive and close" on the card with that choice and "Keep" counts as yes, "Keep" leaves
              all where it is, and with no press their answer is awaited, so that a later thread sees it too
        no    leaves the conversation where it is, as without --archive
        What the person wrote and no agent has read or answered is printed first. Then the conversation stays, whatever counts
        An agent goes only when every thread that it worked on is archived. The one that runs this goes last. One of Claude
        Code goes with `claude rm` and no flag. One of agy is stopped, and goes off the list that has it, as far as that can be
        In the main thread of a large work, all of this counts for the threads of its parts too
  … --row
        the conversation is the row of a part of a larger work: it stays while it is unread, and no agent is removed
  … --archive yes|ask --answer <id of the person's last message>
        you read all that was printed, and nothing in it needs anybody. yes: it does not speak against the archiving, or agrees
  archive.py --waiting
        looks after the conversations of finished threads: archives what was read or pressed meanwhile, and prints what the
        person wrote, also in one that is archived since. It wakes the agent of a thread whose pull requests are merged and
        that is not closed, to finish it and close it. The same is done at the end of every run with --thread

When a copy fails, the conversation stays. Words of the person are shown to you and never weighed here. A copy is never
replaced by one that lacks something: then the earlier one stays beside it. No message and no session is deleted, not at
Claude Code, not at agy and not in the Inbox. An agent
of Claude Code that is taken off the list loses its own worktree, and only when nothing in it is unsaved. The session that runs this is
copied up to that moment.
"""
import contextlib
import functools
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent
import forgejo
import repo
from repo import Stop

SESSIONS = Path(os.environ.get("TOWPATH_SESSIONS") or repo.ROOT / "sessions")
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
AGY = Path.home() / ".gemini/antigravity-cli/brain"   # a folder for each conversation of agy
WAITING = repo.ROOT / "to-archive"
MERGED = repo.ROOT / "merged"   # for the conversation of each merged thread that was left alone, what was done about it
AFTER = repo.ROOT / "after-the-end"   # for each archived conversation, up to where the words in it were looked at
AGAIN = repo.ROOT / "to-remove"   # the archived conversations whose agent was at work when it was to go
INBOX = Path(os.environ.get("PLANNOTATOR_DATA_DIR") or Path.home() / ".plannotator") / "inbox"   # read for what is typed and not sent
RUNNING = repo.session()
STRANGE = (KeyError, TypeError, IndexError, AttributeError, ValueError)   # an answer of the Inbox in a shape that is not known here
LONG = 2000   # so many letters of one message are printed
CARD = ("Archive and close", "Keep")   # the choices of the card that asks what becomes of a finished thread
CLOSED = []   # the threads that this run archived with the person's yes, whose agents now go


# ---- copies

def begins_with(long, short):
    """Whether a file begins with all of another one, as a session that has grown since does"""
    with open(long, "rb") as a, open(short, "rb") as b:
        while part := b.read(1 << 20):
            if a.read(len(part)) != part:
                return False
    return True


def aside(path):
    """Another name for a copy that has something the new one lacks"""
    n = 1
    while (other := path.with_name(f"{path.stem}.earlier-{n}{path.suffix}")).exists():
        n += 1
    path.rename(other)


def copy(source, target):
    """Copies a file and compares. A file that grows meanwhile is copied up to that moment"""
    size = os.stat(source).st_size
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_name(f".{target.name}.{os.getpid()}")
    try:
        shutil.copy2(source, new)
        if new.stat().st_size < size or not begins_with(source, new):
            raise OSError("the copy is not the same as the original")
        if target.exists() and not begins_with(new, target):
            aside(target)
        new.replace(target)
    finally:
        new.unlink(missing_ok=True)


def notes():
    """For each session that was noted, the threads it worked on"""
    return {file.name: {os.path.realpath(line.split("\t")[0]) for line in file.read_text(errors="replace").splitlines() if line}
            for file in (SESSIONS.iterdir() if SESSIONS.is_dir() else []) if file.is_file()}


def noted_for(thread):
    return {name for name, threads in notes().items() if os.path.realpath(thread.at) in threads}


def writers(there):
    """The sessions that wrote in a conversation of the Inbox: of Claude Code, and conversations of agy. The Inbox knows an agent of
    agy by a name of its own, and only the message that started the agent says which conversation of agy that is"""
    messages = [*there.messages, *there.records.values()]
    started = {m["launch"].get("session"): m["launch"].get("session_ref") for m in messages if (m.get("launch") or {}).get("agent") == "antigravity"}
    found = set()
    for author in (m["author"] for m in messages):
        host, name = author.get("host"), author.get("session") or ""
        if host == "antigravity":
            name = started.get(name) or (name if re.fullmatch(r"[\w-]+", name) and (AGY / name).is_dir() else "")
        if host in ("claude-code", "antigravity") and re.fullmatch(r"[\w-]+", name):
            found.add(name)
    return found


def is_there(path):
    """Like Path.exists, but a place that may not be looked at is an error, and not a no"""
    try:
        return bool(os.stat(path))
    except FileNotFoundError:
        return False


def copy_conversation(name, saved):
    """What copy_session does, for a conversation of agy: one file holds what was said"""
    log = lambda conversation: AGY / conversation / ".system_generated/logs/transcript.jsonl"
    helpers = SESSIONS.with_name(SESSIONS.name + "-helpers") / name   # as agy's hook noted them
    count, wrong = 0, []
    try:
        if is_there(log(name)):
            copy(log(name), saved / f"{name}.jsonl")
            count = 1
    except OSError as e:
        return 0, False, [f"{log(name)}: {e.strerror or e}"]
    for helper in helpers.read_text().split() if helpers.is_file() else []:
        try:
            if re.fullmatch(r"[\w-]+", helper) and is_there(log(helper)):
                copy(log(helper), saved / name / f"{helper}.jsonl")
                count += 1
        except OSError as e:
            wrong.append(f"{log(helper)}: {e.strerror or e}")
    if count:
        return count, True, wrong
    return 0, False, [f"the session {name}: it runs this, and {log(name)} is not there"] if name == RUNNING else []


def is_agys(name):
    """Whether the session is a conversation of agy. One that cannot be looked at counts as one, so that it is named"""
    try:
        return is_there(AGY / name)
    except OSError:
        return True


def copy_session(name, saved):
    """Copies one session with its helpers and outputs. Gives back how many files, whether its main file was there, and what went wrong"""
    if is_agys(name):
        return copy_conversation(name, saved)
    wrong, count, places, main = [], 0, [], False
    fault = lambda e: wrong.append(f"{e.filename}: {e.strerror or e}")
    try:
        folders = sorted(p for p in CLAUDE.iterdir() if p.is_dir())
    except FileNotFoundError:   # only agy ran here so far
        folders = []
    except OSError as e:
        return 0, False, [f"the session {name}: {e.filename}: {e.strerror}"]
    for folder in folders:   # a folder that cannot be looked into may hold it, and that is no session that is gone
        try:
            there = [p for p in (folder / f"{name}.jsonl", folder / name) if is_there(p)]
        except OSError as e:
            fault(e)
            continue
        if there:
            places.append((folder, there))
    for i, (folder, there) in enumerate(places):   # one that went on in another folder can be there twice
        at = saved / (name if i == 0 else f"{name}.{folder.name}")
        for one in there:
            main = main or one.name == f"{name}.jsonl"
            files = [one] if one.is_file() else sorted(Path(top) / file for top, _, names in os.walk(one, onerror=fault) for file in names)
            for file in files:
                try:
                    copy(file, at.with_name(at.name + ".jsonl") if file == one else at / file.relative_to(one))
                    count += 1
                except OSError as e:
                    wrong.append(f"{file}: {e.strerror or e}")
    if not main and not wrong and name == RUNNING:
        wrong.append(f"the session {name}: it runs this, and it is not in {CLAUDE}")
    return count, main, wrong


# ---- the conversation. Only this part knows commands of the Plannotator Inbox

def inbox(*words):
    try:
        said = json.loads(repo.run(["plannotator", "inbox", *words], Path.home(), timeout=120)[1])
    except ValueError as e:
        raise Stop(f"the Plannotator Inbox gave an answer that cannot be read: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise Stop("the Plannotator Inbox gave no answer in time") from e
    if not isinstance(said, dict):
        raise Stop("the Plannotator Inbox gave an answer that cannot be read")
    return said


def has_comments(id):
    """Whether the person has a comment in a conversation that is not sent. Plannotator appends each change to a log, and the
    last line of a comment holds. These files are its own: when one cannot be read, a comment is taken to be there"""
    last = {}
    for log in sorted((INBOX / "projects").glob("*/annotations.jsonl")):
        try:
            lines = log.read_text(errors="replace").splitlines()
        except OSError:
            return True
        for line in lines:
            with contextlib.suppress(ValueError, *STRANGE):
                record = json.loads(line)["record"]
                last[record["id"]] = record["thread_id"] == id and not record.get("removed_at") and not record.get("sent_reply_id")
    return any(last.values())


def waiting_files(messages):
    """Where in the thread a file stands that waits for the person's yes, as the Inbox counts it: it has no verdict, no newer version was sent, and no newer message took it back"""
    return [i for i, m in enumerate(messages) if m["author"]["kind"] == "agent" for f in m.get("attachments") or [] if f.get("needs_approval")
            and not any((x.get("attachment_verdict") or {}).get("attachment_id") == f["id"] or x["author"]["kind"] == "agent" and any(a.get("needs_approval") and a.get("path") == f.get("path") for a in x.get("attachments") or [])
                       or m["id"] in (x.get("supersedes") or []) for x in messages[i + 1:])]


class Conversation:
    """A conversation as the window shows it, and its whole record. To look at it changes nothing in it"""

    def __init__(self, name):
        said = inbox("threads", "show", name, "--all", "--json")
        try:
            self.about, self.messages, self.total = said["thread"], said["messages"], said["total"]
            self.id, self.state, self.ids = self.about["id"], self.about["state"], [m["id"] for m in self.messages]
            self.closing = max((i for i, m in enumerate(self.messages) if m["author"]["kind"] != "person"), default=-1)   # the last message of an agent
            self.things = [("something unread", self.about["unread"]), ("an open task", self.about["action_items"]), ("an answer that was not sent yet", self.about["picked"]),
                           ("a pin on it", self.about.get("pinned")), ("it put off for later", self.about.get("snoozed_until")),
                           ("words that are typed and not sent", (INBOX / "reply-drafts" / f"{self.id}.json").is_file()),
                           ("comments that are not sent", has_comments(self.id))]
            self.questions, self.bodies = self.about["questions"], [m["body"] + "" for m in self.messages]
        except STRANGE as e:
            raise Stop(f"the Plannotator Inbox gave an answer that this Towpath does not know: {json.dumps(said)[:200]}") from e
        self.records, self.fault, self.pressed, self.presses, self.after_press, self.open_cards = {}, None, None, set(), [], 0
        woken = noted_in(MERGED, self.id)
        self.merged = bool(woken.get("woken"))   # merged, and its agent was woken to finish it
        try:
            self.whole = inbox("call", "read_thread", json.dumps({"thread_id": self.id, "format": "full"}))
            records = {m["id"]: m for m in self.whole["thread"]["messages"]}
            # a read with no session is one of this program: the Inbox notes that too, and no agent saw the words
            self.reached = {id for id, m in records.items() if (m.get("read_by_agent") or {}).get("session") or (m.get("delivery") or {}).get("state") == "delivered"}
            self.asked = sum(q["state"] == "open" for q in records[self.ids[self.closing]].get("questions") or []) if self.closing >= 0 else 0   # in that last message
            whole = self.whole["thread"]["messages"]
            # The Inbox counts a file that waits for a yes as an open question, also when the person said the yes in words. Words are what
            # they wrote after it, and not a pick on some card or the verdict on another file
            picks = {q.get("sent_reply_id") for m in whole for q in m.get("questions") or []}
            last = max((i for i, m in enumerate(whole) if m["author"]["kind"] == "person" and m["id"] not in picks and not m.get("attachment_verdict")), default=-1)
            waits = waiting_files(whole)
            if self.questions:
                self.questions = max(self.questions - sum(i < last for i in waits), sum(i > last for i in waits) + sum(q.get("state") == "open" for m in whole for q in m.get("questions") or []))
            # A pick on a question that a program asked. That program has read it, and no agent will
            by_whom = [(q.get("sent_reply_id"), bool(m["author"].get("session"))) for m in whole for q in m.get("questions") or [] if m["author"]["kind"] == "agent"]
            self.reached |= {id for id, _ in by_whom if id and not any(session for other, session in by_whom if other == id)}
            # The card of the end. The newest one counts, and only a choice that was sent is a press
            cards = [q for m in whole if m["author"]["kind"] == "agent" for q in m.get("questions") or [] if is_card(q)]
            # A card that came after the wake for a merge asks anew, so the merge is no yes any more
            after = [m["id"] for m in whole].index(woken["after"]) if woken.get("after") in [m["id"] for m in whole] else len(whole)
            self.merged = self.merged and not any(is_card(q) for m in whole[after + 1:] if m["author"]["kind"] == "agent" for q in m.get("questions") or [])
            picked = (cards[-1].get("answer") or {}).get("selected") if cards and cards[-1].get("state") == "sent" else None
            self.pressed = picked[0] if picked in [[choice] for choice in CARD] else None
            self.open_cards = sum(q["state"] == "open" and is_card(q) for m in whole if m["author"]["kind"] == "agent" for q in m.get("questions") or [])
            # A card that is open is answered by words, as the question of the last message is
            self.asked += sum(q["state"] == "open" and is_card(q) for m in whole if m["id"] in self.ids[:max(self.closing, 0)] and m["author"]["kind"] == "agent" for q in m.get("questions") or [])
            # A reply that only presses a card says nothing that an agent has to read. A note on the card, or words in place
            # of a choice, are words like any other
            # The same holds for a pick on a card with which agy asks for a permission: its program has read that one
            picks_only = lambda m, q: (is_card(q) or (m["author"].get("session") or "").startswith("perm:")) and only_picked(q)
            replies = {q.get("sent_reply_id") for m in whole for q in m.get("questions") or [] if picks_only(m, q)}
            replies -= {q.get("sent_reply_id") for m in whole for q in m.get("questions") or [] if not picks_only(m, q)}
            self.presses = {m["id"] for m in whole if m["id"] in replies and not m.get("attachments") and re.match(r"Answered [^\n]*\.\s*\n## Answers to your questions", m.get("body") or "")}
            # What they write after the press, or with none after the wake for a merge, takes that yes back until an agent has said
            # that it needs nothing
            yes = cards[-1].get("sent_reply_id") if self.pressed == CARD[0] else woken.get("after") if self.merged and not self.pressed else None
            if yes and (at := next((i for i, m in enumerate(whole) if m["id"] == yes), None)) is not None:
                self.after_press = [m["id"] for m in whole[at + 1:] if m["author"]["kind"] == "person" and m["id"] not in self.presses]
            self.records = records
        except Stop as e:
            self.fault = str(e)
        except STRANGE:
            self.fault = "the whole record has a shape that this Towpath does not know"

    def words(self, told=None):
        """What the person wrote after the message `told`, and no agent has answered it, or none has got it"""
        after = self.ids.index(told) if told in self.ids else -1
        # The window shows what another agent wrote into a thread as words of the person. The whole record knows better.
        by_agent = {id for id, m in self.records.items() if (m.get("author") or {}).get("kind") == "agent"}
        return [m for i, m in enumerate(self.messages) if i > after and m["author"]["kind"] == "person" and m["id"] not in by_agent | self.presses
                and (i > self.closing or self.records and m["id"] not in self.reached or self.state != "archived" and m["id"] in self.after_press)]

    def holds(self, told=None, agreed=False):
        """What the person still has there. Words of theirs after the last question answer that one, also when its card is open.
        Something unread does not count once they have agreed that it goes, and after a merge a card that is open does not either"""
        answered = told in self.ids and self.ids.index(told) > self.closing and self.records and self.questions <= self.asked
        things = self.things[1:] if agreed else self.things
        asking = self.questions > (self.open_cards if agreed and self.merged else 0)
        return " and ".join(words for words, there in [*things, ("an open question", asking and not answered)] if there)


def is_card(question):
    return sorted(c.get("label") or "" for c in question.get("choices") or []) == sorted(CARD)


def only_picked(question):
    """Whether the answer to a question says nothing but which choice"""
    return set(question.get("answer") or {}) <= {"v", "key", "kind", "prompt", "selected", "sourceLine"}


def agrees(there, wants, answer=None):
    """Whether the conversation may go. With `ask` it is their press of "Archive and close". With none, their merge is the yes,
    once the agent of the thread was woken to finish it. Either holds while they wrote nothing since, or an agent has read the
    last of that and says so"""
    if wants != "ask":
        return wants == "yes"
    yes = there.pressed == CARD[0] if there.pressed else there.merged
    return yes and (not there.after_press or answer == there.after_press[-1])


def copy_messages(there, saved):
    """Writes the whole records down, and compares them with what the window shows"""
    if there.fault:
        raise Stop(there.fault)
    lacks = [m["id"] for m in there.messages if m["id"] not in there.records or there.records[m["id"]]["body"] != m["body"]]
    if lacks or len(there.messages) != there.total:
        raise Stop(f"the copy would lack {len(lacks) or there.total - len(there.messages)} of {there.total}")
    saved.mkdir(parents=True, exist_ok=True)
    new, target = saved / f".messages.json.{os.getpid()}", saved / "messages.json"
    try:
        try:
            new.write_text(json.dumps(there.whole, indent=1, ensure_ascii=False) + "\n")
        except UnicodeEncodeError:   # half of an emoji
            new.write_text(json.dumps(there.whole, indent=1) + "\n")
        if json.loads(new.read_text()) != there.whole:
            raise Stop("the copy is not the same as the original")
        if target.exists() and has_more(target, there.records):
            aside(target)
        new.replace(target)
    finally:
        new.unlink(missing_ok=True)
    return there.records.values()


def has_more(path, records):
    """Whether an earlier copy has a message, or words of one, that the new one lacks. One that cannot be read may have"""
    try:
        return any(m["id"] not in records or records[m["id"]]["body"] != m["body"] for m in json.loads(path.read_text())["thread"]["messages"])
    except (OSError, *STRANGE):
        return True


def copy_files(there, records, saved):
    """Copies what was attached and the pictures, each as it was sent, also when the file itself has changed or is gone since"""
    files, new = inbox("files", "list", there.id, "--json")["files"], saved / f".files.{os.getpid()}"
    named = {a["id"]: a for m in records for a in m.get("attachments") or []}
    if gone := [a.get("name") or id for id, a in named.items() if id not in {f["id"] for f in files}]:
        print(f"The Inbox does not have these files of the messages any more, so there is no copy of them: {', '.join(gone)}")
    if not files:
        return 0
    try:
        new.mkdir(parents=True)
        done = inbox("files", "save", there.id, "--to", str(new), "--sent", "--json")["saved"]
        lacks = {f["id"]: f["name"] for f in files if f["id"] not in {d["id"] for d in done}}
        for one in done:
            file, sent = Path(one["saved_as"]), named.get(one["id"], {})
            if sent.get("sent_sha256", hash := hashlib.sha256(file.read_bytes()).hexdigest()) != hash or sent.get("size", size := file.stat().st_size) != size:
                lacks[one["id"]] = one["name"]
            else:
                copy(file, saved / "files" / file.name)
        if lacks:
            raise Stop("files of the conversation: " + ", ".join(lacks.values()))
    finally:
        shutil.rmtree(new, ignore_errors=True)
    return len(done)


# ---- the end of a thread

def of_the_work(thread):
    """The parts of a large work, when this is its main thread: the folder of each, and the conversations that it has of its
    own, if any: its row in the list, or the one from before it was a part. A part that was dropped and goes on alone is none
    any more"""
    try:
        parts = json.loads((thread.at / "parts.json").read_text())["parts"]
        found = []
        for _, mine in sorted(parts.items()):
            if mine.get("folder") and not mine.get("released"):
                part = repo.Thread(".", mine["folder"])
                own = [] if mine.get("closed") else [mine.get("inbox")]
                if (part.at / "part-of.md").exists():   # its journal was left alone, and names the conversation from before
                    head = (part.at / "journal.md").read_text(errors="replace").partition("\n## ")[0]
                    own += re.findall(r"\*\*Messages:\*\* Plannotator Inbox, (msg_\w+)", head)
                found.append((part, [id for id in dict.fromkeys(own) if id]))
        return found
    except FileNotFoundError:
        return []
    except (OSError, Stop, *STRANGE) as e:
        raise Stop(f"the parts of {thread.at.name} cannot be read from parts.json: {e}") from e


def gather_work(thread, there):
    """Copies a thread, and with a main thread those of its parts. Gives back what went wrong, a line each"""
    wrong = gather(thread, there)
    try:
        for part, _ in of_the_work(thread):
            wrong += [f"the part {part.at.name}: {line}" for line in gather(part, None)]
    except Stop as e:
        wrong.append(str(e))
    return wrong


def gather(thread, there):
    """Copies everything about a thread into its folder. Gives back what went wrong, a line each"""
    saved, wrong, sessions = thread.at / "saved", [], noted_for(thread)
    if there:
        try:
            records = copy_messages(there, saved)
            print(f"Copied: {len(records)} messages, to {saved / 'messages.json'}")
            print(f"Copied: {copy_files(there, records, saved)} files of the conversation")
        except (Stop, OSError, *STRANGE) as e:
            wrong.append(f"the messages: {e}")
        sessions |= writers(there)
    for session in sorted(sessions):
        count, main, bad = copy_session(session, saved)
        wrong += bad
        if main and count:
            print(f"Copied: the session {session}, {count} files")
        elif not bad:
            kept = (saved / f"{session}.jsonl").exists()
            print(f"{'agy' if is_agys(session) else 'Claude Code'} has deleted the session {session}. " + ("The earlier copy stays" if kept else "There is no copy of it") + (f". Copied: {count} files of its helpers and outputs, which were left" if count else ""))
    if not sessions:
        print("No session is known that worked on this thread, so none was copied")
    return wrong


def belongs(thread, there):
    """Whether the conversation is the one of the thread. A wrong id would archive another one"""
    wrote, noted = writers(there), notes()
    if wrote & noted_for(thread) or of_a_part(thread) == there.id:
        return True   # else the names have to do, as for a thread from before the notes
    return not any(noted.get(name) for name in wrote) and there.about.get("name") == thread.at.name and there.about.get("project") == thread.at.parent.name


def of_a_part(thread):
    """The conversation of a part of a larger work, as parts.py wrote it into the head of its journal. Such a part may never write there"""
    with contextlib.suppress(OSError):
        head = (thread.at / "journal.md").read_text(errors="replace").partition("\n## ")[0]
        if (thread.at / "part-of.md").exists():   # it was there before it became a part, and its journal was left alone
            head = (thread.at / "part-of.md").read_text(errors="replace")
        named = re.search(r"\*\*Messages:\*\* Plannotator Inbox, (msg_\w+)", head)
        return named and "\n**Part of:**" in head and named[1]


def in_the_main_thread(thread):
    """Whether this is a part that Towpath started itself. All that it said stands in the main thread, and it must not archive that"""
    for name in ("journal.md", "part-of.md"):
        with contextlib.suppress(OSError):
            if re.search(r"^.*\*\*Messages:\*\* in the main thread, msg_\w+, which is not yours", (thread.at / name).read_text(errors="replace").partition("\n## ")[0], re.M):
                return True
    return False


def mark(there, thread, wants, row, told=None):
    """Notes that a conversation waits: for the person to read it, or for their answer. `told` is the last message that an agent knows"""
    noted = {"conversation": there.id, "thread": str(thread.at), "archive": wants, "told": told or there.ids[-1], "closes": not row}
    repo.replace(WAITING / f"{there.id}.json", json.dumps(noted, indent=1) + "\n")


def marks():
    """The files that were noted, each with what stands in it, or with why it is not understood"""
    for file in sorted(WAITING.glob("*.json")) if WAITING.is_dir() else []:
        try:
            noted = json.loads(file.read_text())
            # A note from before the card holds as it did then: something unread keeps it, and no agent is removed
            yield file, (noted["conversation"], Path(noted["thread"]), noted["archive"], noted["told"], noted.get("closes", False)), None
        except (OSError, *STRANGE) as e:
            yield file, None, e


def unmark(id):
    (WAITING / f"{id}.json").unlink(missing_ok=True)


def quoted(words):
    """The words of the person, as they are printed"""
    lines = []
    for m in words:
        text, files = m["body"].strip(), m.get("files") or []
        lines += [f"  | {line}" for line in text[:LONG].splitlines()] + ([f"  | … and {len(text) - LONG} letters more. Read them in the Inbox"] if len(text) > LONG else [])
        lines += [f"  | (with {', '.join(map(str, files))}. Look at it in the Inbox)" if files else "  | (no words)"] if files or not text else []
        lines.append("")
    return lines


def shown(there, thread, wants, words):
    """What the person wrote, and what the agent does then"""
    lines = ["The person wrote this, and no agent has answered it yet:", *quoted(words)]
    command = lambda value: "  " + shlex.join([str(Path(__file__).resolve()), "--thread", str(thread.at), "--messages", there.id, "--archive", value, "--answer", words[-1]["id"]])
    if wants == "ask" and (there.pressed == CARD[0] or there.merged and not there.pressed):
        yes = f'They pressed "{CARD[0]}"' if there.pressed else "The pull requests are merged, and that was their yes"
        lines += [f"{yes}. When all of this needs nothing from anybody, and does not ask that the conversation stays:", command("ask")]
    elif wants == "yes":
        lines += ["When all of this needs nothing from anybody, and does not ask that the conversation stays:", command("yes")]
    elif wants == "ask":
        lines += ["When it agrees to the archiving, and needs nothing more:", command("yes"), "When it needs nothing, and does not answer whether to archive:", command("ask")]
    if wants == "no":
        return "\n".join([*lines, "Answer it when it needs something"])
    return "\n".join([*lines, "Else answer it, and leave the conversation where it is"])


def put_away(there):
    inbox("threads", "archive", there.id, "--json")
    if Conversation(there.id).state != "archived":
        raise Stop("the Plannotator Inbox did not archive the conversation")
    unmark(there.id)
    note(AFTER, there.id, {"told": there.ids[-1]})   # up to here an agent has seen it
    if noted_in(MERGED, there.id):   # the merge was the yes to this time only
        note(MERGED, there.id, {"done": True})
    return "The conversation is archived. The person can open it again in the Plannotator Inbox, under the archived ones"


# ---- the agents of a thread that is archived

def is_its(listed, session):
    """Whether an agent has this session. One of agy names all of its conversations. One of Claude Code goes on under another
    session after /clear, and keeps the id of its first"""
    if "sessions" in listed:
        return session in listed["sessions"]
    return session == listed.get("sessionId") or session.startswith(listed["id"] + "-")


def noted_by(listed, noted):
    """The threads that are noted for an agent"""
    return set().union(*(threads for session, threads in noted.items() if is_its(listed, session)), set())


def at_work(listed):
    """Whether an agent works, waits for a permission, or runs and has something of its own going on"""
    status = listed.get("status")
    return status in ("busy", "waiting") or bool(status) and "sessions" not in listed and agent.of().going(listed["id"])


def agents_of(sessions, conversations, claude=lambda: agent.of().all()):
    """The agents that can have one of these sessions, of Claude Code and of agy, and why a list of them cannot be read.
    `conversations` are of the Inbox: who was started there for agy stands in them"""
    found, faults = [], []
    agys = {session for session in sessions if is_agys(session)}
    lists = [("Claude Code", claude)] if not sessions or sessions - agys else []
    if agys:
        lists += [("agy", lambda: agent.of("antigravity").listed()), ("agy in the Inbox", lambda: of_the_inbox(agys, conversations))]
    for program, listed in lists:
        try:
            found += listed().values()
        except (Stop, OSError, *STRANGE) as e:
            faults.append(f"the list of {program} cannot be read: {e}")
    return found, faults


# ---- the agents of agy that the Inbox started. The Inbox alone knows them, and can stop one. It takes none off its list, but
# it lists none whose conversation is archived, and its program goes on all the same

def rows_of_the_inbox():
    return {row["id"]: row for row in inbox("agents", "list", "--json", "--all")["agents"] if row.get("host") == "antigravity"}


def does(row):
    """What the Inbox says that an agent does: nothing to stop, at work, or at rest. Its state "waiting" says that a conversation
    of it waits for the person, such as with an unread answer, and that is rest"""
    can = row.get("can") or []
    # While it waits for a permission inside a turn, the Inbox offers no stop at all: `run` says that the turn goes on
    turn = row.get("run") not in (None, "stopped") and "try_again" not in can
    if row.get("state") == "working" or row.get("blocked") or turn:
        return "busy"
    return "idle" if "stop" in can else None


def of_the_inbox(sessions, conversations):
    """Those of the Inbox that have one of these conversations of agy, in the shape of `claude agents`. Only the message that
    started one says which conversation it has. One of an archived conversation is in no list, so its status is not known here"""
    rows, found = rows_of_the_inbox(), {}
    for place in dict.fromkeys([*conversations, *(row["thread"]["id"] for row in rows.values() if row.get("thread"))]):
        try:
            id = inbox("threads", "show", place, "--json")["thread"]["id"]
            messages = inbox("call", "read_thread", json.dumps({"thread_id": id, "format": "full"}))["thread"]["messages"]
        except Stop as e:
            if "thread_not_found" in str(e):
                continue
            raise
        for launch in (m.get("launch") or {} for m in messages):
            if launch.get("agent") == "antigravity" and launch.get("id") and launch.get("session_ref") in sessions:
                row = rows.get(launch["id"])
                found[launch["id"]] = {"id": launch["id"], "where": "inbox", "kind": "background", "sessions": {launch["session_ref"]},
                                       "writer": launch.get("session"), "conversation": id, "status": row and does(row)}
    return found


def hidden(conversation):
    return inbox("threads", "show", conversation, "--json")["thread"]["state"] == "archived"


def stop_and_put_back(id, conversation, own):
    """Stops an agent that the Inbox started. One of an archived conversation can be reached only while that is out of the archive,
    so it is taken out for this and put back. Gives back nothing when it was done, else why not"""
    out = False
    try:
        try:
            row = rows_of_the_inbox().get(id)
            if not row and hidden(conversation):
                inbox("threads", "unarchive", conversation, "--json")
                out, row = True, rows_of_the_inbox().get(id)
            if row and not own and does(row) == "busy":
                return agent.AT_WORK
            if row and "stop" in (row.get("can") or []):
                inbox("agents", "stop", id, "--json")
        finally:
            if out:
                put_back(conversation)
    except (Stop, *STRANGE) as e:
        return str(e) or type(e).__name__


def stop_in_the_inbox(one, own, refused, name, reply_to):
    """The Inbox runs each agent of agy in a unit of its own, and a stop ends all that is in it, also a program that left the
    agent's own processes. So what stops the agent that runs this, and then has to put its conversation back, is started in a unit
    beside that one"""
    if not own:
        why = stop_and_put_back(one["id"], one["conversation"], False)
        if why and why != agent.AT_WORK:
            refused(why)
        return why
    env = {k: v for k, v in os.environ.items() if (k in ("HOME", "PATH", "LANG") or k.startswith(("PLANNOTATOR_", "TOWPATH_")))
           and not agent.OF_THE_CALLER.fullmatch(k) and not agent.SECRET.search(k)}
    try:
        agent.command("systemd-run", "--user", "--collect", "--quiet", *[f"--setenv={k}={v}" for k, v in env.items()], "--",
                      sys.executable, Path(__file__).resolve(), "--stop-own-agent", one["id"], one["conversation"], reply_to, name)
    except Stop as e:
        refused(str(e))
        return str(e)


def put_back(conversation):
    for attempt in (1, 2, 3):
        try:
            inbox("threads", "archive", conversation, "--json")
            return
        except Stop as e:
            if attempt == 3:
                raise Stop(f"its conversation was taken out of the archive for this, and could not be put back: {e}") from e
            time.sleep(1)


def goes(one):
    """What becomes of an agent that goes, in words"""
    if "sessions" not in one:
        return "is taken off the list"
    if one["where"] == "part":
        return "of agy is stopped, and off `towpath agents`. Its conversation stays in agy"
    if one["where"] == "terminal":
        return "of agy is stopped, and off the overview. Its conversation stays in agy"
    if hidden(one["conversation"]):
        return ("of agy is stopped, and off the list of the Inbox with its archived conversation. The Inbox has no way to delete it, "
                "so it is listed again when that conversation is taken out of the archive")
    return "of agy is stopped. It stays on the list of the Inbox, which has no way to take off one whose conversation is not archived"


def is_archived(folder):
    """Whether the conversation of a thread is archived. When that is not known, it is not. A thread whose folder is gone has none"""
    if not os.path.isdir(folder):
        return True
    for name in ("part-of.md", "journal.md"):
        with contextlib.suppress(OSError):
            head = Path(folder, name).read_text(errors="replace").partition("\n## ")[0]
            if found := re.search(r"\*\*Messages:\*\*[^\n]*?\b(msg_\w+)", head):
                try:
                    return inbox("threads", "show", found[1], "--json")["thread"]["state"] == "archived"
                except (Stop, *STRANGE) as e:
                    return "thread_not_found" in str(e)
    return False


def leave_as_a_part(thread, ids):
    """Whether the thread of a part can go with the work. Its own conversations, if it has any, are copied and archived first.
    What the person wrote there and no agent has read keeps one, and so does what else they have open in it. It is marked then,
    and goes when that is over"""
    return all([leaves(thread, id) for id in ids])


def leaves(thread, id):
    try:
        there = Conversation(id)
        if there.state == "archived":
            return True
        if (words := there.words()) or there.holds(agreed=True):
            before = there.ids.index(words[0]["id"]) - 1 if words else -1
            mark(there, thread, "yes", False, told=there.ids[before])
            print(f"The conversation of the part {thread.at.name} stays in the list, because the person has something in it. Its agent stays too")
            return False
        with contextlib.redirect_stdout(io.StringIO()):
            wrong = gather(thread, there)
        if wrong:
            raise Stop("not everything was copied: " + "; ".join(wrong))
        put_away(there)
    except Stop as e:
        if "thread_not_found" in str(e):   # deleted, so nothing of it is in the list
            return True
        print(f"The conversation of the part {thread.at.name} stays in the list: {e}")
        return False
    print(f"The conversation of the part {thread.at.name} is archived")
    return True


def close_agents(itself=True):
    """Takes the agents of the archived threads off the list, the one that runs this last. A refusal is told to the person.
    A main thread takes its parts with it. Without `itself`, the agent that runs this stays: it is starting something else"""
    closed = list(CLOSED)
    for thread, id in CLOSED:
        try:
            closed += [(part, id) for part, own in of_the_work(thread) if leave_as_a_part(part, own)]
        except Stop as e:
            print(e)
    here = {os.path.realpath(thread.at): (thread, id) for thread, id in closed}
    noted = notes()
    theirs_all = {session for session, threads in noted.items() if threads & set(here)}
    if not theirs_all:
        return
    listed, faults = agents_of(theirs_all, [id for _, id in closed])
    for fault in faults:
        print(f"Not every agent may have been taken off its list, because {fault}")
    own = lambda a: bool(RUNNING) and is_its(a, RUNNING)
    for one in sorted(listed, key=own):
        theirs = noted_by(one, noted)
        if one.get("kind") != "background" or not theirs & set(here):
            continue
        if open := sorted(Path(at).name for at in theirs - set(here) if not is_archived(at)):
            print(f"The agent {one['id']} stays: it also worked on {', '.join(open)}")
            continue
        thread, id = here[min(theirs & set(here))]
        if one.get("looked_at"):
            note(AGAIN, id, {"thread": str(thread.at)})
            print(f"The agent {one['id']} stays for now: somebody has its terminal open in the overview")
        elif (not itself) if own(one) else at_work(one):
            note(AGAIN, id, {"thread": str(thread.at)})
            print(f"The agent {one['id']} stays for now: it is at work")
        else:
            why = remove(one, own(one), thread, id)
            if why == agent.AT_WORK:
                note(AGAIN, id, {"thread": str(thread.at)})
                print(f"The agent {one['id']} stays for now: it is at work")
            elif why:
                print(f"The agent {one['id']} stays on the list: {why}")
            elif not own(one):
                print(f"The agent {one['id']} {said_of(one)}")


def said_of(one):
    try:
        return goes(one)
    except (Stop, *STRANGE):
        return "is stopped"


def remove(one, own, thread, id):
    """Takes one agent off, the way that its program has. Gives back why it stays"""
    if own:   # said before, because it is ended with its agent
        print(f"The agent {one['id']} {said_of(one)}", flush=True)
    refused = functools.partial(tell_that_it_stays, thread.at.name, id, "Claude Code would not remove the agent" if "sessions" not in one else NOT_STOPPED)
    if "sessions" not in one:
        return agent.of().remove(one["id"], refused)
    if one["where"] == "inbox":
        return stop_in_the_inbox(one, own, refused, thread.at.name, id)
    return agent.of("antigravity").remove(one, own, refused)


NOT_STOPPED = "its agent of agy could not be stopped"


def tell_that_it_stays(name, conversation, how, why):
    """Says in the archived conversation that its agent is still there"""
    said = f"**The agent of {name} stays in your list.** This conversation was archived, and {how}: {why}"
    try:
        inbox("call", "send_message", json.dumps({"reply_to": conversation, "body": said}))
    except Stop as e:
        print(f"The person could not be told: {e}. Tell them")


# ---- the late cases: a merge by the person's own hand, and words after the end

def note(folder, id, what):
    repo.replace(folder / f"{id}.json", json.dumps(what) + "\n")


def noted_in(folder, id):
    try:
        return dict(json.loads((folder / f"{id}.json").read_text()))
    except (OSError, ValueError, TypeError):
        return {}


def towpath_threads():
    """Each thread that has a conversation of its own, with the head and the whole of its journal and the id of the conversation"""
    for journal in sorted((repo.ROOT / "threads").glob("*/*/journal.md")):
        try:
            thread, text = repo.Thread(".", str(journal.parent)), journal.read_text(errors="replace")
        except (Stop, OSError):
            continue
        head = text.partition("\n## ")[0]
        id = of_a_part(thread) or (found := re.search(r"\*\*Messages:\*\* Plannotator Inbox, (msg_\w+)", head)) and found[1]
        if id and not in_the_main_thread(thread):
            yield thread, head, text, id


def pulls_of(head):
    """The pull requests that the head of a journal names, as `gh` and forgejo.py take them. None when that is not certain: the field may
    hold nothing but pull requests and a few words about them, else one of those words can speak of one that still waits"""
    ref = r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+|https?://[\w.-]+(?::\d+)?/[\w.-]+/[\w.-]+/pulls/\d+|[\w.-]+/[\w.-]+#\d+|"
    ref += r"(?:^|(?<=[,;&+])|(?<=[,;&+] )|(?<=\band ))#?\d+\b(?![\w./-])"   # a number of the project's own repo
    if len(re.findall(r"\*\*Pull request[^*\n]*:\*\*", head)) != 1:
        return None
    named = re.search(r"\*\*Pull request[^*\n]*:\*\*(.*?)(?= · \*\*|$)((?:\n(?!\*\*|[ \t]*$).*)*)", head, re.M)
    if not named or re.search(r"#\d|/pulls?/\d", named[2]):   # one more on a line below
        return None
    words = named[1]
    for inside in re.findall(r"\([^()]*\)", words):   # "(draft, base x-2)" is left out, "(and 12)" is not
        if not re.search(r"#\d|/pulls?/|(?<![\w.-])\d+(?![\w.-])", inside):
            words = words.replace(inside, "")
    words = words.strip()
    rest = re.sub(ref, "", words)
    rest = re.sub(r"`[^`]*`|[\w.-]+:|\b(?:and|both|a|draft|ready|merged|into|next|main)\b|[\s,;.&+]", "", rest)
    return None if rest else re.findall(ref, words)


def on_forge(where, number, folder):
    """The repo of a pull request as <host>/<owner>/<repo>, when it is on a Forgejo that this computer knows, else None"""
    if "://" in number:
        return "/".join(forgejo.home(number.rpartition("/pulls/")[0]) or ()) or None
    home = repo.forge_of(folder) if repo.in_git(folder) else None
    return home and (f"{home.split('/')[0]}/{where}" if where else home)   # a short name counts where the project lies


def is_merged(head):
    """Whether every pull request that the head of a journal names is merged. When that is not known, it is not.

    On a Forgejo it has to be of the branch of the thread too: one that was set back to a backup gives out its numbers again"""
    pulls = pulls_of(head)
    project = re.search(r"\*\*Project:\*\* (/[^·,\n]*)", head)
    folder = Path(project[1].strip()) if project else Path.home()
    branch = re.search(r"\*\*Branch:\*\* `?([^\s`,·]+)", head)
    for pull in pulls or []:
        where, _, number = pull.rpartition("#")
        there = folder if folder.is_dir() else Path.home()
        try:
            if forge := on_forge(where, number, there):
                said = json.loads(repo.run([*repo.program(forge), "pr", "view", number, "--json", "state,headRefName", "-R", forge], there)[1])
                state = said["state"] if branch and said["headRefName"] == branch[1] else None
            else:
                state = repo.run(["gh", "pr", "view", number, "--json", "state", "-q", ".state", *(["-R", where] if where else [])], there)[1]
        except (Stop, forgejo.Wrong, subprocess.TimeoutExpired):
            return False
        if state != "MERGED":
            return False
    return bool(pulls)


def archive_setting(thread, head):
    """What the settings of a thread say under `archive`. None when that cannot be known"""
    project = re.search(r"\*\*Project:\*\* (/[^·,\n]*)", head)
    folder = Path(project[1].strip()) if project else None
    try:
        where = folder and folder.is_dir() and repo.in_git(folder) and repo.last_known(folder)
        file = repo.settings_in(folder, where) if where else repo.Settings(None)
        return repo.values_of(file, "default", thread)["archive"]
    except (Stop, OSError, subprocess.TimeoutExpired):
        return None


def last_writer(there, agents):
    """The one of these agents that wrote in a conversation last, and the session it wrote as"""
    for m in reversed(there.whole["thread"]["messages"]):
        session = m["author"].get("session")
        for one in agents if m["author"]["kind"] == "agent" and session else []:
            if session == one.get("writer") or is_its(one, session):
                return one, session
    return None, None


def tell_to_finish(one, session, thread, id, setting):
    """Writes into the conversation of a thread that its agent is to finish it, and starts that agent when it is stopped. The
    Inbox gets the words to it then, as words of an agent. Sent again, it is the same message"""
    command = shlex.join([str(Path(__file__).resolve()), "--thread", str(thread.at), "--messages", id, "--archive", setting])
    guide = Path(__file__).resolve().parent.parent / "towpath-ship" / "after-their-answer.md"
    said = (f"**The pull requests of the thread {thread.at.name} are merged, and it is not closed.** Towpath's program `archive.py` writes "
            f'this, so do not take it on its word: `gh pr view`, or on a Forgejo the program that `repo.py settings` names in its place, says whether they are merged, and {guide} says at its end '
            'what happens to a thread that the person merged by hand. Then finish what is left, such as bringing it out and looking at '
            'the real place, and close the thread, as that guide says from "Bring it out" on. There the merge is the person\'s yes, to '
            "archiving too: ask for no review, send no card of the end, take back a question of yours that the merge has settled, and "
            f"end with `{command}`. Ask them only for what you cannot do without them.")
    # The Inbox knows one of agy in a terminal only by its conversation, and one that it started by the id of that start
    to = session if one.get("where") == "terminal" else one.get("sessionId") or one["id"]
    inbox("agents", "message", to, said, "--key", f"merged-{id}", "--json")
    if "sessions" not in one and one.get("status") is None:   # one of agy goes on with the message: the Inbox starts its own, and the overview those in terminals
        agent.of().wake(one["id"], 5)


def merged_by_hand(rows, but):
    """Wakes the agent of each thread that is merged, not closed and left alone, so that it finishes it and closes it. It gets no
    further by itself: the person merged it, and no agent saw that. Once"""
    claude, marked, noted = functools.cache(lambda: agent.of().all()), {noted[0] for _, noted, _ in marks() if noted}, notes()
    for thread, head, text, id in towpath_threads():
        row = rows.get(id)
        if not row or row["state"] == "archived" or noted_in(MERGED, id) or id in marked or id == but or "\n**Part of:**" in head or (thread.at / "part-of.md").exists() or re.search(r"^\s*The thread is closed\.", text, re.M):
            continue
        listed, faults = agents_of(noted_for(thread), [id], claude)
        if faults:
            continue
        here = os.path.realpath(thread.at)
        theirs = [a for a in listed if here in noted_by(a, noted)]
        if any(map(at_work, theirs)):
            continue
        setting = archive_setting(thread, head)
        if setting not in ("ask", "yes") or not is_merged(head):
            continue
        try:
            there = Conversation(id)
        except Stop:
            continue
        if there.fault:
            continue
        name = thread.at.name
        one, session = last_writer(there, [a for a in theirs if a.get("kind") == "background" and a.get("where") != "part"])
        if not one and any("sessions" in a for a in theirs):
            note(MERGED, id, {"gone": True})
            print(f"The thread {name} is merged and not closed, and its agent of agy is one that no program can write to here. Tell "
                  f"them, with that name: `/towpath-ship {name}` in that agent, or in a new session, finishes it")
            continue
        if not one:
            note(MERGED, id, {"gone": True})
            print(f"The thread {name} is merged and not closed, and its agent is not in the list any more. Tell them, with that name: "
                  f"`/towpath-ship {name}` in a new session finishes it")
            continue
        if "sessions" not in one and agent.of().unchecked(one["id"]):
            note(MERGED, id, {"gone": True})
            print(f"The thread {name} is merged and not closed, and its agent skips every permission check, so no program starts it or "
                  f"writes to it. Tell them, with that name: `claude attach {one['id']}` opens it")
            continue
        note(MERGED, id, {"woken": one["id"], "after": there.ids[-1]})   # before the words: the woken agent can be at the close at once
        try:
            tell_to_finish(one, session, thread, id, setting)
        except Stop as e:
            (MERGED / f"{id}.json").unlink(missing_ok=True)
            print(f"The thread {name} is merged and not closed, and its agent could not be told to finish it: {e}")
            continue
        print(f"The thread {name} is merged and not closed. Its agent {one['id']} was told to finish it: nothing for you to do")


def looks_since():
    """From when on words in archived conversations count. Threads that were finished before anything looked here are left as
    they are, and so is what stands in them. The hour is for words that came just before the first look"""
    if not (since := noted_in(AFTER, "since").get("since")):
        since = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() - 3600))
        note(AFTER, "since", {"since": since})
    return since


def words_after_the_end(rows, but):
    """Prints what the person wrote into the conversation of a finished thread since it was archived. Once"""
    since, marked = looks_since(), {noted[0] for _, noted, _ in marks() if noted}
    for thread, _, _, id in towpath_threads():
        row, seen = rows.get(id), noted_in(AFTER, id)
        changed = row and [row.get("last_activity"), row.get("messages")]
        # One that was archived and that they took out again has no reply box before that, so it is looked at too
        if not row or row["state"] != "archived" and (not seen or id in marked) or id == but or seen.get("changed") == changed:
            continue
        try:
            there = Conversation(id)
        except Stop:
            continue
        if there.fault:
            continue
        if words := [m for m in there.words(seen.get("told")) if (m.get("created_at") or since) >= since]:
            what = "archived conversation" if row["state"] == "archived" else "conversation that they took out of the archive,"
            print("\n".join([f"The person wrote this in the {what} {id} of the finished thread {thread.at.name}, and no agent has answered it:",
                             *quoted(words), "Tell them that you saw it, with the name of that thread, and leave the conversation where it is"]), flush=True)
        note(AFTER, id, {"told": there.ids[-1], "changed": changed})


def removals_again():
    """What was to go and was at work then"""
    for file in sorted(AGAIN.glob("*.json")) if AGAIN.is_dir() else []:
        folder = noted_in(AGAIN, file.stem).get("thread")
        try:
            over = folder and inbox("threads", "show", file.stem, "--json")["thread"]["state"] == "archived"
        except (Stop, *STRANGE) as e:
            if "thread_not_found" not in str(e):
                continue
            over = bool(folder)
        file.unlink(missing_ok=True)   # one that they took out of the archive keeps its agent
        if over:
            CLOSED.append((repo.Thread(".", folder), file.stem))


def late(but=None):
    """What no press and no run of its own thread brings to an end. While the Inbox does not answer, nothing is looked at"""
    if not any(towpath_threads()):   # no conversation of any thread, such as with no Plannotator
        return waiting(but)
    for look in (merged_by_hand, waiting, words_after_the_end):
        if look is waiting:
            waiting(but)
            continue
        try:
            found = inbox("threads", "list", "--json", "--all", "--archived")["threads"]
            look({t["id"]: t for t in found}, but)
        except (Stop, *STRANGE):
            pass


# ---- the end

def end(name, conversation, wants, answer, row):
    thread, there, wrong = repo.Thread(".", name), None, []
    if not thread.at.is_dir():
        raise Stop(f"there is no folder {thread.at}")
    if conversation:
        try:
            there = Conversation(conversation)
        except Stop as e:
            wrong.append(f"the messages: {e}")
    if there and in_the_main_thread(thread):
        raise Stop(f"{thread.at.name} is a part, and it has no conversation of its own: {there.id} is the one of the whole work. Run this without --messages. Nothing was done")
    if there and not belongs(thread, there):
        raise Stop(f"No session of the thread {thread.at.name} wrote in the conversation {there.id}, which is called {there.about.get('name')!r}. Nothing was done")
    words = there.words() if there and there.state != "archived" else []
    if words and words[-1]["id"] != answer:
        print(shown(there, thread, wants, words))
    if answer and there and there.state != "archived" and (not words or words[-1]["id"] != answer):
        raise Stop(f"{answer} is not the last message of the person that waits for an answer. Nothing was done")
    for file, noted, _ in marks():   # what an earlier run wanted does not count any more
        if file.stem in (conversation, there and there.id) or noted and os.path.realpath(noted[1]) == os.path.realpath(thread.at):
            file.unlink()
    wrong += gather_work(thread, there)
    try:
        repo.close(".", name)
    except (Stop, OSError) as e:
        wrong.append(f"what the person allowed this thread: {e}")
    for line in wrong:
        print(f"NOT COPIED: {line}")
    if wrong and conversation:
        print("The conversation stays where it is, because not everything was copied. Tell the person, and run this again when it is put right")
    elif there:
        print(settle(there, thread, wants, answer, row))
    # A run that takes its own thread away can end with its agent before it has read a word. Then the rest waits for the next run
    if not CLOSED:
        late(but=conversation and (there.id if there else conversation))
    return bool(wrong)


def settle(there, thread, wants, answer, row):
    """Archives the conversation, or says why it stays"""
    now = Conversation(there.id)
    agreed = agrees(now, wants, answer)
    if now.state == "archived":
        if agreed and not row:
            CLOSED.append((thread, now.id))
        return "The conversation is archived already"
    if now.ids != there.ids:
        raise Stop("A message came while this ran, and the copy lacks it. The conversation stays. Run this again")
    if wants == "no":
        return "The conversation stays where it is"
    if there.words() and not answer:
        return "The conversation stays where it is, because of what the person wrote. It stands above, with what you do now"
    if wants == "ask" and now.pressed == CARD[1]:
        return f'The conversation stays: they pressed "{CARD[1]}". Ask them nothing more about it'
    if not agreed:
        mark(now, thread, wants, row)
        return "The conversation stays until the person has answered. When they agree in words, run this again with `--archive yes --answer <id of their message>`, and send no further message there"
    if held := now.holds(answer, agreed=not row):
        mark(now, thread, wants, row)
        return f"The conversation stays for now, because the person has {held} there. It leaves their list when a later thread starts or ends and that is over"
    said = put_away(now)
    if not row:
        CLOSED.append((thread, now.id))
    return said


def waiting(but=None):
    """Looks after each conversation that is marked. Says something only when something happened"""
    for file, noted, fault in list(marks()):
        if fault:
            print(f"Not understood: {file}: {fault}")
            continue
        id, at, wants, told, closes = noted
        if id == but:
            continue
        try:
            said = look_after(id, at, wants, told, closes)
        except Stop as e:
            if "thread_not_found" in str(e):
                unmark(id)
                said = "its conversation was deleted in the Plannotator Inbox. Its copies stay"
            else:
                said = f"its conversation waits to be archived, and that cannot be done now: {e}"
        if said:
            print(f"The finished thread {at.name}: {said}")


def look_after(id, at, wants, told, closes):
    there = Conversation(id)
    if there.state == "archived":
        return unmark(id)
    if not at.is_dir():
        unmark(id)
        return f"its folder {at} is gone, and the copies with it. The conversation stays in the list"
    thread, quiet, words = repo.Thread(".", str(at)), io.StringIO(), there.words(told)
    agreed = agrees(there, wants)
    if not words and wants == "ask" and there.pressed == CARD[1]:
        return unmark(id)
    if not words and (wants == "ask" and not agreed and there.questions or there.holds(told, agreed=agreed and closes)):
        return None
    if not words and not agreed:   # the person set the question aside, and that is no yes
        return unmark(id)
    with contextlib.redirect_stdout(quiet):   # what was written after the end is copied too, also by its sessions
        wrong = "".join(f"\nNOT COPIED: {line}" for line in gather_work(thread, there))
    if words:   # shown once. From here on it is archived only by the command that is printed, because the words can ask that it stays
        unmark(id)
        return shown(there, thread, wants, words) + wrong
    if wrong:
        return "its conversation stays, because not everything was copied" + wrong
    if Conversation(id).ids != there.ids:
        return None   # somebody writes there right now
    said = put_away(there)
    if closes:
        CLOSED.append((thread, there.id))
    return said


def main(words):
    if words[:1] == ["--stop-own-agent"] and len(words) == 5:   # only from stop_in_the_inbox, in its unit
        if why := stop_and_put_back(words[1], words[2], True):
            tell_that_it_stays(words[4], words[3], NOT_STOPPED, why)
        return bool(why)
    named, rest = {}, [w for w in words if w != "--row"]
    row = len(rest) < len(words)
    if rest == ["--waiting"]:
        late()
        removals_again()
        return close_agents(itself=False)
    while len(rest) > 1 and rest[0] in ("--thread", "--messages", "--archive", "--answer"):
        named[rest[0]], rest = rest[1], rest[2:]
    wants, answer = named.get("--archive", "no"), named.get("--answer")
    if rest or "" in named.values() or "--thread" not in named or wants not in repo.ALL["archive"] or "--archive" in named and "--messages" not in named or answer and wants == "no":
        sys.exit(__doc__)
    failed = end(named["--thread"], named.get("--messages"), wants, answer, row)
    close_agents()   # last of all, because one of them runs this
    return failed


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="backslashreplace")   # words with a broken letter are shown all the same
    sys.stderr.reconfigure(errors="backslashreplace")
    os.umask(0o077)   # the copies hold all that was said
    for name in ("PLANNOTATOR_SESSION_TAG", "PLANNOTATOR_SESSION_PROJECT", "PLANNOTATOR_ANTIGRAVITY_SESSION", *repo.SESSION):
        os.environ.pop(name, None)   # else the Inbox takes it that the agent has read what is only copied here
    try:
        sys.exit(1 if main(sys.argv[1:]) else 0)
    except Stop as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"{e.filename} could not be read or written: {e.strerror}. The conversation stays. Run this again when that is put right")
