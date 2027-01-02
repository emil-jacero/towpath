#!/usr/bin/env python3
"""Tries what becomes of a thread at its end.   python3 tests/archive.py

Everything lies in a throwaway home: made-up sessions, a thread, and a small program in place of Plannotator that keeps one
conversation in a file, and a second one of another thread when a check makes it. That the real one answers in this way is
tried in part by the check `archived` of tests/container.py, which sends no card. A small program in place of `claude` keeps the list of the agents, and
one in place of `gh` says what became of a pull request.
"""
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAMS = REPO / "guides/towpath-guards"
MINE, OTHER, OLD = "11111111-aaaa", "22222222-bbbb", "33333333-cccc"
AGENT = {"kind": "agent", "host": "claude-code", "session": MINE}
# A conversation of agy, one of another thread, and a helper of agy. The Inbox knows the agent by an id of its own (BOX), not by
# agy's conversation: only the message that started it names both, as a real Inbox kept it on 2026-12-26.
AGY, AGY_OTHER, AGY_HELPER = "dd470f13-aaaa", "ee581024-bbbb", "ff692135-cccc"
BOX, BOX_OTHER = "553dc51a-aaaa", "664ed62b-bbbb"
INBOX = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
at = Path(os.environ["HOME"]) / "inbox.json"
words = [w for w in sys.argv[2:] if w not in ("--json", "--all")]
d = json.loads(at.read_text())
with open(at.with_name("calls"), "a") as f:
    f.write(" ".join(words) + "\\n")
if signs := sorted(n for n in os.environ if n.startswith(("PLANNOTATOR_ANTIGRAVITY", "PLANNOTATOR_SESSION", "ANTIGRAVITY_", "CLAUDE_CODE_SESSION"))):
    at.with_name("as-the-agent").write_text(" ".join(signs))
if d.get("broken") in words:
    sys.exit("not_found: it does not work today")
if words[:2] == ["call", "send_message"]:
    d["sent"] = [*d.get("sent", []), json.loads(words[2])]; at.write_text(json.dumps(d)); print('{"ok": true}'); sys.exit()
if words[:2] == ["agents", "message"]:   # as the real one: the same key twice is one message
    told = d.setdefault("told", [])
    if not any(key == words[5] for _, key, _ in told):
        told.append([words[2], words[5], words[3]])
        d["messages"].append({"id": f"m{len(d['messages']) + 1}", "author": {"kind": "agent", "name": "An agent"}, "body": words[3], "by_program": True, "delivery": {"state": "delivered"}})
    at.write_text(json.dumps(d)); print('{"ok": true}'); sys.exit()
if words[:1] == ["agents"]:   # as the real one: it lists none whose conversation is archived, and its program runs on
    there = d.get("agy", []) if d["state"] != "archived" else [a for a in d.get("agy", []) if a["thread"]["id"] != "msg_1"]
    if words[1] == "list":
        print(json.dumps({"agents": there, "total": len(there), "counts": {}, "next": None})); sys.exit()
    found = [a for a in there if words[1] == "stop" and a["id"] == words[2]]
    if not found:
        sys.exit("agent_not_found: there is no such agent")
    saved = at.with_name(".towpath") / "threads/laundry/swap/saved"
    d["stopped"] = [*d.get("stopped", []), {"id": words[2], "copied": sorted(p.name for p in saved.glob("*.jsonl"))}]
    found[0].update(run="stopped", can=[], live=False)
    at.write_text(json.dumps(d)); print('{"ok": true}'); sys.exit()
if words[:2] == ["threads", "unarchive"]:
    d["state"] = "quiet"; d["unarchived"] = d.get("unarchived", 0) + 1; at.write_text(json.dumps(d)); print('{"ok": true}'); sys.exit()
if words[:2] == ["threads", "list"]:
    every = [("msg_1", d), *d.get("others", {}).items()]
    found = [{"id": id, "name": t["name"], "project": t.get("project", "laundry"), "state": t["state"], "unread": t.get("unread", False), "questions": t.get("questions", 0), "action_items": 0, "picked": 0, "pinned": t.get("pinned", False), "snoozed_until": None, "messages": len(t["messages"]), "last_activity": max((m.get("created_at", "") for m in t["messages"]), default="")} for id, t in every if t["state"] != "archived" or "--archived" in words or "archived" in words]
    print(json.dumps({"threads": found, "total": len(found), "next": None})); sys.exit()
asked = words[2] if len(words) > 2 else ""
asked = json.loads(asked).get("thread_id") if asked.startswith("{") else asked
if words[:2] == ["threads", "show"] and asked not in ("msg_1", *d.get("others", {})):   # as the real one: the id of a message is none of a conversation
    sys.exit("thread_not_found: No thread " + asked)
if asked in d.get("others", {}):   # the conversation of another thread
    other = d["others"][asked]
    if words[:2] == ["threads", "archive"]:
        other["state"] = "archived"; at.write_text(json.dumps(d)); print('{"ok": true}')
    elif words[:2] == ["files", "list"]:
        print(json.dumps({"files": []}))
    elif words[:2] == ["call", "read_thread"]:
        print(json.dumps({"thread": {"thread_id": asked, "messages": other["messages"]}, "url": "x"}))
    else:
        print(json.dumps({"thread": {"id": asked, "name": other["name"], "project": "laundry", "state": other["state"], "unread": False, "questions": 0, "action_items": 0, "picked": 0, "pinned": other.get("pinned", False), "snoozed_until": None}, "messages": other["messages"], "total": len(other["messages"]), "next": None}))
    sys.exit()
if words[:2] == ["call", "read_thread"]:
    for m in d["messages"]:   # the real one notes each read, also one without a name, from the next answer on
        m |= {"read_by_agent": {"session": None}} if d.get("read") else {}
    at.write_text(json.dumps(json.loads(at.read_text()) | {"read": True}))
    print(json.dumps({"thread": {"thread_id": "msg_1", "messages": [m | ({"body": ""} if d.get("empty") else {}) for m in d["messages"][d.get("lacks", 0):]]}, "url": "x"}))
elif words[:2] == ["threads", "show"]:
    if d.get("shape"):
        print(json.dumps({"waiting_for": "laptop"})); sys.exit()
    seen = [{k: v for k, v in m.items() if k != "questions"} for m in d["messages"] if not m.get("hidden")]   # the window names no cards
    seen = [m | {"author": {"kind": "person"}} if m.get("by_program") else m for m in seen]   # so the window shows it
    print(json.dumps({"thread": {"id": "msg_1", "name": d["name"], "project": d.get("project", "laundry"), "state": d["state"], "unread": d["unread"], "questions": d["questions"], "action_items": d.get("tasks", 0), "picked": d.get("picked", 0), "pinned": d.get("pinned", False), "snoozed_until": d.get("snoozed")}, "messages": seen, "total": len(seen), "next": None}))
elif words[:2] == ["threads", "archive"]:
    d["state"] = "archived"; at.write_text(json.dumps(d)); print('{"ok": true}')
elif words[:2] == ["files", "list"]:
    print(json.dumps({"files": [] if d.get("unlisted") else [{"id": "att_1", "name": "plan.md", "missing": False}, {"id": "att_2", "name": "plan.md", "missing": True}]}))
elif words[:2] == ["files", "save"]:
    to, sent = Path(words[words.index("--to") + 1]), "--sent" in words
    (to / "plan.md").write_text(("cut" if d.get("cut") else "the plan") if sent else "as it is now"); (to / "plan (2).md").write_text("damaged" if d.get("damaged") else "the second plan")
    saved = [{"id": "att_1", "name": "plan.md", "saved_as": str(to / "plan.md")}, {"id": "att_2", "name": "plan.md", "saved_as": str(to / "plan (2).md")}]
    print(json.dumps({"saved": saved if sent and not d.get("unsaved") else saved[:1]}))
else:
    sys.exit("bad usage: " + " ".join(words))
'''
CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
file = home / "claude.json"
now = json.loads(file.read_text())
with open(home / "claude.calls", "a") as f:
    f.write(json.dumps(a) + "\n")
if (home / "claude-down").exists():
    sys.exit("the list of sessions cannot be read")
if a == ["agents", "--json", "--all"]:
    print(json.dumps([{k: v for k, v in x.items() if k != "unsaved"} for x in now]))
elif a[:1] == ["respawn"] and len(a) == 2:
    file.write_text(json.dumps([x | ({"status": "idle"} if x["id"] == a[1] else {}) for x in now]))
elif a[:1] == ["rm"] and len(a) == 2:
    if (home / "claude-gone").exists() and (home / "claude-gone").read_text() == a[1]:   # another run was quicker
        file.write_text(json.dumps([x for x in now if x["id"] != a[1]]))
        sys.exit(f"No job matching '{a[1]}'")
    found = [x for x in now if x["id"] == a[1] and x["kind"] == "background"]
    if not found:
        sys.exit(f"No job matching '{a[1]}'")
    if found[0].get("unsaved"):
        sys.exit(found[0]["unsaved"])
    # The removal of the agent that runs the program ends it, and all that is below it, before the record is gone.
    kills = home / "claude-kills"
    if kills.exists() and kills.read_text().split()[0] == a[1]:
        test, below, pid = int(kills.read_text().split()[1]), [], os.getpid()
        while pid > 1 and pid != test:
            below.append(pid)
            pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
        if pid == test:
            for one in reversed(below):
                os.kill(one, 15)
    with open(home / "claude.removed", "a") as f:   # what was so at the moment of the removal
        saved = home / ".towpath/threads/laundry/swap/saved"
        f.write(json.dumps({"id": a[1], "state": json.loads((home / "inbox.json").read_text())["state"], "copied": sorted(p.name for p in saved.glob("*.jsonl"))}) + "\n")
    file.write_text(json.dumps([x for x in now if x["id"] != a[1]]))
    print(f"removed {a[1]}")
else:
    sys.exit("unknown: " + " ".join(a))
'''
GH = r'''#!/usr/bin/env python3
import json, os, re, subprocess, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
states = json.loads((home / "gh.json").read_text()) if (home / "gh.json").exists() else {}
if states.get("down"):
    sys.exit("error connecting to api.github.com")
if a[:2] != ["pr", "view"]:
    sys.exit("unknown command: gh " + " ".join(a))
words, repo, fields, query, asked = a[2:], None, "", None, None
while words:
    word = words.pop(0)
    if word in ("-R", "--repo"):
        repo = words.pop(0)
    elif word == "--json":
        fields = words.pop(0)
    elif word in ("-q", "--jq"):
        query = words.pop(0)
    else:
        asked = word
if url := re.fullmatch(r"https://github\.com/([^/]+/[^/]+)/pull/(\d+)", asked or ""):
    repo, asked = url[1], url[2]
if not repo:   # as the real one: from the remote of the folder
    there = subprocess.run(["git", "config", "--get", "remote.origin.url"], capture_output=True, text=True).stdout.strip()
    repo = there.removeprefix("https://github.com/")
repo, number = repo.removeprefix("github.com/").removesuffix(".git"), (asked or "").removeprefix("#")
state = states.get(f"{repo}#{number}")
if not number.isdigit() or not state:
    sys.exit(f"GraphQL: Could not resolve to a PullRequest with the number of {asked}. ({repo})")
pull = {"number": int(number), "state": state, "mergedAt": "2026-12-26T10:00:00Z" if state == "MERGED" else None, "closed": state != "OPEN", "isDraft": False, "url": f"https://github.com/{repo}/pull/{number}", "mergeCommit": {"oid": "a" * 40} if state == "MERGED" else None}
if unknown := [f for f in fields.split(",") if f not in pull]:
    sys.exit(f"Unknown JSON field: {unknown}")
answer = {f: pull[f] for f in fields.split(",")}
print(answer[query.lstrip(".")] if query else json.dumps(answer))
'''


# tmux and systemd as far as the removal of an agent of agy asks them. tmux.json: the windows of the server that the overview uses
TMUX = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
file, a = Path(os.environ["HOME"]) / "tmux.json", sys.argv[1:]
if a[:3] != ["-L", "towpath", "-u"]:
    sys.exit("not the server of the overview")
now = json.loads(file.read_text()) if file.exists() else {}
a = a[3:]
if a[0] == "list-panes":
    if not now:
        sys.exit("no server running on /tmp/tmux-1/towpath")
    print("\n".join(f"{name} {w.get('pid', 999999999)} 0 {w.get('attached', 0)}" for name, w in now.items()))
elif a[0] == "capture-pane":
    print(now[a[-1].strip("=:")]["screen"])
elif a[:2] == ["kill-session", "-t"]:
    test, below, pid = now[a[2].removeprefix("=")].get("test"), [], os.getpid()
    while test and pid > 1 and pid != test:   # with the test's own number it ends all that hangs between the two, as the real one ends what runs in the terminal
        below.append(pid)
        pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
    for one in reversed(below) if pid == test else []:
        os.kill(one, 15)
    del now[a[2].removeprefix("=")]
    file.write_text(json.dumps(now))
else:
    sys.exit("unknown: tmux " + " ".join(a))
'''
SYSTEMCTL = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
file = home / "units.json"
up = json.loads(file.read_text()) if file.exists() else []
with open(home / "systemctl.calls", "a") as f:
    f.write(json.dumps(a) + "\n")
units = [w.removesuffix(".service") for w in a if w.endswith(".service")]
if a[1] == "is-active":
    print("\n".join("active" if u in up else "inactive" for u in units))
elif a[1] == "stop":
    file.write_text(json.dumps([u for u in up if u not in units]))
'''
SYSTEMD_RUN = r'''#!/usr/bin/env python3
import json, os, subprocess, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
words = a[a.index("--") + 1:]
env = dict(w.removeprefix("--setenv=").split("=", 1) for w in a[:a.index("--")] if w.startswith("--setenv="))
with open(home / "systemd-run.calls", "a") as f:
    f.write(json.dumps(words) + "\n")
subprocess.run(words, env=env, capture_output=True)   # a unit of its own: nothing of the caller's environment comes along
'''
IDLE = "> \n? for shortcuts"
WORKS = "> \nesc to cancel"
ASKS = "Run it?\n↑/↓ Navigate · enter Select\nesc Cancel"
# A real screen of agy 1.6.4, at rest after its turn, while a command of its own runs on in the background
ROW = "  ● [22:06:26] sleep 90 running\n"
RUNS_ON = """> Start "sleep 90" as a background command
  and end your turn immediately, without
  waiting for it.

● Running (sleep 90) (ctrl+o to expand)

  Started sleep 90 in the background.

─────────────────────────────────────────────
>
─────────────────────────────────────────────
""" + ROW + """─────────────────────────────────────────────
? for shortcuts  auto · Gemini Hydrogen · low"""
# Made from it, as these were not seen: two rows, one for each command, and none once a command has ended, as agy's release notes say
RUN_ON = RUNS_ON.replace(ROW, ROW + "  ● [22:06:31] a-long-command --with many words that are cu…\n")
RAN = RUNS_ON.replace(ROW, "")
HELPS = RUNS_ON.replace(ROW, "  ● Agent(towpath-worker: Sleep Test Helper One)  Wai... · 24s\n")   # agy rests, and a helper that it started works. A narrow footer does not say it
UNIT, TERMINAL = "towpath-part-0000aaaa-1-abcdef", "agy-0000aaaa"


