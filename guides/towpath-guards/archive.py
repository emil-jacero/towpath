#!/usr/bin/env python3
"""Brings everything about a finished thread into its folder, and takes its conversation off the person's list.

  archive.py --thread <name> [--messages <id of the conversation>] [--archive ask|yes|no]
        copies the sessions, the messages and their files into saved/ of the thread, compares each copy with its original,
        and ends what the person allowed this thread. It can run again at any time. Then --archive counts:
        yes   archives the conversation, or marks it for later while the person has something to read or to answer in it
        ask   you asked the person. Notes that their answer is awaited, so that a later thread sees it too
        no    leaves the conversation where it is, as without --archive
        What the person wrote and no agent has read or answered is printed first. Then the conversation stays, whatever counts
  … --archive yes|ask --answer <id of the person's last message>
        you read all that was printed, and nothing in it needs anybody. yes: it does not speak against the archiving, or agrees
  archive.py --waiting
        looks after the conversations of finished threads: archives what was read meanwhile, and prints what the person wrote

When a copy fails, the conversation stays. Words of the person are shown to you and never weighed here. A copy is never
replaced by one that lacks something: then the earlier one stays beside it. Nothing is deleted, not at Claude Code, not at
agy and not in the Inbox. The session that runs this is copied up to that moment.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import repo
from repo import Stop

SESSIONS = Path(os.environ.get("TOWPATH_SESSIONS") or repo.ROOT / "sessions")
CLAUDE = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
AGY = Path.home() / ".gemini/antigravity-cli/brain"   # a folder for each conversation of agy
WAITING = repo.ROOT / "to-archive"
RUNNING = repo.session()
STRANGE = (KeyError, TypeError, IndexError, AttributeError, ValueError)   # an answer of the Inbox in a shape that is not known here
LONG = 2000   # so many letters of one message are printed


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


def waiting_files(messages):
    """Where in the thread a file stands that waits for the person's yes, as the Inbox counts it: it has no verdict, and no newer version was sent"""
    return [i for i, m in enumerate(messages) if m["author"]["kind"] == "agent" for f in m.get("attachments") or [] if f.get("needs_approval")
            and not any((x.get("attachment_verdict") or {}).get("attachment_id") == f["id"] or x["author"]["kind"] == "agent" and any(a.get("needs_approval") and a.get("path") == f.get("path") for a in x.get("attachments") or []) for x in messages[i + 1:])]


class Conversation:
    """A conversation as the window shows it, and its whole record. To look at it changes nothing in it"""

    def __init__(self, name):
        said = inbox("threads", "show", name, "--all", "--json")
        try:
            self.about, self.messages, self.total = said["thread"], said["messages"], said["total"]
            self.id, self.state, self.ids = self.about["id"], self.about["state"], [m["id"] for m in self.messages]
            self.closing = max((i for i, m in enumerate(self.messages) if m["author"]["kind"] != "person"), default=-1)   # the last message of an agent
            self.things = [("something unread", self.about["unread"]), ("an open task", self.about["action_items"]), ("an answer that was not sent yet", self.about["picked"]),
                           ("a pin on it", self.about.get("pinned")), ("it put off for later", self.about.get("snoozed_until"))]
            self.questions, self.bodies = self.about["questions"], [m["body"] + "" for m in self.messages]
        except STRANGE as e:
            raise Stop(f"the Plannotator Inbox gave an answer that this Towpath does not know: {json.dumps(said)[:200]}") from e
        self.records, self.fault = {}, None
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
        return [m for i, m in enumerate(self.messages) if i > after and m["author"]["kind"] == "person" and m["id"] not in by_agent
                and (i > self.closing or self.records and m["id"] not in self.reached)]

    def holds(self, told=None):
        """What the person still has there. Words of theirs after the last question answer that one, also when its card is open"""
        answered = told in self.ids and self.ids.index(told) > self.closing and self.records and self.questions <= self.asked
        return " and ".join(words for words, there in [*self.things, ("an open question", self.questions and not answered)] if there)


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


def mark(there, thread, wants):
    """Notes that a conversation waits: for the person to read it, or for their answer. `told` is the last message that an agent knows"""
    repo.replace(WAITING / f"{there.id}.json", json.dumps({"conversation": there.id, "thread": str(thread.at), "archive": wants, "told": there.ids[-1]}, indent=1) + "\n")


def marks():
    """The files that were noted, each with what stands in it, or with why it is not understood"""
    for file in sorted(WAITING.glob("*.json")) if WAITING.is_dir() else []:
        try:
            noted = json.loads(file.read_text())
            yield file, (noted["conversation"], Path(noted["thread"]), noted["archive"], noted["told"]), None
        except (OSError, *STRANGE) as e:
            yield file, None, e


def unmark(id):
    (WAITING / f"{id}.json").unlink(missing_ok=True)


