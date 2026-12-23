#!/usr/bin/env python3
"""Brings everything about a finished thread into its folder, and takes its conversation off the person's list.

  archive.py --thread <name> [--messages <id of the conversation>]
        copies the sessions, the messages and their files into saved/ of the thread, compares each copy with
        its original, and ends what the person allowed this thread. It can run again at any time
  archive.py --thread <name> --messages <id> --archive
        the same, and then archives the conversation. When a copy failed, it stays. When the person has something
        in it to read or to answer, it also stays, and a later run archives it
  archive.py --waiting
        archives the conversations that waited for the person to read them

A copy is never replaced by one that lacks something: then the earlier one stays beside it. Nothing is deleted here, not
at Claude Code and not in the Inbox. The session that runs this is copied up to that moment.
"""
import contextlib
import filecmp
import json
import os
import re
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


def put(new, target):
    """Puts a finished copy in its place"""
    if target.exists() and not begins_with(new, target):
        aside(target)
    new.replace(target)


def copy(source, target):
    """Copies a file and compares. A file that grows meanwhile is copied up to that moment"""
    target.parent.mkdir(parents=True, exist_ok=True)
    new = target.with_name(f".{target.name}.{os.getpid()}")
    try:
        shutil.copy2(source, new)
        if not begins_with(source, new):
            raise OSError("the copy is not the same as the original")
        put(new, target)
    finally:
        new.unlink(missing_ok=True)


def sessions_of(thread, messages):
    """The sessions that were noted for the thread, and those that wrote in its conversation"""
    noted = {file.name for file in (SESSIONS.iterdir() if SESSIONS.is_dir() else []) if file.is_file()
             and any(line and os.path.realpath(line.split("\t")[0]) == str(thread.at) for line in file.read_text(errors="replace").splitlines())}
    return noted, {name for name in writers(messages) if re.fullmatch(r"[\w-]+", name)}


def writers(messages):
    return {m["author"].get("session") or "" for m in messages if m["author"].get("host") == "claude-code"} - {""}


def copy_session(name, saved):
    """Copies one session with its helpers and outputs. Gives back how many files, and what went wrong"""
    found, wrong, count = sorted(CLAUDE.glob(f"*/{name}.jsonl")), [], 0
    for i, main in enumerate(found):   # one that went on in another folder can be there twice
        at = saved / (name if i == 0 else f"{name}.{main.parent.name}")
        beside = main.with_suffix("")
        for file in [main, *sorted(p for p in beside.rglob("*") if p.is_file())]:
            try:
                copy(file, at.with_name(at.name + ".jsonl") if file == main else at / file.relative_to(beside))
                count += 1
            except OSError as e:
                wrong.append(f"{file}: {e.strerror or e}")
    return count, wrong


# ---- the conversation. Only this part knows commands of the Plannotator Inbox