class Home:
    def __init__(self, at, **inbox):
        self.at, self.thread, self.saved = at, at / ".towpath/threads/laundry/swap", at / ".towpath/threads/laundry/swap/saved"
        self.sessions, self.claude, self.project = at / ".towpath/sessions", at / ".claude/projects/-laundry", at / "laundry"
        for folder in (self.thread, self.sessions, self.claude, self.project, at / "bin", at / ".towpath/threads/laundry/other"):
            folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q", self.project], check=True)
        (at / "bin/plannotator").write_text(INBOX)
        (at / "bin/plannotator").chmod(0o755)
        (at / "bin/claude").write_text(CLAUDE)
        (at / "bin/claude").chmod(0o755)
        (at / "bin/gh").write_text(GH)   # also where no check needs it: the real one is never asked
        (at / "bin/gh").chmod(0o755)
        for name, text in (("tmux", TMUX), ("systemctl", SYSTEMCTL), ("systemd-run", SYSTEMD_RUN)):   # the real ones are never asked
            (at / "bin" / name).write_text(text)
            (at / "bin" / name).chmod(0o755)
        (at / "claude.json").write_text("[]")
        self.inbox(name="swap", state="quiet", unread=False, questions=0, messages=[
            {"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": MINE}, "body": "a plan", "attachments": [{"id": "att_1", "name": "plan.md", "size": 8}, {"id": "att_2", "name": "plan.md", "sent_sha256": hashlib.sha256(b"the second plan").hexdigest()}]},
            {"id": "m2", "author": {"kind": "person", "host": None, "session": None}, "body": "yes", "delivery": {"state": "delivered"}},
            {"id": "m3", "author": {"kind": "person"}, "hidden": True, "body": "a note"}, {"id": "m4", "author": AGENT, "body": "The thread is closed."}], **inbox)
        self.session(MINE, "swap", "one\ntwo\n")
        self.session(OTHER, "other", "of another thread\n")

    def brain(self, conversation):
        """Where agy keeps what was said in one conversation"""
        return self.at / ".gemini/antigravity-cli/brain" / conversation / ".system_generated/logs/transcript.jsonl"

    def agy(self, conversation, thread, text):
        """A conversation of agy, noted for a thread as repo.py notes it. With no thread it is noted as agy's hook does: with no line"""
        self.brain(conversation).parent.mkdir(parents=True, exist_ok=True)
        self.brain(conversation).write_text(text)
        (self.sessions / conversation).write_text(f"{self.thread.with_name(thread)}\t{self.project}\n" if thread else "")

    def agys_messages(self, conversation=AGY, box=BOX):
        """A conversation that an agent of agy began and closed"""
        by = {"kind": "agent", "host": "antigravity", "session": box}
        return [{"id": "m1", "author": {"kind": "agent", "name": "An agent"}, "body": "start", "delivery": {"state": "delivered"},
                 "launch": {"agent": "antigravity", "session": box, "session_ref": conversation}},
                {"id": "m2", "author": by, "body": "a plan"},
                {"id": "m3", "author": {"kind": "person"}, "body": "yes", "delivery": {"state": "delivered"}},
                {"id": "m4", "author": by, "body": "The thread is closed."}]

    def copied(self, conversation):
        """The files of saved/ that are named after this conversation of agy and hold what agy holds of it, byte for byte"""
        return [p for p in self.saved.rglob("*") if p.is_file() and conversation in str(p.relative_to(self.saved)) and p.read_bytes() == self.brain(conversation).read_bytes()]

    def inbox_agent(self, state="idle", conversation=AGY, **more):
        """An agy that the Inbox started in this conversation, for the thread"""
        messages = self.agys_messages(conversation)
        messages[0]["launch"]["id"] = "lch_1"
        row = {"id": "lch_1", "host": "antigravity", "thread": {"id": "msg_1"}, "state": state, "blocked": None, "live": True,
               "run": "working" if state == "working" else None, "can": ["stop"]} | more
        self.inbox(messages=messages, agy=[row])
        self.agy(conversation, "swap", "one of agy\n")

    def row(self):
        return json.loads((self.at / "inbox.json").read_text())["agy"][0]

    def said(self):
        """Whether the thread was taken out of the archive for a stop, and what was stopped"""
        d = json.loads((self.at / "inbox.json").read_text())
        return d.get("unarchived", 0), [s["id"] for s in d.get("stopped", [])]

    def part_agent(self, conversation=AGY, state="idle", up=True):
        """An agy that Towpath started for a part, in its unit"""
        (self.at / ".towpath/agents").mkdir(parents=True, exist_ok=True)
        (self.at / ".towpath/agents" / f"{UNIT}.json").write_text(json.dumps({"id": UNIT, "session": conversation, "main": str(self.thread), "part": "1", "state": state}))
        (self.at / "units.json").write_text(json.dumps([UNIT] if up else []))

    def unit(self):
        """Whether it still runs, and whether it is off `towpath agents`"""
        return UNIT in json.loads((self.at / "units.json").read_text()), bool(json.loads((self.at / ".towpath/agents" / f"{UNIT}.json").read_text()).get("removed"))

    def terminal(self, conversation=AGY, screen=IDLE, past=(), name=TERMINAL, **more):
        """An agy in a terminal of the overview, with the note that the overview keeps of it"""
        folder = self.at / ".local/share/towpath-overview/agy"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{name}.json").write_text(json.dumps({"folder": str(self.project), "conversation": conversation, "past": list(past)}))
        file = self.at / "tmux.json"
        file.write_text(json.dumps((json.loads(file.read_text()) if file.exists() else {}) | {name: {"screen": screen} | more}))

    def windows(self):
        """The terminals that are still there, and the notes of them"""
        file = self.at / "tmux.json"
        return sorted(json.loads(file.read_text()) if file.exists() else {}), sorted(p.stem for p in (self.at / ".local/share/towpath-overview/agy").glob("*.json"))

    def inbox(self, **new):
        file = self.at / "inbox.json"
        file.write_text(json.dumps((json.loads(file.read_text()) if file.exists() else {}) | new))

    def session(self, name, thread, text):
        (self.claude / name / "subagents").mkdir(parents=True, exist_ok=True)
        (self.claude / f"{name}.jsonl").write_text(text)
        (self.claude / name / "subagents/agent-1.jsonl").write_text("helper of " + text)
        if thread:
            (self.sessions / name).write_text(f"{self.thread.with_name(thread)}\t{self.project}\n")

    def writes(self, author, text, more, new):
        d = json.loads((self.at / "inbox.json").read_text())
        id = f"m{len(d['messages']) + 1}"
        at = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        self.inbox(messages=[*d["messages"], {"id": id, "author": author, "body": text, "created_at": at} | new], **more)
        return id

    def says(self, text, new={}, **more):
        """The person writes a message, as an answer or by themselves. No agent has got it"""
        return self.writes({"kind": "person"}, text, {"unread": False} | more, new)

    def agent(self, text, new={}, **more):
        return self.writes(AGENT, text, more, new)

    def messages(self):
        return json.loads((self.at / "inbox.json").read_text())["messages"]

    def noted(self, session, *threads):
        """The threads that a session worked on, as repo.py notes them"""
        (self.sessions / session).write_text("".join(f"{self.thread.with_name(t)}\t{self.project}\n" for t in threads))

    def runs(self, session, id=None, kind="background", **more):
        """An agent in the list of Claude Code. Its id is the start of its first session"""
        file = self.at / "claude.json"
        file.write_text(json.dumps([*json.loads(file.read_text()), {"id": id or session[:8], "sessionId": session, "kind": kind, "status": "idle", "pid": 999999999} | more]))
        self.job(id or session[:8], "--permission-mode=auto")

    def job(self, id, *flags):
        """The note that Claude Code keeps of how an agent is started again"""
        (self.at / ".claude/jobs" / id).mkdir(parents=True, exist_ok=True)
        (self.at / ".claude/jobs" / id / "state.json").write_text(json.dumps({"respawnFlags": list(flags), "inFlight": {"tasks": 0, "kinds": []}}))

    def listed(self):
        return sorted(x["id"] for x in json.loads((self.at / "claude.json").read_text()))

    def lines(self, name):
        file = self.at / name
        return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []

    def removals(self):
        """Each `claude rm` that was tried, also one that was refused"""
        return [words for words in self.lines("claude.calls") if words[:1] == ["rm"]]

    def other_thread(self, state="quiet", session=MINE):
        """Another thread with its own conversation, msg_2, in which this session wrote"""
        for thread, id in ((self.thread, "msg_1"), (self.thread.with_name("other"), "msg_2")):
            (thread / "journal.md").write_text(f"# x\n\n**Project:** x · **Messages:** Plannotator Inbox, {id}\n")
        self.inbox(others={"msg_2": {"name": "other", "state": state, "messages": [{"id": "o1", "author": {"kind": "agent", "host": "claude-code", "session": session}, "body": "a plan"}]}})

    def journal(self, thread="swap", pull="house/laundry#1 (draft)", messages="Plannotator Inbox, msg_1", closed=False, more="", now="Ship: wait for the merge"):
        """The journal of a thread, with the head that the form has"""
        end = "\n## Ship\nThe thread is closed.\n" if closed else ""
        (self.thread.with_name(thread) / "journal.md").write_text(f"# A swap of laundry times\n\n**Project:** {self.project} · **Branch:** {thread} · **Pull request:** {pull} · **Messages:** {messages}\n{more}**Next:** {now}\n\n## Idea\nSwap a time.\n{end}")

    def pulls(self, down=False, **states):
        """What GitHub says about the pull requests: laundry=, infra= the state of number 1 and of number 2"""
        names = {"laundry": "house/laundry#1", "infra": "house/infra#2"}
        (self.at / "gh.json").write_text(json.dumps({"down": down} | {names[name]: state for name, state in states.items()}))

    def remote(self):
        """The project has its main copy on GitHub. Nothing is reached there"""
        address = "https://github.com/house/laundry.git"
        subprocess.run(["git", "-C", self.project, "remote", "add", "origin", address], check=True)
        subprocess.run(["git", "-C", self.project, "config", f"url.{self.at / 'no-network'}.insteadOf", address], check=True)

    def run(self, *words, program="archive.py", **more):
        env = more | {"HOME": str(self.at), "PATH": f"{self.at / 'bin'}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null"}
        done = subprocess.run([PROGRAMS / program, *words], cwd=self.project, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def end(self, *more, messages="msg_1"):
        return self.run("--thread", "swap", *(["--messages", messages] if messages else []), *more)

    def state(self):
        return json.loads((self.at / "inbox.json").read_text())["state"]

    def marks(self):
        return sorted(p.name for p in (self.at / ".towpath/to-archive").glob("*"))

    def all_there(self):
        """Whether each file of the session stands in the folder as it is at Claude Code"""
        return all((self.saved / p.relative_to(self.claude)).read_bytes() == p.read_bytes() for p in self.claude.rglob("*") if p.is_file() and MINE in str(p))

    def later(self):
        """Another thread starts"""
        code, out = self.run("--waiting")
        assert not code, out
        return out

    def left(self):
        return [str(p) for p in self.saved.rglob(".*")]


YES = ("--archive", "yes")


# ---- the agents of agy, at the end of a thread

def wait_for(done):
    for _ in range(100):
        if done():
            return
        time.sleep(0.1)


def agy_of_the_inbox(h):
    """An agy that the Inbox started goes as an agent of Claude Code does: after the copy, it is stopped. It has to be taken out of
    the archive for that, and is put back"""
    h.inbox_agent()
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.said() == (1, ["lch_1"]), (h.said(), out)
    assert f"{AGY}.jsonl" in json.loads((h.at / "inbox.json").read_text())["stopped"][0]["copied"], "stopped before its conversation was copied"
    assert "of agy is stopped" in out and "no way to delete" in out and h.brain(AGY).exists(), out
    assert not h.later() and h.said() == (1, ["lch_1"]), "it was looked at again"


def agy_of_the_inbox_at_work(h):
    """One that is at work stays, and a later thread stops it once it rests"""
    h.inbox_agent("working")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.said()[1] == [] and "at work" in out, (h.said(), out)
    h.inbox(agy=[h.row() | {"state": "waiting", "run": "waiting_answer", "can": []}])   # a card for a permission, inside its turn
    out = h.later()
    assert h.said()[1] == [] and "at work" in out, (h.said(), out)
    h.inbox(agy=[h.row() | {"state": "waiting", "run": None, "can": ["stop"]}])   # its conversation has an unread answer, and that is rest
    out = h.later()
    assert h.state() == "archived" and h.said()[1] == ["lch_1"], (h.said(), out)


def agy_taken_out_again(h):
    """One that was at work, and whose conversation the person took out of the archive meanwhile, keeps its agent"""
    h.inbox_agent("working")
    h.end(*YES)
    h.inbox(state="quiet", agy=[h.row() | {"state": "idle", "run": None}])
    out = h.later()
    assert h.said()[1] == [] and not list((h.at / ".towpath/to-remove").glob("*")), (h.said(), out)


def agy_of_the_inbox_runs_it(h):
    """One that ends its own thread is stopped last, although it is at work"""
    h.inbox_agent("working")
    h.run("--thread", "swap", "--messages", "msg_1", *YES, ANTIGRAVITY_CONVERSATION_ID=AGY)
    wait_for(lambda: h.said()[1] and h.state() == "archived")
    assert h.said() == (1, ["lch_1"]) and h.state() == "archived", (h.said(), h.state())
    beside = h.lines("systemd-run.calls")
    assert len(beside) == 1 and "--stop-own-agent" in beside[0], "a stop that ends all of its unit was run from inside it: " + str(beside)


def agy_asked_for_a_permission(h):
    """A pick on a card with which agy asked for a permission is no word of the person that waits for an agent. A note on it is"""
    h.inbox_agent()
    asked = {"kind": "agent", "host": "antigravity", "session": f"perm:{AGY}"}
    for note, stays in (("", False), ("but not the tests", True)):
        h.inbox(state="quiet", messages=h.messages()[:4], agy=[h.row()], unarchived=0, stopped=[])
        answer = {"selected": ["Allow once"]} | ({"note": note} if note else {})
        h.writes(asked, "a command", {}, {"questions": [{"state": "sent", "sent_reply_id": "m6", "choices": [{"label": "Allow once"}, {"label": "Deny"}], "answer": answer}]})
        h.writes({"kind": "person"}, "Answered 1 question.\n\n## Answers to your questions\n\nAllow once" + note, {}, {})
        h.agent("The thread is closed.")
        code, out = h.end(*YES)
        assert (h.state() == "quiet") == stays, (note, h.state(), out)


def agy_of_two_threads(h):
    """One that worked on another thread too is left alone until that one is archived"""
    h.inbox_agent()
    h.noted(AGY, "swap", "other")
    h.other_thread()
    d = json.loads((h.at / "inbox.json").read_text())
    h.inbox(others=d["others"])
    code, out = h.end(*YES)
    assert not code and h.said()[1] == [] and "also worked on other" in out, (h.said(), out)


def agy_of_the_inbox_not_stopped(h):
    """What cannot be stopped is said in the conversation, which is archived all the same"""
    h.inbox_agent()
    h.inbox(broken="stop")
    code, out = h.end(*YES)
    told = json.dumps(json.loads((h.at / "inbox.json").read_text()).get("sent", []))
    assert not code and h.state() == "archived" and "stays on the list" in out and "could not be stopped" in told and "Traceback" not in out, (told, out)


def agy_of_a_part(h):
    """One that Towpath started for a part is stopped, and is off `towpath agents`"""
    h.part_agent()
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(*YES, messages="msg_1")
    assert not code and h.state() == "archived" and h.unit() == (False, True), (h.unit(), out)
    assert "off `towpath agents`" in out, out


def agy_of_a_part_at_work(h):
    """While it works it stays. The one that runs the end is stopped, by systemd itself"""
    h.part_agent(state="working")
    h.agy(AGY, "swap", "one of agy\n")
    h.run("--thread", "swap", "--messages", "msg_1", *YES, CLAUDE_CODE_SESSION_ID=MINE)
    assert h.unit() == (True, False), h.unit()
    h.inbox(state="quiet")
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, ANTIGRAVITY_CONVERSATION_ID=AGY)
    assert h.unit() == (False, True), (h.unit(), out)
    assert ["--user", "stop", "--no-block", f"{UNIT}.service"] in h.lines("systemctl.calls"), h.lines("systemctl.calls")


