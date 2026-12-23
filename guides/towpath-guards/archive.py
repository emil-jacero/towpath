#!/usr/bin/env python3
"""Brings everything about a finished thread into its folder, and takes its conversation off the person's list.

  archive.py --thread <name> [--messages <id of the conversation>] [--archive ask|yes|no]
        copies the sessions, the messages and their files into saved/ of the thread, compares each copy with its original,
        and ends what the person allowed this thread. It can run again at any time. Then --archive counts:
        yes   archives the conversation, or marks it for later while the person has something to read or to answer in it
        ask   you asked the person. Notes that their answer is awaited, so that a later thread sees it too
        no    leaves the conversation where it is, as without --archive
  … --archive yes --answer <id of the person's message>
        the person agreed in this message, or said nothing in it that needs you. It has to be the last one
  archive.py --waiting
        looks after the conversations of finished threads: archives what was read meanwhile, and prints what the person wrote

When a copy fails, the conversation stays. Words of the person are shown to you and never weighed here. A copy is never
replaced by one that lacks something: then the earlier one stays beside it. Nothing is deleted, not at Claude Code and not
in the Inbox. The session that runs this is copied up to that moment.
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
WAITING = repo.ROOT / "to-archive"
RUNNING = os.environ.get("CLAUDE_CODE_SESSION_ID")
STRANGE = (KeyError, TypeError, IndexError, AttributeError, ValueError)   # an answer of the Inbox in a shape that is not known here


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
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_name(f".{target.name}.{os.getpid()}")
    try:
        shutil.copy2(source, new)
        if not begins_with(source, new):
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


def writers(messages):
    """The sessions of Claude Code that wrote in a conversation"""
    return {name for m in messages if m["author"].get("host") == "claude-code" and re.fullmatch(r"[\w-]+", name := m["author"].get("session") or "")}


def is_there(path):
    """Like Path.exists, but a place that may not be looked at is an error, and not a no"""
    try:
        return bool(os.stat(path))
    except FileNotFoundError:
        return False


def copy_session(name, saved):
    """Copies one session with its helpers and outputs. Gives back how many files, and what went wrong"""
    wrong, count, places = [], 0, []
    fault = lambda e: wrong.append(f"{e.filename}: {e.strerror or e}")
    try:
        folders = sorted(p for p in CLAUDE.iterdir() if p.is_dir())
    except OSError as e:
        return 0, [f"the session {name}: {e.filename}: {e.strerror}"]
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
            files = [one] if one.is_file() else sorted(Path(top) / file for top, _, names in os.walk(one, onerror=fault) for file in names)
            for file in files:
                try:
                    copy(file, at.with_name(at.name + ".jsonl") if file == one else at / file.relative_to(one))
                    count += 1
                except OSError as e:
                    wrong.append(f"{file}: {e.strerror or e}")
    if not count and not wrong and name == RUNNING:
        wrong.append(f"the session {name}: it runs this, and it is not in {CLAUDE}")
    return count, wrong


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


class Conversation:
    """A conversation as the window shows it. To look at it changes nothing in it"""

    def __init__(self, name):
        said = inbox("threads", "show", name, "--all", "--json")
        try:
            self.about, self.messages, self.total = said["thread"], said["messages"], said["total"]
            self.id, self.state, last = self.about["id"], self.about["state"], self.messages[-1]
            self.words = last if last["author"]["kind"] == "person" else None   # the last word is the person's, so nobody has answered it
            self.ids = {m["id"] for m in self.messages}
            holds = [("something unread", self.about["unread"]), ("an open question", self.about["questions"]), ("an open task", self.about["action_items"]), ("an answer that was not sent yet", self.about["picked"]),
                     ("the last word, and nobody answered it", self.words), ("a pin on it", self.about.get("pinned")), ("it put off for later", self.about.get("snoozed_until"))]
        except STRANGE as e:
            raise Stop(f"the Plannotator Inbox gave an answer that this Towpath does not know: {json.dumps(said)[:200]}") from e
        self.holds = " and ".join(words for words, there in holds if there)


def copy_messages(there, saved):
    """Writes the whole records down, and compares them with what the window shows"""
    whole = inbox("call", "read_thread", json.dumps({"thread_id": there.id, "format": "full"}))
    records = {m["id"]: m for m in whole["thread"]["messages"]}
    lacks = [m["id"] for m in there.messages if m["id"] not in records or records[m["id"]]["body"] != m["body"]]
    if lacks or len(there.messages) != there.total:
        raise Stop(f"the copy would lack {len(lacks) or there.total - len(there.messages)} of {there.total}")
    saved.mkdir(parents=True, exist_ok=True)
    new, target = saved / f".messages.json.{os.getpid()}", saved / "messages.json"
    try:
        new.write_text(json.dumps(whole, indent=1, ensure_ascii=False) + "\n")
        if json.loads(new.read_text()) != whole:
            raise Stop("the copy is not the same as the original")
        if target.exists() and not in_file(target) <= set(records):
            aside(target)
        new.replace(target)
    finally:
        new.unlink(missing_ok=True)
    return whole["thread"]["messages"]


def in_file(path):
    """The ids of the messages in a copy. One that cannot be read has something that no other copy has"""
    try:
        return {m["id"] for m in json.loads(path.read_text())["thread"]["messages"]}
    except (OSError, *STRANGE):
        return {"?"}


def copy_files(there, records, saved):
    """Copies what was attached and the pictures, each as it was sent, also when the file itself has changed or is gone since"""
    files, new = inbox("files", "list", there.id, "--json")["files"], saved / f".files.{os.getpid()}"
    if not files:
        return 0
    sent = {a["id"]: a.get("sent_sha256") for m in records for a in m.get("attachments") or []}
    try:
        new.mkdir(parents=True)
        done = inbox("files", "save", there.id, "--to", str(new), "--sent", "--json")["saved"]
        lacks = {f["id"]: f["name"] for f in files if f["id"] not in {d["id"] for d in done}}
        for one in done:
            file = Path(one["saved_as"])
            if sent.get(one["id"]) and hashlib.sha256(file.read_bytes()).hexdigest() != sent[one["id"]]:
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
        sessions |= writers(there.messages)
    for session in sorted(sessions):
        count, bad = copy_session(session, saved)
        wrong += bad
        if count:
            print(f"Copied: the session {session}, {count} files")
        elif not bad:
            kept = (saved / f"{session}.jsonl").exists()
            print(f"Claude Code has deleted the session {session}. " + ("The earlier copy stays" if kept else "There is no copy of it"))
    if not sessions:
        print("No session is known that worked on this thread, so none was copied")
    return wrong


def belongs(thread, there):
    """Whether the conversation is the one of the thread. A wrong id would archive another one"""
    wrote, noted = writers(there.messages), notes()
    if wrote & noted_for(thread):
        return True   # else the names have to do, as for a thread from before the notes
    return not any(noted.get(name) for name in wrote) and there.about.get("name") == thread.at.name and there.about.get("project") == thread.at.parent.name


def mark(there, thread, wants):
    """Notes that a conversation waits: for the person to read it, or for their answer. `told` is the last message that an agent was shown"""
    repo.replace(WAITING / f"{there.id}.json", json.dumps({"conversation": there.id, "thread": str(thread.at), "archive": wants, "told": there.messages[-1]["id"]}, indent=1) + "\n")


def unmark(id):
    (WAITING / f"{id}.json").unlink(missing_ok=True)


def shown(there, thread):
    """The person's last words, and what the agent does when they need nothing more"""
    text = " ".join(there.words["body"].split())
    words = [str(Path(__file__).resolve()), "--thread", str(thread.at), "--messages", there.id, "--archive", "yes", "--answer", there.words["id"]]
    return f"The person wrote last: \"{text[:300]}{'…' if len(text) > 300 else ''}\"\nWhen this agrees to the archiving, or needs nothing from anybody: {shlex.join(words)}\nElse answer it, and leave the conversation where it is"


