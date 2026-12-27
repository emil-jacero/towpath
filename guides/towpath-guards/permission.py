#!/usr/bin/env python3
"""Puts a permission question of a part before the person, in the main thread, and gives their pick to Claude Code.

  permission.py <folder of the main thread> <number of the part>

Claude Code calls it as a hook when a command of that part needs a permission, and agy_part.py for a part that agy does. Nobody calls it by hand. A command runs only
after the person picked "Allow once" for exactly this command. Whatever else happens, this program never allows:

- An answer of another agent, a question that was closed, or words beside a pick, also beside "Allow once": denied, and the part hears why.
- A command that cannot be shown to the person as it will run: denied.
- An Inbox that is off: the part waits, and the question is sent when the Inbox is back.
- A fault in here: denied.

The question names no agent. Else a plain reply of the person after it would go to the part and not to the main agent.
"""
import fcntl
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True
import repo  # noqa: E402
from repo import Stop  # noqa: E402

YES, NO = "Allow once", "Deny"
EVERY = float(os.environ.get("TOWPATH_ASKS") or 3)   # seconds between two looks at the answer
LONG, MANY, WIDE = 3000, 60, 66   # letters and lines that a card shows, and columns of one line. What is longer stands in a file
SIGNS = ("PLANNOTATOR_SESSION_TAG", "PLANNOTATOR_SESSION_PROJECT", "CLAUDE_CODE_SESSION_ID", "ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_ROOT_CONVERSATION_ID", "PLANNOTATOR_ANTIGRAVITY_SESSION")   # by these Plannotator knows who writes
KNOWN = r"\t\n -~\u00a1-\u00ac\u00ae-\u024f\u0386-\u03ff\u0400-\u0482\u048a-\u052f\u2013\u2014\u2018-\u201e\u2020-\u2022\u2026\u20ac\u2190-\u2193\u2500-\u257f\u3041-\u3096\u30a1-\u30fa\u4e00-\u9fff\uac00-\ud7a3"
HIDDEN = re.compile(f"[^{KNOWN}]")   # what no eye can see, what turns the direction, and what can be drawn many columns wide: a letter of more than two columns pushes the end of a command out of the card
BREAKS = re.compile(r"^\s*(:::|~~~|[-*+] \[)|^\W*(Recommended|Suggested|Why|Stopped|Holds up|Stakes|Shows|Details|Replaces|Goal|Assumes|Reversible|Where|Before|After|Pros|Cons|Prototype|Context)\W*:|```", re.M | re.I)   # what could end the card or the frame around the command, or reads as a line of the card
GAP = re.compile(r"[ \t]{9,}")   # behind it the card would show nothing, although the line goes on
ON = "↪ "   # begins what belongs to the line above
OWN_WINDOW = ("AskUserQuestion", "ExitPlanMode")


class Gone(BaseException):
    """The part does not wait any more, because it was stopped"""


def inbox(tool, **fields):
    return json.loads(repo.run(["plannotator", "inbox", "call", tool, json.dumps(fields)], Path.home())[1])


def plain(text):
    """What no eye can see, and what is not known to be one or two columns wide, stands there as its number"""
    return HIDDEN.sub(lambda c: f"⟨U+{ord(c[0]):04X}⟩", text)


def room(before, line):
    """How many letters of the line fit behind what stands before. A tab is drawn up to eight columns wide, and a letter of another script up to two"""
    at = len(before)
    for i, letter in enumerate(line):
        at = at + 8 - at % 8 if letter == "\t" else at + 1 + (letter > "\u017f")
        if at > WIDE:
            return max(i, 1)
    return len(line)