def agy_in_a_terminal(h):
    """One in a terminal of the overview is closed and its note removed, also when it never ran since"""
    h.terminal()
    h.terminal(name="agy-0000bbbb", conversation=AGY_HELPER, past=[AGY])
    (h.at / "tmux.json").write_text(json.dumps({TERMINAL: {"screen": IDLE}}))   # the second one sleeps
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(*YES)
    assert not code and h.windows() == ([], []) and "off the overview" in out and h.brain(AGY).exists(), (h.windows(), out)


def agy_in_a_busy_terminal(h):
    """One that works, asks for a permission, or that somebody looks at, stays. A later thread takes it off"""
    h.agy(AGY, "swap", "one of agy\n")
    for screen, more, why in ((WORKS, {}, "at work"), (ASKS, {}, "at work"), (RUNS_ON, {}, "at work"), (RUN_ON, {}, "at work"), (HELPS, {}, "at work"), ("> \n Press up to edit queued messages  auto · Gemini Neon · high", {}, "at work"), (IDLE, {"attached": 1}, "open in the overview")):
        h.inbox(state="quiet")
        h.terminal(screen=screen, **more)
        code, out = h.end(*YES)
        assert not code and h.windows() == ([TERMINAL], [TERMINAL]) and why in out, (screen, h.windows(), out)
    h.terminal(screen=RAN)   # its command has ended, and the line about it above is only said, not what runs
    out = h.later()
    assert h.windows() == ([], []), (h.windows(), out)


def agy_holds_another(h):
    """The conversation that its program holds counts, also when the overview has not noted it yet: here one of another thread"""
    lock = h.at / ".gemini/antigravity-cli/presence" / f"{AGY_OTHER}.lock"
    lock.parent.mkdir(parents=True)
    lock.touch()
    holder = subprocess.Popen([sys.executable, "-c", "import sys, time; f = open(sys.argv[1]); print(flush=True); time.sleep(60)", lock], stdout=subprocess.PIPE)
    try:
        holder.stdout.readline()
        h.terminal(pid=holder.pid)
        h.agy(AGY, "swap", "one of agy\n")
        h.agy(AGY_OTHER, "other", "of another thread, by agy\n")
        code, out = h.end(*YES)
        assert not code and h.windows() == ([TERMINAL], [TERMINAL]) and "also worked on other" in out, (h.windows(), out)
    finally:
        holder.kill()
        holder.wait()


def agents_of_both(h):
    """Claude Code and agy both worked on the thread: the agents of both go, each the way of its program. With no `claude` there,
    a thread of agy alone ends without a word of it"""
    h.inbox_agent()
    h.inbox(messages=[*h.messages(), {"id": "m9", "author": AGENT, "body": "The thread is closed."}])
    h.part_agent("aa000000-part")
    h.agy("aa000000-part", "swap", "of a part\n")
    h.terminal("bb000000-term")
    h.agy("bb000000-term", "swap", "in a terminal\n")
    h.runs(MINE)
    code, out = close(h, "yes")
    assert not code and h.listed() == [] and h.said()[1] == ["lch_1"] and h.unit() == (False, True) and h.windows() == ([], []), (h.listed(), h.said(), h.unit(), h.windows(), out)
    assert out.index("The agent 11111111 is taken off") > max(out.index(f"The agent {name} of agy") for name in ("lch_1", UNIT, TERMINAL)), "the one that runs it did not go last: " + out


def agy_and_no_claude(h):
    (h.sessions / MINE).unlink()
    h.inbox_agent()
    (h.at / "claude-down").touch()
    code, out = h.end(*YES)
    assert not code and h.said()[1] == ["lch_1"] and "cannot be read" not in out, out


agy_and_no_claude.__doc__ = "A thread of agy alone asks Claude Code nothing, so one without it says nothing about it"


def merged_and_of_agy(h):
    """A merged thread of an agy that the Inbox started: it gets the words, which start it again"""
    h.inbox_agent(run="stopped", can=[])
    h.inbox(messages=h.messages(), questions=0)
    h.journal()
    h.pulls(laundry="MERGED")
    out = h.later()
    assert woke(h, out, session="lch_1") and not respawns(h), (out, told(h))


# ---- a thread that an agy in a terminal of the overview worked on. The Inbox knows such a one by its conversation, and no message started it

def by_agy(conversation=AGY):
    return {"kind": "agent", "host": "antigravity", "session": conversation}


def in_a_terminal(h, merged="MERGED", **more):
    """The thread is all of an agy in a terminal, and its pull request is merged"""
    h.agy(AGY, "swap", "one of agy\n")
    h.terminal(**more)
    h.inbox(messages=[{"id": "m1", "author": by_agy(), "body": "a plan"}, {"id": "m2", "author": {"kind": "person"}, "body": "yes", "delivery": {"state": "delivered"}},
                      {"id": "m3", "author": by_agy(), "body": "It waits for your merge."}])
    h.journal()
    h.pulls(laundry=merged)


def closes_itself(h, *more):
    """The agy in the terminal ends its thread with a command of its own"""
    h.writes(by_agy(), "It is live. The thread is closed.", {"unread": True}, {})
    done = h.run("--thread", "swap", "--messages", "msg_1", *more, ANTIGRAVITY_CONVERSATION_ID=AGY)
    wait_for(lambda: h.windows() == ([], []))
    return done


def to_whom(h):
    return [to for to, _, _ in told(h)]


def closed_from_its_terminal(h):
    """The usual end: agy closes its thread from its own terminal, with the card pressed. It is at work then, and all the same the thread is
    archived, copied, and the terminal and its note are gone, also when what runs there ends with the terminal"""
    in_a_terminal(h, screen=WORKS, test=os.getpid())
    press(h, card(h, by=by_agy()))
    closes_itself(h, "--archive", "ask")
    assert h.state() == "archived" and h.windows() == ([], []), (h.state(), h.windows())
    assert h.copied(AGY) and h.brain(AGY).exists(), "its conversation was not copied, or is gone"
    assert "sent" not in json.loads((h.at / "inbox.json").read_text()), "the person was told that it stays"
    assert not h.later() and not told(h), "it was looked at again"


def merged_in_a_terminal(h):
    """The person merged by hand, and the agy of the thread rests in its terminal: it is told to finish it, once, under the name that the
    Inbox has for it, and the person has nothing to do. When it closes the thread, the merge is the yes, and its terminal goes"""
    in_a_terminal(h, merged="OPEN")
    out = h.later()
    assert not told(h), "not merged yet: " + out
    h.pulls(laundry="MERGED")
    out = h.later()
    assert woke(h, out, session=AGY) and "no program can write" not in out and "/towpath-ship swap" not in out, (out, told(h))
    words = told(h)[0][2]
    assert "--archive ask" in words and "no card" in words and str(h.thread) in words, words
    for out in (h.later(), another_ends(h)):
        assert h.state() == "quiet" and h.windows() == ([TERMINAL], [TERMINAL]) and "swap" not in out, (h.state(), h.windows(), out)
    assert to_whom(h) == [AGY] and not respawns(h), (told(h), respawns(h))
    code, out = closes_itself(h, "--archive", "ask")
    assert not code and h.state() == "archived" and h.windows() == ([], []), (h.state(), h.windows(), out)


def merged_in_a_busy_terminal(h):
    """While it works, asks, has a helper at work or a command that runs on, nobody writes to it and the person hears nothing. Once it
    rests, it is told"""
    in_a_terminal(h)
    for screen in (WORKS, ASKS, HELPS, RUNS_ON):
        h.terminal(screen=screen)
        out = h.later()
        assert not told(h) and "swap" not in out, (screen, out, told(h))
    h.terminal(screen=IDLE)
    out = h.later()
    assert woke(h, out, session=AGY), (out, told(h))


def merged_in_a_stopped_terminal(h):
    """Stopped, as after a long rest: the Inbox keeps words for such a one, so it gets them all the same, once, and its note stays"""
    in_a_terminal(h)
    (h.at / "tmux.json").write_text("{}")
    out = h.later()
    assert woke(h, out, session=AGY) and "no program can write" not in out and "/towpath-ship swap" not in out, (out, told(h))
    h.later()
    assert to_whom(h) == [AGY] and not respawns(h) and h.windows() == ([], [TERMINAL]), (told(h), respawns(h), h.windows())


def merged_by_two_programs(h):
    """Claude Code and an agy in a terminal both worked on the thread: only the one that wrote there last is told, and started"""
    for last, want, starts in ((by_agy(), AGY, []), (AGENT, MINE, [["respawn", "11111111"]])):
        (h.at / "claude.json").write_text("[]")
        (h.at / "claude.calls").unlink(missing_ok=True)
        forget(h)
        in_a_terminal(h)
        h.runs(MINE, status=None)
        for author in (AGENT, by_agy(), last):
            h.writes(author, "I go on with it.", {}, {})
        out = h.later()
        assert to_whom(h) == [want] and respawns(h) == starts, (last, told(h), respawns(h), out)


def merged_beside_other_terminals(h):
    """Of several terminals only the one that wrote in this thread last is told, by the conversation of this thread: not one that wrote
    before it, not one of another thread, and not by another conversation that it had"""
    in_a_terminal(h, past=[AGY_OTHER])
    h.agy(AGY_OTHER, "other", "of another thread, by the same agy\n")
    h.agy("bb000000-term", "swap", "it began the thread\n")
    h.terminal("bb000000-term", name="agy-0000bbbb")
    h.agy("cc000000-term", "other", "of another thread\n")
    h.terminal("cc000000-term", name="agy-0000cccc")
    h.inbox(messages=[{"id": "m0", "author": by_agy("bb000000-term"), "body": "I begin"}, *h.messages()])
    out = h.later()
    assert to_whom(h) == [AGY], (told(h), out)


def merged_and_not_reached_in_a_terminal(h):
    """When the Inbox does not take the words, that is said and nothing counts as done. The next run writes them"""
    in_a_terminal(h)
    h.inbox(broken="message")
    out = h.later()
    assert not told(h) and "could not be told" in out, out
    h.inbox(broken=None)
    out = h.later()
    assert woke(h, out, session=AGY), (out, told(h))


IN_A_TERMINAL = [closed_from_its_terminal, merged_in_a_terminal, merged_in_a_busy_terminal, merged_in_a_stopped_terminal, merged_by_two_programs, merged_beside_other_terminals, merged_and_not_reached_in_a_terminal]


AGY_AGENTS = [agy_of_the_inbox, agy_of_the_inbox_at_work, agy_taken_out_again, agy_of_the_inbox_runs_it, agy_asked_for_a_permission, agy_of_two_threads, agy_of_the_inbox_not_stopped, agy_of_a_part, agy_of_a_part_at_work, agy_in_a_terminal, agy_in_a_busy_terminal, agy_holds_another, agents_of_both, agy_and_no_claude, merged_and_of_agy, *IN_A_TERMINAL]