def put_away(there, thread):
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
    if there and not belongs(thread, there):
        raise Stop(f"No session of the thread {thread.at.name} wrote in the conversation {there.id}, which is called {there.about.get('name')!r}. Nothing was done")
    for file in WAITING.glob("*.json"):   # what an earlier run wanted does not count any more
        if file.stem in (conversation, there and there.id) or f'"{thread.at}"' in file.read_text(errors="replace"):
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
        raise Stop("A message came while this ran, and the copy lacks it. The conversation stays. Look at it, and run this again")
    if wants == "no":
        return "The conversation stays where it is"
    if answer and now.words and now.words["id"] == answer:
        return put_away(now, thread)
    if answer:
        raise Stop(f"{answer} is not the last message of the conversation, so it stays." + (f" {shown(now, thread)}" if now.words else ""))
    mark(now, thread, wants)
    if now.words:
        return f"The conversation stays for now. {shown(now, thread)}"
    if wants == "ask":
        return "The conversation stays until the person has answered. When they agree, run this again with `--archive yes --answer <id of their message>`, and send no further message there"
    if now.holds:
        return f"The conversation stays for now, because the person has {now.holds} there. It leaves their list when a later thread starts or ends, once they have marked it as read"
    return put_away(now, thread)


def waiting(but=None):
    """Looks after each conversation that is marked. Says something only when something happened"""
    for file in sorted(WAITING.glob("*.json")) if WAITING.is_dir() else []:
        try:
            noted = json.loads(file.read_text())
            id, at, wants, told = noted["conversation"], Path(noted["thread"]), noted["archive"], noted["told"]
        except (OSError, *STRANGE) as e:
            print(f"Not understood: {file}: {e}")
            continue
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
    thread, quiet = repo.Thread(".", str(at)), io.StringIO()
    new = there.words and there.words["id"] != told
    if not new and (wants == "ask" and there.about["questions"] or there.holds):
        return None
    if not new and wants == "ask":   # the person set the question aside, and that is no yes
        return unmark(id)
    with contextlib.redirect_stdout(quiet):   # what was written after the end is copied too, also by its sessions
        wrong = gather(thread, there)
    if new:
        mark(there, thread, wants)
        return shown(there, thread) + "".join(f"\nNOT COPIED: {line}" for line in wrong)
    if wrong:
        return "its conversation stays, because not everything was copied" + "".join(f"\nNOT COPIED: {line}" for line in wrong)
    if Conversation(id).ids != there.ids:
        return None   # somebody writes there right now
    return put_away(there, thread)


def main(words):
    named, rest = {}, list(words)
    if rest == ["--waiting"]:
        return waiting()
    while len(rest) > 1 and rest[0] in ("--thread", "--messages", "--archive", "--answer"):
        named[rest[0]], rest = rest[1], rest[2:]
    wants, answer = named.get("--archive", "no"), named.get("--answer")
    if rest or "" in named.values() or "--thread" not in named or wants not in repo.ALL["archive"] or "--archive" in named and "--messages" not in named or answer and wants != "yes":
        sys.exit(__doc__)
    return end(named["--thread"], named.get("--messages"), wants, answer)


if __name__ == "__main__":
    os.umask(0o077)   # the copies hold all that was said
    for name in ("PLANNOTATOR_SESSION_TAG", "PLANNOTATOR_SESSION_PROJECT", "CLAUDE_CODE_SESSION_ID"):
        os.environ.pop(name, None)   # else the Inbox takes it that the agent has read what is only copied here
    try:
        sys.exit(1 if main(sys.argv[1:]) else 0)
    except Stop as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"{e.filename} could not be read or written: {e.strerror}. The conversation stays. Run this again when that is put right")