def seen(text):
    """The text as a person reads it. The card does not break a line, and hides what is too far to the right. So it is broken here, and a long gap says how long it is"""
    out = []
    for line in GAP.sub(lambda c: f"⟨{len(c[0])} {'tabs' if set(c[0]) == {chr(9)} else 'spaces'}⟩", plain(text)).split("\n"):
        before = ""
        while (cut := room(before, line)) < len(line):
            while line[cut - 1] in " \t" and cut > 1:   # the Inbox drops a space at the end of a line, and then the card would not be as meant
                cut -= 1
            if (word := line.rfind(" ", max(cut - 24, 1), cut + 1)) > 0 and line[:word].strip():   # rather between two words
                cut = len(line[:word].rstrip(" \t"))
            out.append(before + line[:cut])
            before, line = ON, line[cut:]
        out.append(before + line)
    return "\n".join(out)


def lines(fields):
    """Fields of a request, one below the other. The lines of a longer one are moved in, so that none looks like a field"""
    out = []
    for name, value in fields.items():
        value = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        out.append(f"{name}: {value}" if "\n" not in value else f"{name}:\n" + "\n".join("    " + line for line in value.split("\n")))
    return "\n".join(out)


def request(event):
    """What is asked for: (the end of the question, all that will run)"""
    tool, given = event["tool_name"], dict(event["tool_input"])
    if tool == "Bash" and isinstance(given.get("command"), str):
        given.pop("description", None)   # the words of the part, which change nothing
        command = given.pop("command")
        return "run this command", command + (f"\n\n# The part asks for this too:\n{lines(given)}" if given else "")
    return f"use {re.sub(r'[^A-Za-z0-9_.-]', '?', tool)[:80]}", lines(given)


def in_line(text, most=200):
    text = plain(" ".join(str(text).split())).replace("`", "'")
    return f"`{text if len(text) <= most else text[:most] + '…'}`"


def card(n, number, event, file):
    """The message, and what it must hold when it is read back. `file` is None when the card itself can show everything"""
    end, whole = request(event)
    shown = seen(whole)
    prompt = f"May part {n} {end}? (question {number})"
    says = event["tool_input"].get("description")
    if file:
        file.parent.mkdir(exist_ok=True)
        file.write_text(shown)
        what = f"This card cannot show it as it is. All of it stands in the file, {len(shown.splitlines())} lines.\n\nShows: [everything that would run]({file})"
    else:
        what = f"```\n{shown}\n```"
    body = "\n".join([":::question", prompt, "", f"In the folder {in_line(event.get('cwd') or 'not known', 400)}", "", what, "",
                      *([f"The part says about it: {in_line(says)}", ""] if says else []),
                      *(["Some of its characters cannot be seen, or are rare. They stand there as ⟨U+…⟩.", ""] if plain(whole) != whole else []),
                      *([f"A line that begins with {ON.strip()} goes on from the one above. ⟨…⟩ says how long a gap is.", ""] if shown != plain(whole) else []),
                      f"Stopped: part {n} waits for this", "",
                      f"- [ ] {YES} — it runs one time. With a note beside it, it does not run yet: the part reads the note first", f"- [ ] {NO} — it does not run. What you write beside it goes to the part", ":::"])
    return body, prompt, shown


def fits(shown):
    return len(shown) <= LONG and len(shown.split("\n")) <= MANY and not BREAKS.search(shown)


def record(thread, message):
    """The message as the Inbox keeps it, and the reply that carried its answer"""
    found = {m["id"]: m for m in inbox("read_thread", thread_id=thread, format="full", limit=100)["thread"]["messages"]}
    return found.get(message), found


def as_meant(message, prompt, shown, file):
    """Whether the person sees what was meant: one question, two choices, and all of the command"""
    asked = message.get("questions") or []
    if len(asked) != 1 or asked[0]["prompt"] != prompt or [c["label"] for c in asked[0]["choices"]] != [YES, NO] or asked[0].get("recommendation"):
        return False
    if file:
        return [a.get("sent_sha256") for a in message.get("attachments") or []] == [hashlib.sha256(shown.encode()).hexdigest()]
    return f"```\n{shown}\n```" in (asked[0].get("context") or "")