def of_a_part(h):
    """A part that asks in the main thread never writes in its own conversation. The head of its journal names it"""
    h.inbox(name="1. greeter: greets", messages=[{"id": "m1", "author": {"kind": "agent", "name": "An agent"}, "body": "Your part is out"}])
    journal = h.thread / "journal.md"
    head = "# x\n\n**Project:** x · **Messages:** Plannotator Inbox, {}\n{}**Next:** x\n\n## Idea\nmsg_1\n"
    part = "**Part of:** part 1 of the main thread /x. What is different\n"
    for wrong_one in (head.format("msg_12", part), head.format("msg_1", "")):
        journal.write_text(wrong_one)
        code, out = h.end()
        assert code and "Nothing was done" in out and not h.saved.exists(), out
    journal.write_text(head.format("msg_1", part))
    code, out = h.end()
    assert not code and h.all_there() and h.state() == "quiet", out
    # a thread that was there before: its journal names the conversation from before, and part-of.md the one of the part
    journal.write_text(head.format("msg_12", ""))
    beside = h.thread / "part-of.md"
    beside.write_text(f"# This thread is a part\n\n{part}**Messages:** Plannotator Inbox, msg_12. x\n")
    code, out = h.end()
    assert code and "Nothing was done" in out, out
    beside.write_text(f"# This thread is a part\n\n{part}**Messages:** Plannotator Inbox, msg_1. x\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def in_the_main_thread(h):
    """A part that Towpath started itself has no conversation. It never archives the one of the whole work, also when it wrote there"""
    line = "**Part of:** part 1 of the main thread /x. What is different\n"
    for name in ("journal.md", "part-of.md"):
        (h.thread / "journal.md").write_text("# x\n\n**Messages:** Plannotator Inbox, msg_9\n")
        (h.thread / name).write_text(f"# x\n\n**Project:** x · **Messages:** in the main thread, msg_1, which is not yours: never archive it\n{line}")
        code, out = h.end(*YES)
        assert code and "Run this without --messages" in out and h.state() == "quiet" and not h.saved.exists(), out
    code, out = h.end(messages=None)
    assert not code and h.all_there() and h.state() == "quiet", out


def of_an_agent(h):
    """What another agent wrote into it needs no answer, although the window shows it as words of the person. Theirs does"""
    h.writes({"kind": "agent"}, "Your part is out. Close it.", {}, {"by_program": True})
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and "The person wrote" not in out, out
    h.inbox(state="quiet")
    h.says("and one more thing")
    code, out = h.end(*YES)
    assert h.state() == "quiet" and "and one more thing" in out and "Close it" not in out, out


def yes_in_words(h):
    """A file that the person approved in words is no open question, and a pick that a program has read needs no answer. A file after their words still waits"""
    file, got = lambda id: {"attachments": [{"id": id, "path": f"/p/{id}.md", "name": "plan.md", "needs_approval": True}]}, {"delivery": {"state": "delivered"}}
    h.agent("My plan waits for your yes.", file("att_1"), questions=1)
    h.says("yes, build it", got)
    h.writes({"kind": "agent"}, "May part 2 run this?", {}, {"by_program": True, "questions": [{"state": "sent", "sent_reply_id": f"m{len(json.loads((h.at / 'inbox.json').read_text())['messages']) + 2}"}]})
    h.says("Answered 1 question.")
    h.agent("Look at this too.", file("att_2"), questions=2)
    code, out = h.end(*YES)
    assert h.state() == "quiet" and "an open question" in out and "The person wrote" not in out, out
    h.says("yes", got)
    h.agent("Done.")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def still_waits(h):
    """A file that waits for a yes holds the row, also when another one has its verdict, when it is a newer version, or when the person only picked on a card since"""
    def waits(why):
        code, out = h.end(*YES)
        assert h.state() == "quiet" and "an open question" in out, (why, out)
    file, got = lambda id, path="/p/plan.md": {"attachments": [{"id": id, "path": path, "name": "x", "needs_approval": True}]}, {"delivery": {"state": "delivered"}}
    h.agent("My plan.", file("att_1"), questions=1)
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_1", "verdict": "approved"}}, questions=0)
    h.agent("And my report.", file("att_2", "/p/report.md"), questions=1)
    waits("the verdict was on another file")
    h.says("shorter, please", got)
    h.agent("Shorter.", file("att_3", "/p/report.md"), questions=1)
    waits("the words were about the version before")
    h.agent("May part 2 run this?", {"questions": [{"state": "sent", "sent_reply_id": f"m{len(json.loads((h.at / 'inbox.json').read_text())['messages']) + 2}"}]})
    h.says("Answered 1 question.", got)
    h.agent("Part 2 goes on.")
    waits("a pick on a card is no yes to a file")
    h.agent("And a drawing.", file("att_4", "/p/drawing.svg"), questions=2)
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_4", "verdict": "approved"}}, questions=1)
    h.agent("Good.")
    waits("the verdict was on the later one of two")
    h.says("", got | {"attachment_verdict": {"attachment_id": "att_3", "verdict": "approved"}}, questions=0)
    h.agent("The result.", file("att_5", "/p/risks.md"), questions=1)
    waits("the last one has no verdict")
    last = json.loads((h.at / "inbox.json").read_text())["messages"][-1]["id"]
    h.agent("The new version, which asks in another way.", {"supersedes": [last]}, questions=0)
    h.says("It is right.", got)
    h.agent("Done.")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def commands(out):
    """What the program offers to run, without its own name"""
    return [line.split()[1:] for line in out.splitlines() if "--answer" in line]


def without(h):
    """archive = no: everything is copied, and the conversation stays"""
    for more in ((), ("--archive", "no")):
        code, out = h.end(*more)
        assert not code and h.state() == "quiet" and h.all_there() and not h.marks(), out
    assert len(json.loads((h.saved / "messages.json").read_text())["thread"]["messages"]) == 4, out
    assert not (h.saved / f"{OTHER}.jsonl").exists(), "the session of another thread was copied"
    assert not [p for p in h.saved.rglob("*") if p.name == "messages.json" and p.stat().st_mode & 0o77], "others can read the messages"


def files(h):
    """Each file as it was sent, two of one name, and one whose original is gone. One that comes back damaged is named"""
    code, out = h.end()
    assert not code and {p.name: p.read_text() for p in (h.saved / "files").iterdir()} == {"plan.md": "the plan", "plan (2).md": "the second plan"}, out
    for fault in ("damaged", "unsaved", "cut"):   # the last has no sum in its message, only a size
        h.inbox(**({"damaged": False, "unsaved": False, "cut": False} | {fault: True}))
        code, out = h.end(*YES)
        assert code and "NOT COPIED" in out and "plan.md" in out and h.state() == "quiet", out
    h.inbox(cut=False, unlisted=True)
    code, out = h.end()
    assert not code and "does not have these files" in out and "plan.md, plan.md" in out, out


def at_once(h):
    """archive = yes, and nothing left to read: copied and archived in one go, and once more changes nothing"""
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.all_there(), out
    stands = lambda: {p: p.stat().st_size for p in h.saved.rglob("*") if p.name != "messages.json"}   # there the Inbox notes each read
    before = stands()
    code, out = h.end(*YES)
    assert not code and "archived already" in out and before == stands(), out


def asked(h):
    """archive = ask: it waits for the answer. The yes is a message, in words or on the card, and the question may still be open"""
    h.agent("Shall it leave your list?", {"questions": [{"state": "open"}]}, unread=True, questions=1)
    code, out = h.end("--archive", "ask")
    assert not code and h.state() == "quiet" and h.marks() and not h.later(), out
    yes = h.says("Yes, archive it.")
    for wrong in ("m1", "m2", "nonsense"):   # it does nothing, and the mark stays too
        code, out = h.end(*YES, "--answer", wrong)
        assert code and h.state() == "quiet" and "Nothing was done" in out and "Yes, archive it." in out and h.marks(), out
    code, out = h.end(*YES, "--answer", yes)
    assert not code and h.state() == "archived" and not h.marks() and yes in (h.saved / "messages.json").read_text(), out


def answered_late(h):
    """The yes comes when the session is gone: a later thread shows it once, and archives only when its agent says so"""
    h.inbox(unread=True, questions=1)
    h.end("--archive", "ask")
    yes = h.says("Yes, archive it.", questions=0)
    out = h.later()
    assert "Yes, archive it." in out and f"--answer {yes}" in out and "swap" in out and h.state() == "quiet", out
    assert yes in (h.saved / "messages.json").read_text() and not h.later(), "it was not copied, or told twice"
    code, out = h.run(*commands(out)[0])
    assert not code and h.state() == "archived" and not h.marks(), out


def set_aside(h):
    """The person read the question and set it aside: that is no yes"""
    h.inbox(unread=True, questions=1)
    h.end("--archive", "ask")
    h.inbox(unread=False, questions=0)
    assert not h.later() and h.state() == "quiet" and not h.marks()


def unread(h):
    """An open question or a pin: it stays, and goes when that is over, from whatever thread"""
    for there, gone in (({"questions": 1}, {"questions": 0}), ({"pinned": True}, {"pinned": False})):
        h.inbox(state="quiet", **there)
        code, out = h.end(*YES)
        assert not code and h.state() == "quiet" and h.marks() == ["msg_1.json"] and "stays for now" in out, out
        assert not h.later() and h.state() == "quiet" and h.marks()
        h.inbox(**gone)
        h.session(MINE, "swap", "one\ntwo\nwritten after the end\n")
        code, out = h.run("--thread", "other")
        assert not code and h.state() == "archived" and not h.marks() and "swap" in out and h.all_there(), out


def written(h):
    """The person writes before the program runs: their words are shown at every value, and nothing is archived over them"""
    wait = h.says("Wait, the page is white!")
    code, out = h.end("--archive", "no")
    assert not code and "| Wait, the page is white!" in out and not commands(out), out
    code, out = h.end(*YES)
    assert not code and h.state() == "quiet" and "the page is white!" in out and f"--answer {wait}" in out and not h.marks(), out
    more = h.says("Otherwise thanks!")
    code, out = h.end(*YES, "--answer", wait)
    assert code and "the page is white!" in out and "Otherwise thanks!" in out and h.state() == "quiet", "not all of the words were shown: " + out
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = h.end(*YES)
    main.chmod(0o600)
    assert code and "NOT COPIED" in out and "the page is white!" in out, "a copy that fails hides the words: " + out
    code, out = h.end(*YES, "--answer", more)
    assert not code and h.state() == "archived", out


def written_later(h):
    """The person writes twice while it waits, or their words cross with an agent's: a later thread shows all of it, once"""
    before = json.loads((h.at / "inbox.json").read_text())["messages"]
    for crossed in (False, True):
        h.inbox(pinned=True, messages=before)
        h.agent("The thread is closed.")
        h.end(*YES)
        h.says("Wait, the page is white!")
        last = h.says("Otherwise thanks!")
        if crossed:
            h.agent("The checks are green.")
        out = h.later()
        assert "the page is white!" in out and "Otherwise thanks!" in out and f"--answer {last}" in out and h.state() == "quiet", out
        assert not h.later() and h.state() == "quiet" and not h.marks(), "told twice"


def crossed(h):
    """The person's words crossed with the last message, and no agent has read them. Asked, a thanks is no yes"""
    thanks = h.says("Thanks!")
    h.agent("The thread is closed. Shall it leave your list?", {"questions": [{"state": "open"}]}, unread=True, questions=1)
    code, out = h.end("--archive", "ask")
    assert not code and "| Thanks!" in out and not h.marks(), out
    code, out = h.run(*commands(out)[1])
    assert not code and h.marks() and f"--answer {thanks}" not in out and not h.later() and h.state() == "quiet", out
    yes = h.says("Yes.")
    out = h.later()
    assert "Yes." in out and "Thanks!" not in out and f"--answer {yes}" in out, out


def leave_it(h):
    """The person asks that it stays, and the agent says yes to that: it is never archived later"""
    h.says("Please leave it in my list.")
    code, out = h.end(*YES)
    assert not code and "leave it in my list" in out, out
    h.agent("It stays.", unread=True)
    h.later()
    h.inbox(unread=False)
    assert not h.later() and h.state() == "quiet"


def still_there(h):
    """The person said thanks, but has a pin, another question or a task there: it goes when that is over"""
    before, asks = json.loads((h.at / "inbox.json").read_text())["messages"], lambda text, state: h.agent(text, {"questions": [{"state": state}]})
    for there, gone in (({"pinned": True}, {"pinned": False}), ({"snoozed": "tomorrow"}, {"snoozed": None}), ({"tasks": 1}, {"tasks": 0})):
        h.inbox(state="quiet", questions=1, messages=before, **there)
        asks("Shall it leave your list?", "open")
        code, out = h.end(*YES, "--answer", h.says("Yes, thanks!"))
        assert not code and h.state() == "quiet" and h.marks() and "stays for now" in out and not h.later(), out
        h.inbox(**gone)   # the card of the question that was answered in words is still open
        assert "is archived" in h.later() and h.state() == "archived"
    h.inbox(state="quiet", questions=2, messages=before)
    asks("Which colour?", "open")
    asks("Shall it leave your list?", "open")
    code, out = h.end(*YES, "--answer", h.says("Yes, thanks!"))
    assert not code and h.state() == "quiet" and "an open question" in out and not h.later(), out


def strange_words(h):
    """A long message, one with half an emoji, one that is only a picture, and a message that nobody wrote"""
    h.says("Thanks. " * 100 + "But the page is white!")
    h.says("Half \ud83d of it")
    h.says("", {"files": ["white-page.png"]})
    h.says("x" * 5000)
    code, out = h.end(*YES)
    assert not code and all(w in out for w in ("But the page is white!", "Half \\ud83d of it", "white-page.png", "3000 letters more", "Look at it in the Inbox")) and h.state() == "quiet", out
    assert json.loads((h.saved / "messages.json").read_text())["thread"]["messages"][5]["body"] == "Half \ud83d of it"
    d = json.loads((h.at / "inbox.json").read_text())
    d["messages"][1]["author"] = None
    h.inbox(messages=d["messages"])
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and "Traceback" not in out and h.state() == "quiet", out


def changed(h):
    """Words that the newer record lacks stay in the earlier copy"""
    h.end()
    d = json.loads((h.at / "inbox.json").read_text())
    d["messages"][0]["body"] = "(removed)"
    h.inbox(messages=d["messages"])
    h.end()
    h.end()
    assert ["a plan" in p.read_text() for p in sorted(h.saved.glob("messages*"))] == [True, False]


def cut_short(h):
    """A copy that ends early without an error is no copy"""
    code = "import runpy, shutil, sys\nshutil.copy2 = lambda a, b: open(b, 'wb').write(open(a, 'rb').read()[:3])\nsys.argv = sys.argv[1:]\nrunpy.run_path(sys.argv[0], run_name='__main__')"
    env = {"HOME": str(h.at), "PATH": f"{h.at / 'bin'}:{os.environ['PATH']}", "GIT_CONFIG_GLOBAL": "/dev/null"}
    done = subprocess.run([sys.executable, "-B", "-c", code, PROGRAMS / "archive.py", "--thread", "swap", "--messages", "msg_1", *YES], cwd=h.project, env=env, capture_output=True, text=True)
    assert done.returncode == 1 and "not the same" in done.stdout and h.state() == "quiet" and not (h.saved / f"{MINE}.jsonl").exists(), done.stdout + done.stderr


def old_mark(h):
    """What an earlier run wanted does not count after one that failed, or that wants no archiving"""
    for then in ("broken", "session", "no"):
        h.inbox(state="quiet", pinned=True, broken=None)
        h.end(*YES)
        assert h.marks()
        h.inbox(pinned=False, broken="read_thread" if then == "broken" else None)
        (h.claude / f"{MINE}.jsonl").chmod(0 if then == "session" else 0o600)
        code, out = h.end("--archive", "no" if then == "no" else "yes")
        assert bool(code) == (then != "no") and not h.marks(), out
        h.inbox(broken=None)
        (h.claude / f"{MINE}.jsonl").chmod(0o600)
        assert not h.later() and h.state() == "quiet", then
    h.inbox(pinned=True)
    h.session(MINE, "bät", "one\ntwo\n")
    there = h.thread.rename(h.thread.with_name("bät"))   # a letter that JSON writes in another way
    assert not h.run("--thread", "bät", "--messages", "msg_1", *YES)[0] and h.marks()
    h.run("--thread", "bät")
    assert not h.marks()
    there.rename(h.thread)


def deleted(h):
    """The conversation or the folder is gone, or the Inbox is off: said once or as long as it lasts, and nothing is archived"""
    h.inbox(pinned=True)
    h.end(*YES)
    h.inbox(broken="show", pinned=False)
    assert "cannot be done now" in h.later() and h.marks()
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho thread_not_found >&2; exit 1\n")
    assert "was deleted" in h.later() and not h.marks() and not h.later()
    (h.at / "bin/plannotator").write_text(INBOX)
    h.inbox(broken=None, pinned=True)
    h.end(*YES)
    h.inbox(pinned=False)
    shutil.rmtree(h.thread)
    assert "is gone" in h.later() and not h.marks() and h.state() == "quiet"


def failed(h):
    """A session cannot be copied: named, the conversation stays, the rest is copied, and the next run mends it"""
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.state() == "quiet" and not h.marks(), out
    assert (h.saved / MINE / "subagents/agent-1.jsonl").exists() and (h.saved / "messages.json").exists() and not h.left(), out
    main.chmod(0o600)
    for folder in (h.claude, h.claude / MINE / "subagents"):   # a folder that may not be looked into is not a session that is gone
        folder.chmod(0)
        code, out = h.end(*YES)
        folder.chmod(0o700)
        assert code and "NOT COPIED" in out and "deleted" not in out and h.state() == "quiet", out
    main.unlink()
    shutil.rmtree(h.saved)
    code, out = h.end()   # only the files of its helpers are left
    assert not code and "deleted the session" in out and "There is no copy of it. Copied: 1 files" in out and (h.saved / MINE / "subagents/agent-1.jsonl").exists(), out
    h.session(MINE, "swap", "one\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived" and h.all_there(), out


def running(h):
    """The session that runs this and is not found is a fault, and not one that was deleted"""
    (h.sessions / OLD).write_text((h.sessions / MINE).read_text())
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, CLAUDE_CODE_SESSION_ID=OLD)
    assert code and "it runs this" in out and h.state() == "quiet", out
    (h.sessions / OLD).unlink()
    (h.claude / f"{MINE}.jsonl").unlink()   # also when the files of its helpers are there
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, CLAUDE_CODE_SESSION_ID=MINE)
    assert code and "it runs this" in out and h.state() == "quiet", out


