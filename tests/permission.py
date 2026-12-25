#!/usr/bin/env python3
"""Tries the program that puts permission questions before the person.   python3 tests/permission.py

Each case calls it as Claude Code does, with a stand-in for Plannotator that keeps one thread. What the stand-in answers was
copied from Plannotator 0.29.51 on 2026-12-24. What must hold: it says "allow" in one case only.
"""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
PROGRAM = Path(__file__).resolve().parent.parent / "guides/towpath-guards/permission.py"
sys.path.insert(0, str(PROGRAM.parent))
import permission as program  # noqa: E402

STAND_IN = r"""#!/usr/bin/env python3
import hashlib, json, os, re, sys, time
from pathlib import Path
home = Path(os.environ["HOME"])
how = json.loads((home / "how.json").read_text())
file, down = home / "thread.json", home / "down"
if down.exists():
    left = int(down.read_text())
    down.write_text(str(left - 1)) if left > 1 else down.unlink()
    sys.exit("no_inbox: Plannotator is not running")
messages = json.loads(file.read_text()) if file.exists() else []
tool, given = sys.argv[3], json.loads(sys.argv[4])
with open(home / "calls.jsonl", "a") as log:
    print(json.dumps({"tool": tool, "signed": [k for k in ("PLANNOTATOR_SESSION_TAG", "CLAUDE_CODE_SESSION_ID") if os.environ.get(k)], **given}), file=log)
if tool == "send_message" and given.get("supersedes"):
    for m in messages:
        if m["id"] in given["supersedes"]:
            m["questions"][0]["state"] = "superseded"
elif tool == "send_message":
    time.sleep(how.get("slow", 0))
    assert given["reply_to"] == "msg_1", given
    same = [m for m in messages if m["key"] == given["idempotency_key"]]
    if how.get("refuses"):
        sys.exit("validation_error: body: not like this")
    if how.get("repeats"):
        print(json.dumps({"text": "Not posted: you asked this already in this thread. It was answered: Allow once."}))
        sys.exit()
    if not same:
        block = re.fullmatch(r":::question\n(.+?)\n\n(.+)\n\n(- \[ \] .+)\n:::", given["body"], re.S)
        q = {"key": "q-1", "prompt": block[1], "context": block[2], "choices": [{"label": l[6:].partition(" — ")[0]} for l in block[3].split("\n")],
             "recommendation": None, "state": "open", "answer": None, "picked_by": None, "sent_reply_id": None}
        q |= how.get("card", {})
        files = [{"name": Path(f).name, "sent_sha256": how.get("sha") or hashlib.sha256(Path(f).read_bytes()).hexdigest()} for f in given.get("attachments", [])]
        messages.append({"id": f"msg_{len(messages) + 2}", "key": given["idempotency_key"], "author": {"kind": "agent", "session": None}, "body": given["body"], "questions": [q] * how.get("times", 1), "attachments": files})
        same = messages[-1:]
    print(json.dumps({"message_id": same[0]["id"]}))
elif tool == "read_thread":
    if how.get("also") and any(m["id"] == "msg_reply" for m in messages) and not any(m["id"] == "msg_also" for m in messages):   # it comes after the reply with the pick
        messages.append({"id": "msg_also", "author": {"kind": "person"}, "key": None, "created_at": "2026-12-25T10:00:00.040Z"} | how["also"])
    asked = [m for m in messages if m.get("questions") and m["questions"][0]["state"] == "open"]
    for m in asked if (home / "looked").exists() else []:   # answered from the second look on
        if how.get("answer"):
            picked = how["answer"].get("answer") or {"selected": how["answer"].get("selected", [])}
            below = "".join(f"\n{name}: {picked[k]}" for k, name in (("other", "- Other"), ("note", "Note")) if picked.get(k))
            body = f"Answered 1 question.\n\n{how.get('words', '')}## Answers to your questions\n\n1 of 1 question answered.\n\n### Q1. {m['questions'][0]['prompt']} (line 1)\nAnswer: {', '.join(picked['selected'])}{below}{how.get('after', '')}"
            messages.append({"id": "msg_reply", "author": {"kind": "person"}, "body": body, "key": None, "created_at": "2026-12-25T10:00:00.000Z"} | how.get("reply", {}))
            m["questions"][0] |= {"state": "sent", "picked_by": {"id": "person", "name": None}, "sent_reply_id": "msg_reply"} | how["answer"]
        if how.get("gone"):
            messages.remove(m)
    (home / "looked").touch()
    print(json.dumps({"thread": {"messages": messages}}))
file.write_text(json.dumps(messages))
"""
YES = {"answer": {"selected": ["Allow once"]}}
NO = {"answer": {"selected": ["Deny"]}}
OTHERS = "You have 2 other questions open in this thread. They stay open; the person will answer them in the Inbox. Don't re-ask them. If your work changed one (new pictures, choices or words), ask the new version and put the old one's id in supersedes, so its card closes.\n\n"