def inbox(*words):
    try:
        return json.loads(repo.run(["plannotator", "inbox", *words], Path.home(), timeout=120)[1])
    except ValueError as e:
        raise Stop(f"the Plannotator Inbox gave an answer that cannot be read: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise Stop("the Plannotator Inbox gave no answer in time") from e


def look(name, *more):
    """How a conversation stands: its id, its state, how many messages it has, and what the person has still to do in it"""
    said = inbox("threads", "show", name, *more, "--json")
    about = said["thread"]
    open_ones = [f"{about[what]} {words}" for what, words in (("questions", "open question(s)"), ("action_items", "open task(s)"), ("picked", "answer(s) not sent yet")) if about.get(what)]
    return about, said, ["something unread"] * bool(about["unread"]) + open_ones


def copy_messages(whole, said, saved):
    """Writes the messages down, and compares them by their ids with what the window shows"""
    lacks = {m["id"] for m in said["messages"]} - {m["id"] for m in whole["thread"]["messages"]}
    if lacks or len(said["messages"]) != said["total"]:
        raise Stop(f"the copy of the messages would lack {len(lacks) or said['total'] - len(said['messages'])} of {said['total']}")
    saved.mkdir(parents=True, exist_ok=True)
    new, target = saved / f".messages.json.{os.getpid()}", saved / "messages.json"
    try:
        new.write_text(json.dumps(whole, indent=1, ensure_ascii=False) + "\n")
        kept = {}
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            kept = {m["id"] for m in json.loads(target.read_text())["thread"]["messages"]}
        if target.exists() and (not kept or kept - {m["id"] for m in json.loads(new.read_text())["thread"]["messages"]}):
            aside(target)
        new.replace(target)
    finally:
        new.unlink(missing_ok=True)


def copy_files(conversation, saved):
    """Copies what was attached and the pictures. Gives back how many, and what is no longer there"""
    files = inbox("files", "list", conversation, "--json")["files"]
    there, gone = [f for f in files if not f.get("missing")], [f["name"] for f in files if f.get("missing")]
    if there:
        new = saved / f".files.{os.getpid()}"
        try:
            new.mkdir(parents=True)
            done = inbox("files", "save", conversation, *[f["id"] for f in there], "--to", str(new), "--json")["saved"]
            if len(done) != len(there):
                raise Stop(f"{len(there) - len(done)} files of the conversation were not saved")
            for file in sorted(p for p in new.rglob("*") if p.is_file()):
                target = saved / "files" / file.relative_to(new)
                if not (target.exists() and filecmp.cmp(file, target, shallow=False)):
                    copy(file, target)
        finally:
            shutil.rmtree(new, ignore_errors=True)
    return len(there), gone


def mark(conversation):
    return WAITING / f"{conversation}.json"


def put_away(conversation, total, thread):
    """Archives a conversation, or marks it for later when the person has something to do in it. Gives back what it did"""
    about, said, waits = look(conversation)
    if about["state"] == "archived":
        mark(conversation).unlink(missing_ok=True)
        return "The conversation is archived already"
    if said["total"] != total:
        mark(conversation).unlink(missing_ok=True)
        raise Stop("a message came that the copy does not have. The conversation stays. Read it, answer what it asks, and run this again")
    if waits:
        repo.replace(mark(conversation), json.dumps({"conversation": conversation, "messages": total, "thread": str(thread)}, indent=1) + "\n")
        return f"The conversation stays for now: it has {' and '.join(waits)} for the person. Once they have marked it as read, it leaves their list when a later thread starts or ends, unless something new was written in it"
    inbox("threads", "archive", conversation, "--json")
    if look(conversation)[0]["state"] != "archived":
        raise Stop("the Plannotator Inbox did not archive the conversation")
    mark(conversation).unlink(missing_ok=True)
    return "The conversation is archived. It can be opened again in the Plannotator Inbox, under the archived ones"


def waiting(but=None):
    """Archives what waited for the person to read it. What still waits, and what cannot be asked now, stays marked"""
    for file in sorted(WAITING.glob("*.json")) if WAITING.is_dir() else []:
        try:
            wants = json.loads(file.read_text())
            name = f"The conversation of the thread {Path(wants['thread']).name}"
            if wants["conversation"] != but:
                said = put_away(wants["conversation"], wants["messages"], wants["thread"])
                if not file.exists():
                    print(f"{name}: {said}")
        except Stop as e:
            print(f"{name}: {e}")
        except (OSError, ValueError, KeyError, TypeError) as e:
            print(f"Not understood: {file}: {e}")


# ---- the whole

def archive(name, conversation, leave):
    thread = repo.Thread(".", name)
    if not thread.at.is_dir():
        raise Stop(f"there is no folder {thread.at}")
    saved, wrong, messages = thread.at / "saved", [], []
    noted, _ = sessions_of(thread, [])
    if conversation:
        try:
            about, said, _ = look(conversation, "--all")
            whole = inbox("call", "read_thread", json.dumps({"thread_id": about["id"], "format": "full"}))
            messages = whole["thread"]["messages"]
        except Stop as e:
            wrong.append(f"the messages: {e}")
        if messages and about["name"] != thread.at.name and not writers(messages) & noted:
            raise Stop(f"The conversation {conversation} is called {about['name']!r}, and no session of the thread {thread.at.name} wrote in it. Nothing was done")
        if messages:
            try:
                copy_messages(whole, said, saved)
                print(f"Copied: {len(messages)} messages, to {saved / 'messages.json'}")
                count, gone = copy_files(about["id"], saved)
                print(f"Copied: {count} files of the conversation" + (f". No longer there: {', '.join(gone)}" if gone else ""))
            except (Stop, OSError) as e:
                wrong.append(f"the messages or their files: {e}")
    for session in sorted(set.union(*sessions_of(thread, messages))):
        count, bad = copy_session(session, saved)
        wrong += bad
        if count:
            print(f"Copied: the session {session}, {count} files")
        elif not bad:
            kept = (saved / f"{session}.jsonl").exists()
            print(f"The session {session} is no longer at Claude Code. " + ("The earlier copy stays" if kept else "There is no copy of it"))
    repo.close(".", name)
    for line in wrong:
        print(f"NOT COPIED: {line}")
    if leave and wrong:
        print("The conversation stays where it is, because not everything was copied. Put that right and run this again, and tell the person")
    elif leave:
        print(put_away(about["id"], said["total"], thread.at))
    waiting(but=about["id"] if messages else None)
    return bool(wrong)


def main(words):
    named, leave = {}, "--archive" in words
    rest = [w for w in words if w != "--archive"]
    if rest == ["--waiting"] and not leave:
        return waiting()
    while len(rest) > 1 and rest[0] in ("--thread", "--messages"):
        named[rest[0]], rest = rest[1], rest[2:]
    if rest or "--thread" not in named or leave and "--messages" not in named:
        sys.exit(__doc__)
    return archive(named["--thread"], named.get("--messages"), leave)


if __name__ == "__main__":
    try:
        sys.exit(1 if main(sys.argv[1:]) else 0)
    except Stop as e:
        sys.exit(str(e))
    except OSError as e:
        sys.exit(f"{e.filename} could not be read or written: {e.strerror}. The conversation stays. Run this again when that is put right")