def no_space(h):
    """The folder cannot be written: nothing is archived"""
    h.saved.write_text("in the way")
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.state() == "quiet", out


def no_mark(h):
    """The mark for later cannot be written: it says so, and the conversation stays"""
    h.inbox(pinned=True)
    (h.at / ".towpath/to-archive").write_text("in the way")
    code, out = h.end(*YES)
    assert code and "could not be read or written" in out and "Traceback" not in out and h.state() == "quiet", out


def inbox_fails(h):
    """The Inbox does not answer, answers with too little, or cannot save the files: the sessions are copied, and nothing is archived"""
    for broken in ({"broken": "read_thread"}, {"broken": "show"}, {"broken": "save"}, {"broken": None, "lacks": 1}, {"lacks": 0, "empty": True}, {"empty": False, "shape": True}):
        h.inbox(**broken)
        code, out = h.end(*YES)
        assert code and "NOT COPIED" in out and h.state() == "quiet" and h.all_there() and not h.left(), (broken, out)
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho nonsense\n")
    code, out = h.end(*YES)
    assert code and "NOT COPIED" in out and h.all_there(), out


def no_inbox(h):
    """Without a conversation, the sessions are copied all the same"""
    code, out = h.end(messages=None)
    assert not code and h.all_there() and not (h.at / "calls").exists(), out
    code, out = h.end(*YES, messages=None)
    assert code and "archive.py --thread" in out, out
    code, out = h.end(*YES, messages="")
    assert code and "Traceback" not in out, out


def grown(h):
    """The session goes on after the first copy, and Claude Code deletes it after the second"""
    h.end()
    h.session(MINE, "swap", "one\ntwo\nthree\n")
    h.end()
    assert h.all_there() and not list(h.saved.glob("*earlier*"))
    (h.claude / f"{MINE}.jsonl").write_text("shorter\n")
    h.end()
    assert (h.saved / f"{MINE}.earlier-1.jsonl").read_text() == "one\ntwo\nthree\n" and h.all_there()
    shutil.rmtree(h.claude)
    code, out = h.end(*YES)
    assert not code and "The earlier copy stays" in out and "deleted" in out and (h.saved / f"{MINE}.jsonl").exists() and h.state() == "archived", out


def not_noted(h):
    """A thread from before the notes: the sessions that wrote in the conversation are copied"""
    (h.sessions / MINE).write_text("")
    code, out = h.end()
    assert not code and h.all_there(), out
    h.session(OLD, "swap", "")
    shutil.rmtree(h.claude / OLD)
    (h.claude / f"{OLD}.jsonl").unlink()
    code, out = h.end()
    assert not code and "There is no copy of it" in out, out
    for file in h.sessions.iterdir():
        file.unlink()
    code, out = h.end(messages=None)
    assert not code and "No session is known" in out, out


def wrong_one(h):
    """The conversation of another thread is left alone"""
    for name in ("another", "swap"):   # another project can have a thread of the same name
        one_wrong(h, name)


def one_wrong(h, name):
    h.inbox(name=name, messages=[{"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": OTHER}, "body": "x"}])
    code, out = h.end(*YES)
    assert code and "Nothing was done" in out and h.state() == "quiet" and not h.saved.exists(), out
    code, out = h.run("--thread", "nobody")
    assert code and "there is no folder" in out, out


def values(h):
    """What the person allowed ends too, and moves into the folder"""
    assert not h.run("override", "--thread", "swap", "autonomy=full", program="repo.py")[0]
    record = h.at / ".towpath/allowed/laundry/swap.json"
    record.parent.mkdir(parents=True)
    record.write_text(json.dumps({"thread": "laundry/swap", "values": {"default": {"autonomy": "full"}}, "pressed": [{"at": "now"}]}))
    code, out = h.end()
    assert not code and not record.exists() and (h.saved / "allowed.json").exists() and (h.saved / "thread.toml").exists(), out


def two_folders(h):
    """A session that went on in another folder is copied from both"""
    there = h.claude.with_name("-laundry-worktree")
    there.mkdir()
    (there / f"{MINE}.jsonl").write_text("in a worktree\n")
    code, out = h.end()
    assert not code and {p.read_text() for p in h.saved.glob("*.jsonl")} == {"one\ntwo\n", "in a worktree\n"}, out


def agy_alone(h):
    """A thread that agy did alone: what was said in its conversation is copied into saved/, that of another thread is not, and agy's own stays"""
    (h.sessions / MINE).unlink()
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    h.agy(AGY_OTHER, "other", "of another thread, by agy\n")
    before = {p: p.read_bytes() for p in (h.at / ".gemini").rglob("*") if p.is_file()}
    code, out = h.end(*YES)
    assert not code and h.copied(AGY), "the conversation of agy was not copied: " + out
    assert not [p for p in h.saved.rglob("*") if AGY_OTHER in str(p)], "that of another thread was copied"
    assert before == {p: p.read_bytes() for p in (h.at / ".gemini").rglob("*") if p.is_file()}, "something of agy changed"
    assert h.state() == "archived" and "Claude Code has deleted" not in out and BOX not in out, out


def agy_no_claude(h):
    """The same where Claude Code has not saved a session yet, so that its folder is not there"""
    shutil.rmtree(h.at / ".claude")
    (h.sessions / MINE).unlink()
    (h.sessions / OTHER).unlink()
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(messages=None)
    assert not code and h.copied(AGY), out


def agy_helpers(h):
    """What a helper of agy said is copied too, as the hook noted it"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    h.brain(AGY_HELPER).parent.mkdir(parents=True)
    h.brain(AGY_HELPER).write_text("of its helper\n")
    helpers = h.sessions.with_name(h.sessions.name + "-helpers")
    helpers.mkdir()
    (helpers / AGY).write_text(f"{AGY_HELPER}\n")
    code, out = h.end(*YES)
    assert not code and h.copied(AGY) and h.copied(AGY_HELPER), out


def agy_runs_it(h):
    """agy, or a helper of it, ends its own thread: it is copied up to that moment. One that is not found is a fault, and nothing is archived"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    for running in ({"ANTIGRAVITY_CONVERSATION_ID": AGY}, {"ANTIGRAVITY_CONVERSATION_ID": AGY_HELPER, "ANTIGRAVITY_ROOT_CONVERSATION_ID": AGY}):
        h.inbox(state="quiet")
        code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, **running, PLANNOTATOR_ANTIGRAVITY_SESSION=BOX)
        assert not code and h.copied(AGY) and h.state() == "archived", (running, out)
        assert not (h.at / "as-the-agent").exists(), "the Inbox was read as the agent: " + (h.at / "as-the-agent").read_text()
    h.inbox(state="quiet")
    h.brain(AGY).unlink()
    code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, ANTIGRAVITY_CONVERSATION_ID=AGY)
    assert code and "it runs this" in out and h.state() == "quiet", out


def both_programs(h):
    """A thread that one program began and the other went on with: the sessions of both are copied, whichever of the two ends it"""
    h.agy(AGY, "swap", "one of agy\n")
    d = json.loads((h.at / "inbox.json").read_text())
    later = [m | {"id": f"a{i}"} for i, m in enumerate(h.agys_messages())]
    for messages in ([*d["messages"], *later], [*later, *d["messages"]]):   # Claude Code began it, or agy did
        for running in ({"CLAUDE_CODE_SESSION_ID": MINE}, {"ANTIGRAVITY_CONVERSATION_ID": AGY}):
            h.inbox(state="quiet", messages=messages)
            shutil.rmtree(h.saved, ignore_errors=True)
            code, out = h.run("--thread", "swap", "--messages", "msg_1", *YES, **running)
            assert not code and h.state() == "archived" and h.all_there() and h.copied(AGY), (running, out)


def agy_wrote_only(h):
    """A conversation of agy that is noted for no thread, and wrote in the thread's conversation, is copied: by agy's id, not by the Inbox's"""
    (h.sessions / MINE).unlink()
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, None, "one of agy\n")
    code, out = h.end()
    assert not code and h.copied(AGY), out
    assert BOX not in out, "the Inbox's name for the agent was taken for a conversation of agy: " + out