def shown(there, thread, wants, words):
    """What the person wrote, and what the agent does then"""
    lines = ["The person wrote this, and no agent has answered it yet:"]
    for m in words:
        text, files = m["body"].strip(), m.get("files") or []
        lines += [f"  | {line}" for line in text[:LONG].splitlines()] + ([f"  | … and {len(text) - LONG} letters more. Read them in the Inbox"] if len(text) > LONG else [])
        lines += [f"  | (with {', '.join(map(str, files))}. Look at it in the Inbox)" if files else "  | (no words)"] if files or not text else []
        lines.append("")
    command = lambda value: "  " + shlex.join([str(Path(__file__).resolve()), "--thread", str(thread.at), "--messages", there.id, "--archive", value, "--answer", words[-1]["id"]])
    if wants == "yes":
        lines += ["When all of this needs nothing from anybody, and does not ask that the conversation stays:", command("yes")]
    if wants == "ask":
        lines += ["When it agrees to the archiving, and needs nothing more:", command("yes"), "When it needs nothing, and does not answer whether to archive:", command("ask")]
    if wants == "no":
        return "\n".join([*lines, "Answer it when it needs something"])
    return "\n".join([*lines, "Else answer it, and leave the conversation where it is"])


def put_away(there):
    inbox("threads", "archive", there.id, "--json")
    if Conversation(there.id).state != "archived":
        raise Stop("the Plannotator Inbox did not archive the conversation")
    unmark(there.id)
    return "The conversation is archived. The person can open it again in the Plannotator Inbox, under the archived ones"


def end(name, conversation, wants, answer):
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
    wrong += gather(thread, there)
    try:
        repo.close(".", name)
    except (Stop, OSError) as e:
        wrong.append(f"what the person allowed this thread: {e}")
    for line in wrong:
        print(f"NOT COPIED: {line}")
    if wrong and conversation:
        print("The conversation stays where it is, because not everything was copied. Tell the person, and run this again when it is put right")
    elif there:
        print(settle(there, thread, wants, answer))
    waiting(but=conversation and (there.id if there else conversation))
    return bool(wrong)


def settle(there, thread, wants, answer):
    """Archives the conversation, or says why it stays"""
    now = Conversation(there.id)
    if now.state == "archived":
        return "The conversation is archived already"
    if now.ids != there.ids:
        raise Stop("A message came while this ran, and the copy lacks it. The conversation stays. Run this again")
    if wants == "no":
        return "The conversation stays where it is"
    if there.words() and not answer:
        return "The conversation stays where it is, because of what the person wrote. It stands above, with what you do now"
    if wants == "ask":
        mark(now, thread, wants)
        return "The conversation stays until the person has answered. When they agree, run this again with `--archive yes --answer <id of their message>`, and send no further message there"
    if held := now.holds(answer):
        mark(now, thread, wants)
        return f"The conversation stays for now, because the person has {held} there. It leaves their list when a later thread starts or ends and that is over"
    return put_away(now)


def waiting(but=None):
    """Looks after each conversation that is marked. Says something only when something happened"""
    for file, noted, fault in list(marks()):
        if fault:
            print(f"Not understood: {file}: {fault}")
            continue
        id, at, wants, told = noted
        if id == but:
            continue
        try:
            said = look_after(id, at, wants, told)
        except Stop as e:
            if "thread_not_found" in str(e):
                unmark(id)
                said = "its conversation was deleted in the Plannotator Inbox. Its copies stay"
            else:
                said = f"its conversation waits to be archived, and that cannot be done now: {e}"
        if said:
            print(f"The finished thread {at.name}: {said}")


def look_after(id, at, wants, told):
    there = Conversation(id)
    if there.state == "archived":
        return unmark(id)
    if not at.is_dir():
        unmark(id)
        return f"its folder {at} is gone, and the copies with it. The conversation stays in the list"
    thread, quiet, words = repo.Thread(".", str(at)), io.StringIO(), there.words(told)
    if not words and (wants == "ask" and there.questions or there.holds(told)):
        return None
    if not words and wants == "ask":   # the person set the question aside, and that is no yes
        return unmark(id)
    with contextlib.redirect_stdout(quiet):   # what was written after the end is copied too, also by its sessions
        wrong = "".join(f"\nNOT COPIED: {line}" for line in gather(thread, there))
    if words:   # shown once. From here on it is archived only by the command that is printed, because the words can ask that it stays
        unmark(id)
        return shown(there, thread, wants, words) + wrong
    if wrong:
        return "its conversation stays, because not everything was copied" + wrong
    if Conversation(id).ids != there.ids:
        return None   # somebody writes there right now
    return put_away(there)


def main(words):
    named, rest = {}, list(words)
    if rest == ["--waiting"]:
        return waiting()
    while len(rest) > 1 and rest[0] in ("--thread", "--messages", "--archive", "--answer"):
        named[rest[0]], rest = rest[1], rest[2:]
    wants, answer = named.get("--archive", "no"), named.get("--answer")
    if rest or "" in named.values() or "--thread" not in named or wants not in repo.ALL["archive"] or "--archive" in named and "--messages" not in named or answer and wants == "no":
        sys.exit(__doc__)
    return end(named["--thread"], named.get("--messages"), wants, answer)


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