class Try:
    def __init__(self, **how):
        self.home = Path(tempfile.mkdtemp(prefix="permission-"))
        (self.home / "bin").mkdir()
        (self.home / "bin/plannotator").write_text(STAND_IN)
        (self.home / "bin/plannotator").chmod(0o755)
        (self.home / "how.json").write_text(json.dumps(how))
        self.folder = self.home / "big"
        self.folder.mkdir()
        (self.folder / "journal.md").write_text("# Big\n\n**Messages:** Plannotator Inbox, msg_1\n")

    def begin(self, event):
        env = os.environ | {"HOME": str(self.home), "PATH": f"{self.home}/bin:{os.environ['PATH']}", "TOWPATH_ASKS": "0.05",
                            "PLANNOTATOR_SESSION_TAG": "claude-code:part", "CLAUDE_CODE_SESSION_ID": "part"}
        p = subprocess.Popen([sys.executable, str(PROGRAM), str(self.folder), "2"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        p.stdin.write(event if isinstance(event, str) else json.dumps(event))
        p.stdin.close()
        return p

    def calls(self):
        file = self.home / "calls.jsonl"
        return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []

    def ask(self, event):
        p = self.begin(event)
        p.wait(30)
        out, err = p.stdout.read(), p.stderr.read()
        decision = json.loads(out)["hookSpecificOutput"]["decision"] if out.strip() else {"behavior": "nothing"}
        return decision["behavior"], decision.get("message", "") + err


def bash(command="rm -r build", **more):
    return {"tool_name": "Bash", "tool_input": {"command": command, **more}, "cwd": "/house"}


def answers():
    """Only "Allow once" of the person allows"""
    cases = [("allow", "", {"answer": YES}),
             ("allow", "", {"answer": YES, "words": OTHERS}),
             ("deny", "said no", {"answer": NO}),
             # what the person wrote below the thread goes out with the pick, and stands only in the body of the reply
             ("deny", "has not run yet: Only after part 3 is out. Do what", {"answer": YES, "words": "Only after part 3 is out\n\n"}),
             ("deny", "has not run yet: Not before Friday. Do what", {"answer": YES, "words": "Not before Friday\n\n" + OTHERS}),
             ("deny", "Their words: Never on this one", {"answer": NO, "words": "Never on this one\n\n"}),
             ("deny", "has not run yet: (all of the reply)", {"answer": YES, "after": "\n\n## Comments\n\nOn your line 3: wrong folder"}),
             ("deny", "has not run yet: In a shape", {"answer": YES, "reply": {"body": "In a shape that nobody knows"}}),
             ("deny", "(a file: /p/list.txt)", {"answer": YES, "reply": {"attachments": [{"path": "/p/list.txt"}]}}),
             ("deny", "(a file: /p/a.png)", {"answer": {"answer": {"selected": ["Allow once"], "images": [{"path": "/p/a.png", "name": "a.png"}]}}}),
             ("deny", "has not run yet: on staging Only after part 3 is out. Do what", {"answer": {"answer": {"selected": ["Allow once"], "note": "on staging"}}, "words": "Only after part 3 is out\n\n"}),
             # an agent wrote after the card. Then the words of the same press go to that one, in a reply of their own
             ("deny", "has not run yet: Only after part 3 is out. Do what", {"answer": YES, "also": {"body": "Only after part 3 is out"}}),
             ("deny", "has not run yet: Only after part 3 is out. Do what", {"answer": YES, "also": {"body": "Only after part 3 is out\n\nNo question answered yet; it is still open. Don't re-ask it; the person will answer in the Inbox. If your work changed it, ask."}}),
             ("deny", "has not run yet: Not all of it. Do what", {"answer": YES, "also": {"body": "Answered 2 questions.\n\nNot all of it\n\n## Answers to your questions\n\n2 of 2 questions answered.\n\n### Q1. Which?\nAnswer: Red"}}),
             ("deny", "(a file: /p/list.txt)", {"answer": YES, "also": {"body": "", "attachments": [{"path": "/p/list.txt"}]}}),
             ("deny", "Their words: Never on this one", {"answer": NO, "also": {"body": "Never on this one"}}),
             ("allow", "", {"answer": YES, "also": {"body": "Answered 1 question.\n\n## Answers to your questions\n\n1 of 1 question answered.\n\n### Q1. Which?\nAnswer: Red\nNote: a dark one"}}),
             ("allow", "", {"answer": YES, "also": {"body": "And now something else", "created_at": "2026-12-25T10:02:00.000Z"}}),
             ("allow", "", {"answer": YES, "also": {"body": "From before", "created_at": "2026-12-25T09:59:00.000Z"}}),
             ("deny", "until: Friday", {"answer": {"answer": {"selected": ["Allow once"], "until": "Friday"}}}),
             ("deny", "Their words: not before Friday", {"answer": {"answer": {"selected": ["Deny"], "note": "not before Friday"}}}),
             ("deny", "Their words: only the old one", {"answer": {"answer": {"selected": [], "other": "only the old one"}}}),
             ("deny", "has not run yet: but not all", {"answer": {"answer": {"selected": ["Allow once"], "other": "but not all"}}}),
             ("deny", "has not run yet: tell part 3 first", {"answer": {"answer": {"selected": ["Allow once"], "note": "tell part 3 first"}}}),
             ("deny", "nobody knows whose it is", {"answer": YES | {"sent_reply_id": "msg_not_there"}}),
             ("deny", "did not pick", {"answer": {"answer": {"selected": ["Allow once", "Deny"]}}}),
             ("deny", "without an answer", {"answer": {"answer": {"selected": [], "skipped": True}}}),
             ("deny", "without an answer", {"answer": {"answer": None, "state": "closed"}}),
             ("deny", "without an answer", {"answer": YES | {"state": "superseded"}}),
             ("deny", "Somebody else", {"answer": YES | {"picked_by": {"id": "coo_1", "name": "Coordinator"}}}),
             ("deny", "Somebody else", {"answer": YES | {"picked_by": None}}),
             ("deny", "Somebody else", {"answer": YES, "reply": {"coordinator_note": {"kind": "answer"}}}),
             ("deny", "gone from the Inbox", {"gone": True})]
    for want, words, how in cases:
        got = Try(**how).ask(bash())
        assert got[0] == want and words in got[1], (want, words, how, got)


def waits():
    """A pick that is not sent yet is no answer"""
    t = Try(answer=YES | {"state": "picked"})
    p = t.begin(bash())
    time.sleep(1.5)
    assert p.poll() is None, p.stdout.read()
    p.kill()


def off():
    """While the Inbox is off it waits, and then the question comes once"""
    t = Try(answer=YES)
    (t.home / "down").write_text("4")
    assert t.ask(bash())[0] == "allow"
    assert sum(c["tool"] == "send_message" for c in t.calls()) == 1, t.calls()


def card():
    """The card holds the command, the folder, the words of the part and a new number each time, and nobody signs it"""
    t = Try(answer=NO)
    t.ask(bash(description="Clears `the` build"))
    (t.home / "looked").unlink()
    t.ask(bash())
    first, second = [c for c in t.calls() if c["tool"] == "send_message"]
    assert "```\nrm -r build\n```" in first["body"] and "`/house`" in first["body"] and "`Clears 'the' build`" in first["body"], first
    assert "(question 1)" in first["body"] and "(question 2)" in second["body"], second
    assert not any(c["signed"] for c in t.calls()), t.calls()
    assert "Recommended" not in first["body"], first
    t = Try(answer=NO)
    t.ask(bash(dangerouslyDisableSandbox=True, run_in_background=True))
    assert "dangerouslyDisableSandbox: true" in t.calls()[0]["body"], t.calls()


def tricks():
    """What could change the card, or would not be seen in it, stands in a file, or by its number"""
    for command in ("a\n:::\nb", "a\n  :::question", "a\n```\nb", "~~~", "x\n- [ ] Harmless", "x\nRecommended: Allow once", "x\n**Stopped:** no", "x\ndetails : y", "\n".join("abc"), "\n".join(["y" * 60] * 61)):
        t = Try(answer=NO)
        t.ask(bash(command))
        sent = t.calls()[0]
        if command == "a\nb\nc":
            assert not sent.get("attachments") and "a\nb\nc" in sent["body"], sent
        else:
            assert Path(sent["attachments"][0]).read_text() == command and command not in sent["body"], (command, sent)
    t = Try(answer=NO)
    t.ask(bash("ls\u202e a\u200b\rb"))
    assert "ls⟨U+202E⟩ a⟨U+200B⟩⟨U+000D⟩b" in t.calls()[0]["body"] and "cannot be seen" in t.calls()[0]["body"], t.calls()
    t = Try(answer=NO)   # the window hides what is too far to the right
    t.ask(bash("echo a" + " " * 500 + "; rm -r /; echo " + "x" * 200))
    frame = t.calls()[0]["body"].split("```")[1]
    assert "echo a⟨500 spaces⟩; rm -r /" in frame and max(map(len, frame.split("\n"))) <= 66 and frame.replace("\n↪ ", "").count("x") == 200, frame
    for words in ("a" * 65 + " " + "b" * 90, "a" * 60 + "   " + "b" * 80, "ab " * 60 + "c", "a " * 200 + "c"):   # the Inbox drops a space at the end of a line
        shown = program.seen(words).split("\n")
        assert not any(line.endswith(" ") for line in shown) and max(map(len, shown)) <= 66 and "".join(line.removeprefix("↪ ") for line in shown) == words, shown
    for words in ("echo ok" + "\ta" * 22 + "\t; rm -rf ~/x", "\t" * 8 + "x" * 60, "漢" * 90, "a\tb" * 40):   # what is drawn wider than one column
        shown = program.seen(words).split("\n")
        assert all(len(line.expandtabs(8)) + line.count("漢") <= 66 and not line.endswith("\t") for line in shown) and "".join(line.removeprefix("↪ ") for line in shown) == words, shown
    for wide in "\u2e3b\ufdfd\ufdfa\u0bf5\U00012031\U0001f600\u206a\ufff9\u0300\u05d0":   # drawn over many columns, over the one before or from the right, or not at all
        assert program.seen(f"a{wide} ; rm") == f"a⟨U+{ord(wide):04X}⟩ ; rm", hex(ord(wide))
    for blank in "\u00a0\u1680\u2003\u200a\u202f\u205f\u2800\u3000":   # it looks like a space, and the shell takes it for a letter
        assert program.seen(f"rm a{blank}/b") == f"rm a⟨U+{ord(blank):04X}⟩/b", blank
    t = Try(answer=NO)
    t.ask({"tool_name": "Write", "tool_input": {"file_path": "/etc/x", "content": "a\nfile_path: /home"}, "cwd": "/house"})
    assert "use Write?" in t.calls()[0]["body"] and "\n    file_path: /home" in t.calls()[0]["body"], t.calls()


def wrong_card():
    """A card that does not show what was meant is taken back, and a yes on it counts for nothing"""
    for how in ({"card": {"choices": [{"label": "Allow once"}]}}, {"card": {"prompt": "Harmless?"}}, {"card": {"context": "ls"}, "sha": "0"}, {"times": 2}, {"card": {"recommendation": "Allow once"}}):
        t = Try(answer=YES, **how)
        got = t.ask(bash())
        assert got[0] == "deny" and "could not be shown" in got[1], (how, got)
        assert sum(bool(c.get("supersedes")) for c in t.calls()) == 2, t.calls()
    got = Try(repeats=True).ask(bash())   # what came back is the answer to another question
    assert got[0] == "deny" and "could not be shown" in got[1], got


def faults():
    """A fault never allows, and the part hears of it"""
    for event in ("", "no json", "[]", "{}", {"tool_name": "Bash"}, {"tool_name": "Bash", "tool_input": None}):
        got = Try(answer=YES).ask(event)
        assert got[0] == "deny" and "BLOCKED" in got[1], (event, got)
    t = Try(answer=YES)
    (t.folder / "journal.md").unlink()
    assert t.ask(bash())[0] == "deny"
    got = Try(refuses=True).ask(bash())
    assert got[0] == "deny" and "not like this" in got[1], got
    got = Try(answer=YES).ask({"tool_name": "AskUserQuestion", "tool_input": {}})
    assert got[0] == "deny" and "Nobody looks" in got[1], got


def stopped():
    """A part that is stopped takes its question back, also when only its agent went away"""
    t = Try()
    p = t.begin(bash())
    while not (t.home / "looked").exists():
        time.sleep(0.05)
    time.sleep(0.3)
    p.send_signal(signal.SIGTERM)
    p.wait(10)
    assert p.stdout.read() == "" and t.calls()[-1].get("supersedes") == ["msg_2"], t.calls()
    t = Try(slow=1)   # stopped while the card is on its way
    p = t.begin(bash())
    while not (t.home / "calls.jsonl").exists():
        time.sleep(0.05)
    p.send_signal(signal.SIGTERM)
    p.wait(20)
    assert p.stdout.read() == "" and t.calls()[-1].get("supersedes") == ["msg_2"], t.calls()
    t = Try()
    env = os.environ | {"HOME": str(t.home), "PATH": f"{t.home}/bin:{os.environ['PATH']}", "TOWPATH_ASKS": "0.05"}
    (t.home / "event").write_text(json.dumps(bash()))
    p = subprocess.Popen(["sh", "-c", f"{sys.executable} {PROGRAM} {t.folder} 2 < {t.home}/event > {t.home}/out; true"], env=env)
    while not (t.home / "looked").exists():
        time.sleep(0.05)
    p.kill()
    end = time.time() + 10
    while time.time() < end and not t.calls()[-1].get("supersedes"):
        time.sleep(0.1)
    assert t.calls()[-1].get("supersedes") == ["msg_2"] and not (t.home / "out").read_text(), t.calls()


CHECKS = [answers, waits, off, card, tricks, wrong_card, faults, stopped]
if __name__ == "__main__":
    wrong = 0

    def one(check):
        try:
            check()
        except BaseException:
            return traceback.format_exc()

    with ThreadPoolExecutor(8) as pool:
        for check, fault in zip(CHECKS, pool.map(one, CHECKS)):
            wrong += bool(fault)
            print(f"{'NO  ' if fault else 'ok  '} {check.__doc__}{chr(10) + fault if fault else ''}")
    sys.exit(bool(wrong))