def agy_other_name(h):
    """The Inbox names the conversation of an agy agent itself. It is the thread's all the same, because a session of the thread wrote there"""
    h.inbox(name="greet-name", messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    code, out = h.end(*YES)
    assert not code and h.state() == "archived", out


def agy_wrong_one(h):
    """The conversation of an agy agent of another thread is left alone, also when it has the thread's name"""
    h.inbox(messages=h.agys_messages(AGY_OTHER, BOX_OTHER))
    h.agy(AGY, "swap", "one of agy\n")
    h.agy(AGY_OTHER, "other", "of another thread, by agy\n")
    code, out = h.end(*YES)
    assert code and "Nothing was done" in out and h.state() == "quiet" and not h.saved.exists(), out


def agy_grown(h):
    """A conversation of agy that grew, got shorter or was deleted loses nothing that was copied before"""
    h.agy(AGY, "swap", "one\n")
    h.end()
    h.agy(AGY, "swap", "one\ntwo\n")
    h.end()
    assert h.copied(AGY) and not list(h.saved.rglob("*earlier*")), "not copied, or a copy that only grew was kept twice"
    holds = lambda text: any(p.is_file() and p.read_text(errors="replace") == text for p in h.saved.rglob("*"))
    h.brain(AGY).write_text("shorter\n")
    h.end()
    assert holds("one\ntwo\n") and h.copied(AGY), "the longer copy is gone, or the new one is not there"
    h.brain(AGY).unlink()
    code, out = h.end(*YES)
    assert not code and holds("shorter\n") and h.state() == "archived", out


def agy_failed(h):
    """A conversation of agy that cannot be read is named, the conversation in the Inbox stays, and the next run mends it"""
    h.inbox(messages=h.agys_messages())
    h.agy(AGY, "swap", "one of agy\n")
    for closed, mode in ((h.brain(AGY), 0o600), (h.brain(AGY).parent, 0o700)):
        closed.chmod(0)
        code, out = h.end(*YES)
        closed.chmod(mode)
        assert code and "NOT COPIED" in out and AGY in out and h.state() == "quiet" and not h.left(), out
    code, out = h.end(*YES)
    assert not code and h.copied(AGY) and h.state() == "archived", out


def agy_after_the_end(h):
    """What agy said after the end is copied too, when a later thread finds the conversation read and archives it"""
    h.inbox(messages=h.agys_messages(), pinned=True)
    h.agy(AGY, "swap", "one of agy\n")
    h.end(*YES)
    h.agy(AGY, "swap", "one of agy\nwritten after the end\n")
    h.inbox(pinned=False)
    h.later()
    assert h.state() == "archived" and h.copied(AGY)


# ---- the card "Archive and close" or "Keep"

CHOICES = ("Archive and close", "Keep")
PROMPT = "Archive this thread when the work is done?"
GOT = {"delivery": {"state": "delivered"}}


def card(h, choices=CHOICES, by=AGENT):
    """The agent asks after the last yes. Gives back the message with the card"""
    question = {"key": f"q-{len(h.messages())}", "kind": "single", "prompt": PROMPT, "state": "open", "choices": [{"label": c, "description": "", "recommended": False} for c in choices]}
    return h.writes(by, "Approved, thank you.", {"unread": True, "questions": 1}, {"questions": [question]})


def press(h, on, choice="Archive and close", sent=True, new=GOT):
    """The person picks a choice of the card and sends it, as the real Inbox keeps that. With sent=False it is only picked"""
    messages = h.messages()
    question = next(m for m in messages if m["id"] == on)["questions"][0]
    question |= {"state": "sent" if sent else "picked", "answer": {"v": 1, "key": question["key"], "kind": "single", "prompt": PROMPT, "selected": [choice]}}
    if not sent:
        return h.inbox(messages=messages, picked=1)
    question["sent_reply_id"] = f"m{len(messages) + 1}"
    h.inbox(messages=messages, picked=0, questions=0, unread=False)
    body = f"Answered 1 question.\n\n## Answers to your questions\n\n1 of 1 questions answered.\n\n### Q1. {PROMPT}\nAnswer: {choice}"
    h.writes({"kind": "person"}, body, {}, {"reply_to": on} | new)


def live(h):
    """The last message of the agent, which the person has not read"""
    h.agent("It is live. The thread is closed.", unread=True)


def close(h, value="ask", *more, running=MINE):
    """The agent of the thread ends it"""
    return h.run("--thread", "swap", "--messages", "msg_1", "--archive", value, *more, CLAUDE_CODE_SESSION_ID=running)


def approved(h, choice="Archive and close", **more):
    """The agent of the thread and one of another thread are there, the card is pressed, and the work is live"""
    h.runs(MINE)
    h.runs(OTHER)
    press(h, card(h), choice, **more)
    live(h)


def stays(h, out, why=""):
    """Neither the conversation nor the agent went"""
    assert h.state() == "quiet" and h.listed() == ["11111111", "22222222"] and not h.removals(), (why, h.state(), h.listed(), out)


def went(h, out, why=""):
    """The conversation is archived, and its agent is off the list. The one of the other thread is not"""
    assert h.state() == "archived" and h.listed() == ["22222222"] and not h.marks(), (why, h.state(), h.listed(), out)


def card_pressed(h):
    """After "Archive and close" it is copied, archived and its agent removed, in this order, also with the closing message unread"""
    approved(h)
    code, out = close(h)
    assert not code and "The person wrote" not in out, out
    went(h, out)
    assert h.all_there() and h.lines("claude.removed") == [{"id": "11111111", "state": "archived", "copied": [f"{MINE}.jsonl"]}], (h.lines("claude.removed"), out)
    assert not h.later() and h.removals() == [["rm", "11111111"]], h.removals()


def press_nobody_got(h):
    """The press itself is no words that wait for an agent, also when no agent got it"""
    approved(h, new={})
    code, out = close(h)
    assert not code and "The person wrote" not in out, out
    went(h, out)


def card_keep(h):
    """After "Keep" the conversation and the agent stay, and nothing waits to be asked or archived"""
    approved(h, "Keep")
    code, out = close(h)
    assert not code, out
    stays(h, out)
    assert not h.marks() and not h.later() and h.all_there(), (h.marks(), out)


def card_open(h):
    """With no press nothing goes, and it is noted as waiting. A choice that is only picked is no press. Sent, it is one"""
    h.runs(MINE)
    h.runs(OTHER)
    on = card(h)
    live(h)
    code, out = close(h)
    assert not code and h.marks() and not h.later(), out
    stays(h, out, "not pressed")
    press(h, on, sent=False)
    code, out = close(h)
    stays(h, out, "picked and not sent")
    press(h, on)
    live(h)
    code, out = close(h)
    went(h, out, "sent")


def newest_card(h):
    """Of several cards the newest one counts, also while it is not pressed"""
    h.runs(MINE)
    h.runs(OTHER)
    before = h.messages()
    for first, second in (("Archive and close", None), ("Archive and close", "Keep"), ("Keep", "Archive and close")):
        h.inbox(messages=before, state="quiet", questions=0)
        press(h, card(h), first)
        h.agent("One more change. Approve it, please.")
        h.says("Approved.", GOT)
        on = card(h)
        if second:
            press(h, on, second)
        live(h)
        code, out = close(h)
        if second == "Archive and close":
            went(h, out, (first, second))
        else:
            stays(h, out, (first, second))


def not_the_card(h):
    """A question with other choices is not the card, whatever was picked on it"""
    h.runs(MINE)
    h.runs(OTHER)
    press(h, card(h, ("Archive and close", "Keep", "Later")))
    press(h, card(h, ("Archive and close", "Delete it")))
    live(h)
    code, out = close(h)
    stays(h, out, "not the card")
    press(h, card(h, CHOICES))
    live(h)
    code, out = close(h)
    went(h, out, "the card")


def pressed_and_written(h):
    """Words of the person after the press that no agent has read keep it, and are shown. When they need nothing, the press holds"""
    approved(h)
    wait = h.says("Wait, the page is white!")
    for value in ("ask", "yes"):
        code, out = close(h, value)
        assert "| Wait, the page is white!" in out and f"--answer {wait}" in out, out
        stays(h, out, value)
    code, out = close(h, "ask", "--answer", wait)
    assert not code, out
    went(h, out)


def pressed_and_held(h):
    """After the press, an open question or task, an unsent answer, or something put off keeps the thread and the agent"""
    approved(h)
    before = h.messages()
    for there, gone in (({"questions": 1}, {"questions": 0}), ({"tasks": 1}, {"tasks": 0}), ({"snoozed": "tomorrow"}, {"snoozed": None}), ({"picked": 1}, {"picked": 0})):
        h.inbox(state="quiet", messages=before, **there)
        h.agent("Which colour?" if "questions" in there else "It is live.", {"questions": [{"state": "open"}]} if "questions" in there else {}, unread=True)
        code, out = close(h)
        stays(h, out, there)
        h.inbox(**gone)
    h.inbox(messages=before)
    live(h)
    code, out = close(h)
    went(h, out)


def pressed_and_pinned(h):
    """After the press, a pin keeps the thread and the agent. When it is gone, a later thread archives and removes, with no press"""
    approved(h)
    h.inbox(pinned=True)
    code, out = close(h)
    stays(h, out, "pinned")
    assert h.marks() and not h.later(), out
    stays(h, out, "still pinned")
    h.inbox(pinned=False)
    out = h.later()
    went(h, out)


def pressed_not_copied(h):
    """After the press, a copy that fails keeps the thread and the agent"""
    approved(h)
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    code, out = close(h)
    main.chmod(0o600)
    assert code and "NOT COPIED" in out, out
    stays(h, out, "the session")
    for broken in ("read_thread", "save", "show"):
        h.inbox(broken=broken)
        code, out = close(h)
        assert code and "NOT COPIED" in out, out
        stays(h, out, broken)
    h.inbox(broken=None)
    code, out = close(h)
    assert not code, out
    went(h, out)


def yes_removes(h):
    """archive = yes is as if it was pressed: no card, archived although the last message is unread, and the agent removed"""
    h.runs(MINE)
    h.runs(OTHER)
    live(h)
    code, out = close(h, "yes")
    assert not code, out
    went(h, out)


def yes_in_an_answer(h):
    """Agreed to in words, the agent goes too"""
    h.runs(MINE)
    h.runs(OTHER)
    h.agent("Shall it leave your list?", {"questions": [{"state": "open"}]}, unread=True, questions=1)
    code, out = close(h)
    stays(h, out)
    code, out = close(h, "yes", "--answer", h.says("Yes, archive it."))
    assert not code, out
    went(h, out)


def removes_nothing(h):
    """archive = no, a run with no --archive or with no conversation removes no agent, also after a press"""
    approved(h)
    for code, out in (close(h, "no"), h.run("--thread", "swap", "--messages", "msg_1"), h.run("--thread", "swap")):
        assert not code, out
        stays(h, out)
    assert not h.later() and not h.marks()


def whose_agent(h):
    """An agent is the thread's when its session or its id is noted for it, also after /clear. One that only wrote there is not"""
    h.session(OLD, "swap", "before /clear\n")
    h.runs("99999999-dddd", id=OLD[:8])   # it went on in another session, which is not noted
    h.runs(MINE, id="55555555")   # its first session is not noted, the one that it has now is
    h.runs("44444444-eeee")   # it wrote into the conversation, and nothing noted it
    h.writes({"kind": "agent", "host": "claude-code", "session": "44444444-eeee"}, "A word from another agent.", {}, {"by_program": True})
    live(h)
    code, out = close(h, "yes")
    assert h.state() == "archived" and h.listed() == ["44444444"], (h.listed(), out)


def terminal_window(h):
    """An agent in a terminal window of the person is never removed"""
    h.session(OLD, "swap", "in a window\n")
    h.runs(MINE)
    h.runs(OLD, kind="interactive")
    live(h)
    code, out = close(h, "yes")
    assert not code and h.state() == "archived" and h.listed() == ["33333333"] and h.removals() == [["rm", "11111111"]], (h.listed(), h.removals(), out)


def two_threads(h):
    """An agent that worked on two threads stays until both are archived, and then goes"""
    h.noted(MINE, "swap", "other")
    h.session(OLD, "swap", "only of this one\n")
    h.runs(MINE)
    h.runs(OLD)
    h.other_thread()
    live(h)
    code, out = close(h, "yes", running=OLD)
    assert h.state() == "archived" and h.listed() == ["11111111"], (h.listed(), out)
    code, out = h.run("--thread", "other", "--messages", "msg_2", "--archive", "yes", CLAUDE_CODE_SESSION_ID=MINE)
    assert not code and h.listed() == [], (h.listed(), out)


def two_threads_after_clear(h):
    """Also when the agent went on to the second thread after /clear, under another session with the same id"""
    h.session(OLD, "other", "the first thread of this agent\n")
    h.session("66666666-ffff", "swap", "of this one only\n")
    h.runs(MINE, id=OLD[:8])
    h.runs("66666666-ffff")
    h.other_thread(session=OLD)
    live(h)
    code, out = close(h, "yes", running="66666666-ffff")
    assert h.state() == "archived" and h.listed() == ["33333333"], (h.listed(), out)


def other_without_conversation(h):
    """A thread of which no archived conversation is known is not archived: the agent that also worked on it stays"""
    h.noted(MINE, "swap", "other")
    h.session(OLD, "swap", "only of this one\n")
    h.runs(MINE)
    h.runs(OLD)
    live(h)
    code, out = close(h, "yes", running=OLD)
    assert h.state() == "archived" and h.listed() == ["11111111"], (h.listed(), out)


def running_last(h):
    """The agent that runs it is removed after the others"""
    for running, others in ((MINE, OLD), (OLD, MINE)):
        h.inbox(state="quiet")
        h.session(OLD, "swap", "the second agent of this thread\n")
        h.session("77777777-aaaa", "swap", "the third one\n")
        (h.at / "claude.json").write_text("[]")
        (h.at / "claude.removed").unlink(missing_ok=True)
        for session in (MINE, OLD, "77777777-aaaa"):
            h.runs(session)
        code, out = close(h, "yes", running=running)
        gone = [x["id"] for x in h.lines("claude.removed")]
        assert not code and len(gone) == 3 and gone[-1] == running[:8], (gone, out)


def removal_refused(h):
    """An agent with unsaved work stays, the thread is archived all the same, and the person is told why. Also when the list cannot be read"""
    reason = "it has 2 files with changes that are not saved"
    h.session(OLD, "swap", "the second agent of this thread\n")
    h.runs(OLD, unsaved=reason)
    approved(h)
    code, out = close(h)
    told = json.dumps(json.loads((h.at / "inbox.json").read_text()).get("sent", []))
    assert h.state() == "archived" and h.listed() == ["22222222", "33333333"] and reason in told and reason in out and "Traceback" not in out, (h.listed(), told, out)
    h.inbox(state="quiet")
    (h.at / "claude-down").touch()
    code, out = close(h)
    told = out + json.dumps(json.loads((h.at / "inbox.json").read_text()).get("sent", []))
    assert h.state() == "archived" and "cannot be read" in told and "Traceback" not in out, out


def ends_with_its_agent(h):
    """`claude rm` of the agent that runs this ends it with all that it started. The removal is done all the same"""
    approved(h)
    (h.at / "claude-kills").write_text(f"11111111 {os.getpid()}")
    _, out = close(h)
    for _ in range(100):
        if h.listed() == ["22222222"]:
            break
        time.sleep(0.1)
    went(h, out)


def removes(h):
    """agent.py takes one off the list with `claude rm` and no more, and gives back why it was refused"""
    h.runs(MINE)
    h.runs(OTHER, unsaved="it has changes that are not saved")
    code = "import json, sys\nsys.path.insert(0, sys.argv[1])\nimport agent\nprint(json.dumps(agent.of().remove(sys.argv[2])))"
    env = {"HOME": str(h.at), "PATH": f"{h.at / 'bin'}:{os.environ['PATH']}"}
    def remove(id):
        done = subprocess.run([sys.executable, "-B", "-c", code, PROGRAMS, id], cwd=h.project, env=env, capture_output=True, text=True, timeout=60)
        assert not done.returncode, done.stderr
        return json.loads(done.stdout)
    why = remove("11111111")
    assert not why and h.listed() == ["22222222"], (why, h.listed())
    why = remove("22222222")
    assert why and "changes that are not saved" in why and h.listed() == ["22222222"], (why, h.listed())
    assert h.removals() == [["rm", "11111111"], ["rm", "22222222"]], h.removals()


def typed_with_the_press(h):
    """Words that the person typed along with the press are words of theirs: when no agent got them, they are shown, and the thread stays"""
    h.runs(MINE)
    h.runs(OTHER)
    press(h, card(h), new={})
    messages = h.messages()
    messages[-1]["body"] = messages[-1]["body"].replace("question.\n\n", "question.\n\nBut check the phone first\n\n")
    h.inbox(messages=messages)
    live(h)
    code, out = close(h)
    assert "| But check the phone first" in out, out
    stays(h, out, "typed")


def press_as_a_row(h):
    """The row of a part stays while it is unread, and no agent is removed for it"""
    approved(h)
    code, out = close(h, "yes", "--row")
    stays(h, out, "unread row")
    h.inbox(unread=False)
    out = h.later()
    assert h.state() == "archived" and h.listed() == ["11111111", "22222222"] and not h.removals(), (h.state(), h.listed(), out)


def agent_at_work_stays(h):
    """An agent of the thread that works is not removed under its hands. A later run takes it off"""
    h.session(OLD, "swap", "the second agent of this thread\n")
    h.runs(MINE)
    h.runs(OLD, status="busy")
    live(h)
    code, out = close(h, "yes")
    assert not code and h.listed() == ["33333333"] and "at work" in out, (h.listed(), out)
    (h.at / "claude.json").write_text("[]")
    h.runs(OLD)
    h.later()
    assert h.listed() == [], h.listed()


def agent_with_a_timer_stays(h):
    """An agent that rests with a timer of its own is not removed, and its merged thread is left to it"""
    h.session(OLD, "swap", "the second agent of this thread\n")
    h.runs(MINE)
    h.runs(OLD)
    note = h.at / ".claude/jobs/33333333/state.json"
    note.write_text(json.dumps({"respawnFlags": [], "inFlight": {"tasks": 0, "kinds": ["session_cron"]}}))
    h.journal()
    h.pulls(laundry="MERGED")
    out = h.later()
    assert not told(h), out
    live(h)
    code, out = close(h, "yes")
    assert not code and h.listed() == ["33333333"] and "at work" in out, (h.listed(), out)


def merged_and_a_new_card(h):
    """A card that comes after the wake asks anew: without a press the thread stays"""
    merged_and_left(h)
    h.later()
    h.agent("I found more to do, and did it.")
    card(h)
    live(h)
    code, out = close(h)
    stays(h, out, "the new card is not pressed")


def shared_stays_when_unknown(h):
    """While the Inbox cannot say whether the other conversation of an agent is archived, the agent stays"""
    h.noted(MINE, "swap", "other")
    h.runs(MINE)
    h.other_thread(state="archived")
    h.inbox(broken="msg_2")
    live(h)
    code, out = close(h, "yes")
    assert h.state() == "archived" and h.listed() == ["11111111"], (h.listed(), out)


def a_part_that_keeps(h):
    """A part whose own conversation they pinned keeps it, and its agent. While something of a part cannot be copied, the whole
    work stays"""
    for keeps in ("a pin", "a copy"):
        h.inbox(state="quiet")
        shutil.rmtree(h.at / ".towpath/to-archive", ignore_errors=True)
        h.other_thread(session=OTHER)
        d = json.loads((h.at / "inbox.json").read_text())["others"]
        h.inbox(others={"msg_2": d["msg_2"] | {"pinned": keeps == "a pin"}})
        part = h.thread.with_name("other")
        (h.thread / "parts.json").write_text(json.dumps({"parts": {"1": {"folder": str(part), "inbox": "msg_2"}}}))
        (h.at / "claude.json").write_text("[]")
        h.runs(MINE)
        h.runs(OTHER)
        (h.claude / f"{OTHER}.jsonl").chmod(0 if keeps == "a copy" else 0o600)
        live(h)
        code, out = close(h, "yes")
        other = json.loads((h.at / "inbox.json").read_text())["others"]["msg_2"]["state"]
        (h.claude / f"{OTHER}.jsonl").chmod(0o600)
        main, stay = ("archived", ["22222222"]) if keeps == "a pin" else ("quiet", ["11111111", "22222222"])
        assert h.state() == main and other == "quiet" and h.listed() == stay, (keeps, h.state(), other, h.listed(), out)


def a_read_row(h):
    """The row of a part that is read goes, and no agent with it"""
    approved(h)
    h.inbox(unread=False)
    code, out = close(h, "yes", "--row")
    assert not code and h.state() == "archived" and h.listed() == ["11111111", "22222222"] and not h.removals(), (h.state(), h.listed(), out)


def a_note_from_before_the_card(h):
    """What an earlier Towpath noted as waiting names no agent, and none is removed for it"""
    h.runs(MINE)
    note = {"conversation": "msg_1", "thread": str(h.thread), "archive": "yes", "told": "m4"}
    (h.at / ".towpath/to-archive").mkdir(parents=True)
    (h.at / ".towpath/to-archive/msg_1.json").write_text(json.dumps(note))
    out = h.later()
    assert h.state() == "archived" and h.listed() == ["11111111"] and not h.removals(), (h.state(), h.listed(), out)


# ---- the late cases: a press days later, work that is not done, a merge by hand, words in an archived thread

def told(h):
    """What a program wrote to an agent: the session, the key and the words of each"""
    return json.loads((h.at / "inbox.json").read_text()).get("told", [])


def woke(h, out, thread="swap", conversation="msg_1", session=MINE):
    """Whether the agent of this thread was told to finish it, and the running agent hears of it"""
    return thread in out and any(to == session and thread in words and conversation in words for to, _, words in told(h))


def forget(h):
    """As if nothing had been done about a merged thread yet"""
    shutil.rmtree(h.at / ".towpath/merged", ignore_errors=True)
    h.inbox(told=[])


def respawns(h):
    return [words for words in h.lines("claude.calls") if words[:1] == ["respawn"]]


def another_ends(h):
    """Another thread ends"""
    code, out = h.run("--thread", "other")
    assert not code, out
    return out


def waits_for_the_press(h):
    """The thread is ended with its card not pressed, and the person has read all of it since"""
    h.runs(MINE)
    h.runs(OTHER)
    on = card(h)
    live(h)
    code, out = close(h)
    stays(h, out, "not pressed")
    h.inbox(unread=False)
    return on


def pressed_days_later(h):
    """With no press nothing goes, however many threads start and end. A press days later still works, also when the agent is stopped"""
    for notices, status in ((h.later, "idle"), (lambda: another_ends(h), None)):
        h.inbox(state="quiet", messages=h.messages()[:4], questions=0)
        (h.at / "claude.json").write_text("[]")
        (h.at / "claude.calls").unlink(missing_ok=True)
        on = waits_for_the_press(h)
        (h.at / "claude.json").write_text("[]")
        h.runs(MINE, status=status)   # days later it rests, or is stopped
        h.runs(OTHER)
        for _ in range(3):
            stays(h, notices(), "not pressed yet")
        press(h, on, new={})
        out = notices()
        went(h, out, status)
        assert h.removals() == [["rm", "11111111"]] and "|" not in h.later(), (h.removals(), out)


def kept_days_later(h):
    """"Keep" days later: thread and agent stay, and nobody asks again, also not once the pull request is merged and its
    agent is woken to finish it"""
    h.journal()
    h.pulls(laundry="OPEN")
    press(h, waits_for_the_press(h), "Keep")
    h.pulls(laundry="MERGED")
    for out in (h.later(), another_ends(h), h.later()):
        stays(h, out, "kept")
        assert "card" not in out.lower() and not h.marks(), (h.marks(), out)
    assert len(told(h)) == 1, told(h)


def work_not_done(h):
    """While the pull request waits, or is closed without a merge, or the work failed after it, a press archives and removes nothing"""
    h.remote()
    h.runs(MINE)
    h.runs(OTHER)
    press(h, card(h))   # the card of the agent of the thread, which did not end it
    h.agent("The deploy failed. I leave the thread open.", unread=True)
    for pull, now in (("OPEN", "Ship: wait for the merge"), ("CLOSED", "Ship: it was closed, ask why"), ("MERGED", "Ship: the deploy failed, put it right")):
        for status in ("idle", "busy", None):
            (h.at / "claude.json").write_text("[]")
            h.runs(MINE, status=status)
            h.runs(OTHER)
            h.journal(now=now)
            h.pulls(laundry=pull)
            for out in (h.later(), another_ends(h)):
                stays(h, out, (pull, status))
    calls = h.at / "calls"   # there is none when the Inbox was never asked
    assert not calls.exists() or "threads archive" not in calls.read_text(), "it was archived"


def merged_and_left(h, status=None):
    """The agent of the thread is stopped or rests, another one works, and the pull request is merged"""
    h.runs(MINE, status=status)
    h.runs(OTHER, status="busy")
    h.journal()
    h.pulls(laundry="MERGED")


def merged_by_hand(h):
    """The person merged by hand and the agent is stopped: the next thread that starts wakes it to finish. When it closes the
    thread, the merge is the yes: it is archived and the agent is gone, with no card and no press"""
    merged_and_left(h)
    h.pulls(laundry="OPEN")
    out = h.later()
    assert not told(h) and not respawns(h), "not merged yet: " + out
    h.pulls(laundry="MERGED")
    out = h.later()
    assert woke(h, out), (out, told(h))
    words = told(h)[0][2]
    assert "--archive ask" in words and "no card" in words and str(h.thread) in words, words
    assert respawns(h) == [["respawn", "11111111"]], h.lines("claude.calls")
    stays(h, out, "not finished yet")
    for out in (h.later(), another_ends(h)):
        stays(h, out, "it is at the work")
    assert len(told(h)) == 1 and len(respawns(h)) == 1, "told twice"
    live(h)
    code, out = close(h)
    went(h, out, "their merge is the yes")
    assert h.removals() == [["rm", "11111111"]], h.removals()


def merged_with_a_card(h):
    """A card that was never pressed does not hold the thread after a merge, and "Keep" that they pressed still does"""
    for choice in (None, "Archive and close", "Keep"):
        h.inbox(state="quiet", messages=h.messages()[:4], questions=0, unread=False)
        (h.at / "claude.json").write_text("[]")
        (h.at / "claude.removed").unlink(missing_ok=True)
        (h.at / "claude.calls").unlink(missing_ok=True)
        forget(h)
        merged_and_left(h, "idle")
        on = card(h)
        if choice:
            press(h, on, choice)
        out = h.later()
        assert woke(h, out) and not respawns(h), (choice, out)
        stays(h, out, (choice, "not finished yet"))
        live(h)
        code, out = close(h)
        assert not code, out
        if choice == "Keep":
            stays(h, out, "they chose Keep")
        else:
            went(h, out, choice)


def merged_and_something_open(h):
    """A question or a file that waits for their yes keeps a merged thread, until it is taken back or answered"""
    merged_and_left(h)
    h.inbox(questions=1)
    out = h.later()
    assert woke(h, out), out
    live(h)
    code, out = close(h)
    stays(h, out, "a question is open")
    h.inbox(questions=0, unread=False)
    out = h.later()
    went(h, out, "nothing is open any more")


def merged_and_words_of_theirs(h):
    """What they wrote and no agent read is shown first. Their merge stands, so the printed command ends the thread"""
    merged_and_left(h)
    h.says("The page is white.")
    h.later()
    live(h)
    code, out = close(h)
    assert "| The page is white." in out and "merged" in out, out
    stays(h, out, "their words")
    code, out = h.run(*commands(out)[0], CLAUDE_CODE_SESSION_ID=MINE)
    went(h, out, "read")


def merged_and_taken_out_again(h):
    """The merge was the yes to that one end. Taken out of the archive, the thread needs a new one"""
    merged_and_left(h)
    h.later()
    live(h)
    close(h)
    assert h.state() == "archived"
    h.inbox(state="quiet", unread=False, told=[])
    h.runs(MINE)
    out = h.later()
    assert not told(h), "woken again: " + out
    code, out = close(h)
    assert not code and h.state() == "quiet", out


def merged_and_settings(h):
    """With `archive = "yes"` the agent is woken too, and with "no" nobody is"""
    merged_and_left(h)
    (h.thread / "thread.toml").write_text('archive = "no"\n')
    out = h.later()
    assert not told(h) and not respawns(h), out
    (h.thread / "thread.toml").write_text('archive = "yes"\n')
    out = h.later()
    assert woke(h, out) and "--archive yes" in told(h)[0][2], (out, told(h))


def merged_and_its_agent_is_gone(h):
    """With no agent left to wake, or one in a window of theirs, the running agent tells the person, once"""
    for kind in (None, "interactive"):
        (h.at / "claude.json").write_text("[]")
        forget(h)
        if kind:
            h.runs(MINE, kind=kind)
        h.runs(OTHER)
        h.journal()
        h.pulls(laundry="MERGED")
        out = another_ends(h)
        assert "swap" in out and "/towpath-ship swap" in out and not told(h) and not respawns(h), (kind, out)
        assert h.state() == "quiet" and not h.removals(), (h.state(), out)
        assert "swap" not in h.later(), "told twice"


def merged_and_two_agents(h):
    """Of two agents of a thread, the one that wrote in its conversation last is woken"""
    h.session(OLD, "swap", "the second agent of this thread\n")
    h.writes({"kind": "agent", "host": "claude-code", "session": OLD}, "I take this thread over.", {}, {})
    h.runs(OLD, status=None)
    merged_and_left(h)
    out = h.later()
    assert woke(h, out, session=OLD) and len(told(h)) == 1 and respawns(h) == [["respawn", "33333333"]], (out, told(h))


def merged_and_the_inbox_fails(h):
    """When the words cannot be written, the next run writes them"""
    merged_and_left(h)
    h.inbox(broken="message")
    out = h.later()
    assert not told(h) and not respawns(h) and "swap" in out, out
    h.inbox(broken=None)
    out = h.later()
    assert woke(h, out), out


def merged_and_told_to_stop(h):
    """What they write after the wake, also when an agent has read it, is shown at the close, and the thread stays until an
    agent says that it needs nothing"""
    merged_and_left(h)
    h.later()
    h.says("Do not archive this one.", {"read_by_agent": {"session": MINE}})
    live(h)
    code, out = close(h)
    assert "| Do not archive this one." in out and "does not ask that the conversation stays" in out, out
    stays(h, out, "their words")
    for out in (h.later(), another_ends(h)):
        stays(h, out, "nobody said that it needs nothing")


def merged_and_skips_checks(h):
    """An agent that skips every permission check, or of which nobody knows, is not started and not written to"""
    for flags in (["--dangerously-skip-permissions"], ["--permission-mode", "bypassPermissions"], None):
        (h.at / "claude.json").write_text("[]")
        forget(h)
        merged_and_left(h)
        h.job("11111111", *(flags or []))
        if flags is None:
            (h.at / ".claude/jobs/11111111/state.json").unlink()
        out = h.later()
        assert "claude attach 11111111" in out and not told(h) and not respawns(h), (flags, out)


def noticed_at_an_end(h):
    """The merge by hand is noticed also when another thread ends"""
    h.runs(MINE, status=None)
    h.runs(OTHER)
    h.journal()
    h.pulls(laundry="MERGED")
    out = another_ends(h)
    assert woke(h, out), out
    assert h.state() == "quiet" and not h.removals(), (h.state(), out)


def pull_request_forms(h):
    """The journal names the pull request by its number alone, with #, or with its repo"""
    h.remote()
    h.runs(MINE)
    for form in ("1", "#1", "house/laundry#1", "1, a draft"):
        forget(h)
        h.journal(pull=form)
        h.pulls(laundry="OPEN")
        out = h.later()
        assert not told(h) and "Traceback" not in out, (form, out)
        h.pulls(laundry="MERGED")
        out = h.later()
        assert woke(h, out), (form, out)


def not_all_merged(h):
    """Nobody is woken while there is no pull request, one is closed without a merge, or one of two still waits"""
    h.runs(MINE)
    two = "house/laundry#1 (draft); overview: house/infra#2 (draft)"
    h.remote()
    for pull, states in (("1 and 2", {"laundry": "MERGED"}), ("house/laundry#1; infra#2", {"laundry": "MERGED", "infra": "OPEN"}),
                         ("house/laundry#1 (house/infra#2)", {"laundry": "MERGED", "infra": "OPEN"}), ("infra #1", {"laundry": "MERGED"}),
                         ("1, and infra#2 later", {"laundry": "MERGED", "infra": "OPEN"}), ("house/laundry#1, infra PR 2", {"laundry": "MERGED", "infra": "OPEN"}),
                         ("house/laundry#1 (the second is PR 2)", {"laundry": "MERGED"}), ("house/laundry#1 (and 2)", {"laundry": "MERGED"}),
                         ("house/laundry#1, the one for infra is not opened yet", {"laundry": "MERGED"}),
                         ("house/laundry#1\n  and house/infra#2", {"laundry": "MERGED", "infra": "OPEN"}),
                         ("house/laundry#1 · **Pull request (infra):** house/infra#2", {"laundry": "MERGED", "infra": "OPEN"})):
        h.journal(pull=pull)
        h.pulls(**states)
        out = h.later()
        assert not told(h) and "Traceback" not in out, (pull, states, out)
    for pull, states in (("none yet", {"laundry": "MERGED"}), ("see pr.md", {"laundry": "MERGED"}), ("house/laundry#1", {"laundry": "CLOSED"}),
                         (two, {"laundry": "MERGED", "infra": "OPEN"}), (two, {"laundry": "OPEN", "infra": "MERGED"}), (two, {"laundry": "MERGED", "infra": "CLOSED"})):
        h.journal(pull=pull)
        h.pulls(**states)
        out = h.later()
        assert not told(h) and "Traceback" not in out, (pull, states, out)
    h.pulls(laundry="MERGED", infra="MERGED")
    out = h.later()
    assert woke(h, out), "both are merged: " + out


def still_at_work(h):
    """While an agent of the thread works or waits for a permission, nobody is woken or told anything"""
    h.session(OLD, "swap", "the second agent of this thread\n")
    h.journal()
    h.pulls(laundry="MERGED")
    for first, second in (("busy", None), ("waiting", None), ("idle", "busy"), (None, "waiting")):
        (h.at / "claude.json").write_text("[]")
        h.runs(MINE, status=first)
        h.runs(OLD, status=second)
        out = h.later()
        assert not told(h) and "swap" not in out, (first, second, out)
    (h.at / "claude.json").write_text("[]")
    h.runs(MINE, status="idle")
    h.runs(OLD, status=None)
    out = h.later()
    assert woke(h, out), "both are quiet: " + out


def nobody_to_wake(h):
    """A closed thread, an archived one, a part of a larger work, and one with no conversation are left alone"""
    h.runs(MINE)
    h.pulls(laundry="MERGED")

    def silent(why):
        out = h.later()
        assert not told(h) and "swap" not in out and "Traceback" not in out and not h.removals(), (why, out)

    h.journal(closed=True)
    silent("closed, as the threads from before")
    h.journal()
    h.inbox(state="archived")
    silent("archived by hand")
    h.inbox(state="quiet")
    h.journal(more="**Part of:** part 1 of the main thread /x. What is different\n")
    silent("a part, and the work is finished by its main agent")
    h.journal(messages="this conversation")
    silent("no Plannotator")
    h.journal()
    out = h.later()
    assert woke(h, out), "an ordinary one: " + out


def part_is_not_woken(h):
    """A thread that was there before and is a part now is left alone when its pull request is merged"""
    h.inbox(name="1. greeter: greets", messages=[{"id": "m1", "author": {"kind": "agent", "name": "An agent"}, "body": "You do a part"}])
    h.journal(messages="Plannotator Inbox, msg_12")   # the conversation from before, which parts.py left alone
    (h.thread / "part-of.md").write_text("# This thread is a part of a larger work\n\n**Part of:** part 1 of the main thread /x. What is different\n**Messages:** Plannotator Inbox, msg_1. The conversation that the journal names is the one from before\n")
    h.runs(MINE, status=None)
    h.pulls(laundry="MERGED")
    for out in (h.later(), another_ends(h)):
        assert not told(h) and not respawns(h) and "swap" not in out, out


def github_down(h):
    """When GitHub does not answer, no thread is named, and what waits is looked after all the same. Later it is noticed"""
    h.other_thread()
    h.noted(MINE, "swap", "other")
    h.runs(MINE)
    h.journal(closed=True, pull="none")
    h.journal("other", messages="Plannotator Inbox, msg_2")
    h.inbox(pinned=True)
    h.end(*YES)
    assert h.marks()
    h.inbox(pinned=False)
    h.pulls(down=True)
    out = h.later()
    assert h.state() == "archived" and not h.marks() and "Traceback" not in out and not told(h), out
    h.pulls(laundry="MERGED")
    out = h.later()
    assert woke(h, out, "other", "msg_2"), out


def ended_and_archived(h):
    """The thread is closed, its card pressed, and it is archived with its agent gone"""
    h.journal(closed=True)
    approved(h)
    code, out = close(h)
    assert not code, out
    went(h, out)


def words_in_an_archived_thread(h):
    """What the person writes into an archived thread is shown to the next thread that starts or ends, once. The thread stays archived"""
    ended_and_archived(h)
    for out in (h.later(), another_ends(h)):
        assert "|" not in out, "nothing was written since: " + out
    h.says("Wait, the page is white!")
    out = h.later()
    assert "| Wait, the page is white!" in out and "swap" in out, "their words are not shown: " + out
    assert h.state() == "archived" and h.listed() == ["22222222"] and not h.marks(), (h.state(), h.listed(), out)
    for out in (h.later(), another_ends(h)):
        assert "the page is white" not in out, "told twice: " + out
    h.says("The heading too.")
    h.says("", {"files": ["white-page.png"]})
    out = another_ends(h)
    assert "| The heading too." in out and "white-page.png" in out and "the page is white" not in out, out
    out = h.later()
    assert "The heading" not in out and "white-page" not in out and h.state() == "archived", out


def archived_by_hand(h):
    """Also in a thread that the person archived by their own hand, while its card waited or long after its end"""
    on = waits_for_the_press(h)
    h.journal(closed=True)
    h.says("Not now. The page is white.")
    h.inbox(state="archived", questions=0)
    out = h.later()
    assert "| Not now. The page is white." in out and "swap" in out and h.state() == "archived", (on, out)
    assert h.listed() == ["11111111", "22222222"] and "the page is white" not in h.later().lower(), out
    h.says("One more thing: the heading.")
    out = h.later()
    assert "| One more thing: the heading." in out and "The page is white" not in out, out


def not_words_of_theirs(h):
    """In an archived thread, what an agent has answered, a press on the card and words of another agent are not shown"""
    h.journal(closed=True)
    on, other = card(h), card(h)
    h.agent("The thread is closed.")
    code, out = h.end(*YES, "--answer", h.says("Thanks, archive it.", GOT, questions=0))
    assert not code and h.state() == "archived", out
    assert "|" not in h.later(), "what was answered at the end is shown again"
    press(h, on, "Keep", new={})
    press(h, other, "Archive and close", new={})
    h.writes({"kind": "agent"}, "From the lead: nothing to do.", {}, {"by_program": True})
    h.says("Which day was it?", GOT)
    h.agent("Tuesday.")
    out = h.later()
    assert "|" not in out and h.state() == "archived", out
    h.says("And the page is white.")
    out = h.later()
    assert [line.strip() for line in out.splitlines() if line.strip().startswith("|")] == ["| And the page is white."], out


def only_towpath_threads(h):
    """Only the conversation of a Towpath thread is looked at, and its words are shown once, also when a part of it names it too"""
    h.journal(closed=True)
    h.journal("other", closed=True, messages="in the main thread, msg_1, which is not yours: never archive it", more="**Part of:** part 1 of the main thread /x. What is different\n")
    h.inbox(state="archived", others={"msg_2": {"name": "a chat", "state": "archived", "messages": [{"id": "o1", "author": {"kind": "person"}, "body": "Of no thread of Towpath"}]}})
    h.says("The page is white.")
    said = h.later() + h.later() + another_ends(h)
    assert said.count("| The page is white.") == 1, said
    assert "Of no thread of Towpath" not in said, said


def words_are_not_lost(h):
    """While the Inbox does not answer, nothing is said to be shown that was not. A deleted conversation breaks nothing"""
    ended_and_archived(h)
    for n, broken in enumerate(("show", "read_thread", "list")):
        h.says(f"Words number {n}.")
        h.inbox(broken=broken)
        first = h.later()
        h.inbox(broken=None)
        said = first + h.later() + h.later()
        assert said.count(f"| Words number {n}.") == 1 and "Traceback" not in said, (broken, said)
    (h.at / "bin/plannotator").write_text("#!/bin/sh\necho thread_not_found >&2; exit 1\n")
    assert "Traceback" not in h.later()


def old_words_are_left(h):
    """What was written long before anything looked at archived conversations is left there: those threads are over"""
    h.journal(closed=True)
    h.inbox(state="archived")
    h.says("Are you done? Then archive this thread", {"created_at": "2026-01-02T10:00:00.000Z"})
    assert "|" not in h.later() + h.later(), "words from before are shown"
    h.says("The page is white.")
    out = h.later()
    assert "| The page is white." in out and "Are you done" not in out, out


# ---- what Verify found

def pressed_with(h, **answer):
    """The card is pressed, and the answer says more than which choice"""
    h.runs(MINE)
    h.runs(OTHER)
    on = card(h)
    live(h)
    reply = press(h, on, new={})
    messages = h.messages()
    question = next(m for m in messages if m["id"] == on)["questions"][0]
    question["answer"] |= answer
    words = answer.get("note") or answer.get("other")
    next(m for m in messages if m["id"] == question["sent_reply_id"])["body"] += f"\nNote: {words}" if "note" in answer else f"\nAnswer: Other: {words}"
    h.inbox(messages=messages)


def note_on_the_card(h):
    """A note on the card, or words in place of a choice, are words of the person: they are shown, and the thread stays"""
    for answer in ({"note": "Fix the heading first"}, {"selected": [], "other": "Fix the heading first"}):
        h.inbox(state="quiet", messages=h.messages()[:4], questions=0)
        (h.at / "claude.json").write_text("[]")
        pressed_with(h, **answer)
        code, out = close(h)
        assert not code and "Fix the heading first" in out, (answer, out)
        stays(h, out, answer)


def thanks_after_the_press(h):
    """What they wrote after the press and an agent has read, before its last message, is shown at the close. The printed
    command then ends the thread"""
    h.runs(MINE)
    h.runs(OTHER)
    press(h, card(h))
    h.says("Thanks!", {"read_by_agent": {"session": MINE}})
    live(h)
    code, out = close(h)
    assert "| Thanks!" in out and commands(out), out
    stays(h, out, "not judged yet")
    code, out = h.run(*commands(out)[0], CLAUDE_CODE_SESSION_ID=MINE)
    assert not code, out
    went(h, out, "it needed nothing")


def words_after_the_press(h):
    """What they write after the press takes it back, also when an agent has answered it: nothing goes by itself after that"""
    h.runs(MINE)
    h.runs(OTHER)
    on = card(h)
    live(h)
    code, out = close(h)
    press(h, on)
    h.says("The heading is wrong, fix it", GOT)
    h.agent("I look into it now.")
    h.inbox(unread=False)
    for out in (h.later(), h.later()):
        stays(h, out, "they wrote after the press")


def something_unsent(h):
    """While words are typed and not sent, or a comment is not sent, the thread stays"""
    h.runs(MINE)
    h.runs(OTHER)
    data = h.at / ".plannotator/inbox"
    draft, log = data / "reply-drafts/msg_1.json", data / "projects/laundry-1/annotations.jsonl"
    comment = {"id": "c1", "thread_id": "msg_1", "removed_at": None, "sent_reply_id": None}
    line = lambda **more: json.dumps({"v": 1, "kind": "annotation", "id": "c1", "record": comment | more}) + "\n"
    press(h, card(h))
    live(h)
    for file, text in ((draft, "{}"), (log, line())):
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)
        h.inbox(state="quiet")
        code, out = close(h)
        stays(h, out, file.name)
        file.unlink()
    log.write_text(line() + line(sent_reply_id="m9"))
    out = h.later()
    assert h.state() == "archived", ("all of it is sent", out)