# A reply that holds one pick and nothing else, as Plannotator 0.29.51 writes it. The line about other questions is its own too
ONLY_A_PICK = re.compile(r"Answered 1 question\.\n\n(You have \d+ other questions? open in this thread\. (It stays|They stay) open; the person will answer (it|them) in the Inbox\. [^\n]*\n\n)?"
                         r"## Answers to your questions\n\n1 of 1 question answered\.\n\n### Q1\. [^\n]*\nAnswer: [^\n]*\s*")


OF_THE_INBOX = re.compile(r"\A(Answered \d+ questions?(, skipped \d+)?|Skipped \d+ questions?)\.$"
                          r"|^(You have \d+ other questions? open in this thread|No questions? answered yet|No new answers in this reply)\b.*\bopen\b.*$", re.M)
AT_ONCE = 15   # seconds after the pick. What the person writes in them belongs to it


def below(reply):
    """What the person wrote in the field below the thread, without the lines that the Inbox adds, and the files that they put there"""
    head = ("\n" + (reply.get("body") or "")).partition("\n## Answers to your questions\n")[0].strip()
    return [w for w in (OF_THE_INBOX.sub("", head).strip(), *(f"(a file: {f.get('path') or f.get('name')})" for f in reply.get("attachments") or [])) if w]


def when(message):
    return datetime.fromisoformat(message["created_at"].replace("Z", "+00:00")).timestamp()


def beside(answer, reply, found):
    """What the person sent together with the pick: in the card, or below the thread. One press on Send makes a reply for each agent, and
    the words go to the one that wrote last. So they can stand in another reply than the pick. What this program does not know counts too"""
    words = [str(answer[k]) for k in ("other", "text", "note") if answer.get(k)]
    words += [f"(a file: {f.get('path') or f.get('name')})" for f in answer.get("images") or []]
    known = {"v", "key", "kind", "prompt", "selected", "sourceLine", "skipped", "other", "text", "note", "images"}
    words += [f"{k}: {v}" for k, v in answer.items() if v and k not in known]
    words += below(reply)
    if not words and not ONLY_A_PICK.fullmatch(reply.get("body") or ""):
        words.append(f"(all of the reply) {reply.get('body')}"[:2000])
    for m in found.values():
        if m["id"] != reply["id"] and m["author"]["kind"] == "person" and -1 <= when(m) - when(reply) <= AT_ONCE:
            words += below(m)
    return " ".join(words)


def verdict(question, found):
    """None while the person has not answered, else (allowed, the words for the part)"""
    if question["state"] in ("open", "picked"):   # picked and not sent can still be changed
        return None
    answer, reply = question.get("answer") or {}, found.get(question.get("sent_reply_id"))
    if question["state"] != "sent" or answer.get("skipped"):
        return False, "The person closed the question without an answer, so it does not run."
    if reply is None:
        return False, "The record of the answer could not be read, so nobody knows whose it is, and it does not run. Run it again, and the person is asked once more."
    if (question.get("picked_by") or {}).get("id") != "person" or reply.get("coordinator_note"):
        return False, "Somebody else than the person answered. That does not count, so it does not run."
    words = beside(answer, reply, found)
    if answer.get("selected") == [YES] and not words:
        return True, ""
    if answer.get("selected") == [YES]:   # it can be a condition, and with a yes no word reaches the part
        return False, f"The person allowed it and wrote something beside it, so it has not run yet: {words.rstrip(". ")}. Do what they say. When the command is still right then, run it again, and they are asked once more."
    no = "The person said no." if answer.get("selected") == [NO] else f'The person did not pick "{YES}", so it has not run.'
    return False, no + (f" Their words: {words}" if words else "")


def take_back(thread, message, why):
    try:
        inbox("send_message", reply_to=message, body=why, supersedes=[message], reason=why)
    except (Stop, subprocess.TimeoutExpired, ValueError):
        pass   # it stays there, and an answer to it runs nothing