def not_the_agent_that_starts(h):
    """A thread starting never removes the agent that runs it. Another run does it later"""
    on = waits_for_the_press(h)
    press(h, on)
    code, out = h.run("--waiting", CLAUDE_CODE_SESSION_ID=MINE)
    assert not code and h.state() == "archived" and h.listed() == ["11111111", "22222222"], (h.listed(), out)
    out = h.later()
    assert h.listed() == ["22222222"], (h.listed(), out)


def nothing_is_lost_with_the_agent(h):
    """A run that takes its own agent away keeps what it would have to tell for the next one"""
    h.other_thread()
    h.journal("other", closed=True, messages="Plannotator Inbox, msg_2")
    d = json.loads((h.at / "inbox.json").read_text())
    d["others"]["msg_2"] |= {"state": "archived"}
    d["others"]["msg_2"]["messages"].append({"id": "o2", "author": {"kind": "person"}, "body": "The page is white", "created_at": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())})
    h.inbox(others=d["others"])
    approved(h)
    code, out = close(h)
    went(h, out)
    assert "The page is white" not in out, "said to an agent that is going: " + out
    out = h.later()
    assert "| The page is white" in out, out


def yes_in_words_with_the_card_open(h):
    """A yes in words counts while the card stands open before the last message"""
    h.runs(MINE)
    card(h)
    live(h)
    code, out = close(h)
    yes = h.says("Yes, archive it", GOT, questions=1)
    code, out = close(h, "yes", "--answer", yes)
    assert not code and h.state() == "archived", out


def gone_is_no_refusal(h):
    """When another run removed the agent meanwhile, the person is told nothing"""
    h.runs(MINE)
    approved(h)
    (h.at / "claude-gone").write_text("11111111")
    code, out = close(h)
    assert "stays on the list" not in out and "sent" not in json.loads((h.at / "inbox.json").read_text()), out


def late_with_a_failed_copy(h):
    """A press that comes late archives nothing while a copy fails"""
    on = waits_for_the_press(h)
    press(h, on)
    main = h.claude / f"{MINE}.jsonl"
    main.chmod(0)
    out = h.later()
    stays(h, out, "the copy failed")
    main.chmod(0o600)


def the_first_look_stays(h):
    """From when on words count is noted once, and not at each run"""
    h.journal(closed=True)
    h.later()
    since = (h.at / ".towpath/after-the-end/since.json").read_text()
    time.sleep(1.1)
    h.later()
    assert (h.at / ".towpath/after-the-end/since.json").read_text() == since


FOUND = [note_on_the_card, words_after_the_press, something_unsent, not_the_agent_that_starts, nothing_is_lost_with_the_agent, yes_in_words_with_the_card_open, thanks_after_the_press, gone_is_no_refusal, late_with_a_failed_copy, the_first_look_stays]


KEPT = [agent_at_work_stays, agent_with_a_timer_stays, shared_stays_when_unknown, a_part_that_keeps, a_read_row, a_note_from_before_the_card]


LATE = [*FOUND, *KEPT, old_words_are_left, pressed_days_later, kept_days_later, work_not_done, merged_by_hand, merged_with_a_card, merged_and_something_open, merged_and_words_of_theirs, merged_and_taken_out_again, merged_and_settings, merged_and_its_agent_is_gone, merged_and_two_agents, merged_and_the_inbox_fails, merged_and_told_to_stop, merged_and_a_new_card, merged_and_skips_checks, noticed_at_an_end, pull_request_forms, not_all_merged, still_at_work, nobody_to_wake, part_is_not_woken, github_down, words_in_an_archived_thread, archived_by_hand, not_words_of_theirs, only_towpath_threads, words_are_not_lost]


def uncertain_before_merged(h):
    """A quiet thread whose journal says that its pull request is not there yet hides none that is merged and stands after it"""
    merged_and_left(h)
    h.other_thread()
    h.journal()
    h.thread.with_name("other").rename(h.thread.with_name("a-first-one"))
    h.journal("a-first-one", pull="none yet", messages="Plannotator Inbox, msg_2", now="Build")
    out = h.later()
    assert woke(h, out), (out, told(h))


CHECKS = [uncertain_before_merged, agy_helpers, agy_alone, agy_no_claude, agy_runs_it, both_programs, agy_wrote_only, agy_other_name, agy_wrong_one, agy_grown, agy_failed, agy_after_the_end, *AGY_AGENTS, typed_with_the_press, press_as_a_row, card_pressed, press_nobody_got, card_keep, card_open, newest_card, not_the_card, pressed_and_written, pressed_and_held, pressed_and_pinned, pressed_not_copied, yes_removes, yes_in_an_answer, removes_nothing, whose_agent, terminal_window, two_threads, two_threads_after_clear, other_without_conversation, running_last, removal_refused, ends_with_its_agent, removes, in_the_main_thread, of_an_agent, yes_in_words, still_waits, without, of_a_part, files, at_once, asked, answered_late, set_aside, unread, written, written_later, crossed, leave_it, still_there, strange_words, changed, cut_short, old_mark, deleted, failed, running, no_space, no_mark, inbox_fails, no_inbox, grown, not_noted, wrong_one, values, two_folders, *LATE]


def judge(check, top):
    originals = lambda h: {p: p.read_bytes() for p in (h.at / ".claude").rglob("*") if p.is_file() and OTHER in str(p)}
    try:
        home = Home(top / check.__name__)
        before = originals(home)
        check(home)
        assert check in (grown, agy_no_claude) or before == originals(home), "a file of another thread changed"
        assert all(len(words) == 2 for words in home.removals()), f"claude rm with more than the id: {home.removals()}"
    except Exception as e:  # noqa: BLE001  a failed check must not stop the others
        return f"FAIL {check.__name__}: {check.__doc__}\n     {type(e).__name__}: {str(e)[:900]}"


with tempfile.TemporaryDirectory() as temp, ThreadPoolExecutor(8) as pool:
    wrong = [w for w in pool.map(lambda c: judge(c, Path(temp).resolve()), CHECKS) if w]
print("\n".join(wrong) or f"All right: {len(CHECKS)} ends of a thread. What could be copied was, what could not was named, and no conversation left the list too early")
sys.exit(bool(wrong))