class Hook:
    def __init__(self, folder, n):
        self.folder, self.n, self.parent, self.open, self.stopped = Path(folder), int(n), os.getppid(), None, False
        self.thread = re.findall(r"\*\*Messages:\*\*.*?\b(msg_\w+)", (self.folder / "journal.md").read_text())[0]

    def number(self, tool):
        """A number that no question had before. Plannotator does not post one with the same words again, and gives back the old answer"""
        with open(self.folder / "asked.log", "a+") as log:
            fcntl.flock(log, fcntl.LOCK_EX)
            log.seek(0)
            number = len(log.readlines()) + 1
            print(f"{number}\t{time.strftime('%Y-%m-%d %H:%M:%S')}\tpart {self.n}\t{tool}", file=log)
        return number

    def lives(self):
        if self.stopped or os.getppid() != self.parent:
            raise Gone
        return True

    def stop(self, *_):
        """Only a note, which is read between two calls. A sending that was broken off would leave a card that nobody takes back"""
        self.stopped = True

    def rest(self):
        for _ in range(int(EVERY * 2) or 1):
            self.lives()
            time.sleep(min(EVERY, 0.5))

    def patient(self, act):
        """What the Inbox answers, however long it is away"""
        while self.lives():
            try:
                return act()
            except (Stop, subprocess.TimeoutExpired, ValueError) as e:
                if re.search(r"\b(validation_error|message_not_found|thread_not_found|not_found)\b", str(e)):
                    raise
                self.rest()

    def ask(self, event):
        for in_file in ([False, True] if fits(seen(request(event)[1])) else [True]):
            number = self.number(event["tool_name"])
            file = self.folder / "asked" / f"{number}.sh" if in_file else None
            body, prompt, shown = card(self.n, number, event, file)
            key = f"permission-{self.folder.name}-{number}-{os.getpid()}"
            sent = self.patient(lambda: inbox("send_message", reply_to=self.thread, body=body, idempotency_key=key, **({"attachments": [str(file)]} if file else {})))
            if not sent.get("message_id"):   # it was not posted, and what came back is about another question
                continue
            self.open = sent["message_id"]
            message, _ = self.patient(lambda: record(self.thread, self.open))
            if message and as_meant(message, prompt, shown, file):
                return self.wait()
            take_back(self.thread, self.open, "Taken back: this card did not show the command rightly.")
            self.open = None
        return False, "It could not be shown to the person as it would run, so they were not asked. Do it in a simpler way, such as a script in a file."

    def wait(self):
        while True:
            message, found = self.patient(lambda: record(self.thread, self.open))
            if not message:
                return False, "The question is gone from the Inbox."
            if verdict(message["questions"][0], found) is not None:
                self.open = None
                self.rest()   # words sent with the same press can come a moment later, in a reply of their own
                self.rest()
                message, found = self.patient(lambda: record(self.thread, message["id"]))
                return verdict(message["questions"][0], found) if message else (False, "The question is gone from the Inbox.")
            self.rest()


def main():
    hook = None
    try:
        for name in SIGNS:
            os.environ.pop(name, None)
        event = json.load(sys.stdin)
        if event["tool_name"] in OWN_WINDOW:
            allowed, words = False, "Nobody looks at your window. Ask through `parts.py tell main`, as towpath-forms/parts.md says."
        else:
            hook = Hook(*sys.argv[1:3])
            for one in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
                signal.signal(one, hook.stop)
            allowed, words = hook.ask(event)
    except Gone:
        if hook and hook.open:
            take_back(hook.thread, hook.open, f"Part {hook.n} was stopped, so this question is closed. Nothing ran.")
        return
    except BaseException as e:   # also what nobody thought of
        allowed, words = False, f"The question could not be put to the person ({' '.join(str(e).split())[:300] or type(e).__name__}), so it does not run. Tell the main agent: BLOCKED."
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PermissionRequest", "decision": {"behavior": "allow"} if allowed is True else {"behavior": "deny", "message": words}}}))


if __name__ == "__main__":
    main()
