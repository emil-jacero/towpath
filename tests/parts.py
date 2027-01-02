#!/usr/bin/env python3
"""Tries the list of the parts, as the agent of a main thread uses it.   python3 tests/parts.py [name of a job ...]

`WAIT=4` before it makes each wait four times as long, for a computer that is busy with other work. The quiet time of the watcher
grows with it: when one round takes longer than that, the watcher believes that the computer slept, and never says a word.

The jobs `agy_...` try the parts that agy does, with stand-ins for agy and for systemd.

Every call runs in a throwaway home folder, with a stand-in for Plannotator. It keeps the checklist that it is given, and
its agents do nothing. What it answers was copied from Plannotator 0.29.51 on 2026-12-23. After each call the checklist is
held against the list. A stand-in for Claude Code 2.1.358 keeps the sessions that Towpath starts itself.

Most jobs go the way of the works that began before that, because the Inbox starts their agents. `own=True` is the new way.
"""
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/parts.py"
WAIT = float(os.environ.get("WAIT", 1))
WATCH = " ".join(f"{seconds * WAIT:g}" for seconds in (0.1, 0.5, 2))   # the watcher looks, calls an agent quiet, and waits for one that it woke
sys.path.insert(0, str(PROGRAM.parent))
import parts as program  # noqa: E402
import real_lines  # noqa: E402

STAND_IN = r"""#!/usr/bin/env python3
import fcntl, json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[2:]
if (home / "down").exists():
    sys.exit("no_inbox: Plannotator is not running")
lock = open(home / "inbox.lock", "w")
fcntl.flock(lock, fcntl.LOCK_EX)
file, me = home / "inbox.json", os.environ.get("PLANNOTATOR_SESSION_TAG", "").rpartition(":")[2] or os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "")
now = {"agents": {}, "said": [], "members": {}, "swarm": False, "open": {}} | (json.loads(file.read_text()) if file.exists() else {})
option = lambda name: a[a.index(name) + 1] if name in a else None
stop = sys.exit
def answer(what):
    fresh = home / "inbox.new"
    fresh.write_text(json.dumps(now, indent=1))
    fresh.replace(file)
    print(json.dumps(what))
def awake(agent):
    agent |= {"state": "working", "run": None, "last_seen_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}
if a[:2] == ["call", "steps"]:
    if not os.environ.get("PLANNOTATOR_SESSION_TAG"):
        sys.exit("validation_error: agent_session: steps belong to an agent session")
    steps = json.loads(a[2])
    assert steps["thread_id"] == "msg_1" and len(steps["steps"]) <= 12, steps
    assert all(len(s["step"]) <= 80 and len(s.get("note", "")) <= 80 and s["status"] in ("todo", "doing", "done", "waiting", "dropped") for s in steps["steps"]), steps
    (home / "steps.new").write_text(json.dumps(steps["steps"]))   # in one act, because the bench reads it meanwhile
    (home / "steps.new").replace(home / "steps.json")
elif a[:2] == ["threads", "show"] or a[:2] == ["call", "read_thread"] and ((json.loads(a[2]).get("thread_id") or "").startswith("msg_part") or json.loads(a[2]).get("thread_id") == "msg_1" and (home / "msg_1.json").exists()):   # what archive.py reads
    id = a[2] if a[0] == "threads" else json.loads(a[2])["thread_id"]
    kept = home / f"{id}.json"
    talk = {"state": "quiet", "unread": False, "extra": []} | (json.loads(kept.read_text()) if kept.exists() else {})
    said = [{"id": id, "author": {"kind": "agent"}, "body": "You do a part"}, *talk["extra"]]
    if a[0] == "threads" and id != "msg_1":   # the window shows the words of another agent as those of the person
        said = [m | {"author": {"kind": "person"}} for m in said]
    answer({"thread": {"id": id, "name": "x", "project": "x", "state": talk["state"], "unread": talk["unread"], "action_items": 0, "picked": 0, "questions": talk.get("questions", 0), "messages": said}, "messages": said, "total": len(said)})
elif a[:2] == ["threads", "archive"]:
    kept = home / f"{a[2]}.json"
    kept.write_text(json.dumps((json.loads(kept.read_text()) if kept.exists() else {}) | {"state": "archived"}))
    answer({"ok": True})
elif a[:2] == ["files", "list"]:
    answer({"files": []})
elif a[:2] == ["call", "read_thread"]:
    answer({"thread": {"messages": [{"id": "msg_plan", "author": {"kind": "agent"}, "body": "The plan of the whole, for your yes"}, {"id": "msg_yes", "author": {"kind": "person"}, "body": "Approved.", "reply_to": "msg_plan", "created_at": "2026-06-01T10:00:00.000Z" if now.get("cards") else datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")}, {"id": "msg_early", "author": {"kind": "person"}, "body": "Approved.", "reply_to": "msg_plan", "created_at": "2026-01-01T10:00:00.000Z"}, *(json.loads((home / "more").read_text()) if (home / "more").exists() else []), *now.get("cards", [])]}})
elif a[:2] == ["call", "send_message"]:
    if (home / "mute").exists():
        sys.exit("internal: not now")
    given = json.loads(a[2])
    now["said"].append({"by": me, "how": "person", **given})
    block = re.fullmatch(r":::question\n(.+?)\n\n(.+)\n\n(- \[ \] .+)\n:::", given.get("body", ""), re.S)
    if given.get("supersedes"):
        for m in now.get("cards", []):
            if m["id"] in given["supersedes"]:
                m["questions"][0]["state"] = "superseded"
    if block and block[1].startswith("May part "):   # a card of permission.py, which the job answers as the person
        q = {"prompt": block[1], "context": block[2], "choices": [{"label": l[6:].partition(" \u2014 ")[0]} for l in block[3].split("\n")],
             "recommendation": None, "state": "open", "answer": None, "picked_by": None, "sent_reply_id": None}
        card = {"id": f"msg_card{len(now.get('cards', [])) + 1}", "author": {"kind": "agent", "session": None}, "body": given["body"], "questions": [q], "attachments": [],
                "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"), "reply_to": given["reply_to"]}
        now.setdefault("cards", []).append(card)
        answer({"message_id": card["id"]})
    else:
        now["said"][-1]["id"] = id = f"msg_said{len(now['said'])}"
        answer({"ok": True, "message_id": id, "thread_id": given.get("reply_to") or id})
elif a[:2] == ["call", "resolve_message"]:
    now["open"].pop(json.loads(a[2])["message_id"])
    answer({"ok": True})
elif a[:2] == ["projects", "list"]:
    answer({"projects": [{"id": "prj_1", "name": "house", "root": str(home / "house")}]})
elif a[:2] == ["agents", "list"]:
    answer({"agents": [{k: v for k, v in x.items() if k != "session"} for x in now["agents"].values()]})   # the real one names no session either
elif a[:2] == ["agents", "show"]:
    found = [x for x in now["agents"].values() if a[2] in (x["id"], x["session"])]
    answer({"agent": {k: v for k, v in found[0].items() if k != "session"}}) if found else stop("agent_not_found: No agent " + a[2])
elif a[:2] == ["agents", "stop"]:
    now["agents"][a[2]] |= {"state": "idle", "run": "stopped"}
    answer({"ok": True})
elif a[:2] == ["agents", "message"]:   # one of agy that has stopped gets it only when something starts it
    now.setdefault("cards", []).append({"id": f"msg_word{len(now.get('cards', []))}", "author": {"kind": "agent", "name": "An agent"}, "to": {"host": "antigravity", "session": a[2]},
                                        "coordinator_note": {"kind": "tell"}, "delivery": None, "body": a[3], "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")})
    answer({"ok": True, "delivery": {"state": "waiting", "at": None}})
elif a[:2] == ["agents", "start"] and option("--thread"):
    if (home / "refuses").exists():
        stop("unknown_session: This Inbox has never seen session x: nothing was sent")
    now["said"].append({"by": me, "how": "thread", "to": option("--thread"), "text": a[2]})
    for x in now["agents"].values():
        if x["thread"]["id"] == option("--thread") and not (home / "deaf").exists() and x["state"] != "ended" and not x.get("removed"):
            awake(x)
    answer({"ok": True, "delivery": {"state": "delivered", "at": None}})
elif a[:2] == ["agents", "start"]:
    if option("--name") in now["open"].values():
        stop("thread_name_taken: An open thread has this name")
    assert option("--project") == "prj_1" and option("--key") and len(option("--name")) <= 80, a
    n = 1 + sum(x["id"] != "lch_0" for x in now["agents"].values())
    x = {"id": f"lch_{n}", "session": f"s-{n}", "name": option("--name"), "thread": {"id": f"msg_part{n}"}, "words": a[2], "agent": option("--agent"), "model": option("--model"), "blocked": None}
    awake(x)
    now["agents"][x["id"]], now["open"][x["thread"]["id"]] = x, option("--name")
    answer({"ok": True, "thread": x["thread"], "launch": {"id": x["id"], "state": "starting"}})
elif a[:2] == ["subagents", "list"]:
    print(json.dumps({"subagents": [{"state": s} for s in now.get("helpers", {}).get(a[2], [])]}))
elif a[0] == "swarm" and (home / "swarm-off").exists():
    stop("swarm_off: Swarms are off. The person switches them on in Settings, Capabilities.")
elif a[0] == "swarm" and not now["swarm"]:
    stop("not_a_swarm: Thread msg_1 is not a swarm. The person starts a swarm from New message.")
elif a[:2] == ["swarm", "join"]:
    me = option("--session") or me
    if now["members"].get(option("--as"), me) != me:
        stop("name_taken: that name is taken in this swarm: pick another with --as.")
    now["members"][option("--as")] = me
    answer({"ok": True})
elif a[:2] == ["swarm", "say"]:
    if option("--to") not in now["members"]:
        stop("member_not_found: No member is named so.")
    now["said"].append({"by": option("--session") or me, "how": "ghost", "to": option("--to"), "text": a[2]})
    answer({"ok": True})
else:
    stop(f"unknown: {a}")
"""
CLAUDE = r"""#!/usr/bin/env python3
import fcntl, json, os, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
if (home / "claude-down").exists():
    sys.exit("the list of sessions cannot be read")
lock = open(home / "claude.lock", "w")
fcntl.flock(lock, fcntl.LOCK_EX)
file = home / "claude.json"
now = json.loads(file.read_text()) if file.exists() else {}
option = lambda name: a[a.index(name) + 1] if name in a else None
if a[0] == "--bg" and (home / "claude-no-bg").exists():
    sys.exit("no session in the background now")
if a[0] == "--bg":
    id = f"c{len(now) + 1}"
    now[id] = {"id": id, "kind": "background", "sessionId": f"own-{len(now) + 1}", "name": option("--name"), "status": "busy", "state": "working", "cwd": os.getcwd(), "words": a[-1], "mode": option("--permission-mode"),
               "model": option("--model"), "effort": option("--effort"), "settings": option("--settings"), "env": sorted(os.environ), "times": 1}
    print(f"backgrounded \u00b7 {id} \u00b7 {option('--name')}\n  claude agents             list sessions\n  claude stop {id}      stop this session")
elif a[0] == "agents":
    assert a == ["agents", "--json", "--all"], a
    print(json.dumps([{k: v for k, v in x.items() if k in ("id", "kind", "sessionId", "name", "status", "state", "cwd") and v is not None} for x in now.values()]))
elif a[0] in ("stop", "respawn"):
    if a[1] not in now:
        sys.exit(f"No job matching '{a[1]}'")
    now[a[1]] |= {"status": None, "state": "stopped"} if a[0] == "stop" else {"status": "idle", "state": "working", "times": now[a[1]]["times"] + 1}
elif a[0] == "rm":
    assert len(a) == 2, a
    if a[1] not in now or now[a[1]]["kind"] != "background":
        sys.exit(f"No job matching '{a[1]}'")
    if now[a[1]].get("unsaved"):
        sys.exit(now[a[1]]["unsaved"])
    with open(home / "claude.removed", "a") as f:   # whether its session was copied by the moment of the removal
        f.write(json.dumps({"id": a[1], "copied": any(home.glob(f".towpath/threads/*/*/saved/{now[a[1]]['sessionId']}.jsonl"))}) + "\n")
    del now[a[1]]
else:
    sys.exit(f"unknown: {a}")
file.write_text(json.dumps(now, indent=1))
"""
GH = r"""#!/usr/bin/env python3
# GitHub for several repos. It merges for real, in the folder of the server, in the way that a repo has as its default.
import json, os, subprocess, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
where = (a[a.index("-R") + 1] if "-R" in a else a[2]).split("/")[-1]
if a[0] == "issue" or "visibility" in a and where == "list":   # the tracker is the repo house/list, with its issues in one file
    assert where == "list", a
    if (home / "gh-down").exists():
        sys.exit("error connecting to api.github.com")
    file = home / "issues.json"
    issues = json.loads(file.read_text()) if file.exists() else {}
    if a[0] == "repo":
        print(json.dumps({"visibility": "PUBLIC" if (home / "public").exists() else "PRIVATE"}))
    elif a[1] == "create":
        number = str(len(issues) + 7)
        issues[number] = {"title": a[a.index("--title") + 1], "body": a[a.index("--body") + 1], "state": "OPEN"}
        print(f"https://github.com/house/list/issues/{number}")
    elif a[1] == "view":
        if (home / "gh-hiccup").exists():
            left = (home / "gh-hiccup").read_text()
            (home / "gh-hiccup").write_text(left[1:]) if left[1:] else (home / "gh-hiccup").unlink()
            sys.exit("HTTP 502")
        print(json.dumps({"body": issues[a[2]]["body"]}))
    elif a[1] == "edit":
        issues[a[2]]["body"] = a[a.index("--body") + 1]
    elif a[1] == "close":
        issues[a[2]]["state"] = "CLOSED"
    file.write_text(json.dumps(issues))
    sys.exit()
far = home / f"{where}.git"
file = home / "pulls.json"
all = json.loads(file.read_text())
WHO = {f"GIT_{r}_{f}": "g@localhost" for r in ("AUTHOR", "COMMITTER") for f in ("NAME", "EMAIL")}
git = lambda *w: subprocess.run(["git", "-C", str(far), *w], check=True, capture_output=True, text=True, env=os.environ | WHO).stdout.strip()
if a[:2] == ["repo", "view"]:
    print(json.dumps({"viewerDefaultMergeMethod": all[where].get("method", "SQUASH"), "visibility": "PRIVATE"}))
    sys.exit()
if a[:2] == ["pr", "create"]:
    assert "--draft" in a, a
    all[where]["pulls"]["9"] = {"branch": a[a.index("--head") + 1], "draft": True, "body": a[a.index("--body") + 1]}
    file.write_text(json.dumps(all))
    print(f"https://github.com/house/{where}/pull/9")
    sys.exit()
pull = all[where]["pulls"][a[2]]
head = pull.get("merged") or git("rev-parse", "refs/heads/" + pull["branch"])
git("update-ref", f"refs/pull/{a[2]}/head", head)
if a[1] == "ready":
    pull["draft"] = False
    file.write_text(json.dumps(all))
elif a[1] == "merge":
    with open(home / "merges", "a") as log:
        log.write(where + "#" + a[2] + "\n")
    assert a[a.index("--match-head-commit") + 1] == head, "Head branch was modified. Review and try the merge again."
    if pull.get("breaks"):
        sys.exit("GraphQL: something went wrong on our side")
    tree = subprocess.run(["git", "-C", str(far), "merge-tree", "--write-tree", "HEAD", head], capture_output=True, text=True)
    if tree.returncode:
        sys.exit("Pull request is not mergeable: the merge commit cannot be cleanly created")
    new = git("commit-tree", tree.stdout.split()[0], "-p", git("rev-parse", "HEAD"), *(["-p", head] if "--merge" in a else []), "-m", "merged")
    git("update-ref", git("symbolic-ref", "HEAD"), new)
    pull |= {"merged": head, "commit": new}
    file.write_text(json.dumps(all))
elif a[1] == "view":
    person = {"login": "marta"}
    said = {"number": int(a[2]), "state": "MERGED" if pull.get("merged") else "OPEN", "headRefOid": head, "headRefName": pull["branch"], "title": "x", "baseRefName": git("symbolic-ref", "--short", "HEAD"), "author": {"is_bot": False, "login": "marta"},
            "isDraft": pull.get("draft", False), "mergeStateStatus": "CLEAN", "mergeCommit": {"oid": pull.get("commit")} if pull.get("commit") else None,
            "commits": [], "statusCheckRollup": [{"name": "check", "status": "COMPLETED", "conclusion": pull.get("check", "SUCCESS"), "workflowName": "CI"}]}
    print(json.dumps({k: v for k, v in said.items() if k in a[a.index("--json") + 1].split(",")}))
"""
TEXT = """Every place that greets somebody uses the same greeting.

## Parts

- [ ] 1. greeter: gives the greeting for a language
  - State: designing · Needs: nothing
- [ ] 2. page: shows the greeting
  - Needs: 1
- [ ] 3. bot: answers with the greeting
  - State: designing · Needs: 1
- [ ] 4. page: a switch for the language
  - State: designing · Needs: 2

## What passes between the parts
- 1 to 2 and 3: `greeting(language)` gives one line of text

## Not affected
- docs: names no greeting
"""
wrong, count = [], 0


class Try:
    """A home folder with a workspace and a main thread in it"""

    def __init__(self, text=TEXT, settings="", inbox="msg_1", own=False):
        self.own, self.more, self.unset = own, {}, set()
        self.home = Path(tempfile.mkdtemp(dir=TEMP))
        (self.home / "bin").mkdir()
        (self.home / "bin/plannotator").write_text(STAND_IN)
        (self.home / "bin/plannotator").chmod(0o755)
        (self.home / "bin/claude").write_text(CLAUDE)
        (self.home / "bin/claude").chmod(0o755)
        (self.home / "bin/gh").write_text(GH)
        (self.home / "bin/gh").chmod(0o755)
        (self.home / "gitconfig").write_text(f'[url "{self.home}/"]\n\tinsteadOf = git@github.invalid:house/\n[user]\n\tname = t\n\temail = t@localhost\n')
        self.space = self.home / "house"
        self.space.mkdir()
        if settings:
            (self.space / "towpath.toml").write_text(settings)
        self.folder = self.home / ".towpath/threads/house/greetings"
        self.folder.mkdir(parents=True)
        (self.folder / "journal.md").write_text(f"# Greetings\n\n**Project:** {self.space} · **Messages:** Plannotator Inbox, {inbox}\n\n## Idea\n")
        (self.home / "text.md").write_text(text)
        self.list, self.session = self.folder / "parts.md", "s-main"

    def env(self):
        env = {"PATH": f"{self.home / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home), "GIT_CONFIG_GLOBAL": str(self.home / "gitconfig"), "TOWPATH_WATCH": WATCH}
        if self.session:
            env |= {"CLAUDE_CODE_SESSION_ID": self.session, "PLANNOTATOR_SESSION_TAG": f"claude-code:{self.session}", "PLANNOTATOR_SESSION_PROJECT": "x"}
        return {k: v for k, v in (env | self.more).items() if k not in self.unset}

    def call(self, *words, at=None):
        if words[0] == "make" and len(words) == 2:
            words = (*words, "approved=msg_yes")
        done = subprocess.run([PROGRAM, "--thread", "greetings", *words], cwd=at or self.home, env=self.env(), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        kept = self.folder / "parts.json"
        if words[0] == "make" and not self.own and kept.exists():   # as a work looks that began before Towpath started the agents
            kept.write_text(json.dumps({k: v for k, v in json.loads(kept.read_text()).items() if k != "way"}))
        return done

    def ok(self, name, *words, says=(), steps=True):
        global count
        count += 1
        done = self.call(*words)
        if done.returncode or done.stderr or any(s not in done.stdout for s in says):
            wrong.append(f"{name}: {words} gave {done.returncode}: {done.stdout[-600:]}{done.stderr[-900:]}")
        if steps:
            self.same(name)
        return done.stdout

    def no(self, name, *words, says):
        """It is refused with that reason, and nothing changed"""
        global count
        count += 1
        before = self.state()
        done = self.call(*words)
        if not done.returncode or says not in done.stderr or "Traceback" in done.stderr or self.state() != before:
            wrong.append(f"{name}: {words} should be refused with \"{says}\", and gave {done.returncode}: {done.stdout[-300:]}{done.stderr[-900:]}{' and changed something' if self.state() != before else ''}")

    def state(self):
        kept = json.loads((self.folder / "parts.json").read_text()) if (self.folder / "parts.json").exists() else {}
        return [p.read_text() if p.exists() else None for p in (self.list, self.home / "steps.json")] + [{k: v for k, v in kept.items() if k not in ("sessions", "names")}]

    def inbox(self, **change):
        """What the stand-in knows, under its lock"""
        file = self.home / "inbox.json"
        with open(self.home / "inbox.lock", "w") as lock:
            program.fcntl.flock(lock, program.fcntl.LOCK_EX)
            now = json.loads(file.read_text()) if file.exists() else {"agents": {}, "said": [], "members": {}, "swarm": False}
            for id, new in change.pop("agent", {}).items():
                now["agents"][id] = now["agents"].get(id, {}) | new
            if change or now:
                file.write_text(json.dumps(now | change))
            return now | change

    def claude(self, **change):
        """The sessions that Towpath started, and changes to them"""
        file = self.home / "claude.json"
        with open(self.home / "claude.lock", "w") as lock:
            program.fcntl.flock(lock, program.fcntl.LOCK_EX)
            now = json.loads(file.read_text()) if file.exists() else {}
            for id, new in change.items():
                now[id] |= new
            file.write_text(json.dumps(now))
        return now

    def agent(self, which, **new):
        self.inbox(agent={which: new})

    def repos(self, *names):
        """Each with a server beside it, and one commit that this computer has not fetched yet"""
        for name in names:
            sh(self.space, f"git init -q --bare -b main ../{name}.git; git clone -q ../{name}.git {name}; cd {name}; git switch -q -c main; echo a > a; git add .; git commit -qm a; git push -q origin main; git remote set-head origin -a; "
               f"cd ../..; git clone -q {name}.git {name}-2; cd {name}-2; echo b > b; git add .; git commit -qm b; git push -q origin main")

    def build(self, n, text, noted=True):
        """Work in the worktree of a part, committed and on the server"""
        sh(self.tree[n], f"echo {text} >> work; git add .; git commit -qm '{text}'; GIT_CONFIG_GLOBAL={self.home}/gitconfig git push -q origin $(printf '%s\\n' HEAD:refs/heads/greetings-{n} HEAD:refs/heads/$(git branch --show-current) | sort -u); git -C {self.home}/{self.tree[n].name}.git update-ref refs/pull/{n}/head refs/heads/greetings-{n}")
        if noted:
            self.note(n)

    def press(self, name, said, good=True, hand=True):
        """The command of the card, as the button runs it"""
        global count
        count += 1
        found = re.findall(r"^(\S+/parts\.py --thread .+)$", said, re.M)
        if len(found) != 1:
            return wrong.append(f"{name}: no card in {said}")
        words = sh(self.home, f"printf '%s\\n' {found[0]}").splitlines()[1:]
        done = subprocess.run([sys.executable, "-c", HAND, *words] if hand else [PROGRAM, *words], cwd=self.home, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60,
                              env={"PATH": f"{self.home / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home), "GIT_CONFIG_GLOBAL": str(self.home / "gitconfig")})
        if bool(done.returncode) == good:
            wrong.append(f"{name}: {done.returncode} {done.stdout[-300:]}{done.stderr[-600:]}")
        return done.stdout + done.stderr

    def close(self):
        for journal in self.home.glob(".towpath/threads/*/greetings-?/journal.md"):
            journal.write_text(journal.read_text() + "\n**The thread is closed.**\n")
            (journal.parent / "saved").mkdir(exist_ok=True)
            (journal.parent / "saved/messages.json").write_text("[]")

    def note(self, n):
        sh(self.tree[n], f"HOME={self.home} GIT_CONFIG_GLOBAL={self.home}/gitconfig {PROGRAM.parent}/repo.py note approved --thread greetings-{n} HEAD")

    def allowed(self, name, **more):
        """A thread wants the agent to ship, and the person has pressed for it"""
        want, record = self.home / ".towpath/threads" / name / "thread.toml", self.home / f".towpath/allowed/{name}.json"
        record.parent.mkdir(parents=True, exist_ok=True)
        values = {"ship.shipped_by": "agent"} | {f"ship.{field}": value for field, value in more.items()}
        want.write_text("".join(f'{field} = "{value}"\n' for field, value in values.items()))
        record.write_text(json.dumps({"thread": name, "values": {"default": values}, "pressed": [{"by": "button"}]}))
        return want, record

    def server(self, name):
        return sh(self.home, f"git -C {name}.git show HEAD:work 2> /dev/null || true")

    def until(self, name, true, seconds=60):
        seconds *= WAIT
        for _ in range(int(seconds * 10)):
            if true():
                return
            time.sleep(0.1)
        log = self.folder / "watch.log"
        wrong.append(f"{name}: it did not happen in {seconds} s. {log.read_text()[-800:] if log.exists() else 'the watcher never ran'}")

    def same(self, name):
        """The checklist says for each part what the list says"""
        list = program.List(self.list.read_text())
        seen = json.loads((self.home / "steps.json").read_text())
        if seen != program.overview(list.parts):
            wrong.append(f"{name}: the overview says {seen}")

    def says(self, n):
        p = program.List(self.list.read_text()).parts[n]
        return p.state, p.needs, p.pull

    def expect(self, name, n, *what):
        if self.says(n)[:len(what)] != what:
            wrong.append(f"{name}: part {n} is {self.says(n)}, and not {what}")


def sh(folder, text):
    env = {"PATH": os.environ["PATH"], "HOME": str(folder), "GIT_CONFIG_GLOBAL": "/dev/null"} | {f"GIT_{w}_{f}": "t@localhost" for w in ("AUTHOR", "COMMITTER") for f in ("NAME", "EMAIL")}
    done = subprocess.run(["bash", "-ec", text], cwd=folder, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    assert done.returncode == 0, (text, done.stderr)
    return done.stdout


def a_whole_work():
    t = Try()
    t.no("no list yet", "show", says="has no list yet")
    t.ok("make", "make", str(t.home / "text.md"), says=["with 4 parts"])
    t.expect("a part without a state begins with its design", 2, "designing", [1])
    t.no("a second list", "make", str(t.home / "text.md"), says="there is a list already")
    t.no("build before its plan is approved", "set", "1", "state=building", says="is not approved yet")
    t.ok("the plan waits", "set", "1", "state=waits for you: its plan")
    if [s["status"] for s in json.loads((t.home / "steps.json").read_text())] != ["waiting", "doing", "doing", "doing"]:
        wrong.append("the overview does not say that part 1 waits for the person")
    t.ok("approved", "set", "1", "state=can start", says=["Part 1: can start"])
    t.ok("approved, and it has to wait", "set", "2", "state=can start", says=["Part 2: waits for 1"])
    t.ok("another one", "set", "3", "state=can start")
    t.ok("building", "set", "1", "state=building")
    t.no("what it needs is not there", "set", "2", "state=building", says="needs 1, which is not ready yet")
    t.ok("with its pull request", "set", "1", "state=checking", "pull=house/greeter#3")
    t.ok("ready", "set", "1", "state=ready", says=["Part 2 can start now", "Part 3 can start now"])
    t.expect("ready", 1, "ready", [], "house/greeter#3")
    t.ok("two at the same time", "set", "2", "state=building")
    t.ok("two at the same time", "set", "3", "state=building")
    t.no("a changed need without a reason", "set", "4", "needs=2,3", says="takes a reason")
    t.no("a need that is not there", "set", "4", "needs=9", "why=x", says="there is no such part")
    t.no("a circle", "set", "1", "needs=4", "why=x", says="in a circle")
    t.ok("a changed need", "set", "4", "needs=2, 3", "why=the bot keeps the choice", "state=can start", says=["Part 4: waits for 2, 3"])
    if "part 4 needs 2 and 3, before it was 2: the bot keeps the choice" not in t.list.read_text():
        wrong.append("the changed need does not stand with its reason under what changed")
    t.ok("out", "set", "1", "state=out")
    if "- [x] 1. greeter" not in t.list.read_text():
        wrong.append("a part that is out is not ticked")
    t.ok("back to work after it was out", "set", "2", "state=ready")
    t.ok("a repair of a part that is out", "set", "1", "state=building")
    if "- [ ] 1. greeter" not in t.list.read_text():
        wrong.append("a part in repair is still ticked")
    t.no("no such part", "set", "7", "state=ready", says="there is no part 7")
    t.no("no such state", "set", "3", "state=nearly done", says="is no state")
    t.no("stopped without a word", "set", "3", "state=stopped", says="has to say why")
    t.ok("stopped", "set", "3", "state=stopped", "why=the club has no bot any more")
    t.expect("stopped", 3, "stopped: the club has no bot any more")
    t.ok("dropped", "set", "3", "state=dropped: nobody uses it", says=["Part 4 still needs it"])
    if "\n- 3. bot" not in t.list.read_text():
        wrong.append("a part that is dropped still has a box, which nobody will ever tick")
    t.ok("and taken up again", "set", "3", "state=designing")
    if "\n- [ ] 3. bot" not in t.list.read_text():
        wrong.append("a part that is taken up again has no box")
    t.list.write_text(t.list.read_text().replace("- [ ] 3.", "- 3."))
    t.ok("a box that somebody took away", "show", says=["Put this right: part 3 has no box"])
    t.ok("and it is put right", "set", "3", "state=dropped: nobody uses it")
    t.no("nothing to change", "set", "3", says="parts.py --thread")
    if "## Not affected\n- docs: names no greeting" not in t.list.read_text():
        wrong.append("the text beside the parts was lost")


def agreements():
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    t.no("a new wording without a reason", "agree", "1", "2,3", "gives None", says="takes a reason")
    t.no("only one of those who use it", "agree", "1", "2", "gives None", "why=x", says="has one agreement with 2 and 3")
    t.ok("before", "set", "2", "state=waits for you: its plan")
    t.ok("a changed agreement", "agree", "1", "2,3", "gives None for a language that it does not know", "why=the person wants no guess", says=["Tell part 1, 2 and 3", "Part 2 is waits for you"])
    t.ok("a new one", "agree", "3", "4", "the list of the languages", says=["Tell part 3 and 4"])
    t.ok("one more who uses it", "agree", "1", "2,3,4", "gives None", "why=the switch greets too")
    text = t.list.read_text()
    between = text.split("## What passes between the parts\n")[1].split("\n\n")[0]
    if between != "- 1 to 2, 3 and 4: gives None\n- 3 to 4: the list of the languages" or "what passes from 1 to 2 and 3: the person wants no guess" not in text:
        wrong.append(f"the agreements: {text}")
    t.no("with itself", "agree", "1", "1", "x", says="write: agree")
    bare = Try(TEXT.split("## What passes")[0])
    bare.ok("make", "make", str(bare.home / "text.md"))
    bare.ok("a need changes first", "set", "4", "needs=3", "why=x")
    bare.ok("the first agreement in a list without any", "agree", "1", "2", "one line of text")
    if bare.list.read_text().index("## What passes") > bare.list.read_text().index("## Changed"):
        wrong.append("the agreements stand below what changed")


def by_hand():
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    t.list.write_text(t.list.read_text().replace("- docs: names no greeting", "- docs: names no greeting\n- shop: closed").replace("3. bot: answers", "3. bot: greets").replace("\n", "\r\n"))
    t.no("a change by hand that nobody read", "set", "1", "state=can start", says="changed the list by hand")
    t.no("the same for an agreement", "agree", "1", "2,3", "x", "why=x", says="changed the list by hand")
    t.ok("it is shown", "show", says=["Somebody changed it by hand", "- shop: closed"])
    t.ok("then the change goes on", "set", "1", "state=can start")
    if "- shop: closed" not in t.list.read_text() or "3. bot: greets" not in t.list.read_text():
        wrong.append("the words of the person were overwritten")
    if "by hand" in t.ok("the second look", "show"):
        wrong.append("the same change is named twice")
    t.list.write_text(t.list.read_text().replace("- [ ] 2.", "- [x] 2.").replace("State: designing · Needs: 1\n", "State: nearly · Needs: 1\n").replace("State: nearly", "State: designing", 1))
    t.ok("a tick and a state that nobody knows", "show", says=['Put this right: part 3: "nearly" is no state', "Put this right: part 2 is ticked"])
    t.ok("and it is put right", "set", "2", "state=designing")
    t.ok("and it is put right", "set", "3", "state=designing")
    if "Put this right" in t.ok("nothing is left", "show"):
        wrong.append("what was put right is still named")
    for name, text, says in (("no parts", "Only words.\n", "no part stands"), ("a line that is no part", TEXT.replace("2. page", "page"), "is no part"), ("a number twice", TEXT.replace("2. page", "1. page"), "stands there twice"),
                             ("a circle", TEXT.replace("gives the greeting for a language\n  - State: designing · Needs: nothing", "x\n  - State: designing · Needs: 4"), "in a circle"), ("a word as a need", TEXT.replace("Needs: 2", "Needs: the page"), "is no list of parts")):
        bad = Try(text)
        bad.no(f"a first list with {name}", "make", str(bad.home / "text.md"), says=says)


def in_an_issue():
    """The list stands in an issue. Nothing is made before the person saw its text, and nothing is lost when GitHub is away"""
    t = Try(settings='[workspace]\nlist = "issue"\nplace = "house/list"\n')
    text, file = str(t.home / "text.md"), t.home / "issues.json"
    issues = lambda: json.loads(file.read_text())
    t.no("its text was not shown", "make", text, "approved=msg_yes", says="has to see its text before")
    (t.home / "public").touch()
    said = t.call("make", text, "approved=")   # as the agent calls it before it asks
    for words in ("Nothing is made yet", "a new issue in house/list", 'the title "Greetings"', "is public, so everybody can read it", "- [ ] 1. greeter: gives"):
        if words not in said.stdout:
            wrong.append(f"before the yes it does not say \"{words}\": {said.stdout} {said.stderr}")
    if file.exists() and issues():
        wrong.append("an issue was made before the yes")
    changed = t.home / "changed.md"
    changed.write_text(TEXT.replace("- docs: names", "- shop: names"))
    t.no("another text than the one that was shown", "make", str(changed), "approved=msg_yes", says="has to see its text before")
    t.list = SimpleNamespace(read_text=lambda: issues()["7"]["body"], exists=lambda: file.exists() and "7" in issues())   # from here on `same` reads the issue
    t.ok("make", "make", text, "approved=msg_yes", says=["The list stands in issue house/list#7, with 4 parts"])
    t.no("a second list", "make", text, "approved=msg_yes", says="there is a list already")
    if (t.folder / "parts.md").exists():
        wrong.append("the list stands in a file as well")
    t.ok("a state", "set", "1", "state=can start")
    if "State: can start" not in issues()["7"]["body"]:
        wrong.append("the state is not in the issue")
    def by_hand(old, new):
        now = issues()
        assert old in now["7"]["body"], now
        now["7"]["body"] = now["7"]["body"].replace(old, new).replace("\n", "\r\n")
        file.write_text(json.dumps(now))
    by_hand("- docs: names no greeting", "- docs: names no greeting\n- shop: closed")
    t.no("a change by hand", "set", "1", "state=building", says="changed the list by hand")
    t.ok("it is shown", "show", says=["- shop: closed", "Somebody changed it by hand", "It stands in issue house/list#7"])
    # GitHub is away: the work goes on, the overview too, and the next change writes it there
    away = t.home / "gh-down"
    away.touch()
    t.ok("GitHub is away", "set", "1", "state=building", says=["issue house/list#7 DOES NOT ANSWER", "IS OLDER THAN THE LIST", "Part 1: building"], steps=False)
    t.ok("and once more", "set", "1", "state=checking", says=["IS OLDER THAN THE LIST"], steps=False)
    if json.loads((t.home / "steps.json").read_text())[0]["note"] != "checking" or "State: can start" not in issues()["7"]["body"]:
        wrong.append("while GitHub is away the overview has to go on, and the issue cannot")
    away.unlink()
    t.ok("it is back", "set", "1", "state=ready", says=["Part 1: ready"])
    if "State: ready" not in issues()["7"]["body"] or "- shop: closed" not in issues()["7"]["body"]:
        wrong.append(f"the issue did not get what happened meanwhile: {issues()}")
    # the person changes the issue while the program cannot see it
    away.touch()
    t.ok("away again", "set", "2", "state=can start", steps=False)
    by_hand("- shop: closed", "- shop: closed on Monday")
    away.unlink()
    t.no("both changed it", "set", "2", "state=building", says="changed the list by hand")
    t.ok("the words of the person count", "show", says=["closed on Monday", "Somebody changed it by hand"])
    kept = t.folder / "parts-not-written.md"
    if not kept.exists() or "2. page: shows the greeting\n  - State: can start" not in kept.read_text():
        wrong.append("what the thread changed meanwhile is lost")
    t.ok("and it is said again", "set", "2", "state=can start")
    # GitHub fails only while it is read, and the person has changed the issue just before
    by_hand("- shop: closed on Monday", "- shop: closed on Tuesday")
    (t.home / "gh-hiccup").touch()
    done = t.call("set", "3", "state=can start")
    if "somebody changed issue house/list#7 by hand meanwhile" not in done.stderr or "closed on Tuesday" not in issues()["7"]["body"]:
        wrong.append(f"the words of the person in the issue were overwritten: {done.stdout} {done.stderr}")
    t.no("and nobody has read them yet", "set", "3", "state=can start", says="changed the list by hand")
    t.ok("they are shown", "show", says=["closed on Tuesday"])
    t.ok("then it goes on", "set", "3", "state=can start")
    by_hand("- shop: closed on Tuesday", "- shop: closed on Friday")
    (t.home / "gh-hiccup").write_text("xx")
    t.ok("no reading answers", "set", "4", "state=can start", says=["IS OLDER THAN THE LIST"], steps=False)
    if "closed on Friday" not in issues()["7"]["body"]:
        wrong.append("the issue was written although nobody could look at it")
    t.ok("they are shown", "show", says=["closed on Friday"])
    for n in "1234":
        t.ok("dropped", "set", n, "state=dropped: x")
    t.ok("end", "end", says=["issue house/list#7 is closed"])
    if issues()["7"]["state"] != "CLOSED" or len(issues()) != 1:
        wrong.append(f"at the end the issue is not closed, or there are several: {issues()}")


OPENSPEC = r"""#!/usr/bin/env python3
# OpenSpec with one store. What it answers was copied from 2.1.1 on 2026-12-23
import json, os, sys
from pathlib import Path
if sys.argv[1:4] == ["store", "list", "--json"]:
    print(json.dumps({"stores": [{"id": "designs", "root": os.environ["HOME"] + "/store"}], "status": []}))
elif sys.argv[1:3] == ["new", "change"]:
    at = Path("openspec/changes") / sys.argv[3]
    at.mkdir(parents=True)
    (at / ".openspec.yaml").write_text("schema: spec-driven\\n")
else:
    sys.exit("unknown")
"""


def in_a_store(settings):
    """The list is an entry in a store. The checkout of the person stays as it is, and the entry goes out by the rules of its repo"""
    t = Try(settings='[workspace]\nlist = "store"\nplace = "designs"\n')
    (t.home / "bin/openspec").write_text(OPENSPEC)
    (t.home / "bin/openspec").chmod(0o755)
    (t.home / "pulls.json").write_text(json.dumps({"store": {"pulls": {}}}))
    sh(t.home, f"git init -q --bare -b main store.git; git clone -q store.git store; cd store; git switch -q -c main; mkdir -p openspec/changes; echo x > openspec/config.yaml; printf '%s' '{settings}' > towpath.toml; git add .; git commit -qm a; git push -q origin main; git remote set-head origin -a; git remote set-url origin git@github.invalid:house/store.git")
    text, tasks = str(t.home / "text.md"), "openspec/changes/greetings/tasks.md"
    there = lambda branch="greetings": subprocess.run(["git", "-C", t.home / "store.git", "show", f"{branch}:{tasks}"], capture_output=True, text=True).stdout
    said = t.call("make", text)
    before = t.call("make", text, "approved=")
    if 'a new entry "greetings" in the store designs, in a draft pull request to github.invalid/house/store. That repo is private' not in before.stdout or there():
        wrong.append(f"before the yes: {said.stderr} {before.stdout} {before.stderr}")
    hook = t.home / "store.git/hooks/pre-receive"
    hook.write_text("#!/bin/sh\necho closed >&2; exit 1\n")
    hook.chmod(0o755)
    broken = t.call("make", text, "approved=msg_yes")
    if "closed" not in broken.stderr or sh(t.home / "store", "git branch; git worktree list | wc -l").split() != ["*", "main", "1"]:
        wrong.append(f"a server that refuses the entry leaves something behind: {broken.stderr}")
    hook.unlink()
    t.list = SimpleNamespace(read_text=there, exists=lambda: bool(there()))
    t.ok("make", "make", text, "approved=msg_yes", says=["The list stands in the entry greetings in the store designs, with 4 parts"])
    pull = json.loads((t.home / "pulls.json").read_text())["store"]["pulls"]["9"]
    if not pull["draft"] or "Every place that greets" not in pull["body"]:
        wrong.append(f"the draft pull request: {pull}")
    t.no("a second one", "make", text, "approved=msg_yes", says="there is a list already")
    t.ok("a state", "set", "1", "state=can start")
    # the person changes it on the branch, as in the window of GitHub
    sh(t.home, f"git clone -q -b greetings store.git edit; cd edit; sed -i 's/names no greeting/names no greeting at all/' {tasks}; git commit -qam hand; git push -q origin greetings")
    t.no("a change by hand", "set", "1", "state=building", says="changed the list by hand")
    t.ok("it is shown", "show", says=["names no greeting at all", "It stands in the entry greetings"])
    # the server is away
    (t.home / "store.git").rename(t.home / "away.git")
    t.ok("the server is away", "set", "1", "state=building", says=["DOES NOT ANSWER", "IS OLDER THAN THE LIST"], steps=False)
    (t.home / "away.git").rename(t.home / "store.git")
    t.ok("it is back", "set", "1", "state=checking")
    if "State: checking" not in there() or "at all" not in there():
        wrong.append(f"the entry did not get what happened meanwhile: {there()}")
    for n in "1234":
        t.ok("dropped", "set", n, "state=dropped: x")
    if sh(t.home / "store", "git status --porcelain; git branch --show-current; ls openspec/changes") != "main\n":
        wrong.append("the checkout of the person changed")
    if settings:
        t.ok("no yes to the whole yet", "end", says=["IS NOT CLOSED", "nobody has noted this version as approved", "call end again"], steps=False)
        t.ok("end", "end", "approved=msg_yes", says=["is on the main branch of the store"], steps=False)
        if there("main").count("dropped") < 4:
            wrong.append(f"the entry is not on the main branch: {there('main')}")
    else:
        t.allowed("house/greetings")   # a press for the main thread does not reach into the repo of the store
        said = t.ok("the person brings it out", "end", "approved=msg_yes", says=["waits for the person", "gh pr merge 9 -R github.invalid/house/store --squash --match-head-commit"], steps=False)
        if there("main") or json.loads((t.home / "pulls.json").read_text())["store"]["pulls"]["9"]["draft"]:
            wrong.append(f"it went out without the person, or is a draft still: {said}")
    if (t.space / ".towpath").exists() or "greetings" in sh(t.home / "store", "git worktree list"):
        wrong.append("the worktree of the store is left")


def every_state():
    """Each state that the guide knows comes into the list and the overview, and nothing else does"""
    for state, shown in (("designing", "doing"), ("waits for you: a question", "waiting"), ("can start", "todo"), ("building", "doing"), ("checking", "doing"), ("ready", "doing"), ("out", "done"), ("stopped: x", "waiting"), ("dropped: x", "dropped")):
        t = Try(TEXT.replace("State: designing · Needs: nothing", "State: can start · Needs: nothing"))
        t.ok("make", "make", str(t.home / "text.md"))
        t.ok(f"the state {state}", "set", "1", f"state={state}")
        t.expect(f"the state {state}", 1, state)
        got = json.loads((t.home / "steps.json").read_text())[0]
        if got["status"] != shown:
            wrong.append(f"{state} is shown as {got}")


def the_plan():
    """Nothing is built before the plan of the part is approved, whatever its state is called meanwhile"""
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    for before in ("designing", "waits for you: approve its plan", "waits for you: a question", "stopped: x"):
        t.ok(before, "set", "1", f"state={before}")
        for state in ("building", "checking", "ready"):
            t.no(f"{state} after {before}", "set", "1", f"state={state}", says="the plan of part 1 is not approved yet")
    t.ok("approved", "set", "1", "state=can start")
    t.ok("it builds", "set", "1", "state=building")
    t.ok("a question on the way", "set", "1", "state=waits for you: which colour")
    t.ok("and it goes on", "set", "1", "state=building")
    t.ok("its plan changes", "set", "1", "state=waits for you: its changed plan")
    t.no("that needs a yes", "set", "1", "state=building", says="the plan of part 1 is not approved yet")
    t.list.write_text(t.list.read_text().replace("State: waits for you: its changed plan", "State: can start"))
    t.ok("the person writes it into the list", "show")
    t.ok("and that is a yes too", "set", "1", "state=building")
    t.ok("in capitals", "set", "1", "state=waits for you: PLAN, changed")
    t.no("that needs a yes too", "set", "1", "state=building", says="the plan of part 1 is not approved yet")
    t.ok("approved", "set", "1", "state=can start")
    t.ok("built", "set", "1", "state=building")
    t.ok("its result", "set", "1", "state=waits for you: the result, it departs from the plan")
    t.ok("that is no question about the plan", "set", "1", "state=ready")


def many():
    """Fourteen parts, and long names"""
    text = "Much.\n\n## Parts\n\n" + "".join(f"- [ ] {n}. repo-{n}: {'`words` ' * 20}\n  - State: designing · Needs: nothing\n" for n in range(1, 15))
    t = Try(text, "[workspace]\nat_once = 3\n")
    t.ok("fourteen parts", "make", str(t.home / "text.md"))
    for n in (1, 2, 3):
        t.ok("out", "set", str(n), "state=out")
    t.ok("one waits", "set", "14", "state=waits for you: its plan")
    for n in (4, 5, 6, 7):
        t.ok("can start", "set", str(n), "state=can start")
    for n in (4, 5, 6):
        t.ok("three at the same time, as the workspace says", "set", str(n), "state=building")
    t.no("a fourth", "set", "7", "state=building", says="4, 5 and 6 build or check already, and the workspace allows 3")
    steps = json.loads((t.home / "steps.json").read_text())
    if len(steps) != 12 or steps[-1]["step"] != "and 3 more: 3 done" or not any(s["step"].startswith("14.") and s["status"] == "waiting" for s in steps):
        wrong.append(f"the overview of fourteen parts: {steps}")


def around():
    t = Try()
    (t.home / "down").touch()
    t.no("without an Inbox nobody can look at the yes", "make", str(t.home / "text.md"), says="the yes could not be looked at")
    t.ok("with the words of the person the list is made", "make", str(t.home / "text.md"), "approved=yes", says=["THE OVERVIEW OF THE PERSON WAS NOT SET"], steps=False)
    (t.home / "down").unlink()
    t.ok("and the next change brings it", "set", "1", "state=waits for you: its plan")
    t = Try(inbox="none yet")
    t.ok("no thread in the Inbox", "make", str(t.home / "text.md"), says=["names no thread of the Inbox"], steps=False)
    t = Try(settings='[workspace]\nat_once = "many"\n[default.ship]\nshipped_by = "agent"\n')
    t.ok("mistakes in the settings are named", "make", str(t.home / "text.md"), says=["workspace.at_once", "Only [workspace] counts"])
    t.ok("and the default counts", "set", "1", "state=can start")
    t = Try()
    t.no("not approved", "make", str(t.home / "text.md"), "questions=main", says="when the person has approved")
    t.no("a message of the agent as the yes", "make", str(t.home / "text.md"), "approved=msg_plan", says="is no message of the person")
    t.no("a message that is not there", "make", str(t.home / "text.md"), "approved=msg_9", says="is no message of the person")
    t.no("words as the yes, although the Inbox is on", "make", str(t.home / "text.md"), "approved=Yes, go on", says="name the message in which the person said yes")
    t.ok("the message of the person", "make", str(t.home / "text.md"), "approved=msg_yes")
    t = Try()
    (t.folder / "journal.md").write_text("# Greetings\n\n**Project:** house · **Messages:** msg_1\n")
    t.no("no whole path of the workspace", "make", str(t.home / "text.md"), says="does not name the workspace folder")
    other = t.home / ".towpath/threads/shop/greetings"
    other.mkdir(parents=True)
    t.no("two threads of one name", "show", says="several threads have this name")


def the_agents(swarm):
    """From the start of the agents to their end, with and without a swarm"""
    t = Try()
    t.repos("greeter", "page", "bot")
    t.inbox(swarm=swarm)
    t.session = "s-main"
    t.no("no list", "start", "1", says="has no list yet")
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes", "questions=parts")
    t.ok("start", "start", "1", "model=haiku", "effort=medium", says=["The agent of part 1 is started"])
    tree, folder = t.space / ".towpath/greetings/1/greeter", t.home / ".towpath/threads/greeter/greetings-1"
    if sh(tree, "git branch --show-current; cat b") != "greetings-1\nb\n":
        wrong.append("the worktree does not begin at what the server has")
    journal, words = (folder / "journal.md").read_text(), t.inbox()["agents"]["lch_1"]
    if "msg_part1" not in journal or str(tree) not in journal or f"part 1 of the main thread {t.folder}" not in journal or str(folder) not in words["words"] or words["model"] != "haiku":
        wrong.append(f"the thread of the part: {journal} {words}")
    if program.repo.git(t.space / "greeter", "status", "--porcelain") or (t.space / ".towpath/.gitignore").read_text() != "*\n":
        wrong.append("the worktree shows up in the repo")
    t.no("a second agent", "start", "1", says="part 1 has an agent: it is working")
    for n in "234":
        t.ok("all are designed at the same time", "start", n)
    if "write to the person in your own thread" not in t.inbox()["agents"]["lch_3"]["words"] or f"{t.folder} tell main" not in t.inbox()["agents"]["lch_3"]["words"]:
        wrong.append(f"a part does not hear where it asks: {t.inbox()['agents']['lch_3']['words']}")
    t.ok("one asks elsewhere", "set", "3", "questions=main", says=["Its questions come in the main thread", "never write to them with the Inbox"])
    looked = t.ok("look", "look")
    if looked.count("asks in the thread of the part") != 3 or "msg_part3" not in looked or looked.count("agent: working") != 4:
        wrong.append(f"look: {looked}")

    # who says what to whom
    t.ok("to a part that has not called yet", "tell", "2", "state=x is no option here", says=["Written into the thread of part 2", "is no swarm" if not swarm else "not in the swarm yet"])
    t.session = "s-2"
    t.ok("from a part", "tell", "main", "my plan is written", says=["behind the ghost" if swarm else "Written into the main thread, where the person sees it too, because the main thread is no swarm"])
    if (t.inbox()["said"][-1]["text"], t.inbox()["said"][-1]["to"]) != ("Part 2: my plan is written", "Main" if swarm else "msg_1"):
        wrong.append(f"what the part said: {t.inbox()['said'][-1]}")
    t.ok("a part reads the yes itself", "read", "msg_yes", says=["The person wrote this", "Approved.", "It answers this message", "The plan of the whole"])
    t.no("a message of an agent is no yes", "read", "msg_plan", says="msg_plan is no message of the person")
    t.no("a part writes the list", "set", "2", "state=ready", says="only the main agent does that, and you are the agent of part 2")
    t.no("a part starts another one", "start", "3", says="only the main agent")
    t.list.write_text(t.list.read_text() + "\nby hand\n")
    t.no("ready, and nobody noted its version", "tell", "main", "READY: x", says="nobody has noted")
    sh(t.space / ".towpath/greetings/2/page", f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note approved --thread greetings-2 HEAD")
    t.no("ready, and it left out Verify", "tell", "main", "READY: x", says="reports/verify.md. No phase is left out")
    report = t.home / ".towpath/threads/page/greetings-2/reports/verify.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("x")
    t.ok("ready", "tell", "main", "READY: x")
    t.ok("a part reads the list", "show", says=["by hand"])
    t.session = None   # as Codex calls it, which hands on no session
    for at, said in ((tree, "Part 1: x"), (folder, "Part 1: x")):
        if t.call("tell", "main", "x", at=at).returncode or t.inbox()["said"][-1]["text"] != said:
            wrong.append(f"an agent without a session is not known by its place: {t.inbox()['said'][-1]}")
    if "you are the agent of part 1" not in t.call("set", "1", "state=ready", at=tree).stderr:
        wrong.append("an agent without a session can write the list")
    t.session = "s-main"
    t.no("and what it read counts as unread for the main agent", "set", "2", "state=can start", says="changed the list by hand")
    t.ok("show", "show")
    t.ok("to a part", "tell", "2", "go on", says=["behind the ghost" if swarm else "Written into the thread of part 2"])
    t.no("to a part that is not there", "tell", "9", "go on", says="part 9 has no agent yet")
    if not {"s-main", "s-2"} <= {f.name for f in (t.home / ".towpath/sessions").iterdir()}:
        wrong.append("the guards do not know the sessions")
    if "greetings-2\t" not in (t.home / ".towpath/sessions/s-2").read_text() or (t.home / ".towpath/sessions/s-main").read_text():
        wrong.append("it is not noted which thread the session of a part works on, so nothing of it would be copied at the end")

    # one is gone, and a new one goes on in the same folder
    t.session = "s-1"
    t.ok("it had called before", "tell", "main", "x")
    t.session = "s-main"
    (tree / "half").write_text("half")
    (folder / "journal.md").write_text(journal + "half way\n")
    t.agent("lch_1", state="idle", run="stopped", removed=True)
    t.ok("its session was removed, so a word does not start it again", "tell", "1", "go on", says=["It does not start again, so give the part a new agent"])
    t.agent("lch_1", state="ended")
    t.no("nobody would read it", "tell", "1", "go on", says="the agent of part 1 is gone")
    t.ok("a new agent", "start", "1", says=["The agent of part 1 is started"])
    fresh = t.inbox()["agents"]["lch_5"]
    if "Another agent worked on it" not in fresh["words"] or fresh["model"] != "haiku" or not (tree / "half").exists() or "half way" not in (folder / "journal.md").read_text() or "msg_part5" not in (folder / "journal.md").read_text():
        wrong.append(f"the new agent does not go on where the old one was: {fresh}")
    t.ok("before the new one has called", "tell", "1", "hello", says=["Written into the thread of part 1"])
    if swarm:
        t.session = "s-5"
        t.ok("the new one takes another name", "tell", "main", "y", says=["behind the ghost"])
        t.session = "s-main"
        t.ok("and is reached by it", "tell", "1", "z", says=["behind the ghost"])
        if t.inbox()["said"][-1]["to"] != "Part 1 (2)":
            wrong.append(f"the new agent is not reached by its new name: {t.inbox()['said'][-1]}")

    # the same repo twice
    for n in "123":
        t.ok("approved", "set", n, "state=can start")
    t.ok("1 is out", "set", "1", "state=out")
    t.ok("2 is ready", "set", "2", "state=ready")
    t.ok("4 is approved", "set", "4", "state=can start")
    t.ok("4 begins", "set", "4", "state=building", says=["take in its branch first: greetings-2"])

    # an agent that nobody knows yet, while the Inbox is off: its place says who it is
    (t.home / "down").touch()
    t.session = "s-unknown"
    done = t.call("set", "1", "state=out", at=tree)
    if "only the main agent does that, and you are the agent of part 1" not in done.stderr:
        wrong.append(f"a part changes the list while the Inbox is off: {done.stdout} {done.stderr}")
    (t.home / "down").unlink()
    t.session = "s-main"

    if swarm:   # a new session of the main agent only looks, and from then on it is the one that the parts reach
        t.session = "s-main-2"
        t.ok("a new main agent", "look")
        t.session = "s-3"
        t.ok("a part writes to it", "tell", "main", "z", says=["behind the ghost"])
        if t.inbox()["said"][-1]["to"] != "Main (2)":
            wrong.append(f"the parts still write to the main agent before: {t.inbox()['said'][-1]}")
        t.session = "s-main-2"

    # the end
    t.no("not all are out", "end", says="part 2, 3 and 4 is not out and not dropped")
    for n in "234":
        t.ok("out", "set", n, "state=out")
    t.no("work that is not committed", "end", says="the worktree of part 1 holds work that is not committed")
    (tree / "half").unlink()
    t.no("a part that has not closed its thread", "end", says="part 1, 2, 3 and 4 has not closed its thread")
    for journal in t.home.glob(".towpath/threads/*/greetings-?/journal.md"):
        journal.write_text(journal.read_text() + "\nThe thread is not closed yet, the messages are still to be copied.\n")
    t.no("it says that it is not closed", "end", says="part 1, 2, 3 and 4 has not closed its thread: the last line")
    for journal in t.home.glob(".towpath/threads/*/greetings-?/journal.md"):
        journal.write_text(journal.read_text() + "\nThe thread is closed.\n")
    t.no("nothing is copied", "end", says="its folder saved/ holds no copy")
    t.close()
    t.ok("end", "end", says=["4 worktrees are removed", "The conversations of these parts are still in the person's list", *(f"greetings-{n} --messages " for n in "1234"), "--archive yes"])
    if (t.space / ".towpath").exists() or any(a["run"] != "stopped" and a["state"] != "ended" for a in t.inbox()["agents"].values()) or "greetings-1" not in sh(t.space / "greeter", "git branch"):
        wrong.append(f"after the end: {t.inbox()['agents']}")
    t.until("the watcher ends", lambda: not program.watched(t))


MINE = '[default.ship]\nshipped_by = "agent"\nreview = "approval"\n'


def ready(settings, needs=("nothing", "1", "1", "2, 3"), method="SQUASH", verified=(), main="main"):
    """Four parts in three repos, all of them built, approved and ready. Part 4 stands on the branch of part 2, in the same repo.
    `settings`: the towpath.toml of each repo that has one. `verified`: the parts for which nobody said yes. `main`: the branch that the server
    calls its main one since a while, which this computer does not know yet"""
    text = "x\n\n## Parts\n\n" + "".join(f"- [ ] {n}. {r}: x\n  - State: designing · Needs: {need}\n" for n, r, need in zip((1, 2, 3, 4), ("greeter", "page", "bot", "page"), needs))
    t = Try(text)
    t.repos("greeter", "page", "bot")
    for name in ("greeter", "page", "bot"):
        sh(t.space / name, f"git pull -q origin main; printf '%s' '{settings.get(name, '')}' > towpath.toml; git add .; git commit -qm settings; git push -q origin main; git remote set-url origin git@github.invalid:house/{name}.git")
        if main != "main":
            sh(t.home, f"git -C {name}.git branch {main} main; git -C {name}.git symbolic-ref HEAD refs/heads/{main}; git clone -q {name}.git {name}-3; cd {name}-3; echo c > c; git add .; git commit -qm c; git push -q origin {main}")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"))
    for n in "1234":
        t.ok("start", "start", n)
    t.tree = {n: t.space / f".towpath/greetings/{n}/{r}" for n, r in ((1, "greeter"), (2, "page"), (3, "bot"), (4, "page"))}
    t.pulls = {"greeter": {"pulls": {"1": {"branch": "greetings-1"}}, "method": method}, "page": {"pulls": {"2": {"branch": "greetings-2"}, "4": {"branch": "greetings-4"}}, "method": method}, "bot": {"pulls": {"3": {"branch": "greetings-3"}}, "method": method}}
    (t.home / "pulls.json").write_text(json.dumps(t.pulls))
    for n in (1, 2, 3, 4):
        if n == 4:
            sh(t.tree[4], "git merge -q greetings-2")
        t.build(n, f"part {n}", noted=n not in verified)
        if n in verified:
            sh(t.tree[n], f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note verified --thread greetings-{n} HEAD")
        t.ok("its plan is approved", "set", str(n), "state=can start")
        t.ok("ready", "set", str(n), "state=ready", f"pull=house/{t.tree[n].name}#{n}")
    return t


def way_out():
    """Everything by the agent, in both ways to merge"""
    for method, main in (("SQUASH", "main"), ("MERGE", "main"), ("SQUASH", "next")):
        t = ready({name: MINE for name in ("greeter", "page", "bot")}, method=method, main=main)
        t.no("nobody has checked it", "out", "approved=msg_yes", says="nobody has checked the whole")
        t.ok("check", "check", says=["with part 2 at", "with part 3 at"])
        whole = t.space / ".towpath/greetings/whole"
        if [(whole / r / "work").read_text() for r in ("greeter", "page", "bot")] != ["part 1\n", "part 2\npart 4\n", "part 3\n"]:
            wrong.append("the versions do not lie beside each other")
        t.no("without a yes to the whole", "out", says="with the yes of the person")
        t.no("with a yes of the agent", "out", "approved=msg_plan", says="is no message of the person")
        t.no("with a yes from before the check", "out", "approved=msg_early", says="msg_early is older than the check of the whole")
        t.no("with words", "out", "approved=nobody said anything", says="is no id of a message")
        t.ok("out", "out", "approved=msg_yes", says=["Part 1 is out", "Part 2 is out: within part 4", "Part 3 is out", "Part 4 is out"])
        if (t.home / "merges").read_text().split() != ["greeter#1", "bot#3", "page#4"] or t.server("page") != "part 2\npart 4\n":
            wrong.append(f"{method}: merged {(t.home / 'merges').read_text().split()}, and the page has {t.server('page')}")
        if main != "main" and ("work" in sh(t.home, "git -C page.git ls-tree --name-only main").split() or not (whole / "page/c").exists()):
            wrong.append("the work did not begin from the branch that the server calls its main one, or went to another")
        t.ok("nothing is left", "out", "approved=msg_yes", says=["Every part is out already"])
        t.close()
        t.ok("end", "end")
        if (t.space / ".towpath").exists() or "whole" in sh(t.space / "page", "git worktree list"):
            wrong.append("the check of the whole left something behind")


def pressed():
    """The repos leave it to the person, and the person allowed it to the threads of the parts. It ends with them"""
    t = ready({})
    t.ok("check", "check")
    files = [f for n, r in ((1, "greeter"), (4, "page")) for f in t.allowed(f"{r}/greetings-{n}", **({"way": "push"} if n == 1 else {}))]
    t.allowed("house/greetings")
    t.ok("one is left to the person", "out", "approved=msg_yes", says=["gh pr merge 3 -R github.invalid/house/bot"], steps=False)
    if "bot#3" in ((t.home / "merges").read_text() if (t.home / "merges").exists() else ""):
        wrong.append("a part went out without the press of its own thread")
    if "greeter#1" in ((t.home / "merges").read_text() if (t.home / "merges").exists() else ""):
        wrong.append("the thread of part 1 pushes to the main branch, and its pull request was merged")
    files += t.allowed("bot/greetings-3")
    t.ok("part 4 holds part 2, and that is left to the person", "out", "approved=msg_yes", says=["Part 3 is out", "The person brings out part 2 and 4", "gh pr merge 4"], steps=False)
    if "page#4" in (t.home / "merges").read_text():
        wrong.append("a part went out within another one, without the press of its own thread")
    files += t.allowed("page/greetings-2")
    t.ok("out", "out", "approved=msg_yes", says=["Part 2 is out: within part 4", "Part 4 is out"])
    t.close()
    t.ok("end", "end")
    left, kept = [str(f) for f in files if f.exists()], len([f for f in t.home.glob(".towpath/threads/*/greetings-?/saved/*") if f.name != "messages.json"])
    if left or kept != 8:
        wrong.append(f"after the end the press still holds: {left}, and {kept} files are kept")


HAND = f"import sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(PROGRAM.parent)!r}); import parts; parts.repo.hand = lambda: 'button'; parts.main(sys.argv[1:])"


def by_themselves():
    """The person lets some parts decide by themselves, with one press. Those ask no more, and the others ask as before"""
    t = Try(TEXT)
    t.repos("greeter", "page", "bot")
    t.no("before there is a list", "alone", "all", says="no list yet")
    t.ok("make", "make", str(t.home / "text.md"))
    t.no("a part that is not there", "alone", "7", says="there is no part 7")
    t.no("a step at which a part asks", "alone", "1", "autonomy=gates", says="At the other steps a part asks")
    t.no("a kind of work that the repo does not have", "alone", "1", "kind=docs", says="has no kind of work docs")
    press = t.press
    pressed = lambda: sorted(f"{f.parent.name}/{f.stem}" for f in t.home.glob(".towpath/allowed/*/*.json"))

    said = t.ok("one card for two parts", "alone", "1,2", says=["Part 1 and 2 wait for the person's press", "- **1.** greeter: gives the greeting", "- **2.** page: shows the greeting", "| | Their repos | These parts, after your press |", "Let part 1 and 2 decide by themselves", "`gates`", "`full`", "No other part gets this"], steps=False)
    if "3.** bot" in said or said.count("`gates`") != 1 or said.count(":::run") != 1 or "|" in said[said.index(":::run"):]:
        wrong.append(f"the card: {said}")
    if not said.endswith((file := (t.folder / "card-1-2.md").read_text())) or not file.startswith("- **1.** greeter") or str(t.folder / "card-1-2.md") not in said:
        wrong.append(f"the file of the card: {file}")
    t.no("nobody has pressed yet", "start", "1", says="the person has not pressed the card")
    t.ok("a part that the card does not name begins", "start", "3")
    if "own hand" not in (press("the agent presses by itself", said, good=False, hand=False) or "") or pressed():
        wrong.append(f"an agent pressed: {pressed()}")
    t.ok("the smaller step says what it means for a part", "alone", "2", "autonomy=design", says=["`design`: the plan of the whole stays yours"], steps=False)
    newer = t.ok("other values", "alone", "2", "autonomy=full", "ask=security", says=["Let part 2 decide by itself", "no longer irreversible, spending, decided, breaking, dependency"], steps=False)
    if "changed since" not in (press("the card from before, of which one part has changed", said, good=False) or "") or pressed():
        wrong.append(f"a press on an old card gave something: {pressed()}")
    said = t.ok("the card once more", "alone", "1,2", says=["Let part 1 and 2", "| | Its repo | This part, after your press |"], steps=False)
    press("the press", said)
    if pressed() != ["greeter/greetings-1", "page/greetings-2"]:
        wrong.append(f"one press for two parts gave it to {pressed()}")
    press("the same card again", said, good=False)
    press("a card that the press has overtaken", newer, good=False)
    t.ok("look", "look", says=["decides by itself (full)"])
    if "4. page: a switch for the language\n   list: designing · agent: not started · asks in the main thread\n" not in t.call("look").stdout:
        wrong.append("a part that nobody named decides by itself")
    t.ok("start", "start", "1")
    t.ok("start", "start", "2")
    by = {a["name"][0]: a for a in t.inbox()["agents"].values()}
    for n, sign in (("1", "You decide by yourself, at autonomy = full"), ("2", "You decide by yourself"), ("3", "The yes to your plan does not start the build")):
        if sign not in by[n]["words"] or n == "3" and "You decide by yourself" in by[n]["words"]:
            wrong.append(f"the first words to part {n}: {by[n]['words']}")
    # what a part says to the main agent
    t.session = by["3"]["session"]
    t.no("a part takes the freedom that others got", "tell", "main", "PLANNED: plan.md", says="you do not decide by yourself")
    t.no("a part gives it to itself", "alone", "3", says="only the main agent does that")
    t.ok("it asks as before", "tell", "main", "ASK: a comma or an exclamation mark?")
    t.session = by["1"]["session"]
    t.ok("its plan stands", "tell", "main", "PLANNED: plan.md")
    t.no("a question that is its own", "tell", "main", "ASK: at the top or at the bottom?", says="you decide by yourself")
    t.ok("a critical decision", "tell", "main", "ASK: security: may the page keep the name of the visitor?")
    t.session = by["2"]["session"]
    t.no("a decision that this part may take", "tell", "main", "ASK: decided: other words than the plan?", says="It can be: security. ")
    t.session = "s-main"
    t.ok("a smaller step needs no new press", "alone", "2", "autonomy=design", says=["may decide by itself already"], steps=False)
    t.session = by["2"]["session"]
    t.ok("at design the plan of the whole stays the person's", "tell", "main", "ASK: decided: the page has no place for the greeting")
    t.session = "s-main"
    # what counts as a version that is ready
    t.tree = {n: t.space / f".towpath/greetings/{n}/{r}" for n, r in ((1, "greeter"), (2, "page"), (3, "bot"))}
    for n in (1, 3):
        t.build(n, f"part {n}", noted=False)
        sh(t.tree[n], f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note verified --thread greetings-{n} HEAD")
        at = t.home / f".towpath/threads/{t.tree[n].name}/greetings-{n}/reports"
        at.mkdir()
        (at / "verify.md").write_text("Good.\n")
        t.session = by[str(n)]["session"]
        if n == 3:
            t.no("verified is not enough for a part that asks", "tell", "main", "READY: x", says="the person has not said that it is right")
        else:
            t.no("nobody has seen what it decided", "tell", "main", "READY: x", says="summary.md")
            (at / "summary.md").write_text("The greeting is Hej.\n")
            t.ok("ready without a yes", "tell", "main", "READY: x")
        t.session = "s-main"
    # taken back
    t.ok("taken back", "alone", "1", "not", says=["Part 1 asks the person again"], steps=False)
    t.session = by["1"]["session"]
    t.no("from then on it asks", "tell", "main", "READY: x", says="the person has not said that it is right")
    t.session = "s-main"
    if "`full`" not in t.ok("and more needs a new press", "alone", "1", steps=False):
        wrong.append("a part got back without a press what was taken from it")

    # The yes to the whole is the one for the parts that decided by themselves
    files = {"greeter": '[default]\nautonomy = "full"\n' + MINE.replace("approval", "guided"), "page": '[default]\nautonomy = "design"\n' + MINE, "bot": MINE}
    t = ready(files, needs=("nothing", "1", "1", "1"), verified=(1, 2))
    t.no("verified, and nobody lets them decide", "check", says="the person has not said that it is right")
    t.ok("the files of their repos allow it", "alone", "1", says=["Part 1 may decide by itself already"], steps=False)
    t.ok("the files of their repos allow it", "alone", "2", "autonomy=design", says=["Part 2 may decide by itself already"], steps=False)
    t.no("before the rest, without a yes", "out", "1", "why=the plan says so", says="the person has seen nothing of it")
    t.no("before the rest, with a yes from before it was ready", "out", "1", "why=the plan says so", "approved=msg_early", says="msg_early is older")
    t.ok("before the rest", "out", "1", "why=the plan says so", "approved=msg_yes", says=["Part 1 is out"])
    said = t.ok("check", "check", says=["The person has seen nothing of part 2", "greetings-2/reports/summary.md"])
    if wanted(said) != (set(), {}):   # its repo wants no such review, and the part of the one that does is out
        wrong.append(f"documents are wanted for {wanted(said)}: {said}")
    t.ok("the button looks only", "button", says=["is brought out by you"])
    t.no("without a yes", "out", says="with the yes of the person")
    t.no("with a yes from before the check", "out", "approved=msg_early", says="older than the check")
    t.ok("out", "out", "approved=msg_yes", says=["Part 2 is out", "Part 3 is out", "Part 4 is out"])

    t = ready({"greeter": '[default]\nautonomy = "full"\n', "page": '[default]\nautonomy = "full"\n'}, verified=(1, 2, 4))
    t.ok("the files allow it", "alone", "1,2,4", steps=False)
    said = t.ok("check", "check", says=["part 1, 2 and 4"])
    ns, repos = wanted(said)
    if ns != {1, 2, 4} or set(repos) != {"greeter", "page"} or "guided review" in said:
        wrong.append(f"the documents of the whole are wanted for part {ns}, with the repos {repos}: {said}")
    patch = (t.folder / "evidence/whole.patch").read_text()
    if "+++ b/greeter/work\n@@ -0,0 +1 @@\n+part 1\n" not in patch or "+++ b/page/work\n@@ -0,0 +1,2 @@\n+part 2\n+part 4\n" not in patch or "bot" in patch:
        wrong.append(f"the patch of what the person has not seen: {patch}")
    t.ok("the press of the person is their yes", "button", says=["The person brings out part 1, 2, 3 and 4"])


def freedom():
    """What a part may do is never more than what the person was told, and holds for the kind of work that they were told"""
    t = Try(TEXT)
    t.repos("greeter", "page", "bot")
    for name, text in (("greeter", '[default]\nautonomy = "full"\n'), ("page", '[default]\nautonomy = "full"\n[docs]\nautonomy = "gates"\n'), ("bot", '[default]\nask = ["security"]\n')):
        sh(t.space / name, f"git pull -q origin main; printf '%s' '{text}' > towpath.toml; git add .; git commit -qm settings; git push -q origin main")
    t.ok("make", "make", str(t.home / "text.md"))
    state = lambda n: json.loads((t.folder / "parts.json").read_text())["states"][str(n)]
    # what nobody names stays as it was
    t.ok("less than the file allows", "alone", "1", "autonomy=design", says=["may decide by itself already (design)"], steps=False)
    t.ok("one more question", "alone", "1", "ask=irreversible,spending,decided,security,breaking,dependency", says=["(design)"], steps=False)
    t.no("a decision that does not exist", "alone", "1", "ask=colour", says="there is no colour")
    # kinds of work
    t.no("a repo with several kinds", "alone", "1,2,3", says="Say of which kind part 2 is")
    t.no("not one of its kinds", "alone", "2", "kind=shop", says="has no kind of work shop")
    if (t.home / ".towpath/threads/page/greetings-2").exists() or (t.home / ".towpath/threads/bot/greetings-3").exists():
        wrong.append("a call that was refused left something behind")
    said = t.ok("its kind", "alone", "2,3", "kind=docs", says=["For part 2 it holds for work of the kind docs", "**You are still asked about:** access and what is stored about people.\n", "**You are still asked about:** what cannot be undone or what others see; money;"])
    if [state(n) for n in (2, 3)] != ["waits for you: your press on the card"] * 2:
        wrong.append(f"the list while the parts wait for the press: {[state(n) for n in (2, 3)]}")
    t.press("the press", said)
    t.ok("start", "start", "2")
    if state(2) != "designing" or state(3) == "designing":
        wrong.append(f"the list after one of them was started: {state(2)}, {state(3)}")
    if "of the kind docs only" not in [a for a in t.inbox()["agents"].values()][-1]["words"]:
        wrong.append("a part does not hear for which kind of work it is free")
    t.ok("the others ask again", "alone", "3", "not")
    if state(3) != "designing":
        wrong.append(f"the list after the card was left: {state(3)}")
    t.tree = {2: t.space / ".towpath/greetings/2/page"}
    t.build(2, "part 2", noted=False)
    note = lambda kind: sh(t.tree[2], f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note verified --thread greetings-2 --kind {kind} HEAD")
    at = t.home / ".towpath/threads/page/greetings-2/reports"
    at.mkdir()
    (at / "verify.md").write_text("Good.\n")
    (at / "summary.md").write_text("x\n")
    note("default")
    t.session = [a for a in t.inbox()["agents"].values()][-1]["session"]
    t.no("another kind than the press was for", "tell", "main", "READY: x", says="is noted for the kind of work default")
    sh(t.tree[2], "git for-each-ref --format='%(refname)' refs/towpath/verified refs/towpath | grep default | xargs -n1 git update-ref -d")
    note("docs")
    t.ok("its own kind", "tell", "main", "READY: x")
    t.session = "s-main"
    # more than what was pressed: the program says what counts until the press
    if "asks again" in t.ok("fewer questions", "alone", "2", "ask=none", says=["Part 2 is at work already: tell it when the press has come", "**You are still asked about:** nothing."], steps=False):
        wrong.append("a part goes on by itself, and the main agent is told that it asks again")
    said = t.ok("the smaller step", "alone", "3", "autonomy=design")
    t.press("the press", said)
    t.ok("the larger step", "alone", "3", "autonomy=full", says=["Until then part 3 asks again"])

    # A part that goes out before the rest: the yes is for the version that was ready
    t = ready({"greeter": '[default]\nautonomy = "full"\n' + MINE}, verified=(1,))
    t.ok("the file allows it", "alone", "1", steps=False)
    t.build(1, "towpath", noted=False)
    sh(t.tree[1], "printf '%s' '[default]' >> towpath.toml; git commit -qam rules")
    sh(t.tree[1], f"GIT_CONFIG_GLOBAL={t.home}/gitconfig git push -q origin HEAD:greetings-1; git -C {t.home}/greeter.git update-ref refs/pull/1/head refs/heads/greetings-1; HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note verified --thread greetings-1 HEAD")
    t.no("another version than the one that was ready", "out", "1", "why=the plan says so", "approved=msg_yes", says="has another version than the one that was ready")
    t.ok("check", "check", says=["PART 1 CHANGES towpath.toml"])
    t.ok("ready again", "set", "1", "state=ready")
    t.no("the yes from before", "out", "1", "why=the plan says so", "approved=msg_early", says="is older")


def changes_of_specs():
    """Where the person approves each OpenSpec change, a part that decides by itself does not wait for that. The card says it"""
    t = Try(TEXT)
    t.repos("greeter", "page", "bot")
    for name, text in (("greeter", '[default.build]\nopenspec = "approve"\n'), ("page", '[default.build]\nopenspec = "write"\n'), ("bot", '[default]\nautonomy = "full"\n[default.build]\nopenspec = "approve"\n[docs]\nwhen = "Only text changes"\n[docs.build]\nopenspec = "none"\n')):
        sh(t.space / name, f"git pull -q origin main; printf '%s' '{text}' > towpath.toml; git add .; git commit -qm settings; git push -q origin main")
    t.ok("make", "make", str(t.home / "text.md"))
    row = "| Your yes to each OpenSpec change | `approve`: you approve each change before it is built | `write`: the changes are written, and nobody asks you |"

    def counts(n, repo, value, kind="default"):
        global count
        count += 1
        said = sh(t.space / repo, f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py settings --thread greetings-{n} --kind {kind}")
        if f"\nbuild.openspec = {value}\n" not in said:
            wrong.append(f"part {n} in {repo}, for work of the kind {kind}: openspec is not {value}: {said}")

    said = t.ok("the card names it", "alone", "1", says=[row, "| How far the agent goes by itself |"], steps=False)
    counts(1, "greeter", "approve")
    t.press("the press", said)
    counts(1, "greeter", "write")
    t.ok("a smaller step keeps it, with no new press", "alone", "1", "autonomy=design", says=["may decide by itself already (design)"], steps=False)
    counts(1, "greeter", "write")
    if "OpenSpec" in t.ok("nobody asked before", "alone", "2", steps=False):
        wrong.append("the card takes away a yes that nobody wanted")
    counts(2, "page", "write")
    # the person wants the yes to each change in this one part, which its repo does not ask for: that is stricter, so it stays, and the card says it
    sh(t.space / "page", f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py override --thread greetings-2 build.openspec=approve")
    said = t.ok("an own wish stands on the card", "alone", "2", says=["each OpenSpec change before it is built, as you wanted for this part"], steps=False)
    if row in said:
        wrong.append(f"the card takes away what the person wanted for this part: {said}")
    t.press("the press", said)
    counts(2, "page", "approve")
    # a repo whose file lets the agent decide all but this
    said = t.ok("only the yes to the changes is left", "alone", "3", "kind=default", says=["Part 3 waits for the person's press", row], steps=False)
    if "How far the agent goes" in said:
        wrong.append(f"the card asks for what the file allows already: {said}")
    t.no("nobody has pressed yet", "start", "3", says="the person has not pressed the card")
    t.press("the press", said)
    counts(3, "bot", "write")
    t.ok("start", "start", "3")
    t.ok("taken back", "alone", "1", "not", steps=False)
    counts(1, "greeter", "approve")
    if row not in t.ok("and more needs a new press", "alone", "1", steps=False):
        wrong.append("a part got back without a press that it does not wait for the yes to a change")
    counts(1, "greeter", "approve")


def edges():
    """Threads that were there: what is taken for closed, how it is given back, and that never two agents work in one place"""
    t = Try(TEXT.replace("bot: answers with the greeting", "bot: answers with the greeting (the thread on-main)"))
    t.repos("greeter", "page", "bot")
    t.ok("make", "make", str(t.home / "text.md"))
    old = t.home / ".towpath/threads"

    def there(repo, name, last="- x", branch=None, how="true", then="Build."):
        at = old / repo / name
        at.mkdir(parents=True)
        (at / "journal.md").write_text(f"# {name}\n\n**Project:** {t.space / repo} · **Branch:** {branch or name} · **Messages:** x\n**Next:** {then}\n\n## Idea\nx\n\n{last}\n")
        sh(t.space / repo, f"git branch {name}; {how}")
        return at
    for name, last, then in (("about-closed", "It builds on the thread closed-engine.", "Build."), ("issue", "- x", "Build. Issue #12 is closed, and nothing waits."), ("not-yet", "The thread is closed when the last piece is out.", "Build."),
                             ("other", "The engine thread is closed, so piece 2 can begin.", "Build."), ("parser", "Closed the gap in the parser.", "Build.")):
        there("greeter", name, last, then=then)
        t.ok(name, "take", "1", name, says=["its worktree"])
        t.no("twice", "take", "1", name, says="To give it back: take 1 not")
        t.ok("given back", "take", "1", "not", says=["is as it was"])
        if (old / "greeter" / name / "part-of.md").exists() or (t.space / ".towpath/greetings/1").exists() or name not in sh(t.space / "greeter", "git branch"):
            wrong.append(f"{name} was not given back as it was")
    for name, last in (("by-name", "The thread by-name is closed."), ("by-date", "2026-12-23: closed."), ("has-been", "The thread has been closed."), ("after-drop", "The thread is closed after its part was dropped.")):
        there("greeter", name, last)
        t.ok(name, "take", "1", name, says=["It is closed, by its line"])
        t.ok("given back", "take", "1", "not")
    mine = there("greeter", "ended", "**The thread is closed.** 2026-12-23")
    t.ok("a closed one", "take", "1", "greeter/ended", says=["It is closed, by its line"])
    t.no("it gets no agent", "start", "1", says="is a thread that is closed")
    t.no("and decides nothing", "alone", "1", says="a closed thread")
    t.ok("given back", "take", "1", "not")
    t.ok("it goes on", "take", "1", "ended", "closed=no", says=["its worktree"])
    # an agent and a session never share a thread
    (t.home / ".towpath/sessions").mkdir(exist_ok=True)
    (t.home / ".towpath/sessions/s-old").write_text(f"{mine}\t{t.space / 'greeter'}\n")
    t.agent("lch_old", id="lch_old", session="s-old", state="working", run=None, thread={"id": "msg_before"}, blocked=None, name="old", last_seen_at=None)
    t.no("a session works on it again", "start", "1", says="a session is at work on ended")
    (t.home / ".towpath/sessions/s-old").write_text(f"{mine}\t{t.space / 'greeter'}\n{old / 'greeter/other'}\t{t.space / 'greeter'}\n")
    t.ok("a wish that nobody pressed for", "alone", "1", "autonomy=design")
    t.ok("taken back", "alone", "1", "not")
    (mine / "thread.toml").write_text('autonomy = "design"\n')
    said = t.ok("that session is at another thread now, and the part waits for the press", "alone", "1", "autonomy=full")
    t.press("the press", said)
    t.ok("start", "start", "1")
    (t.home / ".towpath/sessions/s-old").write_text(f"{mine}\t{t.space / 'greeter'}\n")
    # dropped, it is free at once, and as a part it is one again
    t.ok("dropped", "set", "1", "state=dropped: later")
    if (mine / "part-of.md").exists() or any(json.loads(f.read_text())["values"].get("default") for f in t.home.glob(".towpath/allowed/greeter/*")):
        wrong.append("a dropped thread is a part still, or keeps the freedom of one")
    if (mine / "thread.toml").read_text().count('autonomy = "design"') != 1:
        wrong.append("a dropped thread does not want what it wanted before")
    t.ok("it comes back", "set", "1", "state=designing")
    if not (mine / "part-of.md").exists():
        wrong.append("a thread that came back does not know that it is a part")
    agent = next(id for id, a in t.inbox()["agents"].items() if id != "lch_old")
    t.agent(agent, state="ended")
    t.no("the person went on in it meanwhile", "start", "1", says="a session is at work on ended")
    t.list.write_text(t.list.read_text().replace("- [ ] 1. ", "- 1. ", 1).replace("State: designing", "State: dropped: by hand", 1))
    t.ok("the person drops it by hand", "show")
    if (mine / "part-of.md").exists():
        wrong.append("a thread that the person dropped by hand is a part still")
    # places where no agent works
    t.no("the list names a thread that nobody took", "alone", "3", says="Take it first: take 3 on-main")
    t.no("the list names a thread that nobody took", "start", "3", says="Take it first: take 3 on-main")
    there("bot", "on-main", branch="main")
    t.no("the main branch", "take", "3", "on-main", says="the main branch, and a part has a branch of its own")
    there("bot", "open-here", how="git switch -q open-here")
    t.no("the person's own checkout", "take", "3", "open-here", says="the person's own checkout")
    there("bot", "lost-tree", how=f"git worktree add -q {t.home}/lost lost-tree; rm -r {t.home}/lost")
    t.no("a worktree that is gone", "take", "3", "lost-tree", says="git worktree prune")
    at = there("bot", "in-idea", branch="none yet", how="git branch -q -D in-idea")
    t.ok("nothing is built yet", "take", "3", "in-idea", says=["its branch in-idea", "no plan yet"])
    t.ok("given back", "take", "3", "not")
    if "in-idea" in sh(t.space / "bot", "git branch"):
        wrong.append("the branch that `take` made stays behind")
    (at / "reports").mkdir()
    (at / "reports/build.md").write_text("x\n")
    t.no("something is built, and nobody says where", "take", "3", "in-idea", says="Say which one holds the work: branch=...")
    (t.home / ".towpath/sessions/s-main").write_text(f"{at}\t{t.space / 'bot'}\n")
    t.agent("lch_main", id="lch_main", session="s-main", state="working", run=None, thread={"id": "msg_1"}, blocked=None, name="main", last_seen_at=None)
    sh(t.space / "bot", "git branch in-idea")
    t.ok("the main agent did that thread itself once", "take", "3", "in-idea", "branch=in-idea")
    t.ok("given back", "take", "3", "not")
    (t.home / ".towpath/sessions/s-idea").write_text(f"{at}\t{t.space / 'bot'}\n")
    (t.home / "down").touch()
    t.no("the Inbox is off", "take", "3", "in-idea", "branch=in-idea", says="the Inbox does not answer")
    (t.home / "down").unlink()
    # at the end, a thread that goes on alone keeps the worktree that somebody works in
    for n in "234":
        t.ok("dropped", "set", n, "state=dropped: later")
    tree = t.space / ".towpath/greetings/1/greeter"
    said = t.ok("end", "end", says=["The worktree of part 1, which was dropped, stays"])
    if not tree.exists() or "archive.py" in said:
        wrong.append(f"the end took the worktree of somebody who works in it, or takes their conversation off the list: {said}")


def existing():
    """Threads that were there before become parts. Nothing that stands in them changes, and what is theirs stays"""
    t = Try(TEXT)
    t.repos("greeter", "page", "bot")
    t.ok("make", "make", str(t.home / "text.md"))
    old = t.home / ".towpath/threads"
    before = {}

    def there(repo, name, head, last, branch, how=""):
        at = old / repo / name
        (at / "reports").mkdir(parents=True)
        (at / "journal.md").write_text(f"# {name}\n\n**Project:** {head} · **Branch:** `{branch}`, from `origin/main`, in a worktree of its own · **Pull request:** none yet · **Messages:** Plannotator Inbox, msg_before\n**Next:** Build.\n\n## Idea\nx\n\n{last}\n")
        (at / "plan.md").write_text("# The plan\n")
        sh(t.space / repo, f"git branch {branch}; {how}")
        before[at] = {f: f.read_bytes() for f in at.rglob("*") if f.is_file()}
        return at
    unchanged = lambda at: {f: f.read_bytes() for f in before[at]} == before[at]

    done = there("greeter", "the-list", t.space / "greeter", "Closed on 2026-12-23.", "the-list")
    mine = there("page", "shows-it", t.space / "page", "- x", "shows-it", "mkdir -p ../elsewhere; git worktree add -q ../elsewhere/shows-it shows-it; cd ../elsewhere/shows-it; echo new > work; git add .; git commit -qm new; echo more > open")
    plain = there("bot", "answers", "bot", "The thread is not closed yet.", "bot/answers")
    lead = there("bot", "leads", t.space / "bot", "- x", "leads")
    (lead / "parts.json").write_text("{}")
    other = there("bot", "elsewhere", t.home / "greeter-2", "- x", "elsewhere")
    theirs = there("bot", "theirs", t.space / "bot", "- x", "theirs")
    (theirs / "part-of.md").write_text("# This thread is a part of a larger work\n")
    there("page", "old-page", t.space / "page", "The thread is closed.", "old-page")
    lost = there("bot", "lost", t.space / "bot", "- x", "lost", "git branch -D lost")
    for name, words, says in (("no such thread", ("3", "nothing"), "there is no thread in"), ("a main thread", ("3", "leads"), "is a main thread itself"), ("a part of another work", ("3", "theirs"), "is a part of a larger work already"), ("another repo", ("3", str(other)), "is a thread of"),
                              ("a thread of another part's repo", ("3", str(mine)), "is a thread of"), ("no such branch", ("3", "lost"), "branch=..."), ("no such part", ("9", "answers"), "there is no part 9")):
        t.no(name, "take", *words, says=says)
    # a session is at work on it
    (t.home / ".towpath/sessions").mkdir(exist_ok=True)
    (t.home / ".towpath/sessions/s-old").write_text(f"{mine}\t{t.space / 'page'}\n")
    t.agent("lch_old", id="lch_old", session="s-old", state="working", run=None, thread={"id": "msg_before"}, blocked=None, name="old", last_seen_at=None)
    t.no("a session is at work on it", "take", "2", "shows-it", says="a session is at work on shows-it")
    t.agent("lch_old", state="idle")

    t.ok("a finished one", "take", "1", "the-list", says=["It is closed, by its line \"Closed on 2026-12-23.\", so it gets no agent", "Its work is on origin/main"])
    t.ok("its work is out", "set", "1", "state=out")
    t.no("it gets no agent", "start", "1", says="part 1 is out")
    t.ok("a closed one leaves no file in its folder", "take", "4", "old-page", says=["it gets no agent"])
    t.no("for two parts", "take", "2", "old-page", says="is a part of a larger work already")
    said = t.ok("an open one", "take", "2", "shows-it", says=["which was there before and stays at the end", "holds work that is not committed", "It has plan.md. 1 commits are not on origin/main", "A session of it is still open"])
    t.no("twice", "take", "2", "shows-it", says="has a thread already")
    t.ok("one without a worktree", "take", "3", "answers", says=["its branch bot/answers", str(t.space / ".towpath/greetings/3/bot")])
    for n in "23":
        t.ok("its plan was approved", "set", n, "state=can start")
        t.ok("start", "start", n)
    if not all(map(unchanged, before)):
        wrong.append("a thread that was taken in has changed")
    said = {a["name"][0]: a["words"] for a in t.inbox()["agents"].values() if a["id"] != "lch_old"}
    if not all(s in said["2"] for s in ("was there before the large work", str(mine), "elsewhere/shows-it", "The list says of your part now: can start")) or "msg_part2" not in (mine / "part-of.md").read_text():
        wrong.append(f"the first words to a thread that was there: {said['2']}")
    if sh(t.space / ".towpath/greetings/3/bot", "git branch --show-current").strip() != "bot/answers":
        wrong.append("part 3 works on another branch than its thread")
    # the way out is the same as for every part, and what was there before stays
    t.tree = {2: t.space / "elsewhere/shows-it"}
    sh(t.tree[2], "git add .; git commit -qm more")
    sh(t.tree[2], f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note approved --thread {mine} HEAD")
    t.ok("ready", "set", "2", "state=ready")
    said = t.ok("dropped", "set", "3", "state=dropped: later", says=["so it stays open for the person"])
    t.ok("dropped", "set", "4", "state=dropped: later")
    t.ok("check", "check", says=["with part 2 at"])
    if (t.space / ".towpath/greetings/whole/page/open").read_text() != "more\n":
        wrong.append("the check of the whole does not hold the work of a thread that was there")
    t.ok("out by hand", "set", "2", "state=out")
    t.no("it has not closed its thread", "end", says="part 2 has not closed its thread")
    (mine / "journal.md").write_text((mine / "journal.md").read_text() + "\nThe thread is closed.\n")
    (mine / "saved").mkdir()
    (mine / "saved/messages.json").write_text("[]")
    (t.tree[2] / "later").write_text("not committed\n")
    t.ok("end", "end", says=["1 worktrees are removed"])
    if not (t.space / "elsewhere/shows-it/later").exists() or (t.space / ".towpath").exists() or (plain / "part-of.md").exists() or not (mine / "part-of.md").exists():
        wrong.append("the end took away what was there before, or left what it made")
    if not all(unchanged(at) for at in before if at != mine):
        wrong.append("the end changed a thread that was there before")


def stops():
    """What may not go out, and what happens then"""
    mine = {name: MINE for name in ("greeter", "page", "bot")}
    t = ready(mine)
    t.ok("check", "check")
    t.pulls["bot"]["pulls"]["3"]["check"] = "FAILURE"
    (t.home / "pulls.json").write_text(json.dumps(t.pulls))
    t.no("a red check, seen before anything goes out", "out", "approved=msg_yes", says="Nothing went out. part 3: these checks did not end well")
    if (t.home / "merges").exists():
        wrong.append("something was merged although a part may not go out")
    t.pulls["bot"]["pulls"]["3"] |= {"check": "SUCCESS", "breaks": True}
    (t.home / "pulls.json").write_text(json.dumps(t.pulls))
    done = t.call("out", "approved=msg_yes")
    if not done.returncode or "STOPPED. Out: 1. Not out: 2, 3 and 4. Part 3 was refused" not in done.stderr or [t.says(n)[0] for n in (1, 2, 3, 4)] != ["out", "ready", "ready", "ready"]:
        wrong.append(f"a merge that is refused in the middle: {done.stdout} {done.stderr} {[t.says(n)[0] for n in (1, 2, 3, 4)]}")
    if "part 3" in (t.server("bot") or "") or t.server("page"):
        wrong.append("the rest went on after a refusal")
    now = json.loads((t.home / "pulls.json").read_text())
    now["bot"]["pulls"]["3"]["breaks"] = False
    (t.home / "pulls.json").write_text(json.dumps(now))
    t.ok("and the rest later", "out", "approved=msg_yes", says=["Part 3 is out", "Part 4 is out"])

    t = ready(mine)
    t.ok("check", "check")
    t.build(3, "changed", noted=False)
    t.no("a version without a yes", "out", "approved=msg_yes", says="as approved")
    t.note(3)
    t.no("a version that was not checked", "out", "approved=msg_yes", says="part 3 has another version than the one that was checked")
    t.ok("check again", "check")
    (t.tree[3] / "late").write_text("x")
    t.no("work that is not committed", "out", "approved=msg_yes", says="that is not committed")
    (t.tree[3] / "late").unlink()
    sh(t.home / "bot-2", "git pull -q origin main; echo c > c; git add .; git commit -qm c; git push -q origin main")
    t.no("somebody else changed the main branch", "out", "approved=msg_yes", says="the main branch of bot has moved")
    t.ok("check again", "check")
    t.ok("a part goes back to work", "set", "2", "state=building")
    t.no("the check of the whole", "check", says="part 2 is not ready yet")
    t.no("and the way out", "out", "approved=msg_yes", says="part 2 is not ready any more")

    t = ready(mine, needs=("nothing", "nothing", "nothing", "nothing"))
    t.no("early, without a reason", "out", "3", says="only where the approved plan says so")
    t.ok("early", "out", "3", "why=the plan lets it out early", says=["Part 3 is out"])
    if "part 3 goes out before the rest: the plan lets it out early" not in t.list.read_text() or t.server("bot") != "part 3\n":
        wrong.append("a part that goes out early")
    (t.tree[2] / "work").unlink()
    t.build(2, "other")
    t.no("two parts of one repo that do not fit", "check", says="does not fit onto what is there")


def dropped():
    """What a dropped part made does not go out within another one. What that one had from a third part is no fault"""
    t = ready({name: MINE for name in ("greeter", "page", "bot")})
    t.ok("part 4 needs it no more", "set", "4", "needs=3", "why=2 is dropped")
    t.ok("dropped", "set", "2", "state=dropped: not wanted")
    t.no("part 4 stands on the branch of part 2", "check", says="part 4 holds work of part 2, which is dropped")
    sh(t.tree[4], "git reset -q --hard HEAD^1; git merge -q --ff-only HEAD; git reset -q --hard main; echo 'part 4' > work; git add .; git commit -qm 'only part 4'")
    sh(t.tree[4], f"GIT_CONFIG_GLOBAL={t.home}/gitconfig git push -q --force origin HEAD:greetings-4; git -C {t.home}/page.git update-ref refs/pull/4/head refs/heads/greetings-4")
    t.note(4)
    t.ok("without it", "check", says=["with part 4 at"])
    t = ready({name: MINE for name in ("greeter", "page", "bot")})
    t.ok("check", "check")
    t.ok("part 4 needs it no more", "set", "4", "needs=nothing", "why=2 is dropped")
    t.ok("the person wants all but part 2", "set", "2", "state=dropped: not wanted")
    t.no("that was never tried", "out", "approved=msg_yes", says="part 2 was checked with the others and does not go out any more")
    t.no("nor may it go early", "out", "4", "why=x", says="part 4 holds work of part 2, which is dropped")
    if (t.home / "merges").exists():
        wrong.append("the work of a dropped part went out")


def names():
    """Two repos with the same last name, one of them a link, and a part that comes on the way"""
    t = Try("x\n\n## Parts\n\n- [ ] 1. web/api: x\n- [ ] 2. shop/api: y\n\n## Not affected\n- docs\n")
    for name in ("web", "shop"):
        (t.space / name).mkdir()
        sh(t.space, f"git init -q --bare -b main ../{name}-api.git; git clone -q ../{name}-api.git {name}/api; cd {name}/api; git switch -q -c main; echo a > a; printf '%s' '{MINE}way = \"push\"\n' > towpath.toml; git add .; git commit -qm a; git push -q origin main; git remote set-head origin -a")
    (t.space / "shop/api").rename(t.home / "elsewhere")
    (t.space / "shop/api").symlink_to(t.home / "elsewhere")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"))
    t.no("a new part without a reason", "add", "web/api: z", says="takes a reason")
    t.no("a new part in no repo", "add", "nowhere: z", "why=x", says="is no checkout of a repo")
    t.no("a new part that needs what is not there", "add", "web/api: z", "needs=7", "why=x", says="there is no such part")
    t.ok("a new part", "add", "web/api: z", "needs=1", "why=the person wants it", says=["Part 3 stands in the list"])
    text = t.list.read_text()
    if text.index("3. web/api: z") > text.index("## Not affected") or t.says(3) != ("designing", [1], "") or "part 3 is new: the person wants it" not in text:
        wrong.append(f"the new part: {text}")
    t.ok("dropped again", "set", "3", "state=dropped: x")
    for n in (1, 2):
        t.ok("start", "start", str(n))
        tree = next((t.space / f".towpath/greetings/{n}").iterdir())
        sh(tree, "echo b > b; git add .; git commit -qm b")
        sh(tree, f"HOME={t.home} GIT_CONFIG_GLOBAL={t.home}/gitconfig {PROGRAM.parent}/repo.py note approved --thread {t.home}/.towpath/threads/{'api' if n == 1 else 'elsewhere'}/greetings-{n} HEAD")
        t.ok("approved", "set", str(n), "state=can start")
        t.ok("ready", "set", str(n), "state=ready")
    t.ok("check", "check")
    t.ok("and once more", "check")
    if not all((t.space / ".towpath/greetings/whole" / r / "api/b").exists() for r in ("web", "shop")):
        wrong.append("two repos of one name do not lie beside each other")
    t.ok("out", "out", "approved=msg_yes", says=["Part 1 is out", "Part 2 is out"])
    t.close()
    t.ok("end", "end")
    if (t.space / ".towpath").exists():
        wrong.append("two repos of one name leave something behind")


def terminal():
    """What the person reads in a terminal of their own, the main agent has not read"""
    t = Try()
    t.ok("make", "make", str(t.home / "text.md"))
    t.list.write_text(t.list.read_text() + "- shop: closed\n")
    ours, theirs = os.openpty()
    env = {"PATH": f"{t.home / 'bin'}:{os.environ['PATH']}", "HOME": str(t.home)}
    done = subprocess.run([PROGRAM, "--thread", "greetings", "show"], cwd=t.home, env=env, stdin=theirs, stdout=theirs, stderr=theirs, timeout=60)
    os.close(theirs)
    os.close(ours)
    if done.returncode:
        wrong.append("show does not work in a terminal")
    t.no("the main agent has not seen it", "set", "1", "state=can start", says="changed the list by hand")


def button():
    """The person ships one repo, and the agent the others. The button is pressed as it stands"""
    def press(t, said):
        command = said.split("Exactly this command:\n\n")[1].split("\n\n")[0]
        env = {"PATH": f"{t.home / 'bin'}:{os.environ['PATH']}", "HOME": str(t.home), "GIT_CONFIG_GLOBAL": str(t.home / "gitconfig")}
        done = subprocess.run(["bash", "-c", command], cwd=t.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return done.returncode, done.stderr

    t = ready({"greeter": MINE, "bot": MINE})
    t.ok("check", "check")
    t.ok("the button alone brings nothing out", "button", says=["Part 1 is brought out by you: out approved="])
    if (t.home / "merges").exists():
        wrong.append("printing the button brought something out")
    t.no("the button takes no yes", "button", "approved=msg_yes", says="prints the command for the person's button")
    said = t.ok("the agent's parts go, and the button is for the rest", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "The person brings out part 2 and 4, with one button"])
    if said.count("gh pr merge") != 1 or "gh pr merge 4 -R github.invalid/house/page --squash --match-head-commit" not in said:
        wrong.append(f"the button: {said}")
    if press(t, said)[0]:
        wrong.append(f"the button does not run: {press(t, said)}")
    t.ok("after the press", "out", "approved=msg_yes", says=["Part 4 is out", "Part 2 is out"])

    t = ready({"page": MINE, "bot": MINE})
    t.ok("check", "check")
    said = t.ok("the person's part is first", "out", "approved=msg_yes", says=["The person brings out part 1, with one button", "Then part 3 and 4 can go out too"])
    if (t.home / "merges").exists():
        wrong.append("a part went out before what it needs")
    press(t, said)
    t.ok("then the agent goes on", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "Part 4 is out"])

    t = ready({})
    t.ok("check", "check")
    said = t.ok("all by the person, and their press is the yes", "button", says=["part 1, 2, 3 and 4, with one button"])
    if re.findall(r"merge (\d) ", said) != ["1", "3", "4"]:
        wrong.append(f"the order of the button: {said}")
    t.pulls["bot"]["pulls"]["3"]["breaks"] = True
    (t.home / "pulls.json").write_text(json.dumps(t.pulls))
    if not press(t, said)[0] or t.server("page"):
        wrong.append("the button goes on after a refusal")
    t.ok("what arrived is seen", "button", says=["Part 1 is out", "part 2, 3 and 4, with one button"])

    push = '[default.ship]\nway = "push"\n'
    t = ready({"greeter": push, "page": push + 'shipped_by = "agent"\nreview = "approval"\n', "bot": MINE})
    t.ok("check", "check")
    said = t.ok("a push by the person", "out", "approved=msg_yes", says=["part 1, with one button", "env -u GIT_CONFIG_COUNT git -C"])
    if press(t, said)[0]:
        wrong.append("the push of the button does not run")
    t.ok("and one by the agent", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "Part 4 is out"])
    if t.server("page") != "part 2\npart 4\n":
        wrong.append("the push of the agent did not arrive")


def own_agents():
    """Towpath starts the agents itself: none has a row, and all is said through the swarm"""
    t = Try(own=True)
    t.repos("greeter", "page", "bot")
    t.session = "s-main"
    t.more = {"PLANNOTATOR_LAUNCH_KEY": "k", "PLANNOTATOR_LAUNCH": "lch_x", "CLAUDE_EFFORT": "max", "PLANNOTATOR_DATA_DIR": "/data", "PLANNOTATOR_BITBUCKET_TOKEN": "x"}
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    t.no("before /swarm", "start", "1", says="send /swarm as a reply in this thread of the Inbox, and the parts start")
    (t.home / "swarm-off").touch()
    t.no("swarms are off", "start", "1", says="switch on Swarm in Plannotator under Settings, Capabilities")
    (t.home / "swarm-off").unlink()
    if t.claude() or (t.space / ".towpath").exists():
        wrong.append(f"something began before /swarm: {t.claude()}")
    t.inbox(swarm=True)
    t.no("another agent", "start", "1", "agent=codex", says="codex is not one of them")
    said = t.ok("start", "start", "1", "model=haiku", "effort=medium", says=["The agent of part 1 is started", "no thread of its own"])
    one, folder = t.claude()["c1"], t.home / ".towpath/threads/greeter/greetings-1"
    if t.inbox()["agents"] or t.inbox().get("open") or t.inbox()["said"]:
        wrong.append(f"the person sees something of the part: {t.inbox()}")
    if (one["mode"], one["model"], one["effort"], one["cwd"]) != ("auto", "haiku", "medium", str(t.space.resolve())) or str(folder) not in one["words"] or "join" not in one["words"] or "only through the main agent" not in one["words"]:
        wrong.append(f"how it was started: {one}")
    file = Path(one["settings"])
    given = json.loads(file.read_text())
    if file.stat().st_mode & 0o077 or set(given["env"]) - {"PATH", "PLANNOTATOR_DATA_DIR", "TOWPATH_WATCH"} or "PLANNOTATOR_DATA_DIR" not in given["env"] or given["permissions"] != {"allow": ["mcp__plannotator__plannotator_inbox"]} \
            or given["hooks"]["PermissionRequest"][0]["matcher"] != "*" or given["hooks"]["PermissionRequest"][0]["hooks"][0]["command"] != f"exec {PROGRAM.parent}/permission.py {t.folder} 1":
        wrong.append(f"its settings: {given}")
    if {"PLANNOTATOR_LAUNCH_KEY", "PLANNOTATOR_LAUNCH", "CLAUDE_EFFORT", "PLANNOTATOR_SESSION_TAG", "CLAUDE_CODE_SESSION_ID"} & set(one["env"]):
        wrong.append(f"the agent would write as the main agent: {one['env']}")
    journal = (folder / "journal.md").read_text()
    if "in the main thread, msg_1, which is not yours: never archive it" not in journal or "Plannotator Inbox, " in journal:
        wrong.append(f"the journal of the part: {journal}")
    t.no("a second agent", "start", "1", says="part 1 has an agent: it is working")

    # who says what to whom
    t.ok("before it has joined", "tell", "1", "first word", says=["Kept for part 1"])
    t.ok("and one more", "tell", "1", "second word", says=["Kept for part 1"])
    t.session = "own-1"
    t.ok("its first call", "join", says=["You are Part 1 in the swarm", "first word\n\nsecond word"])
    if "first word" in t.ok("again", "join"):
        wrong.append("a part reads the same word twice")
    t.ok("to the main agent", "tell", "main", "my plan stands", says=["behind the ghost"])
    t.no("a part writes the list", "set", "1", "state=ready", says="you are the agent of part 1")
    t.session = "s-main"
    t.ok("to the part", "tell", "1", "go on", says=["behind the ghost"])
    if [(x["how"], x["to"], x["text"]) for x in t.inbox()["said"]] != [("ghost", "Main", "Part 1: my plan stands"), ("ghost", "Part 1", "go on")]:
        wrong.append(f"what was said: {t.inbox()['said']}")
    t.claude(c1={"status": "idle"})
    t.ok("look", "look", says=["agent: idle", "asks through the main agent"])

    # stopped, gone, and nobody knows
    t.claude(c1={"status": None, "state": "done"})
    t.ok("one that was stopped", "tell", "1", "wake up", says=["behind the ghost", "It had stopped, and now it is idle"])
    if t.claude()["c1"]["times"] != 2 or t.inbox()["said"][-1]["text"] != "wake up":
        wrong.append(f"it is not started again: {t.claude()}")
    (t.home / "claude-down").touch()
    t.no("Claude Code does not answer", "tell", "1", "x", says="the list of sessions cannot be read")
    t.no("nor for a start", "start", "1", says="the list of sessions cannot be read")
    (t.home / "claude-down").unlink()
    (t.home / "swarm-off").touch()
    t.no("the swarm is switched off on the way", "tell", "1", "x", says="NOT SENT, because swarms are off")
    (t.home / "swarm-off").unlink()
    t.claude(c1={"status": None, "state": "stopped"})
    t.ok("a new agent", "start", "1", says=["The agent of part 1 is started"])
    if "Another agent worked on it" not in t.claude()["c2"]["words"] or t.claude()["c1"]["status"] or t.claude()["c2"]["model"] != "haiku":
        wrong.append(f"the new agent: {t.claude()}")
    t.ok("before the new one is there", "tell", "1", "hello", says=["Kept for part 1"])
    t.session = "own-2"
    t.ok("the new one", "join", says=["You are Part 1 (2) in the swarm", "hello"])
    t.session = "s-main"
    gone = t.claude()
    del gone["c2"]
    (t.home / "claude.json").write_text(json.dumps(gone))
    t.no("one that is gone", "tell", "1", "x", says="the agent of part 1 is gone")

    # stopped before its first call: nobody can reach it, so it gets a new agent, and that one reads what was said
    t.ok("start", "start", "3")
    lost = list(t.claude())[-1]
    t.claude(**{lost: {"status": None, "state": "stopped"}})
    t.ok("it never came", "tell", "3", "are you there", says=["Kept for part 3", "Give the part a new one, which reads this: start 3"])
    t.claude(**{lost: {"status": "idle"}})
    t.ok("nor when it rests", "start", "3", says=["The agent of part 3 is started"])
    if t.claude()[lost]["status"]:
        wrong.append("two agents work on part 3")
    t.session = t.claude()[list(t.claude())[-1]]["sessionId"]
    t.ok("the new one reads it", "join", says=["are you there"])
    t.session = "s-main"
    t.inbox(swarm=False)
    t.no("the swarm has ended", "start", "4", says="send /swarm as a reply")
    t.inbox(swarm=True)

    # each part asks by itself, in the main thread
    t.ok("it asks by itself", "set", "2", "questions=parts")
    t.ok("start", "start", "2")
    if "write to the person in the main thread yourself. Give msg_1 as reply_to" not in list(t.claude().values())[-1]["words"]:
        wrong.append(f"where it asks: {list(t.claude().values())[-1]['words']}")
    t.ok("taken back", "set", "2", "state=dropped: x")


def own_watcher():
    """What stands still in the new way, what only looks like it, and that nothing is left at the end"""
    t = Try(own=True)
    t.repos("greeter", "page", "bot")
    t.session = "s-main"
    t.inbox(swarm=True)
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    t.agent("lch_0", id="lch_0", session="s-main", thread={"id": "msg_1"}, state="idle", run=None, blocked=None, last_seen_at=None)
    for n in "1234":
        t.ok("start", "start", n)
    for n in "1234":
        t.session = f"own-{n}"
        t.ok("join", "join")
    t.session = "s-main"
    said = lambda *words: [x for x in t.inbox()["said"] if (x["how"] != "ghost" or x["by"] == "towpath-watcher-msg_1") and all(w in json.dumps(x) for w in words)]
    more = lambda *messages: (t.home / "more").write_text(json.dumps(messages))
    # all of them work, also with a helper, or wait for a permission that the person was asked for
    more({"id": "msg_ask", "author": {"kind": "agent", "session": None}, "body": "", "created_at": "2099-01-01T00:00:00Z", "questions": [{"prompt": "May part 2 run this command? (question 1)", "state": "open"}]})
    t.claude(c2={"status": "waiting"})
    t.ok("look", "look", says=["agent: waits for the person, who is asked for a permission in the main thread"])
    time.sleep(1.5 * WAIT)
    if said():
        wrong.append(f"parts that work or wait for the person are called quiet: {said()}")
    more()
    t.until("one that asks in its window, and nobody sees it", lambda: said("part 2 is designing", "in its own window"))
    t.claude(c2={"status": "busy"}, c3={"status": None, "state": "done"})
    t.agent("own-3", id="own-3", session="own-3", thread={"id": "msg_1"}, state="working", run=None, blocked=None, last_seen_at=None)   # it wrote in the main thread, and is not the main agent
    t.until("one that has stopped", lambda: said("part 3 is designing", "it is stopped"))
    t.claude(c3={"status": "busy"}, c4={"status": "idle"})
    t.agent("lch_0", state="idle")
    t.until("one that rests", lambda: said("part 4 is designing", "it is idle"))
    now = t.claude()
    (t.home / "claude.json").write_text(json.dumps({k: v for k, v in now.items() if k != "c4"}))
    t.agent("lch_0", state="idle")
    t.until("one that is gone", lambda: said("part 4 is designing", "it is gone"))
    (t.home / "claude.json").write_text(json.dumps(now | {"c4": now["c4"] | {"status": "busy"}}))

    # the person answers a part directly
    ask = {"id": "msg_part", "author": {"kind": "agent", "session": "own-1"}, "body": "x", "created_at": "2099-01-01T00:00:00Z"}
    answer = {"id": "msg_direct", "author": {"kind": "person"}, "body": "do it", "reply_to": "msg_part", "created_at": "2099-01-01T00:00:01Z"}
    t.claude(c1={"status": None, "state": "stopped"})
    more(ask, answer)
    t.until("a part that had stopped is started for the answer", lambda: t.claude()["c1"]["times"] == 2 and t.claude()["c1"]["status"])
    if said("msg_direct"):
        wrong.append("the main agent hears of a message before anybody got it")
    more(ask, answer | {"delivery": {"state": "delivered", "session": "own-1"}})
    t.until("the main agent hears what the person said to a part", lambda: said("msg_direct", "gave it to the agent of part 1"))
    t.claude(c1={"status": None})
    time.sleep(0.6 * WAIT)
    if t.claude()["c1"]["times"] != 2:
        wrong.append("a part is started for an answer that it has")
    # nobody gets the answer: its agent was replaced, or its part is finished
    t.claude(c1={"status": "busy"})
    more(ask | {"author": {"kind": "agent", "session": "own-9"}}, answer | {"id": "msg_replaced"})
    kept = json.loads((t.folder / "parts.json").read_text())
    (t.folder / "parts.json").write_text(json.dumps(kept | {"sessions": kept["sessions"] | {"own-9": "1"}}))
    t.until("the agent that asked was replaced", lambda: said("msg_replaced", "was replaced by another one"))
    t.ok("out", "set", "2", "state=out")
    t.claude(c2={"status": None, "state": "stopped"})
    more(ask | {"author": {"kind": "agent", "session": "own-2"}}, answer | {"id": "msg_finished"})
    t.until("the part is finished", lambda: said("msg_finished", "no agent has got it"))
    more(*[{"id": f"msg_{i}", "author": {"kind": "agent", "session": "s-main"}, "body": "", "created_at": "2099-01-01T00:00:00Z"} for i in range(1)], answer | {"id": "msg_working", "reply_to": "msg_part2"}, ask | {"id": "msg_part2"})
    time.sleep(1.5 * WAIT)
    if said("msg_working"):
        wrong.append("the main agent hears of an answer that the part gets when it has done what it does")
    # the watcher was away while the person answered
    gap = lambda id: [x for x in said(id) if "gave it to the agent of part 1" in json.dumps(x)]
    os.kill(int((t.folder / "watch.lock").read_text().split()[0]), signal.SIGKILL)
    t.until("it is killed", lambda: not program.watched(t))
    more(ask | {"id": "msg_part3"}, answer | {"id": "msg_away", "reply_to": "msg_part3", "created_at": program.datetime.now().astimezone().isoformat(), "delivery": {"state": "delivered", "session": "own-1"}},
         answer | {"delivery": {"state": "delivered", "session": "own-1"}})
    time.sleep(1.1 * WAIT)
    before = len(gap("msg_direct"))
    t.ok("the next call starts one", "look")
    t.until("the main agent hears of what came meanwhile", lambda: gap("msg_away"))
    if len(gap("msg_direct")) != before:
        wrong.append("the main agent hears twice of the same answer")
    began, _ = program.heard_before(t.folder)
    (t.home / "passed").mkdir()
    (t.home / "passed/watch.passed").write_text("")   # a file that a power cut left empty
    if program.heard_before(t.home / "passed")[0] <= began:
        wrong.append("a damaged file is taken for a good one")
    # a card that its program could not take back
    card = {"id": "msg_card", "author": {"kind": "agent", "session": None}, "body": "", "created_at": "2099-01-01T00:00:00Z", "questions": [{"prompt": "May part 3 run this command? (question 9)", "state": "open"}]}
    closed = lambda: [x for x in t.inbox()["said"] if "msg_card" in json.dumps(x)]
    more(card)
    time.sleep(1 * WAIT)
    if closed():
        wrong.append("the card of a part that runs is taken back")
    t.claude(c3={"status": None, "state": "stopped"})
    t.until("a card that was left is taken back", closed)
    t.claude(c3={"status": "busy"})
    more()
    # a part that is dropped while its question is open: it waits for that and hears nothing else
    t.ok("dropped", "set", "4", "state=dropped: nobody wants it")
    question = {"questions": [{"prompt": "May part 4 run this command? (question 10)", "state": "open"}]}
    t.claude(c4={"status": "waiting"})
    more(card | question | {"id": "msg_dropped", "created_at": "2026-01-01T00:00:00Z"}, card | question | {"id": "msg_closes"})   # the second one it asks to close its thread
    t.until("the card of a dropped part goes", lambda: [x for x in t.inbox()["said"] if "msg_dropped" in json.dumps(x)])
    time.sleep(1 * WAIT)
    if any("msg_closes" in json.dumps(x) for x in t.inbox()["said"]):
        wrong.append("a part that is dropped cannot close its thread: what it asks for that is taken back")
    t.claude(c4={"status": "idle"})
    more()
    # a watcher from before an update makes way
    lock = t.folder / "watch.lock"
    old = lock.read_text().split()[0]
    t.ok("nothing is new", "look")
    if lock.read_text().split()[0] != old:
        wrong.append("a watcher is ended although nothing is new")
    other = subprocess.Popen(["sleep", "60"])   # the number of a watcher that is gone can belong to another program
    lock.write_text(f"{other.pid}\n")
    program.end_old_watch(SimpleNamespace(folder=t.folder))
    if other.poll() is not None:
        wrong.append("a program that is no watcher was ended")
    other.kill()
    for name, words in (("the watcher of another work", [t.folder.parent / "another", "watch"]), ("another call in this work", [t.folder, "look"])):   # or to one of these
        other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", "--thread", *map(str, words)])
        lock.write_text(f"{other.pid}\n")
        program.end_old_watch(SimpleNamespace(folder=t.folder))
        if other.poll() is not None:
            wrong.append(f"{name} was ended")
        other.kill()
    lock.write_text(old + "\n")
    t.ok("Towpath was updated", "look")
    t.until("a new watcher", lambda: lock.read_text().split()[:1] not in ([], [old]) and program.watched(t))
    # one folder can have two names, such as /home and /var/home, and the old watcher was started with the other one
    old = lock.read_text().split()[0]
    lock.write_text(old + "\n")
    (t.home / "other-name").symlink_to(t.folder.parent)
    program.end_old_watch(SimpleNamespace(folder=t.home / "other-name" / t.folder.name))
    if program.watched(t):
        wrong.append("an old watcher goes on because it was started under another name of the folder")
    t.ok("updated again", "look")
    t.until("a new watcher, also under another name of the folder", lambda: lock.read_text().split()[:1] not in ([], [old]) and program.watched(t))
    # somebody set the pace of the watcher, and whoever calls next does not know of it. One from before an update has it only in its environment
    pace = lambda: [v for v in Path(f"/proc/{lock.read_text().split()[0]}/environ").read_text().split("\0") if v.startswith("TOWPATH_WATCH=")]
    t.unset, t.more = {"TOWPATH_WATCH"}, t.more | {"COLUMNS": "80"}   # with that, ps cuts what it says
    for how in ("ended", "killed"):
        old = lock.read_text().split()[0]
        if how == "ended":
            lock.write_text(old + "\n")
        else:
            os.kill(int(old), signal.SIGKILL)
            t.until("it is killed", lambda: not program.watched(t))
        t.ok(f"the old watcher is {how}", "look")
        t.until(f"a new watcher after one that was {how}", lambda: lock.read_text().split()[:1] not in ([], [old]) and program.watched(t))
        if pace() != [f"TOWPATH_WATCH={WATCH}"]:
            wrong.append(f"the new watcher has not the pace of the one that was {how}: {pace()}")
    t.unset = set()
    del t.more["COLUMNS"]
    if astray := [x for x in said() if x["how"] == "thread" or x["how"] == "ghost" and x["to"] != "Main"]:
        wrong.append(f"what is for the main agent went to the thread, and there to whoever wrote last: {astray}")
    there, kept = {x["id"]: x for x in t.inbox()["agents"].values()}, json.loads((t.folder / "parts.json").read_text())
    if [a["id"] for a in program.leads(kept, there, "msg_1")] != ["lch_0"]:
        wrong.append(f"a part counts as the main agent: {there}")
    if [a["id"] for a in program.leads(kept, there | {"s-main": {"id": "s-main", "thread": {"id": "msg_other"}}}, "msg_1")] != ["s-main"]:
        wrong.append("the main agent is not known when its session wrote in another thread")

    # the end
    for n in "1234":
        t.ok("out", "set", n, "state=out")
    t.close()
    (t.home / "claude-down").touch()
    t.no("nobody knows whether they stopped", "end", says="the list of sessions cannot be read")
    (t.home / "claude-down").unlink()
    if "take them off too" in t.ok("end", "end", says=["4 worktrees are removed"]):
        wrong.append("the end speaks of conversations that there are not")
    if any(x["status"] for x in t.claude().values()) or (t.space / ".towpath").exists():
        wrong.append(f"after the end: {t.claude()}")
    t.until("the watcher ends", lambda: not program.watched(t))


def review(id, title, text="**Part 1 is done.** Is it right?", session="s-main", **more):
    """A guided review, as Plannotator 0.29.56 gives it back"""
    return {"id": id, "author": {"kind": "agent", "session": session}, "body": text, "reply_to": "msg_1", "created_at": "2099-01-01T00:00:00Z", "guide": {"title": title, "review": True} | more}


def verdict(of, how="approved"):
    """What the person says to it. The other word is changes_requested"""
    return {"id": f"{of}_verdict", "author": {"kind": "person"}, "body": "I approved your review.", "reply_to": of, "created_at": "2099-01-01T00:00:01Z", "review_verdict": {"of": of, "verdict": how, "comments": 0},
            "delivery": {"state": "delivered", "session": "s-main"}}


def who_waits():
    """What of a part waits for the person, in a thread that all parts share"""
    kept, n = {"sessions": {"s-main": "main", "own-1": "1", "own-2": "2"}, "parts": {"2": {"folder": "/x/x-2"}}}, iter(range(99))
    def agent(session, text, state=None, to=None, id=None, **file):
        return {"id": id or f"m{next(n)}", "author": {"kind": "agent", "session": session}, "body": text, "reply_to": to, "questions": [{"state": state, "prompt": "Which?", "sent_reply_id": "pick" if state == "sent" else None}] if state else [],
                "attachments": [{"id": "a", "path": "/p", "needs_approval": True}] if file else []}
    person = lambda text, to, id=None, **more: {"id": id or f"m{next(n)}", "author": {"kind": "person"}, "body": text, "reply_to": to} | more
    old, plan = agent("own-1", "**Part 1:** which language?", "open", id="old"), agent("own-1", "**Part 1:** my plan", id="plan", file=True)
    risks, by_main = agent("own-1", "**Part 1:** it is done.", id="risks", file=True), agent("s-main", "**Part 2:** it is done.", id="risks2", file=True)
    for name, said_there, waits in (
            ("its card", [old], {"1"}),
            ("a card of the main agent for it", [agent("s-main", "**Part 2:** yes?", "open")], {"2", "main"}),
            ("a permission of it", [agent(None, "May part 2 run this command? (question 1)", "open")], {"2"}),
            ("another part", [agent("own-2", "x", "open")], {"2"}),
            ("a plan that waits for a yes", [plan], {"1"}),
            ("the yes on the file", [plan, person("", "plan", attachment_verdict={"attachment_id": "a"})], set()),
            ("the yes in words, and an old card beside it", [old, person("Swedish, please", "m0"), plan, person("yes, build it", "plan")], set()),
            ("words that were answered, and the card stays", [old, person("what does that mean?", "old"), agent("own-1", "It means ...")], {"1"}),
            ("a pick on another card", [old, agent("own-1", "And this?", "sent", id="two"), person("Answered 1 question.", "two", id="pick")], {"1"}),
            ("part 12 is not part 1", [agent("s-main", "**Part 12:** yes?", "open")], {"main"}),
            ("a verdict on a review, and an old card beside it", [old, review("code", "x-1: One greeting", session="own-1"), verdict("code")], {"1"}),
            ("the yes on a file, and a review beside it", [review("code", "x-1: One greeting", session="own-1"), plan, person("", "plan", attachment_verdict={"attachment_id": "a"})], {"1"}),
            ("the yes on a file, and an old card beside it", [old, plan, person("", "plan", attachment_verdict={"attachment_id": "a"})], set()),
            ("the yes on a file, and a review of another part", [review("page", "x-2: The page", session="own-2"), plan, person("", "plan", attachment_verdict={"attachment_id": "a"})], {"2"}),
            ("the Risks of a part, sent by itself", [risks], {"1"}),
            ("the Risks of a part, sent by the main agent for it", [by_main], {"2", "main"}),
            ("the yes on them", [by_main, person("", "risks2", attachment_verdict={"attachment_id": "a"})], set()),
            ("the yes on them, and a guided review of today that is still open", [review("code", "x-1: One greeting", session="own-1"), by_main, person("", "risks2", attachment_verdict={"attachment_id": "a"})], {"1"}),
            ("the verdict on that guided review, and the Risks are still open", [review("code", "x-1: One greeting", session="own-1"), by_main, verdict("code")], {"2", "main"}),
            ("a thread that cannot be read", None, set())):
        got = {who for who in ("1", "2", "main") if program.open_for_part(kept, said_there, who)}
        if got != waits:
            wrong.append(f"{name}: {got} waits for the person, and not {waits}")
    if program.open_for_person(None):
        wrong.append("a thread that cannot be read has something open for the person")

    # guided reviews: for whom one waits, and which ones
    code, tests, docs = three = [review(k, f"x-1: One greeting, {k}") for k in ("code", "tests", "docs")]
    second, third = review("code2", "x-1 (round 2): One greeting, code"), review("code3", "x-1 (round 3): One greeting, code")
    both, other = {"1", "main"}, review("other2", "x-1 (round 2): Two greetings, code")   # a round shows what changed since, so its words are others
    for name, said_there, waits, ids in (
            ("three reviews of a part", three, both, {"code", "tests", "docs"}),
            ("a verdict on the first", [*three, verdict("code")], both, {"tests", "docs"}),
            ("a verdict on the last", [*three, verdict("docs")], both, {"code", "tests"}),
            ("changes for one, and the others wait", [*three, verdict("tests", "changes_requested")], both, {"code", "docs"}),
            ("a verdict on two", [*three, verdict("code"), verdict("tests")], both, {"docs"}),
            ("a verdict on all", [*three, *map(verdict, ("code", "tests", "docs"))], set(), set()),
            ("a verdict on all, and one wants changes", [*three, verdict("code"), verdict("tests"), verdict("docs", "changes_requested")], set(), set()),
            ("a newer round of one of two", [code, tests, second], both, {"tests", "code2"}),
            ("a verdict on the newer round", [code, second, verdict("code2")], set(), set()),
            ("a verdict on the older round", [code, second, verdict("code")], both, {"code2"}),
            ("only the first of three names the part in its text", [review("a", "x-2: Go, code", "**Part 2 is done.**"), review("b", "x-2: Go, tests", "The tests."), verdict("a")], {"2", "main"}, {"b"}),
            ("the title names the part in words", [review("a", "Greetings, part 1: Go", "It is done.")], both, {"a"}),
            ("the button in its message is pressed", [review("a", "x: All", "**Part 1:** done.\n:::run\nMerge\n:::"), person("It exited with code 0", "a", run_note=True), agent("s-main", "**Part 1:** is out")], set(), set()),
            ("the button of another message is pressed", [code, person("It exited with code 0", "m0", run_note=True)], both, {"code"}),
            ("a newer round with other words", [code, tests, other], both, {"tests", "other2"}),
            ("a verdict on one with other words", [code, other, verdict("other2")], set(), set()),
            ("an older round that came later", [other, code], both, {"code", "other2"}),
            ("another review of the same thread, and no round", [code, review("more", "x-1: Two greetings, code")], both, {"code", "more"}),
            ("a round of another thread", [code, review("page2", "x-2 (round 2): The page, code")], {"1", "2", "main"}, {"code", "page2"}),
            ("a round of one review alone", [review("one", "x-1: One greeting"), review("one2", "x-1 (round 2): Two greetings")], both, {"one2"}),
            ("titles that nobody wrote by the form", [review("free", "Greetings"), review("free2", "Greetings (round 2)")], both, {"free", "free2"}),
            ("a third round", [second, third], both, {"code3"}),
            ("a round after changes", [code, verdict("code", "changes_requested"), second], both, {"code2"}),
            ("the same round once more", [second, second | {"id": "again"}], both, {"again"}),
            ("a guide that asks for no verdict", [code | {"guide": {"title": "x-1: One greeting, code"}}], set(), set()),
            ("one that says so", [review("tour", "x-1: One greeting, code", review=False)], set(), set()),
            ("a guide that asks for none replaces no review", [code, review("tour", "x-1: One greeting, code", review=False)], both, {"code"}),
            ("a part asks by itself", [review("code", "x-1: One greeting", session="own-1")], {"1"}, {"code"}),
            ("another part", [review("page", "x-2: The page", "**Part 2 is done.**")], {"2", "main"}, {"page"}),
            ("two parts, and a verdict on the first", [code, review("page", "x-2: The page, code", "**Part 2 is done.**"), verdict("code")], {"2", "main"}, {"page"}),
            ("one review names two parts", [review("two", "x: Both", "**Part 1 and part 2 are done.**")], {"1", "2", "main"}, {"two"}),
            ("one over the whole", [review("whole", "x: All of it", "**All is done.**")], {"main"}, {"whole"}),
            ("plain words to it, and no answer yet", [code, person("what is this?", "code")], both, {"code"}),
            ("a question beside it, and the answer names no part", [code, person("what states are there?", "code"), agent("s-main", "There are five.")], both, {"code"}),
            ("the button of another part is pressed", [code, agent("s-main", "**Part 2:** done.\n:::run\nMerge\n:::", id="b"), person("It exited with code 0", "b", run_note=True)], both, {"code"}),
            ("plain words that were answered", [code, person("what is this?", "code"), agent("s-main", "**Part 1:** It is ...")], both, {"code"})):
        got = {who for who in ("1", "2", "main") if program.open_for_part(kept, said_there, who)}
        if got != waits:
            wrong.append(f"reviews, {name}: {got} waits for the person, and not {waits}")
        if (found := program.waits_for_verdict(said_there)) != ids:
            wrong.append(f"reviews, {name}: {found} wait for a verdict, and not {ids}")
        if program.open_for_person(said_there) != bool(ids):
            wrong.append(f"reviews, {name}: in a thread of its own {'nothing' if ids else 'something'} is open for the person")


def reviews_wait(own):
    """The real watcher says nothing while a guided review has no verdict, and speaks when the last one has it"""
    t, way = Try(own=own), "the new way" if own else "the old way"
    t.repos("greeter", "page", "bot")
    t.session = "s-main"
    t.inbox(swarm=own)
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    t.agent("lch_0", id="lch_0", session="s-main", thread={"id": "msg_1"}, state="working", run=None, blocked=None, last_seen_at=None)
    t.ok("start", "start", "1")   # one agent only: with more of them at rest a round takes so long at this pace that the watcher believes the computer slept
    if own:
        t.session = "own-1"
        t.ok("join", "join")
        t.session = "s-main"
    heard = lambda words: [x for x in t.inbox()["said"] if words in json.dumps(x)]
    more = lambda *messages: (t.home / "more").write_text(json.dumps(messages))
    def rest():
        t.claude(c1={"status": "idle"}) if own else t.agent("lch_1", state="idle")
        t.agent("lch_0", state="idle")
    def silent(name, words):
        time.sleep(2 * WAIT)   # four times as long as an agent may rest here
        if heard(words):
            wrong.append(f"{way}, {name}: a false alarm: {heard(words)[0]}")
        return not heard(words)

    # the three reviews of a part
    three, nothing = [review(k, f"greetings-1: One greeting, {k}") for k in ("code", "tests", "docs")], "part 1 is waits for you: three reviews, and nothing is open for the person"
    more(*three)
    t.ok("it waits", "set", "1", "state=waits for you: three reviews")
    rest()
    if silent("three reviews wait", nothing):
        more(*three, verdict("code"))
        if silent("two of three wait", nothing):
            more(*three, verdict("code"), verdict("tests"), verdict("docs", "changes_requested"))
            t.until(f"{way}: each review has its verdict, and nobody goes on", lambda: heard(nothing))

    # the review of the whole, which only the main agent asks for
    whole, turn = review("whole", "greetings: Every place greets alike", "**All is done.** Is it right?"), "all parts are ready, and nothing goes on"
    more(whole)
    for n in "234":
        t.ok("only one part is left", "set", n, "state=dropped: x")
    t.ok("approved", "set", "1", "state=can start")
    t.ok("and ready", "set", "1", "state=ready")
    rest()
    if silent("the review of the whole waits", turn):
        more(whole, verdict("whole"))
        t.until(f"{way}: the whole has its verdict, and nobody brings it out", lambda: heard(turn))


def rows_leave():
    """In a work that began before Towpath started the agents, the row of a finished part leaves the list, and no other"""
    t = Try()
    t.repos("greeter", "page", "bot")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    t.agent("lch_0", id="lch_0", session="s-main", thread={"id": "msg_1"}, state="working", run=None, blocked=None, last_seen_at=None)
    for n in "1234":
        t.ok("start", "start", n)
    archived = lambda: [n for n in "1234" if (t.home / f"msg_part{n}.json").exists() and '"archived"' in (t.home / f"msg_part{n}.json").read_text()]
    (t.home / "msg_part2.json").write_text(json.dumps({"unread": True}))
    (t.home / "msg_part3.json").write_text(json.dumps({"extra": [{"id": "msg_x", "author": {"kind": "person"}, "body": "and one more thing"}]}))
    t.ok("out", "set", "1", "state=out")
    t.agent("lch_1", state="idle")
    time.sleep(1.5 * WAIT)
    if archived():
        wrong.append("the row of a part left that has not closed its thread")
    t.inbox(helpers={"msg_part1": ["working"]})
    t.close()
    time.sleep(1.5 * WAIT)
    if archived():
        wrong.append("the row of a part left whose helper works")
    t.agent("lch_1", state="working")
    time.sleep(4 * WAIT)   # a round of the watcher that saw it at rest is over by then, also when the computer is busy
    t.inbox(helpers={})
    time.sleep(1.5 * WAIT)
    if archived():
        wrong.append(f"rows of parts that are not finished left: {archived()}")
    for n in "23":
        t.ok("out", "set", n, "state=out")
    time.sleep(1.5 * WAIT)
    if archived():
        wrong.append(f"rows of parts that still work left: {archived()}")
    t.agent("lch_1", state="idle")
    t.agent("lch_2", state="idle")
    t.agent("lch_3", state="idle")
    t.agent("lch_4", state="idle")
    t.until("the row of a finished part leaves", lambda: archived() == ["1"])
    t.until("and its agent is stopped", lambda: t.inbox()["agents"]["lch_1"]["run"] == "stopped")
    log = lambda: (t.folder / "watch.log").read_text()
    t.until("one that the person has not read stays", lambda: "of part 2 stays for now" in log())
    t.until("one in which they wrote something stays", lambda: "of part 3 stays for now" in log())
    if archived() != ["1"] or t.inbox()["agents"]["lch_3"]["run"] == "stopped":
        wrong.append(f"too many rows left, or an agent was stopped that has to answer: {archived()}")
    (t.home / "msg_part2.json").write_text(json.dumps({"unread": False}))
    t.until("when it was read it leaves", lambda: "2" in archived())
    (t.home / "msg_part1.json").write_text(json.dumps({"state": "quiet"}))
    time.sleep(6 * WAIT)
    if "1" in archived():
        wrong.append("a row that the person took back is taken away again")
    t.ok("the last one", "set", "4", "state=dropped: x")
    t.until("a dropped one leaves too", lambda: "4" in archived())
    said = t.ok("end", "end", says=["greetings-3 --messages msg_part3"])
    if "msg_part1" in said or "msg_part2" in said:
        wrong.append(f"the end names rows that have left: {said}")
    t.until("the watcher ends", lambda: not program.watched(t))

    t = Try(settings="")
    t.repos("greeter", "page", "bot")
    sh(t.space / "greeter", f"cp /dev/null towpath.toml; printf '[default]\\narchive = \"no\"\\n' > towpath.toml; git add .; git commit -qm s; git pull -q --rebase origin main; git push -q origin main")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    t.ok("start", "start", "1")
    t.ok("out", "set", "1", "state=out")
    t.close()
    t.agent("lch_1", state="idle")
    time.sleep(3 * WAIT)
    if (t.home / "msg_part1.json").exists():
        wrong.append("a row left although the settings say that it stays")


# ---- what a part and the main thread send with message.py

MESSAGE = PROGRAM.parent / "message.py"
AGENT = '[default.ship]\nshipped_by = "agent"\n'
WORDS = "The greeting is there in two languages, för alla.\n\n- **Not checked:** the third one.\n- No Risks document: nobody can get hurt.\n"
ASK = """:::question
Which language comes first?

- [ ] Swedish — most of them speak it
- [ ] English — everybody reads it

Recommended: Swedish
Why: the page is for the house.
:::
"""


def holds(name, true, shown=""):
    """One thing that has to be true. The others are looked at all the same"""
    global count
    count += 1
    if not true:
        wrong.append(f"{name}: {str(shown)[:400]}")


def one_part(questions="parts", settings="", own=True, before=None):
    """Part 1 is at work in a worktree of its own, its work is pushed, and it has its plan and both documents of its review. `t.session` is its agent"""
    t = Try(TWO, own=own)
    t.more = {"TOWPATH_WATCH": "1 900 5"}   # the watcher has nothing to say meanwhile
    t.repos("greeter", "page")
    sh(t.space / "greeter", f"git pull -q origin main; printf '%s' '{settings}' > towpath.toml; git add .; git commit -qm settings; git push -q origin main; git remote set-url origin git@github.invalid:house/greeter.git")
    t.inbox(swarm=own)
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes", f"questions={questions}")
    if before:
        before(t)
    t.ok("start", "start", "1")
    mine = json.loads((t.folder / "parts.json").read_text())["parts"]["1"]
    t.thread, t.tree, t.session = Path(mine["folder"]), {1: Path(mine["tree"])}, "own-1" if own else "s-1"
    if own:
        t.ok("join", "join")
    (t.home / "pulls.json").write_text(json.dumps({"greeter": {"pulls": {"1": {"branch": sh(t.tree[1], "git branch --show-current").strip()}}}}))
    t.build(1, "part 1", noted=False)
    journal = t.thread / "journal.md"
    journal.write_text(journal.read_text().replace("**Pull request:** none yet", "**Pull request:** 1"))
    (t.thread / "plan.md").write_text("# The plan of part 1\n")
    its_documents(t)
    return t


def document(thread, title, versions):
    """One of a review, with its last line and its note as real_lines.py writes them"""
    at = thread / "review" / f"{title} - one greeting.md"
    at.parent.mkdir(exist_ok=True)
    at.write_text(f"# {title}: one greeting\n\nThe code is that of version {versions}.\n")
    note = at.parent / real_lines.KEPT
    there = json.loads(note.read_text()) if note.exists() else {}
    note.write_text(json.dumps(there | {at.name: {"sha": real_lines.sha(at.read_text())}}))
    return str(at)


def its_documents(t):
    version = sh(t.tree[1], "git rev-parse HEAD").strip()
    return [document(t.thread, title, f"`{version[:12]}`") for title in ("Risks", "How it works")]


def ran(t, words, at):
    """A command of the agent `t.session`. What it gave back, what the person got of it, and what the main agent heard"""
    before = len(t.inbox()["said"])
    done = subprocess.run(words, cwd=at, env=t.env(), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    new = [x for x in t.inbox()["said"][before:] if x["by"] == t.session]   # not those of the watcher
    holds("message.py broke", "Traceback" not in done.stderr, done.stderr[-900:])
    return SimpleNamespace(code=done.returncode, said=done.stdout + done.stderr, person=[x for x in new if x["how"] == "person"], main=[x["text"] for x in new if x["how"] == "ghost"])


def sends(t, kind, text=WORDS, *more, thread=None, at=None):
    """message.py, called by `t.session`, with the path of the text as it is seen from there"""
    at, file = at or t.tree[1], (thread or t.thread) / "text.md"
    if not thread:   # a second agent saw the version of the part that is there now
        (t.thread / "evidence").mkdir(exist_ok=True)
        (t.thread / "evidence/second-look.md").write_text(f"**Version:** {sh(t.tree[1], 'git rev-parse HEAD')}")
    file.write_text(text)
    return ran(t, [MESSAGE, kind, "--thread", thread or t.thread, *more, os.path.relpath(file, at)], at)


def buttons(body):
    """The words of each command under a button"""
    return [shlex.split(c.replace("\\\n", " ")) for text in re.findall(r"^:::run\n(.*?)^:::$", body, re.S | re.M) for c in re.findall(r"^```\w*\n(.*?)^```$", text, re.S | re.M)]


def places(m):
    """Where a message asks for a yes"""
    return ["button"] * m["body"].count(":::run") + [Path(a).name.partition(" - ")[0] for a in [m.get("approval")] if a] + ["question"] * len(re.findall(r"^:::question", m["body"], re.M))


def waiting_for(t, m, approved=False):
    """For whom this message waits for the person, as the watcher sees it"""
    there = [{"id": "m", "author": {"kind": "agent", "session": m["by"]}, "body": m["body"], "questions": [{"state": "open", "prompt": q} for q in re.findall(r"^:::question\n(.*)", m["body"], re.M)],
              "attachments": [{"id": f, "path": f, "needs_approval": f == m.get("approval")} for f in m.get("attachments", [])]}]
    if approved:
        there.append({"id": "yes", "author": {"kind": "person"}, "body": "", "reply_to": "m", "attachment_verdict": {"attachment_id": m["approval"]}})
    kept = json.loads((t.folder / "parts.json").read_text())
    return {who for who in ("1", "2", "main") if program.open_for_part(kept, there, who)}


def came(t, name, got, files=(), yes=(), into="msg_1", text=WORDS):
    """One message of part 1 came to the person: into this conversation, with its number in front, these files and this one place for the yes"""
    holds(f"{name}: one message", got.code == 0 and len(got.person) == 1, (got.code, got.said, got.person))
    if len(got.person) != 1:
        return None
    m = got.person[0]
    holds(f"{name}: the conversation", m.get("reply_to") == into and not m.get("subject"), m)
    holds(f"{name}: it says once whose it is", re.match(r"\*\*Part 1:\*\*\s", m["body"]) and m["body"].count("**Part 1:**") == 1 and text.strip() in m["body"], m["body"])
    holds(f"{name}: the files", m.get("attachments", []) == list(files), m.get("attachments"))
    holds(f"{name}: the place for the yes", places(m) == list(yes), (places(m), m["body"]))
    holds(f"{name}: its journal names the message, and that of the main thread does not", m["id"] in (t.thread / "journal.md").read_text() and m["id"] not in (t.folder / "journal.md").read_text(), got.said)
    return m


def nothing_came(name, got, says=None, main=()):
    """The person got nothing. `says`: it was refused, with these words. Then the main agent heard nothing either"""
    holds(f"{name}: the person got something", not got.person, got.person)
    if says:
        holds(f"{name}: it is refused, and says why", got.code and re.search(says, got.said, re.I), (got.code, got.said))
        holds(f"{name}: the main agent heard of it", not got.main, got.main)


def a_part_asks(settings):
    """A part that asks by itself: one message in the main thread, never with a button, also where the person ships. The main agent hears each time that it waits"""
    t, who = one_part(settings=settings), "the agent ships" if settings else "the person ships"
    plan, (risks, how) = str(t.thread / "plan.md"), its_documents(t)

    def asks(kind, name, word, files=(), yes=(), text=WORDS):
        got = sends(t, kind, text)
        m = came(t, f"{who}, {name}", got, files, yes, text=text)
        holds(f"{who}, {name}: what the main agent hears", len(got.main) == 1 and got.main[0].startswith(f"Part 1: ASK: {word}"), got.main)
        if m:
            holds(f"{who}, {name}: the watcher knows that part 1 waits", waiting_for(t, m) == {"1"}, waiting_for(t, m))
            if m.get("approval"):
                holds(f"{who}, {name}: after Approve nothing waits", waiting_for(t, m, approved=True) == set(), waiting_for(t, m, approved=True))
        return m

    asks("plan", "the plan", "PLAN", [plan], ["plan.md"])
    asks("result", "the result", "RESULT", [risks, how], ["Risks"])
    asks("questions", "two questions", "Which language comes first?", yes=["question", "question"], text=WORDS + "\n" + ASK + "\n" + ASK.replace("first", "last"))
    got = sends(t, "news")
    came(t, f"{who}, news", got)
    holds(f"{who}, news: the main agent hears of it", not got.main, got.main)
    came(t, f"{who}, with the number in the text", sends(t, "news", "**Part 1:** It is done.\n"), text="It is done.")

    # something changed after they saw it
    t.build(1, "more", noted=False)
    its_documents(t)
    asks("again", "the new version", "RESULT", [risks, how], ["Risks"])
    # without Risks the yes is a question about this part, and nothing is brought out by it
    Path(risks).unlink()
    for kind, files in (("result", [how]), ("again", [])):
        if not files:
            Path(how).unlink()
        if m := asks(kind, f"{kind} without Risks", "RESULT", files, ["question"]):
            asked = (re.findall(r"^:::question\n(.*?)^:::$", m["body"], re.S | re.M) or ["no question"])[0]
            holds(f"{who}, {kind} without Risks: what it asks", re.search(r"\bpart 1\b.*\bright\b", asked.splitlines()[0], re.I) and asked.count("- [ ] ") >= 2, asked)


def a_part_asks_through_main():
    """A part whose questions come from the main agent sends the person nothing. The main agent gets the command that does, and it runs as it stands, from anywhere"""
    t = one_part("main")
    plan, (risks, how), picture = str(t.thread / "plan.md"), its_documents(t), t.tree[1].parent / "page.png"
    picture.write_bytes(b"x")
    for kind, name, files, yes, text, more in (
            ("plan", "the plan", [plan], ["plan.md"], WORDS, ()),
            ("result", "the result", [risks, how], ["Risks"], WORDS, ()),
            ("again", "the new version", [risks, how], ["Risks"], WORDS, ()),
            ("questions", "a question", [], ["question"], WORDS + "\n" + ASK, ()),
            ("news", "news with a picture", [str(picture)], [], WORDS, ("--file", "../page.png"))):
        name, t.session = f"through the main agent, {name}", "own-1"
        before = (t.thread / "journal.md").read_text()
        if kind == "again":   # with the same words they would not come again
            for file in (risks, how):
                Path(file).write_text(Path(file).read_text().replace("\n\nThe code", "\n\nSomething new.\n\nThe code"))
                note = Path(file).with_name(real_lines.KEPT)
                there = json.loads(note.read_text())
                there[Path(file).name]["sha"] = real_lines.sha(Path(file).read_text())
                note.write_text(json.dumps(there))
        got = sends(t, kind, text, *more)
        nothing_came(name, got)
        holds(f"{name}: the journal says that something was sent", (t.thread / "journal.md").read_text() == before, before)
        command = re.search(r"\"?[^\s\"`]*message\.py\"?[^\n`]*", "\n".join(got.main))
        holds(f"{name}: the main agent hears of it once, with the command", got.code == 0 and len(got.main) == 1 and got.main[0].startswith("Part 1: ASK") and command, (got.code, got.said, got.main))
        if not command:
            continue
        words = shlex.split(command[0])
        holds(f"{name}: the command", words[1:4] == [kind, "--thread", str(t.thread)], words)
        t.session = "s-main"
        got = ran(t, ["bash", "-c", command[0]], t.space)
        m = came(t, f"{name}, sent by the main agent", got, files, yes, text=text)
        holds(f"{name}: the main agent told itself", not got.main, got.main)
        if m and yes:
            holds(f"{name}: the watcher knows that part 1 waits", waiting_for(t, m) == {"1", "main"}, waiting_for(t, m))


def where_a_part_writes():
    """The conversation is that of part-of.md, else of its journal, else of the main thread, and never a new one"""
    def was_there(t):   # a thread that had a conversation of its own before it became a part
        at = t.home / ".towpath/threads/greeter/step-files"
        at.mkdir(parents=True)
        (at / "journal.md").write_text(f"# Step files\n\n**Name:** Step files\n**Project:** {t.space / 'greeter'} · **Branch:** step-files · **Pull request:** none yet · **Messages:** Plannotator Inbox, msg_before\n**Next:** Build.\n\n## Idea\nx\n")
        sh(t.space / "greeter", "git branch step-files")
        t.ok("take", "take", "1", "step-files")

    t = one_part(before=was_there)
    for kind, yes in (("news", []), ("result", ["Risks"])):
        came(t, f"a thread that was there before, {kind}", sends(t, kind), its_documents(t) if yes else [], yes)
    holds("a thread that was there before: its head stays", "Plannotator Inbox, msg_before" in (t.thread / "journal.md").read_text(), "")

    t = one_part()
    journal = t.thread / "journal.md"
    journal.write_text(re.sub(r"\*\*Messages:\*\*.*", "**Messages:** none", journal.read_text(), count=1))
    for kind in ("news", "news"):   # the second one too: nothing new may have begun
        came(t, "a journal that names no conversation", sends(t, kind))

    t = one_part(own=False)
    came(t, "a work from before, where a part has a conversation of its own", sends(t, "result"), its_documents(t), ["Risks"], into="msg_part1")


def a_part_is_refused(questions):
    """What is refused in an ordinary thread is refused here, in both ways to ask. Neither the person nor the main agent gets anything"""
    t = one_part(questions)
    (risks, how), journal, run = its_documents(t), (t.thread / "journal.md").read_text(), ":::run\nMerge it\n\n```sh\ngh pr merge 1\n```\n:::\n"
    for name, kind, text, says in (("a button of its own", "result", WORDS + "\n" + run, "button"), ("too many words", "news", "word " * 301, "300"),
                                   ("a question without a reason", "questions", ASK.replace("Why: the page is for the house.\n", ""), "why|reason"), ("a question beside Risks", "result", WORDS + "\n" + ASK, "question")):
        nothing_came(f"questions={questions}, {name}", sends(t, kind, text), says)
    got = sends(t, "result", WORDS, "--show")
    nothing_came(f"questions={questions}, --show", got)
    holds(f"questions={questions}, --show: it shows the message, and sends nothing", got.code == 0 and not got.main and f"**Part 1:** {WORDS.strip()}" in got.said and ":::run" not in got.said, (got.main, got.said))
    Path(risks).unlink()
    got = sends(t, "result", WORDS + "\n" + ASK)
    nothing_came(f"questions={questions}, a question of its own in place of the one about the result", got, "question")
    its_documents(t)
    sh(t.tree[1], "echo x >> work; git add .; git commit -qm 'not pushed'")
    nothing_came(f"questions={questions}, a version that was not pushed", sends(t, "result"), "push")
    t.build(1, "pushed", noted=False)
    nothing_came(f"questions={questions}, documents of the version before", sends(t, "result"), "Risks.*real_lines")
    holds(f"questions={questions}: the journal says that something was sent", (t.thread / "journal.md").read_text() == journal, "")


def a_part_at_full():
    """The plan of a part waits for a yes at each step of its repo, also at `full`. A part that the person lets decide by itself asks only what `ask` names"""
    t = one_part(settings='[default]\nautonomy = "full"\n')
    came(t, "the plan at full", sends(t, "plan"), [str(t.thread / "plan.md")], ["plan.md"])
    t.session = "s-main"
    t.ok("it may decide", "alone", "1", says=["Part 1 may decide by itself already"], steps=False)
    t.session = "own-1"
    nothing_came("a question that is its own", sends(t, "questions", ASK), "decide by yourself")
    for kind, says in (("plan", "PLANNED"), ("result", "READY"), ("again", "READY")):
        nothing_came(f"it decides by itself, {kind}", sends(t, kind), says)
    critical = ASK.replace("Which language", "security: may the page keep which language")
    got = sends(t, "questions", critical)
    came(t, "a critical decision", got, yes=["question"], text=critical)
    holds("a critical decision: the main agent hears its name", len(got.main) == 1 and got.main[0].startswith("Part 1: ASK: security: may the page"), got.main)


def a_part_in_rare_cases():
    """An OpenSpec change at `approve` goes to the person also from a part that decides by itself. Nobody sends for another part. Words that do not
    reach the main agent are said. A part of a repo without pull requests asks about its branch. A work from before asks through the main agent too"""
    t = one_part(settings='[default]\nautonomy = "full"\n[default.build]\nopenspec = "approve"\n')
    t.session = "s-main"
    t.ok("it may decide", "alone", "1", steps=False)
    t.session, change = "own-1", t.tree[1] / "proposal.md"
    change.write_text("# A change\n")
    came(t, "an OpenSpec change of a part that decides by itself", sends(t, "plan", WORDS, "--plan", "proposal.md"), [str(change)], ["proposal.md"])
    nothing_came("its plan is still its own", sends(t, "plan"), "PLANNED")

    t = one_part()
    kept = json.loads((t.folder / "parts.json").read_text())
    kept["parts"]["2"]["agents"] = ["s-2"]
    (t.folder / "parts.json").write_text(json.dumps(kept))
    t.session = "s-2"
    nothing_came("the agent of another part", sends(t, "news", at=t.home), "agent of part 2, and this is the thread of part 1")
    t.session = "own-1"
    (t.home / "swarm-off").touch()
    got = sends(t, "result")
    came(t, "the main agent cannot be told", got, its_documents(t), ["Risks"])
    holds("the main agent cannot be told: it says so", "main agent does not know that you wait" in got.said and not got.main, got.said)

    t = one_part(settings='[default.ship]\nway = "push"\n')
    journal = t.thread / "journal.md"
    journal.write_text(journal.read_text().replace("**Pull request:** 1", "**Pull request:** none yet"))
    m = came(t, "a part without a pull request", sends(t, "result"), its_documents(t), ["Risks"])
    holds("a part without a pull request: nothing is pushed by the yes", m and "git push" not in m["body"], m)

    t = one_part("main", own=False)
    got = sends(t, "result")
    nothing_came("a work from before, through the main agent", got)
    command = re.search(r"\"?[^\s\"`]*message\.py\"?[^\n`]*", "\n".join(x["text"] for x in t.inbox()["said"] if x["how"] == "thread" and "message.py" in x["text"]) or got.said)
    holds("a work from before: the main agent has the command", command, (got.said, t.inbox()["said"][-2:]))
    if command:
        t.session = "s-main"
        came(t, "a work from before, sent by the main agent", ran(t, ["bash", "-c", command[0]], t.space), its_documents(t), ["Risks"], into="msg_1")


def whole_says(t, kind="result", text=WORDS):
    """message.py for the main thread, from the folder of the workspace"""
    return sends(t, kind, text, thread=t.folder, at=t.space)


def the_button(t):
    """What `parts.py button` prints now, as words"""
    return shlex.split(t.ok("button", "button").split("Exactly this command:\n\n")[1].split("\n\n")[0].replace("\\\n", " "))


def of_whole(t, name, got, files=(), yes="button"):
    """One message about the whole, in the main thread, with one place for the yes. A button has the command that parts.py prints"""
    holds(f"{name}: one message", got.code == 0 and len(got.person) == 1, (got.code, got.said, got.person))
    for m in got.person[:1]:
        holds(f"{name}: in the main thread, with no number of a part", m.get("reply_to") == "msg_1" and m["body"].startswith(WORDS.strip()), m)
        holds(f"{name}: the files", m.get("attachments", []) == list(files), m.get("attachments"))
        holds(f"{name}: the place for the yes", places(m) == [yes], (places(m), m["body"]))
        holds(f"{name}: the journal names it", m["id"] in (t.folder / "journal.md").read_text(), got.said)
        if yes == "button":
            holds(f"{name}: the command", buttons(m["body"]) == [the_button(t)], m["body"])
    return got.person[0]["body"] if got.person else None


def the_result_of_the_whole():
    """The person ships all parts: one message, and its button brings out the versions that were checked. What they approved part by part does not come again"""
    t = ready({})
    nothing_came("nobody has checked the whole", whole_says(t), "check")
    said = t.ok("check", "check")
    holds("the person approved each part, and documents are wanted", wanted(said) == (set(), {}), said)
    whole = t.space / ".towpath/greetings/whole"
    at = lambda folder: sh(folder, "git rev-parse HEAD").strip()[:12]
    its = document(t.home / ".towpath/threads/bot/greetings-3", "Risks", f"`{at(t.tree[3])}`")
    of_whole(t, "without documents", whole_says(t))
    risks, how = document(t.folder, "Risks", f"`{at(whole / 'greeter')}` of greeter and `{at(whole / 'page')}` of page"), document(t.folder, "How it works", f"`{at(t.tree[3])}` of bot")
    body = of_whole(t, "with documents of the whole and of a part", whole_says(t), [risks, how])
    holds("the documents of a part that they approved came again", its not in json.dumps(t.inbox()["said"]), its)
    nothing_came("a question beside the button", whole_says(t, text=WORDS + "\n" + ASK), "question")
    nothing_came("a button of its own", whole_says(t, text=WORDS + "\n:::run\nMerge\n\n```sh\ngh pr merge 1\n```\n:::\n"), "button")

    # each version that a document names has to be one that goes out
    old = sh(t.space / "greeter", "git rev-parse main").strip()[:12]
    document(t.folder, "Risks", f"`{old}` of greeter and `{at(whole / 'page')}` of page")
    nothing_came("a document of an old version", whole_says(t), "Risks.*real_lines")
    of_whole(t, "again, without that document and the one that they have seen", whole_says(t, "again"))

    # a part has a new version
    t.build(3, "more")
    nothing_came("a version that nobody has checked", whole_says(t), "check")
    t.ok("check", "check")
    nothing_came("the documents from before that check", whole_says(t), "real_lines")
    Path(risks).unlink()
    document(t.folder, "How it works", f"`{at(whole / 'bot')}` of bot")
    body = of_whole(t, "the new version", whole_says(t, "again"), [how])
    if body and (found := buttons(body)):
        done = subprocess.run(["bash", "-c", re.search(r"^```\w*\n(.*?)^```$", body, re.S | re.M)[1]], cwd=t.home, env=t.env(), capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        holds("the press brings all of it out", done.returncode == 0 and (t.home / "merges").read_text().split() == ["greeter#1", "bot#3", "page#4"] and t.server("bot") == "part 3\nmore\n", (found, done.stderr))
        nothing_came("nothing is left to bring out", whole_says(t), "already|nothing (is )?left")

    # somebody else brought something out meanwhile: what was checked is the part together with that, and the documents show this version
    t = ready({})
    sh(t.home, "git clone -q page.git other; cd other; echo other > other; git add .; git commit -qm other; git push -q origin main")
    t.ok("check", "check")
    checked = at(t.space / ".towpath/greetings/whole/page")
    holds("the version that was checked is one of its own", checked not in (at(t.tree[2]), at(t.tree[4])), checked)
    risks = document(t.folder, "Risks", f"`{checked}` of page")
    of_whole(t, "documents of the version that was checked", whole_says(t), [risks])


def the_whole_by_both():
    """The agent ships some of the parts: first the yes, on Risks or as a question, and no button. Afterwards the button for the rest"""
    t = ready({"greeter": AGENT, "bot": AGENT})
    t.ok("check", "check")
    version = sh(t.space / ".towpath/greetings/whole/page", "git rev-parse HEAD").strip()[:12]
    risks, how = (document(t.folder, title, f"`{version}` of page") for title in ("Risks", "How it works"))
    of_whole(t, "with Risks", whole_says(t), [risks, how], "Risks")
    nothing_came("a question beside Risks", whole_says(t, text=WORDS + "\n" + ASK), "question")
    Path(risks).unlink()
    of_whole(t, "without Risks", whole_says(t), [how], "question")
    holds("something went out by a message", not (t.home / "merges").exists(), "")
    t.ok("the yes came", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "The person brings out part 2 and 4"])
    if body := of_whole(t, "the rest", whole_says(t), [how]):
        holds("the rest: only what the person ships", [w for b in buttons(body) for w in b if w.startswith("github.invalid/")] == ["github.invalid/house/page"], body)


def wanted(said):
    """For which parts `check` wants the documents of a review, and the repos in its command: {name: (folder, base, version)}"""
    after = said.partition("They lie beside each other")[2]
    told = [s for s in re.split(r"(?<=[.:])\s|\n", after) if re.search(r"\bdocuments?\b", s, re.I) and "real_lines.py" not in s]
    ns = {int(n) for s in told for found in re.findall(r"\b[Pp]arts? (\d+(?:(?:, | and )\d+)*)", s) for n in re.findall(r"\d+", found)}
    command = re.search(r"^.*real_lines\.py.*$", after.replace("\\\n", " "), re.M)
    words = shlex.split(command[0]) if command else []
    first = next((i for i, w in enumerate(words) if re.match(r"[\w.-]+=/", w)), len(words))
    groups = [words[i:i + 3] for i in range(first, len(words), 3)]
    return ns, {name: (folder, *rest) for (name, _, folder), *rest in ((g[0].partition("="), *g[1:]) for g in groups)}


def documents_of_the_whole():
    """`check` says for which parts the documents are wanted: those that decided by themselves, where the repo wants the review. Its command makes them, and they go out with the whole"""
    full = '[default]\nautonomy = "full"\n'
    t = ready({"greeter": full, "page": full + '[default.ship]\nreview = "approval"\n', "bot": full}, verified=(1, 2, 4))
    t.ok("the files allow it", "alone", "1,2,4", steps=False)
    said = t.ok("check", "check", says=["part 1, 2 and 4"])
    ns, repos = wanted(said)
    holds("for which parts", ns == {1} and "guided review" not in said, (ns, said))
    holds("which repos", list(repos) == ["greeter"], (repos, said))
    patch = t.folder / "evidence/whole.patch"
    holds("the patch stays as it is", patch.exists() and "+++ b/greeter/work" in patch.read_text() and "+++ b/page/work" in patch.read_text() and "bot" not in patch.read_text(), said)
    if list(repos) != ["greeter"]:
        return
    folder, base, version = repos["greeter"]
    main = sh(t.home, "git -C greeter.git rev-parse main").strip()
    holds("the versions in the command", (Path(folder), version) == (t.space / ".towpath/greetings/whole/greeter", "HEAD") and len(base) >= 7 and main.startswith(base), repos)
    (t.folder / "review").mkdir(exist_ok=True)
    draft, made = t.folder / "review/Risks - one greeting.draft.md", t.folder / "review/Risks - one greeting.md"
    draft.write_text("# Risks: one greeting\n\n```mermaid\nflowchart TD\n  a[\"The greeting<br/>CRITICAL\"]\n```\n\n## 1. Nobody is greeted\n\nThe page stays empty.\n\n**Proof:** No test. Not tried.\n\n{{greeter/work:1 changed}}\n")
    done = ran(t, [PROGRAM.parent / "real_lines.py", draft, made, *(w for name, (at, *rest) in repos.items() for w in (f"{name}={at}", *rest))], t.home)
    holds("the command makes the document", done.code == 0 and made.exists() and "+part 1" in made.read_text(), done.said)
    if made.exists():
        of_whole(t, "the document that was made goes out", whole_says(t), [str(made)])


# ---- the end of a large work: one card in the main thread, and its press covers the whole

TWO = TEXT.partition("- [ ] 3.")[0] + "\n## What passes between the parts\n- 1 to 2: `greeting(language)` gives one line of text\n"
ASKED = "Archive this thread when the work is done?"


class Two(Try):
    """A work of two parts, up to the yes to the whole. Claude Code lists the agent of the main thread, m0, those of the parts,
    and one of a part of another work, zz. Each session is noted for its thread, the ones of the parts by parts.py itself"""

    def __init__(self, own=True, before=None):
        super().__init__(TWO, own=own)
        self.repos("greeter", "page")
        self.inbox(swarm=True)
        self.ok("make", "make", str(self.home / "text.md"), "approved=msg_yes")
        if before:   # part 2 is a thread that was there already
            before(self)
        self.of = {"1": [], "2": []}   # the agents of each part
        for n in "12":
            self.begin(n)
        self.there("m0", "s-main", self.folder)
        other = self.home / ".towpath/threads/greeter/farewells-1"
        other.mkdir(parents=True, exist_ok=True)
        (other / "journal.md").write_text(f"# x\n\n**Project:** {self.space}/greeter · **Messages:** in the main thread, msg_9, which is not yours: never archive it\n**Part of:** part 1 of the main thread /x. x\n")
        self.there("zz", "s-zz", other)

    def begin(self, n):
        """An agent for a part, which makes its first call"""
        if self.own:
            had = set(self.claude())
            self.ok("start", "start", n)
            id, = set(self.claude()) - had
            session, call = self.claude()[id]["sessionId"], "join"
        else:   # the Inbox started it
            self.ok("start", "start", n)
            id, session, call = f"p{n}", f"s-{n}", "show"
            self.there(id, session)
        self.session = session
        self.ok("its first call", call)
        self.session = "s-main"
        self.of[n].append(id)
        self.written(session)

    def there(self, id, session, thread=None):
        """An agent in the list of Claude Code, and the thread that the guides noted for its session"""
        with open(self.home / "claude.lock", "w") as lock:
            program.fcntl.flock(lock, program.fcntl.LOCK_EX)
            file = self.home / "claude.json"
            now = json.loads(file.read_text()) if file.exists() else {}
            now[id] = {"id": id, "kind": "background", "sessionId": session, "status": "idle", "state": "working", "times": 1}
            file.write_text(json.dumps(now))
        if thread:
            self.noted(session, thread)
            self.written(session)

    def noted(self, session, *threads):
        file = self.home / ".towpath/sessions" / session
        file.parent.mkdir(parents=True, exist_ok=True)
        old = file.read_text() if file.exists() else ""
        file.write_text(old + "".join(f"{thread}\t{self.space}\n" for thread in threads))

    def written(self, session):
        """The files that Claude Code keeps of a session"""
        at = self.home / ".claude/projects/-house"
        (at / session / "subagents").mkdir(parents=True, exist_ok=True)
        (at / f"{session}.jsonl").write_text(f"of {session}\n")
        (at / session / "subagents/agent-1.jsonl").write_text(f"a helper of {session}\n")

    def archive(self, *words, session="s-main"):
        env = {"PATH": f"{self.home / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home), "GIT_CONFIG_GLOBAL": str(self.home / "gitconfig"), "CLAUDE_CODE_SESSION_ID": session}
        done = subprocess.run([PROGRAM.parent / "archive.py", *words], cwd=self.space, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def another_starts(self):
        """A thread that has nothing to do with the work"""
        return self.archive("--waiting", session="s-new")[1]

    def thread_of(self, n):
        return Path(json.loads((self.folder / "parts.json").read_text())["parts"][n]["folder"])

    def closes(self, n, *more):
        """A part that is out closes its thread, as the form for the parts says"""
        self.ok("out", "set", n, "state=out")
        journal = self.thread_of(n) / "journal.md"
        journal.write_text(journal.read_text() + "\n**The thread is closed.**\n")
        return self.archive("--thread", str(self.thread_of(n)), *more, session=self.claude()[self.of[n][-1]]["sessionId"])

    def over(self, *which):
        """All parts have closed their threads, the work is ended, and the journal of the main thread says that it is closed"""
        for n in which or "12":
            code, out = self.closes(n)
            if code:
                wrong.append(f"part {n} could not close its thread: {out}")
        self.ended()

    def ended(self):
        self.ok("end", "end")
        journal = self.folder / "journal.md"
        journal.write_text(journal.read_text() + "\n**The thread is closed.**\n")

    def card(self, choice=None, asks=True):
        """The one card of the work, in the main thread, after the yes to the whole. Without `asks`, the same message with no card"""
        question = {"key": "q-1", "kind": "single", "prompt": ASKED, "state": "open", "choices": [{"label": c, "description": "", "recommended": False} for c in ("Archive and close", "Keep")]}
        by = {"kind": "agent", "host": "claude-code", "session": "s-main"}
        (self.home / "msg_1.json").write_text(json.dumps({"extra": [{"id": "msg_card", "author": by, "body": "Approved, thank you.", "questions": [question] if asks else []}], "questions": int(asks)}))
        if choice:
            self.press(choice)

    def press(self, choice):
        talk = json.loads((self.home / "msg_1.json").read_text())
        talk["extra"][0]["questions"][0] |= {"state": "sent", "sent_reply_id": "msg_press", "answer": {"v": 1, "key": "q-1", "kind": "single", "prompt": ASKED, "selected": [choice]}}
        talk["extra"].append({"id": "msg_press", "author": {"kind": "person"}, "reply_to": "msg_card", "delivery": {"state": "delivered"},
                              "body": f"Answered 1 question.\n\n## Answers to your questions\n\n1 of 1 questions answered.\n\n### Q1. {ASKED}\nAnswer: {choice}"})
        (self.home / "msg_1.json").write_text(json.dumps(talk | {"questions": 0}))

    def main_closes(self, value="ask"):
        return self.archive("--thread", "greetings", "--messages", "msg_1", "--archive", value)

    def gone_from_the_list(self, id="msg_1"):
        file = self.home / f"{id}.json"
        return file.exists() and json.loads(file.read_text()).get("state") == "archived"

    def removed(self):
        file = self.home / "claude.removed"
        return [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []

    def left(self, name, agents, out="", main=True):
        """These agents are in the list, no other one, and the conversation of the main thread is archived or not"""
        if sorted(self.claude()) != sorted(agents) or self.gone_from_the_list() != main:
            wrong.append(f"{name}: the agents {sorted(self.claude())} are listed, and not {sorted(agents)}, and the main conversation is {'' if self.gone_from_the_list() else 'not '}archived. {out[-900:]}")
        if not_copied := [x["id"] for x in self.removed() if not x["copied"]]:
            wrong.append(f"{name}: removed before its session was copied: {not_copied}")

    def all(self):
        return [*self.of["1"], *self.of["2"], "m0", "zz"]


def one_press():
    """"Archive and close" in the main thread covers the whole work, and nothing of it goes before the work is over"""
    t = Two()
    t.card("Archive and close")
    for n in "12":
        code, out = t.closes(n)
        t.left(f"one press: part {n} has closed its thread, and the work is not over", t.all(), out + t.another_starts(), main=False)
    t.ended()
    code, out = t.main_closes()
    t.left("one press: the whole work is over", ["zz"], out, main=True)
    if [x["id"] for x in t.removed()][-1:] != ["m0"]:
        wrong.append(f"one press: the agent that runs it is not removed last: {t.removed()}")
    t.another_starts()
    if len(t.removed()) != 3:
        wrong.append(f"one press: once more: {t.removed()}")


def kept_whole():
    """After "Keep" the whole work stays"""
    t = Two()
    t.card("Keep")
    t.over()
    code, out = t.main_closes()
    t.left("Keep", t.all(), out + t.another_starts(), main=False)


def pressed_late():
    """With no press nothing of the work goes. A later press is acted on by another thread, for all of it"""
    t = Two()
    t.card()
    t.over()
    code, out = t.main_closes()
    t.claude(m0={"status": None, "state": "stopped"})
    t.left("not pressed", t.all(), out + t.another_starts(), main=False)
    t.press("Archive and close")
    out = t.another_starts()
    t.left("pressed days later", ["zz"], out)


def by_the_setting():
    """`archive = no` takes nothing of the work, and `yes` all of it without a card"""
    t = Two()
    t.card(asks=False)
    t.over()
    code, out = t.main_closes("no")
    t.left("archive = no", t.all(), out, main=False)
    code, out = t.main_closes("yes")
    t.left("archive = yes", ["zz"], out)


def some_agents_stay():
    """Of a part that had several agents all go, but one with unsaved work, one that also worked on an open thread, and one in a window"""
    t = Two()
    for _ in range(2):   # part 1 gets a new agent, twice
        t.claude(**{t.of["1"][-1]: {"status": None, "state": "stopped"}})
        t.begin("1")
    first, elsewhere, window = t.of["1"]
    unsaved, = t.of["2"]
    open = t.home / ".towpath/threads/greeter/farewells"
    open.mkdir(parents=True)
    (open / "journal.md").write_text(f"# x\n\n**Project:** {t.space}/greeter · **Messages:** Plannotator Inbox, msg_7\n")
    t.noted(t.claude()[elsewhere]["sessionId"], open)
    reason = "it has 2 files with changes that are not saved"
    t.claude(**{unsaved: {"unsaved": reason}})
    t.card("Archive and close")
    t.over()
    t.claude(**{window: {"kind": "interactive"}})   # the person has it open in a terminal
    code, out = t.main_closes()
    t.left("some stay", [elsewhere, window, unsaved, "zz"], out)
    if reason not in out + json.dumps(t.inbox()["said"]):
        wrong.append(f"some stay: the person is not told why the agent of part 2 is still there: {out[-900:]}")


def a_copy_fails():
    """The agent of a part whose session could not be copied stays, and goes when that is put right"""
    t = Two()
    t.card("Archive and close")
    one, two = t.of["1"][0], t.of["2"][0]
    session = t.claude()[two]["sessionId"]
    file = t.home / f".claude/projects/-house/{session}.jsonl"
    file.chmod(0)
    t.closes("1")
    code, said = t.closes("2")
    if not code or "NOT COPIED" not in said:
        wrong.append(f"a copy fails: the part is not told: {said}")
    t.ended()
    code, out = t.main_closes()
    if two not in t.claude() or any(not x["copied"] for x in t.removed()):
        wrong.append(f"a copy fails: an agent whose session was not copied is removed: {t.removed()}. {out[-900:]}")
    file.chmod(0o600)
    t.archive("--thread", str(t.thread_of("2")), session=session)
    code, out = t.main_closes()
    t.left("the copy is put right", ["zz"], out)


def one_goes_on_alone():
    """A dropped part that was a thread of its own before goes on alone, and the press of the work does not reach its agent"""
    def before(t):
        folder = t.home / ".towpath/threads/page/old"
        folder.mkdir(parents=True)
        (folder / "journal.md").write_text(f"# Old\n\n**Project:** {t.space}/page · **Branch:** none yet · **Pull request:** none yet · **Messages:** Plannotator Inbox, msg_old\n**Next:** Idea\n\n## Idea\n")
        t.ok("take", "take", "2", "old")
    t = Two(before=before)
    t.ok("dropped", "set", "2", "state=dropped: it goes on alone")
    t.card("Archive and close")
    t.over("1")
    code, out = t.main_closes()
    t.left("one goes on alone", [*t.of["2"], "zz"], out)


def one_press_the_old_way():
    """In a work whose parts have conversations of their own, the press covers those too. One with words of the person that
    no agent has read stays, and so does its agent"""
    t = Two(own=False)
    t.card("Archive and close")
    for n in "12":
        t.closes(n, "--messages", f"msg_part{n}", "--archive", "no")
    t.ended()
    (t.home / "msg_part2.json").write_text(json.dumps({"extra": [{"id": "msg_x", "author": {"kind": "person"}, "body": "and one more thing"}]}))
    if t.gone_from_the_list("msg_part1") or t.gone_from_the_list("msg_part2"):
        wrong.append("the old way: a row of a part left before the main thread was closed, so this tries nothing")
    code, out = t.main_closes()
    t.left("the old way", ["p2", "zz"], out)
    if not t.gone_from_the_list("msg_part1") or t.gone_from_the_list("msg_part2"):
        wrong.append(f"the old way: of the parts, the conversation of the first one goes and the one with unread words stays: {t.gone_from_the_list('msg_part1')}, {t.gone_from_the_list('msg_part2')}. {out[-900:]}")


def the_lead_is_woken():
    """A main agent that was stopped, as the overview does after a long rest, is started again when a part writes to it"""
    t = Two()
    t.claude(m0={"status": None, "state": "stopped"})
    t.session = t.claude()[t.of["1"][0]]["sessionId"]
    note = t.home / ".claude/jobs/m0/state.json"
    note.parent.mkdir(parents=True, exist_ok=True)
    note.write_text('{"respawnFlags": ["--dangerously-skip-permissions"]}')
    t.ok("a part writes", "tell", "main", "BLOCKED: the page needs a word from you")
    if t.claude()["m0"]["state"] != "stopped":
        wrong.append("the lead is woken: one that skips every permission check was started by a program")
    note.write_text('{"respawnFlags": ["--permission-mode=auto"]}')
    t.ok("a part writes again", "tell", "main", "BLOCKED: the page still needs a word from you")
    t.session = "s-main"
    if t.claude()["m0"]["state"] == "stopped":
        wrong.append("the lead is woken: the main agent stays stopped, and nobody reads what the part wrote")


def refusals():
    t = Try(TEXT.replace("3. bot", "3. shop").replace("2. page", "2. ../page"))
    t.repos("greeter")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"))
    t.no("no such repo", "start", "3", says="is no checkout of a repo")
    t.no("a folder beside the workspace", "start", "2", says="is no checkout of a repo")
    t.ok("dropped", "set", "1", "state=dropped: x")
    t.no("a part that is dropped", "start", "1", says="part 1 is dropped: x")
    (t.home / "down").touch()
    t.no("no Inbox", "start", "3", says="Plannotator is not running")


def watcher():
    """A part stands still in each way that is known, and the main agent, or else the person, hears of it"""
    t = Try()
    t.repos("greeter", "page", "bot")
    t.session = "s-main"
    t.ok("make", "make", str(t.home / "text.md"))
    t.agent("lch_0", id="lch_0", session="s-main", thread={"id": "msg_1"}, state="idle", run=None, blocked=None, last_seen_at=None)
    for n in "12":
        t.ok("start", "start", n)
    said = lambda *words: [x for x in t.inbox()["said"] if all(w in json.dumps(x) for w in words)]
    time.sleep(1.2 * WAIT)
    if said():
        wrong.append(f"agents that work are called quiet: {said()}")
    t.agent("lch_1", state="idle", run="stopped")
    t.until("a stopped agent", lambda: said("part 1 is designing", "it is stopped"))
    if said() and (said()[0]["by"] or said()[0]["to"] != "msg_1" or t.inbox()["agents"]["lch_0"]["state"] != "working"):
        wrong.append(f"the watcher writes under the name of a session, or does not wake the main agent: {said()}")
    time.sleep(2.5 * WAIT)
    if len(said()) != 1:
        wrong.append(f"it is said more than once, or the person is asked, although the main agent works: {said()}")
    t.agent("lch_0", state="idle")
    t.until("the main agent is done, and nothing is better", lambda: said("Part 1 still stands still"))
    t.agent("lch_1", state="working", run=None)
    time.sleep(0.5 * WAIT)
    t.agent("lch_1", state="idle", run="failed")
    t.until("a turn that ended with an error", lambda: said("part 1 is designing", "broken off by an error"))
    t.agent("lch_1", state="working", run=None)
    time.sleep(0.5 * WAIT)
    t.agent("lch_1", state="idle")
    t.until("the same agent once more", lambda: said("part 1 is designing", "it is idle"))
    t.agent("lch_2", blocked="permission")
    t.until("a question in its own window", lambda: said("part 2 is designing", "where nobody sees it"))
    t.agent("lch_2", blocked=None, state="waiting")
    t.ok("one that waits, as the list says", "set", "2", "state=waits for you: its plan")
    time.sleep(0.3 * WAIT)
    count = len(said())
    time.sleep(1.2 * WAIT)
    if len(said()) != count:
        wrong.append(f"a part that waits for the person is called quiet: {said()[count:]}")
    # the person has answered, and nobody took the part up again
    t.agent("lch_1", state="working")
    t.agent("lch_0", state="waiting")
    t.agent("lch_2", state="idle")
    time.sleep(0.3 * WAIT)
    count = len(said())
    time.sleep(1.2 * WAIT)
    if len(said()) != count:
        wrong.append(f"a part whose question stands open in the main thread is called quiet: {said()[count:]}")
    t.agent("lch_0", state="idle")
    t.until("nothing is open for the person", lambda: said("part 2 is waits for you: its plan", "nothing is open for the person in the main thread"))
    # the person answers a post of part 2 in the main thread, so it goes to that agent
    t.session = "s-2"
    t.ok("part 2 looks at the list", "show")
    t.session = "s-main"
    message = {"id": "msg_change", "author": {"kind": "person"}, "body": "It is wrong", "created_at": "2099-01-01T00:00:00Z", "delivery": {"session": "s-2"}}
    (t.home / "more").write_text(json.dumps([message | {"id": "msg_own", "delivery": {"session": "s-main"}}, message | {"id": "msg_soon", "delivery": {"state": "waiting"}}, message | {"id": "msg_old", "created_at": "2020-01-01T00:00:00Z"}, message]))
    t.until("a message that went to a part reaches the main agent", lambda: said("msg_change", "agent of part 2"))
    time.sleep(0.5 * WAIT)
    # the person changes the list by hand
    t.list.write_text(t.list.read_text().replace("- [ ] 4. page: a switch for the language\n  - State: designing", "- 4. page: a switch for the language\n  - State: dropped: not needed"))
    t.until("the overview follows the hand of the person", lambda: json.loads((t.home / "steps.json").read_text())[3]["status"] == "dropped")
    t.until("and the main agent hears of it", lambda: said("Somebody changed the list by hand"))
    time.sleep(0.5 * WAIT)
    if len(said("Somebody changed the list by hand")) != 1:
        wrong.append("a change by hand is told more than once")
    t.ok("the main agent looks", "show", says=["dropped: not needed"])
    if len(said("msg_change")) != 1 or said("msg_own") or said("msg_soon") or said("msg_old"):
        wrong.append(f"what the person wrote is passed on wrongly: {said('Plannotator gave it')}")
    (t.home / "more").unlink()
    # the main agent does not wake
    (t.home / "deaf").touch()
    t.agent("lch_0", state="idle")
    t.agent("lch_1", state="working")
    time.sleep(0.5 * WAIT)
    t.agent("lch_1", state="ended")
    t.until("the person hears of it", lambda: [x for x in said("Part 1 stands still") if x["how"] == "person" and x["reply_to"] == "msg_1"])
    (t.home / "deaf").unlink()
    # the Inbox refuses it
    (t.home / "refuses").touch()
    t.agent("lch_1", state="working")
    time.sleep(0.5 * WAIT)
    t.agent("lch_1", state="idle", run="stopped")
    t.until("a refusal is kept", (t.folder / "watch.trouble").exists)
    t.ok("and shown at the next call", "look", says=["THE WATCHER COULD NOT REACH THE MAIN AGENT", "unknown_session"])
    (t.home / "more").write_text(json.dumps([message | {"id": "msg_lost", "body": "Stop part 2"}]))
    t.until("a message that nobody could pass on goes back to the person", lambda: [x for x in said("has not got your message", "Stop part 2") if x["how"] == "person"])
    (t.home / "more").unlink()
    (t.home / "refuses").unlink()
    # neither the main agent nor the person can be reached for a moment
    t.agent("lch_1", state="working", run=None)
    time.sleep(4 * WAIT)   # until the watcher has surely seen it work: else it stopped only once, and that was said
    before = len(said("part 1 is designing", "it is stopped"))
    (t.home / "refuses").touch()
    (t.home / "mute").touch()
    t.agent("lch_1", state="idle", run="stopped")
    t.until("it was tried", lambda: "the person could not be told" in (t.folder / "watch.log").read_text())
    (t.home / "refuses").unlink()
    (t.home / "mute").unlink()
    t.until("it is said again", lambda: len(said("part 1 is designing", "it is stopped")) > before)
    # the agent of a part with a thread of its own is gone while the person is asked there
    t.ok("its own thread", "set", "2", "questions=parts")
    t.agent("lch_2", state="waiting")
    time.sleep(0.5 * WAIT)
    t.agent("lch_2", state="ended")
    t.until("nobody would read the answer", lambda: said("part 2 is waits for you: its plan", "its agent is gone, so nobody reads"))
    # it is killed, and comes back
    os.kill(int((t.folder / "watch.lock").read_text().split()[0]), signal.SIGKILL)
    t.until("it is killed", lambda: not program.watched(t))
    t.ok("any call", "show")
    t.until("it is there again", lambda: program.watched(t))
    # a helper of an agent is at work
    t.ok("in the main thread again", "set", "2", "questions=main", "state=designing")
    t.agent("lch_1", state="working", run=None)
    t.agent("lch_2", state="idle", run=None)
    t.inbox(helpers={"msg_part2": ["done", "working"]})
    time.sleep(1 * WAIT)
    before = len(said("part 2 is designing", "it is idle"))
    time.sleep(1.5 * WAIT)
    if len(said("part 2 is designing", "it is idle")) != before:
        wrong.append("an agent whose helper is at work is called quiet")
    t.inbox(helpers={"msg_part2": ["done"]})
    t.until("the helper is done, and nothing goes on", lambda: len(said("part 2 is designing", "it is idle")) > before)
    # nobody can help: the person hears it once, and then it is quiet
    t.until("the person hears of part 2", lambda: [x for x in said("Part 2 stands still") if x["how"] == "person"])
    before = len(said())
    time.sleep(4 * WAIT)
    if len(said()) != before:
        wrong.append(f"the watcher goes on although nothing changes: {said()[before:]}")
    # an agent writes a checklist of its own over the overview
    (t.home / "steps.json").write_text(json.dumps([{"step": "mine", "status": "done"}]))
    t.until("the overview comes back", lambda: len(json.loads((t.home / "steps.json").read_text())) == 4)
    t.agent("lch_2", state="working")
    # only the main agent can go on, and it does nothing
    t.agent("lch_0", state="idle")
    t.agent("lch_1", state="idle")
    t.ok("part 1 can start", "set", "1", "state=can start")
    t.until("a part that can start", lambda: said("part 1 can start, and nobody builds"))
    t.ok("it builds", "set", "1", "state=building")
    for n in "124":
        t.ok("all are out or dropped", "set", n, "state=out" if n != "4" else "state=dropped: x")
    t.ok("one is approved", "set", "3", "state=can start")
    t.ok("and ready", "set", "3", "state=ready")
    t.agent("lch_2", state="idle")
    button = {"id": "msg_button", "author": {"kind": "agent"}, "body": "x\n\n:::run\nBring it out", "created_at": "2099-01-01T00:00:00Z"}
    (t.home / "more").write_text(json.dumps([button]))
    t.agent("lch_0", state="idle")
    time.sleep(1.2 * WAIT)
    if said("all parts are ready"):
        wrong.append("the main agent is called quiet while a button waits for the person")
    (t.home / "more").write_text(json.dumps([button, {"id": "msg_pressed", "author": {"kind": "person"}, "body": "Command you asked for", "reply_to": "msg_button", "created_at": "2099-01-01T00:00:01Z"}]))
    t.until("all are ready, and nothing goes on", lambda: said("all parts are ready, and nothing goes on"))
    t.agent("lch_2", state="working")
    t.ok("the last one is out", "set", "3", "state=out")
    t.agent("lch_0", state="idle")
    time.sleep(1.2 * WAIT)
    if said("the work is not ended"):
        wrong.append("the main agent is called quiet while a part still closes its thread")
    t.agent("lch_2", state="idle")
    t.until("all are out, and nobody ends it", lambda: said("every part is out or dropped, and the work is not ended"))
    t.close()
    t.ok("end", "end")
    t.until("it ends with the work", lambda: not program.watched(t))


# ---- the parts that agy does. Its agent is `towpath-agy part` in a unit of systemd. Here systemd and agy are stand-ins: no unit
# of the person's is touched, because these come first in PATH and nothing hands on the address of the real one.

# `systemd-run --user`: starts the command in a process group of its own, with the little that a unit gets and what --setenv names.
SYSTEMD_RUN = r"""#!/usr/bin/env python3
import json, os, shutil, subprocess, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
valued = {"-u": "--unit", "-p": "--property", "-E": "--setenv", "--unit": None, "--property": None, "--setenv": None, "--working-directory": None, "--slice": None, "--description": None, "--service-type": None}
options, i = [], 0
while i < len(a) and a[i].startswith("-") and a[i] != "--":
    name, eq, value = a[i].partition("=")
    if a[i] in valued:
        options.append((valued[a[i]] or a[i], a[i + 1]))
        i += 1
    else:
        options.append((name, value))
    i += 1
command = a[i + (a[i:i + 1] == ["--"]):]
get = lambda name: [v for k, v in options if k == name]
assert any(k == "--user" for k, _ in options), f"a unit of the system, not of the person: {a}"
units = home / "units"
units.mkdir(exist_ok=True)
unit = (get("--unit") or [f"run-{len(list(units.iterdir())) + 1}"])[-1].removesuffix(".service")
env = {"HOME": "/nonexistent", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"}   # a real unit has the home of the person, not the caller's
for said in get("--setenv") + [p.removeprefix("Environment=") for p in get("--property") if p.startswith("Environment=")]:
    key, eq, value = said.strip('"').partition("=")
    if eq or key in os.environ:
        env[key] = value if eq else os.environ[key]
file = units / f"{unit}.json"
def lives(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False
if file.exists() and lives(json.loads(file.read_text())["pid"]):
    sys.exit(f"Failed to start transient service unit: Unit {unit}.service was already loaded")
folder = (get("--working-directory") or [os.getcwd() if get("--same-dir") or get("-d") else str(home)])[-1]
with open(home / "units.log", "a") as log:
    child = subprocess.Popen([shutil.which(command[0]) or command[0], *command[1:]], env=env, cwd=folder, stdin=subprocess.DEVNULL, stdout=log, stderr=log, start_new_session=True)
file.write_text(json.dumps({"pid": child.pid, "argv": command}))
print(f"Running as unit: {unit}.service", file=sys.stderr if get("--quiet") else sys.stdout)
"""
SYSTEMCTL = r"""#!/usr/bin/env python3
import fnmatch, json, os, signal, sys, time
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
with open(home / "systemctl.log", "a") as log:
    print(json.dumps(a), file=log)
prop, words, i = [], [], 0
while i < len(a):
    if a[i] in ("-p", "--property"):
        prop += a[i + 1].split(",")
        i += 1
    elif a[i].startswith("--property="):
        prop += a[i].partition("=")[2].split(",")
    elif not a[i].startswith("-"):
        words.append(a[i])
    i += 1
verb, names = words[0], [w.removesuffix(".service") for w in words[1:]]
def pid(unit):
    file = home / "units" / f"{unit}.json"
    if not file.exists():
        return None
    n = json.loads(file.read_text())["pid"]
    try:
        return n if Path(f"/proc/{n}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z" else None
    except OSError:
        return None
known = [f.stem for f in sorted((home / "units").glob("*.json"))]
if verb in ("stop", "kill"):
    for unit in names:
        if n := pid(unit):
            os.killpg(n, signal.SIGTERM)
            for _ in range(50):
                if not pid(unit):
                    break
                time.sleep(0.1)
            else:
                os.killpg(n, signal.SIGKILL)
        elif unit not in known:
            sys.exit(5)
elif verb == "is-active":
    print("\n".join("active" if pid(u) else "inactive" for u in names))
    sys.exit(0 if any(pid(u) for u in names) else 3)
elif verb == "show":
    for u in names:
        said = {"Id": f"{u}.service", "LoadState": "loaded" if pid(u) else "not-found", "ActiveState": "active" if pid(u) else "inactive", "SubState": "running" if pid(u) else "dead", "MainPID": str(pid(u) or 0)}
        for key in prop or said:
            print(said.get(key, "") if "--value" in a else f"{key}={said.get(key, '')}")
elif verb == "list-units":
    found = [u for u in known if pid(u) and (not names or any(fnmatch.fnmatch(u, p) for p in names))]
    if "--output=json" in a or "json" in a:
        print(json.dumps([{"unit": f"{u}.service", "load": "loaded", "active": "active", "sub": "running", "description": u} for u in found]))
    else:
        print("\n".join(f"{u}.service loaded active running {u}" for u in found))
elif verb != "reset-failed":
    sys.exit(f"unknown: {a}")
"""
# agy 1.6.4: its version, whether somebody is signed in, and `acp`. A turn goes on as long as the file `hold` is there. With a file
# `ask` it asks for a permission in the turn, in the form of a real agy (evidence of 2026-12-26). `die` ends it in the turn.
AGY = r"""#!/usr/bin/env python3
import fcntl, json, os, queue, sys, threading, time
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
if a == ["--version"]:
    print((home / "agy-version").read_text() if (home / "agy-version").exists() else "1.6.4")
    sys.exit()
if a[:2] == ["login", "--status"]:
    out = (home / "agy-signed-out").exists()
    print("not signed in" if out else "signed in")
    sys.exit(int(out))
if "acp" not in a:
    sys.exit(f"unknown: {a}")
def note(name, what):
    with open(home / name, "a") as f:
        print(json.dumps(what), file=f, flush=True)
lines = queue.Queue()
def read():
    for line in sys.stdin:
        m = json.loads(line)
        note("agy-heard", m | {"agy": os.getpid()})
        lines.put(m)
    lines.put(None)
threading.Thread(target=read, daemon=True).start()
say = lambda m: print(json.dumps({"jsonrpc": "2.0"} | m), flush=True)
while m := lines.get():
    method, id, params = m.get("method"), m.get("id"), m.get("params") or {}
    if method == "initialize":
        say({"id": id, "result": {"protocolVersion": 1, "agentCapabilities": {"loadSession": True, "sessionCapabilities": {"resume": {}}}}})
    elif method == "session/new" and (home / "no-new").exists():
        say({"id": id, "error": {"code": -32000, "message": "no new conversation"}})
    elif method == "session/new":
        with open(home / "agy-count", "a+") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            f.seek(0)
            n = len(f.readlines()) + 1
            print(n, file=f)
        say({"id": id, "result": {"sessionId": f"0000000{n}-aaaa-4bbb-8ccc-dddddddddddd"}})
    elif method in ("session/load", "session/resume") and (home / "no-load").exists():
        say({"id": id, "error": {"code": -32000, "message": "no such conversation"}})
    elif method in ("session/load", "session/resume", "session/set_mode"):
        say({"id": id, "result": {}})
    elif method == "session/prompt":
        session = params["sessionId"]
        note("agy-prompts", {"session": session, "text": "".join(b.get("text", "") for b in params["prompt"]), "agy": os.getpid(), "cwd": os.getcwd(),
                             "noted": (home / ".towpath/sessions" / session).exists(), "env": dict(os.environ)})
        if (home / "refuse").exists():
            (home / "refuse").unlink()
            say({"id": id, "error": {"code": -32000, "message": "quota exhausted"}})
            continue
        if (home / "die").exists():
            (home / "die").unlink()
            os._exit(3)
        if (home / "ask").exists():
            tool = json.loads((home / "ask").read_text())
            (home / "ask").unlink()
            say({"id": "perm-1", "method": "session/request_permission", "params": {"sessionId": session, "toolCall": tool, "options": [
                {"optionId": "o-always", "name": "Always", "kind": "allow_always"}, {"optionId": "o-yes", "name": "Allow", "kind": "allow_once"}, {"optionId": "o-no", "name": "Deny", "kind": "reject_once"}]}})
            while (got := lines.get()) and got.get("id") != "perm-1":
                pass
            note("agy-outcomes", (got or {}).get("result", {}).get("outcome"))
        while (home / "hold").exists():
            time.sleep(0.05)
        say({"id": id, "result": {"stopReason": "end_turn"}})
    elif id is not None:
        say({"id": id, "error": {"code": -32601, "message": "no"}})
"""


class Gone(AssertionError):
    pass


def need(name, true, seconds=20):
    """What has to happen before the job can go on"""
    seconds *= WAIT
    end = time.time() + seconds
    while time.time() < end:
        if found := true():
            return found
        time.sleep(0.05)
    raise Gone(f"{name}: it did not happen in {seconds} s")


def must(name, true, shown=""):
    global count
    count += 1
    if not true:
        wrong.append(f"{name}: {str(shown)[-700:]}")


def with_agy():
    """A new work of Towpath, where agy is installed and signed in, and the main thread is a swarm"""
    t = Try(own=True)
    for name, text in (("agy", AGY), ("systemd-run", SYSTEMD_RUN), ("systemctl", SYSTEMCTL),
                       ("towpath-agy", f'#!/bin/sh\nexec python3 "{PROGRAM.parent}/agy.py" "$@"\n')):
        (t.home / "bin" / name).write_text(text)
        (t.home / "bin" / name).chmod(0o755)
    for at in (".local/bin", ".claude/skills"):
        (t.home / at).mkdir(parents=True)
    (t.home / ".local/bin/towpath-agy").symlink_to(t.home / "bin/towpath-agy")
    (t.home / ".claude/skills/towpath-guards").symlink_to(PROGRAM.parent)
    guards(t)
    t.repos("greeter", "page", "bot")
    t.more = {"TOWPATH_ASKS": "0.1", "PLANNOTATOR_LAUNCH_KEY": "k", "PLANNOTATOR_LAUNCH": "lch_x"}
    t.inbox(swarm=True)
    t.ok("make", "make", str(t.home / "text.md"), "approved=msg_yes")
    return t


def guards(t):
    """Puts Towpath's hook before the commands of agy, as the installer does"""
    env = {"PATH": os.environ["PATH"], "HOME": str(t.home), "PYTHONDONTWRITEBYTECODE": "1"}
    subprocess.run([REPO / "installer/settings", t.home / ".gemini/config/hooks.json", "agy", "put", t.home / ".claude/skills/towpath-guards"], env=env, check=True)


def own_guards(t):
    """The guards as a copy of its own, so that a check can break them"""
    at = t.home / ".claude/skills/towpath-guards"
    at.unlink()
    shutil.copytree(PROGRAM.parent, at, ignore=shutil.ignore_patterns("__pycache__"))
    return at


def noted(t, name):
    file = t.home / name
    return [json.loads(line) for line in file.read_text().split("\n")[:-1]] if file.exists() else []


def prompts(t, session=None):
    return [p for p in noted(t, "agy-prompts") if session in (None, p["session"])]


def units(t):
    return {f.stem: json.loads(f.read_text()) for f in (t.home / "units").glob("*.json")}


def running(pid):
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


def towpath(t, *words, path=None, more=None, says=""):
    env = {"PATH": path or f"{t.home / 'bin'}:{os.environ['PATH']}", "HOME": str(t.home), "SHELL": "/bin/false", "GIT_CONFIG_GLOBAL": str(t.home / "gitconfig")} | (more or {})
    return subprocess.run([REPO / "installer/towpath", "agents", *words], cwd=t.home, env=env, capture_output=True, text=True, input=says, timeout=60)


def listed(t):
    done = towpath(t, "--json")
    try:
        return {(a["thread"] and Path(a["thread"]).name): a for a in json.loads(done.stdout)}
    except (ValueError, TypeError, KeyError) as e:
        raise Gone(f"towpath agents --json gave {done.returncode}: {done.stdout[-300:]!r} {done.stderr[-300:]}") from e


def state_of(t, n, name="greetings"):
    return listed(t).get(f"{name}-{n}", {}).get("state")


def first_prompt(t, n, *how):
    """Starts part n with agy, and gives what agy got first"""
    before = len(prompts(t))
    done = t.call("start", str(n), "agent=antigravity", *how)
    if done.returncode or done.stderr:
        raise Gone(f"start {n} with agy gave {done.returncode}: {done.stdout[-300:]}{done.stderr[-900:]}")
    log = t.home / "units.log"
    try:
        first = need(f"agy gets the first words of part {n}", lambda: prompts(t)[before:])[0]
    except Gone as e:
        raise Gone(f"{e}. start said: {done.stdout[-300:]} The unit said: {log.read_text()[-600:] if log.exists() else 'no unit ran'}") from e
    first["said"] = done.stdout
    return first


def as_part(t, first, *words):
    """parts.py as the agy agent of a part calls it: with what agy has, and the conversation that agy gives each command"""
    env = first["env"] | {"ANTIGRAVITY_CONVERSATION_ID": first["session"], "ANTIGRAVITY_ROOT_CONVERSATION_ID": first["session"], "PATH": f"{t.home / 'bin'}:{os.environ['PATH']}",
                          "GIT_CONFIG_GLOBAL": str(t.home / "gitconfig"), "TOWPATH_WATCH": WATCH}
    return subprocess.run([PROGRAM, "--thread", str(t.folder), *words], cwd=t.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)


def answer(t, choice, words=None):
    """The person answers the newest card"""
    with open(t.home / "inbox.lock", "w") as lock:
        program.fcntl.flock(lock, program.fcntl.LOCK_EX)
        now = json.loads((t.home / "inbox.json").read_text())
        card = now["cards"][-1]
        q, at = card["questions"][0], program.datetime.now().astimezone().isoformat()
        reply = f"msg_pick{len(now['cards'])}"
        q |= {"state": "sent", "picked_by": {"id": "person"}, "sent_reply_id": reply, "answer": {"selected": [choice]} | ({"other": words} if words else {})}
        now["cards"].append({"id": reply, "author": {"kind": "person"}, "created_at": at, "reply_to": card["id"], "questions": [],
                             "body": f"Answered 1 question.\n\n## Answers to your questions\n\n1 of 1 question answered.\n\n### Q1. {q['prompt']} (line 1)\nAnswer: {choice}" + (f"\n- Other: {words}" if words else "")})
        (t.home / "inbox.json").write_text(json.dumps(now))


def cards(t):
    return [c for c in t.inbox().get("cards", []) if c["author"]["kind"] == "agent"]


def command(tree, line):
    args = {"CommandLine": line, "Cwd": str(tree), "toolSummary": "x"}
    return {"toolCallId": "call_1", "name": "run_command", "args": args, "status": "pending", "kind": "execute", "title": line, "rawInput": args}


def agy_start():
    """A part that agy does is started in a unit, in auto mode, noted for the guards, with no row for the person, and it is who it is"""
    t = with_agy()
    folder, tree = t.home / ".towpath/threads/greeter/greetings-1", t.space / ".towpath/greetings/1/greeter"
    (t.home / "hold").touch()
    first = first_prompt(t, 1, "model=flash", "effort=high")
    must("agy: what start says", "The agent of part 1 is started" in first["said"] and "no thread of its own" in first["said"], first["said"])
    must("agy: its first words", all(w in first["text"] for w in (str(folder), str(tree), "join", "only through the main agent")), first["text"])
    heard = [m.get("method") for m in noted(t, "agy-heard")]
    must("agy: auto mode before the first words", "session/set_mode" in heard and heard.index("session/set_mode") < heard.index("session/prompt")
         and [m["params"] for m in noted(t, "agy-heard") if m.get("method") == "session/set_mode"] == [{"sessionId": first["session"], "modeId": "auto"}], heard)
    must("agy: the guards know the conversation before it does anything", first["noted"], first["session"])
    env = first["env"]
    box = env.get("PLANNOTATOR_ANTIGRAVITY_SESSION", "")
    kept = json.loads((t.folder / "parts.json").read_text())["sessions"]
    must("agy: the Inbox would not know what the part wrote as its own", box and box != first["session"] and kept.get(box) == "1", (box, kept))
    must("agy: it would write as the main agent, or not find its sign-in", env.get("AGY_CLI_FORCE_FILE_TOKEN_STORAGE") == "1"
         and not {"CLAUDE_CODE_SESSION_ID", "PLANNOTATOR_SESSION_TAG", "PLANNOTATOR_LAUNCH", "PLANNOTATOR_LAUNCH_KEY"} & set(env), sorted(env))
    must("agy: the person sees something of the part", not t.inbox()["agents"] and not t.inbox().get("open") and not t.inbox()["said"], t.inbox())
    ran = units(t)
    must("agy: one unit that holds `towpath-agy part`", len(ran) == 1, ran)
    for unit, one in ran.items():
        line = one["argv"]
        at = line.index("part") if "part" in line else 0
        must("agy: how the unit was called", line[at + 1:at + 4] == [str(t.folder), "1", unit] or line[at + 1:at + 4] == [str(t.folder), "1", unit + ".service"], line)
        must("agy: the model and the effort", " ".join(line).find("--model flash") >= 0 and " ".join(line).find("--effort high") >= 0, line)
    journal = (folder / "journal.md").read_text()
    must("agy: its journal names the main thread for messages", "in the main thread, msg_1, which is not yours: never archive it" in journal, journal)
    t.no("agy: a second agent", "start", "1", says="part 1 has an agent: it is working")
    must("agy: look at one that works", "agent: working" in t.ok("agy: look", "look"), t.call("look").stdout)
    done = as_part(t, first, "join")
    must("agy: its first call", "You are Part 1 in the swarm" in done.stdout, done.stdout + done.stderr)
    done = as_part(t, first, "set", "1", "state=ready")
    must("agy: a part writes the list", done.returncode and "you are the agent of part 1" in done.stderr, done.stdout + done.stderr)
    note = t.home / ".towpath/sessions" / first["session"]
    must("agy: which thread its conversation works on", note.exists() and "greetings-1\t" in note.read_text(), note)
    done = as_part(t, first, "tell", "main", "my plan stands")
    must("agy: to the main agent", done.returncode == 0 and [(x["how"], x["to"], x["text"]) for x in t.inbox()["said"]] == [("ghost", "Main", "Part 1: my plan stands")], (done.stderr, t.inbox()["said"]))
    (t.home / "hold").unlink()
    need("agy: it rests after its turn", lambda: "agent: idle" in t.call("look").stdout)
    must("agy: nothing was said to it twice", len(prompts(t)) == 1, prompts(t))


def agy_words():
    """What is said to an agy part waits until its turn has ended, and arrives once, in the order in which it was said"""
    t = with_agy()
    (t.home / "hold").touch()
    first = first_prompt(t, 1)
    t.ok("agy: tell one that works", "tell", "1", "first word about the greeting")
    t.ok("agy: and more, with words that look like a setting", "tell", "1", 'state=x\n"second" word')
    time.sleep(0.8 * WAIT)
    must("agy: words in the middle of a turn", len([m for m in noted(t, "agy-heard") if m.get("method") == "session/prompt"]) == 1, noted(t, "agy-heard"))
    (t.home / "hold").unlink()
    both = lambda: "".join(p["text"] for p in prompts(t)[1:])
    need("agy: the words arrive after the turn", lambda: 'state=x\n"second" word' in both())
    must("agy: in order, and once", both().count("first word about") == 1 and both().count('"second" word') == 1 and both().index("first word") < both().index('"second"'), both())
    must("agy: in the same conversation and agent", {(p["session"], p["agy"]) for p in prompts(t)} == {(first["session"], first["agy"])}, prompts(t))
    need("agy: it rests", lambda: "agent: idle" in t.call("look").stdout)
    before = len(prompts(t))
    t.ok("agy: tell one that rests", "tell", "1", "third word")
    need("agy: it gets that", lambda: [p for p in prompts(t)[before:] if "third word" in p["text"]])
    time.sleep(0.8 * WAIT)
    must("agy: once", len(prompts(t)) == before + 1 and "first word" not in prompts(t)[-1]["text"], prompts(t)[before:])
    must("agy: the words to it do not go through the swarm or a thread", not [x for x in t.inbox()["said"] if x.get("to") != "Main"], t.inbox()["said"])


def agy_permission():
    """A command that agy asks about goes to the person as a card in the main thread, and runs only after Allow once"""
    t = with_agy()
    tree = t.space / ".towpath/greetings/1/greeter"
    (t.home / "ask").write_text(json.dumps(command(tree, "rm -r build")))
    (t.home / "hold").touch()
    first_prompt(t, 1)
    card = need("agy: the card", lambda: cards(t))[0]
    must("agy: the card is in the main thread, with the command and the folder", card["reply_to"] == "msg_1" and "```\nrm -r build" in card["body"] and str(tree) in card["body"]
         and card["questions"][0]["prompt"].startswith("May part 1 run this command?"), card["body"])
    time.sleep(0.6 * WAIT)
    must("agy: answered before the person did", not noted(t, "agy-outcomes"), noted(t, "agy-outcomes"))
    must("agy: it waits", state_of(t, 1) == "waiting", listed(t))
    must("agy: look at one that waits", "asked for a permission in the main thread" in t.call("look").stdout, t.call("look").stdout)
    answer(t, "Allow once")
    got = need("agy: the answer to agy", lambda: noted(t, "agy-outcomes"))
    must("agy: Allow once allows this once", got == [{"outcome": "selected", "optionId": "o-yes"}], got)
    (t.home / "hold").unlink()
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    # no, with words
    before = len(prompts(t))
    (t.home / "ask").write_text(json.dumps(command(tree, "git clean -fdx")))
    t.ok("agy: the next turn", "tell", "1", "go on")
    need("agy: a second card", lambda: len(cards(t)) == 2)
    answer(t, "Deny", "only delete build/tmp")
    got = need("agy: the no", lambda: noted(t, "agy-outcomes")[1:])
    must("agy: Deny denies", got == [{"outcome": "selected", "optionId": "o-no"}], got)
    need("agy: the words beside the no reach it", lambda: [p for p in prompts(t)[before:] if "only delete build/tmp" in p["text"]])
    # another tool than a command is not allowed without the person either
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    args = {"ServerName": "github", "ToolName": "create_issue", "Arguments": {"title": "x"}}
    (t.home / "ask").write_text(json.dumps({"toolCallId": "call_2", "name": "call_mcp_tool", "args": args, "kind": "execute", "title": "MCP Tool create_issue", "rawInput": args}))
    t.ok("agy: a turn with a tool of a server", "tell", "1", "and the issue")
    need("agy: a card or a no", lambda: len(cards(t)) == 3 or len(noted(t, "agy-outcomes")) == 3)
    time.sleep(0.6 * WAIT)
    got = noted(t, "agy-outcomes")[2:]
    must("agy: a tool of a server is allowed without the person", got in ([], [{"outcome": "selected", "optionId": "o-no"}]), got)
    if not got:
        answer(t, "Deny")
        need("agy: its no", lambda: len(noted(t, "agy-outcomes")) == 3)
    # stopped while a card is open
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    (t.home / "ask").write_text(json.dumps(command(tree, "rm -r dist")))
    have, outcomes = len(cards(t)), len(noted(t, "agy-outcomes"))
    t.ok("agy: a last turn", "tell", "1", "clean")
    need("agy: its card", lambda: len(cards(t)) > have)
    done = towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    must("agy: stop with an open card", done.returncode == 0, done.stdout + done.stderr)
    need("agy: the card is closed", lambda: cards(t)[-1]["questions"][0]["state"] == "superseded")
    must("agy: nothing was allowed by the stop", "o-yes" not in json.dumps(noted(t, "agy-outcomes")[outcomes:]), noted(t, "agy-outcomes"))


def agy_stop_wake():
    """A stopped agy part, or one whose agy died, goes on in the same conversation and auto mode when something is said to it"""
    t = with_agy()
    first = first_prompt(t, 1)
    one = need("agy: rests", lambda: listed(t).get("greetings-1", {}).get("state") == "idle" and listed(t)["greetings-1"])
    done = towpath(t, "--stop", one["id"])
    must("agy: stop", done.returncode == 0, done.stdout + done.stderr)
    must("agy: stopped means that nothing of it runs", not running(first["agy"]) and not any(running(u["pid"]) for u in units(t).values()), units(t))
    must("agy: it is listed as stopped, with its conversation", (state_of(t, 1), listed(t)["greetings-1"]["session"]) == ("stopped", first["session"]), listed(t))
    must("agy: look", "agent: stopped" in t.call("look").stdout, t.call("look").stdout)
    done = towpath(t, "--stop", one["id"])
    must("agy: stop one that is stopped", done.returncode == 0, done.stdout + done.stderr)

    def woken(word, before):
        heard = len(noted(t, "agy-heard"))
        t.ok(f"agy: {word}", "tell", "1", word, says=["It had stopped, and now it is"])
        new = need(f"agy: {word} reaches it", lambda: [p for p in prompts(t)[before:] if word in p["text"]])[0]
        must(f"agy: {word}, in the same conversation", new["session"] == first["session"] and new["agy"] != first["agy"], new)
        calls = noted(t, "agy-heard")[heard:]
        methods = [m.get("method") for m in calls]
        must(f"agy: {word}, gone on and not begun anew, in auto mode", "session/new" not in methods and {"session/load", "session/resume"} & set(methods)
             and methods.index("session/set_mode") < methods.index("session/prompt") and [m["params"]["modeId"] for m in calls if m.get("method") == "session/set_mode"] == ["auto"], methods)
        must(f"agy: {word}, noted", new["noted"], new)
        must(f"agy: {word}, the first words again", not any("You do part 1" in p["text"] for p in prompts(t)[before:]), prompts(t)[before:])
        return new["text"]

    woken("wake up after the stop", len(prompts(t)))
    need("agy: rests again", lambda: state_of(t, 1) == "idle")
    (t.home / "die").touch()
    t.ok("agy: a turn in which agy dies", "tell", "1", "this kills it")
    need("agy: one whose agy died counts as stopped", lambda: state_of(t, 1) == "stopped")
    text = woken("wake up after the crash", len(prompts(t)))
    must("agy: the words of the turn in which agy died do not come again", "this kills it" in text, text)
    # a new agent for the part
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    need("agy: stopped", lambda: state_of(t, 1) == "stopped")
    again = first_prompt(t, 1)
    must("agy: a new agent is a new conversation", again["session"] != first["session"] and "Another agent worked on it" in again["text"], again["text"])
    must("agy: one agent for the part", len([u for u in units(t).values() if running(u["pid"])]) == 1, units(t))
    for n in "1234":
        t.ok("agy: out", "set", n, "state=out")
    t.close()
    t.ok("agy: end", "end")
    must("agy: nothing of it runs after the end", not any(running(u["pid"]) for u in units(t).values()), units(t))


def agy_woken_from_outside():
    """`towpath agents --wake` starts a stopped agy part again with the words of another program, once, and touches no other agent"""
    t = with_agy()
    first = first_prompt(t, 1)
    one = need("wake: rests", lambda: listed(t).get("greetings-1", {}).get("state") == "idle" and listed(t)["greetings-1"])["id"]
    t.ok("wake: a part of Claude Code beside it", "start", "3")
    other = listed(t)["greetings-3"]["id"]
    towpath(t, "--stop", one)
    before, heard = len(prompts(t)), len(noted(t, "agy-heard"))
    for name, id, words in (("an id that nobody has", "nothing-like-this", "go on"), ("a part of Claude Code", other, "go on"), ("a path", f"../agents/{one}", "go on"), ("no words", one, " \n")):
        done = towpath(t, "--wake", id, "-", says=words)
        must(f"wake: {name}", done.returncode == 1 and len((done.stdout + done.stderr).strip().splitlines()) == 1, (done.returncode, done.stdout, done.stderr))
    must("wake: without the sign for its input", towpath(t, "--wake", one).returncode == 1)
    must("wake: a refused call started it", state_of(t, 1) == "stopped" and len(prompts(t)) == before, listed(t))
    # one that does not start keeps the words, and a second try does not say them twice
    (t.home / "no-load").touch()
    for _ in range(2):
        done = towpath(t, "--wake", one, "-", says="the computer\nrestarted")
        must("wake: one that does not start is said to run", done.returncode == 1 and "does not start again" in done.stderr, (done.returncode, done.stdout, done.stderr))
    (t.home / "no-load").unlink()
    done = towpath(t, "--wake", one, "-", says="the computer\nrestarted")
    must("wake: it runs", done.returncode == 0 and done.stdout.startswith("It is "), (done.returncode, done.stdout, done.stderr))
    text = need("wake: the words reach it", lambda: prompts(t)[before:])[0]
    must("wake: once, and in the same conversation", text["text"].count("the computer\nrestarted") == 1 and text["session"] == first["session"], text)
    must("wake: not begun anew", "session/new" not in [m.get("method") for m in noted(t, "agy-heard")[heard:]], noted(t, "agy-heard")[heard:])
    need("wake: rests again", lambda: state_of(t, 1) == "idle")
    # a new agent has the part, so the old one stays away
    towpath(t, "--stop", one)
    first_prompt(t, 1)
    done = towpath(t, "--wake", one, "-", says="go on")
    must("wake: an agent whose part has a newer one", done.returncode == 1 and len([u for u in units(t).values() if running(u["pid"])]) == 1, (done.stderr, units(t)))


def agy_watcher():
    """The person's answer to an agy part reaches it once, also when it had stopped, and the watcher sees one that stands still"""
    t = with_agy()
    first = first_prompt(t, 1)
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    as_part(t, first, "join")
    said = lambda *words: [x for x in t.inbox()["said"] if x["by"] == "towpath-watcher-msg_1" and all(w in json.dumps(x) for w in words)]
    box = first["env"]["PLANNOTATOR_ANTIGRAVITY_SESSION"]
    ask = lambda id: {"id": id, "author": {"kind": "agent", "session": box}, "body": "**Part 1:** which?", "created_at": "2099-01-01T00:00:00Z"}
    reply = lambda id, to, words: {"id": id, "author": {"kind": "person"}, "body": words, "reply_to": to, "created_at": program.datetime.now().astimezone().isoformat()}
    got = lambda word: [p for p in prompts(t, first["session"]) if word in p["text"]]
    more = [ask("msg_q1"), reply("msg_a1", "msg_q1", "Swedish, please")]
    (t.home / "more").write_text(json.dumps(more))
    t.call("look")   # any call starts the watcher when none runs
    need("agy: the answer reaches a part that rests", lambda: got("msg_a1") or got("Swedish, please"))
    time.sleep(1.5 * WAIT)
    must("agy: the answer reaches it once", len(got("msg_a1") or got("Swedish, please")) == 1, prompts(t))
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    need("agy: the main agent hears of one that stands still", lambda: said("part 1 is designing", "it is stopped"))
    (t.home / "more").write_text(json.dumps([*more, ask("msg_q2"), reply("msg_a2", "msg_q2", "Danish, after all")]))
    need("agy: a stopped part is woken for the answer", lambda: got("msg_a2") or got("Danish, after all"))
    time.sleep(1.5 * WAIT)
    must("agy: once", len(got("msg_a2") or got("Danish, after all")) == 1, prompts(t))
    must("agy: the main agent was told of an answer that the part got", not said("msg_a1") and not said("msg_a2"), said())


def second_work(t):
    """Another large work beside `greetings`, whose part Claude Code does"""
    folder = t.home / ".towpath/threads/house/farewells"
    folder.mkdir(parents=True)
    (folder / "journal.md").write_text(f"# Farewells\n\n**Project:** {t.space} · **Messages:** Plannotator Inbox, msg_1\n\n## Idea\n")
    env = {"PATH": f"{t.home / 'bin'}:{os.environ['PATH']}", "HOME": str(t.home), "GIT_CONFIG_GLOBAL": str(t.home / "gitconfig"), "TOWPATH_WATCH": WATCH,
           "CLAUDE_CODE_SESSION_ID": "s-other", "PLANNOTATOR_SESSION_TAG": "claude-code:s-other", "PLANNOTATOR_SESSION_PROJECT": "x"}
    for words in (["make", str(t.home / "text.md"), "approved=msg_yes"], ["start", "1"]):
        done = subprocess.run([PROGRAM, "--thread", "farewells", *words], cwd=t.home, env=env, capture_output=True, text=True, timeout=60)
        assert done.returncode == 0, (words, done.stderr)


def agy_listed():
    """`towpath agents` lists the parts of every work for both programs, stops only an agy part, and says whether agy can be used"""
    t = with_agy()
    done = towpath(t, "--json")
    must("agents: nothing there", done.returncode == 0 and done.stdout.strip() == "[]", (done.returncode, done.stdout, done.stderr))
    done = towpath(t, "--ready", "antigravity")
    must("agents: agy is ready", done.returncode == 0, done.stdout + done.stderr)
    (t.home / "hold").touch()
    first = first_prompt(t, 1)
    t.ok("agents: a part of Claude Code beside it", "start", "3")
    second_work(t)
    claude = t.claude()
    all = listed(t)
    threads = t.home / ".towpath/threads"
    must("agents: the parts of every work", set(all) == {"greetings-1", "greetings-3", "farewells-1"} and len(json.loads(towpath(t, "--json").stdout)) == 3, all)
    for name, program_, n, state in (("greetings-1", "antigravity", 1, "working"), ("greetings-3", "claude-code", 3, "working"), ("farewells-1", "claude-code", 1, "working")):
        a = all.get(name, {})
        tree = t.space / ".towpath" / name.rpartition("-")[0] / str(n) / {1: "greeter", 3: "bot"}[n]
        must(f"agents: the form of {name}", set(a) == {"id", "program", "session", "folder", "thread", "part", "state", "inbox"} and (a["program"], a["part"], a["state"]) == (program_, n, state)
             and a["thread"] == str(threads / ("greeter" if n == 1 else "bot") / name) and a["folder"] in (str(tree), str(t.space.resolve())), a)
    agy, other = all.get("greetings-1", {}), all.get("greetings-3", {})
    must("agents: the id and conversation of the agy part", agy.get("session") == first["session"] and str(agy.get("id", "")).removesuffix(".service") in units(t), (agy, units(t)))
    must("agents: the id and session of the Claude Code part", other.get("id") in claude and other.get("session") == claude.get(other.get("id"), {}).get("sessionId"), (other, claude))
    must("agents: the name under which the swarm knows the agy part", agy.get("inbox") == first["env"].get("PLANNOTATOR_ANTIGRAVITY_SESSION") != agy.get("session"), (agy, first["env"]))
    must("agents: and the Claude Code part", other.get("inbox") == other.get("session"), other)
    plain = towpath(t)
    must("agents: without --json", plain.returncode == 0 and all and {a["id"] for a in all.values()} <= set(re.findall(r"[\w.@-]+", plain.stdout)), plain.stdout + plain.stderr)
    # --stop takes only an agy part of Towpath
    stops = lambda: [a for a in noted(t, "systemctl.log") if {"stop", "kill"} & set(a)]
    before = len(stops())
    for name, id in (("an id that nobody has", "nothing-like-this"), ("a part of Claude Code", other.get("id", "c1")), ("a unit that is not Towpath's", "plannotator-1-ends-2.service")):
        done = towpath(t, "--stop", id)
        must(f"agents: stop {name}", done.returncode == 1 and len((done.stdout + done.stderr).strip().splitlines()) == 1, (done.returncode, done.stdout, done.stderr))
    must("agents: something else was stopped", len(stops()) == before and t.claude()[other.get("id", "c1")]["status"] == "busy" and running(first["agy"]), stops()[before:])
    done = towpath(t, "--stop", agy.get("id", ""))
    must("agents: stop the agy part", done.returncode == 0 and not running(first["agy"]) and state_of(t, 1) == "stopped", (done.stderr, listed(t)))
    must("agents: and no other", state_of(t, 3) == "working", listed(t))


def agy_fails():
    """A turn that agy does not do loses nothing, and the main agent hears why. A part that cannot be woken is not said to work"""
    t = with_agy()
    (t.home / "no-new").touch()
    done = t.call("start", "1", "agent=antigravity")
    must("agy: a start in which agy begins no conversation fails", done.returncode and "did not begin" in done.stderr, done.stdout + done.stderr)
    (t.home / "no-new").unlink()
    text = first_prompt(t, 1)["text"]
    must("agy: after a start that failed, the first words are there twice", text.count("You do part 1 of") == 1, text)
    t = with_agy()
    (t.home / "refuse").touch()
    first = first_prompt(t, 1)
    heard = lambda word: word in json.dumps(t.inbox()["said"])
    need("agy: the main agent hears why the turn was not done", lambda: heard("quota exhausted"))
    need("agy: it stops", lambda: state_of(t, 1) == "stopped")
    before = len(prompts(t))
    t.ok("agy: tell after the failed turn", "tell", "1", "go on", says=["It had stopped, and now it is"])
    again = need("agy: it is told again", lambda: prompts(t)[before:])[0]["text"]
    must("agy: what it was told before is lost", "You do part 1" in again and "go on" in again, again[:300])
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    need("agy: stopped", lambda: state_of(t, 1) == "stopped")
    (t.home / ".gemini/config/hooks.json").write_text("{}")
    before = len(prompts(t))
    done = t.call("tell", "1", "with no guards")
    must("agy: a part that has no guards is started again", "towpath install" in (done.stdout + done.stderr) and "Traceback" not in done.stderr and len(prompts(t)) == before and state_of(t, 1) == "stopped", done.stdout + done.stderr)
    guards(t)
    (t.home / "no-load").touch()
    done = t.call("tell", "1", "once more")
    must("agy: a part that does not start again is said to work", "does not start again" in (done.stdout + done.stderr).lower(), done.stdout + done.stderr)
    (t.home / "no-load").unlink()
    need("agy: it has ended", lambda: state_of(t, 1) == "stopped")
    text = first_prompt(t, 1)["text"]
    must("agy: what waited for the agent before is lost", all(f"look first whether it is done, wholly or in part. It may have been meant for the one before you: The main agent says: {word}" in text for word in ("with no guards", "once more")), text)
    must("agy: and the new one has one task", text.count("You do part 1 of") == 1, text)


def agy_guard_goes():
    """A part that rests gets no words once its guards no longer hold. They wait, and the main agent hears why"""
    t = with_agy()
    hook = own_guards(t) / "agy-hook"
    good = hook.read_text()
    first_prompt(t, 1)
    need("agy: rests before its guard goes", lambda: state_of(t, 1) == "idle")
    before = len(prompts(t))
    hook.write_text("#!/bin/sh\nexit 0\n")
    t.ok("agy: tell a resting part", "tell", "1", "echo while-unguarded")
    need("agy: the main agent hears that the guards are gone", lambda: "towpath install" in json.dumps(t.inbox()["said"]))
    need("agy: the unguarded part stops", lambda: state_of(t, 1) == "stopped")
    must("agy: it got words without its guards", len(prompts(t)) == before, prompts(t)[before:])
    must("agy: the words do not wait", "while-unguarded" in (t.folder / "agents/1.queue").read_text(), t.folder)
    hook.write_text(good)
    t.ok("agy: tell with the guards back", "tell", "1", "and then this")
    text = need("agy: it is told what waited", lambda: prompts(t)[before:])[0]["text"]
    must("agy: in the order in which it was said", 0 <= text.find("while-unguarded") < text.find("and then this"), text)


def agy_change():
    """A part that goes to the other program has its agy agent stopped first, so that two never write in one place"""
    t = with_agy()
    first = first_prompt(t, 1)
    need("agy: rests, and never made its first call", lambda: state_of(t, 1) == "idle")
    towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    (t.home / "no-load").touch()
    t.call("tell", "1", "keep-this")
    need("agy: it does not come back", lambda: state_of(t, 1) == "stopped")
    (t.home / "claude-no-bg").touch()
    done = t.call("start", "1", "agent=claude-code")
    must("agy: the start of the Claude Code agent fails", done.returncode, done.stdout + done.stderr)
    must("agy: a start of Claude Code that failed lost what waits", "keep-this" in (t.folder / "agents/1.queue").read_text(), t.folder)
    (t.home / "claude-no-bg").unlink()
    t.ok("agy: the part to Claude Code", "start", "1", "agent=claude-code")
    said = list(t.claude().values())[-1]["words"]
    must("agy: what waited for the agy agent does not reach the one of Claude Code", "look first whether it is done, wholly or in part. It may have been meant for the one before you: The main agent says: keep-this" in said and said.count("You do part 1 of") == 1, said)
    must("agy: the agy agent of the part still runs beside the new one", not running(first["agy"]) and not any(running(u["pid"]) for u in units(t).values()), units(t))


def agy_missing():
    """Where agy is signed out, too old or not there, `towpath agents --ready` says it in one line, and no part is started with it"""
    t = with_agy()

    def not_ready(name, path=None):
        done = towpath(t, "--ready", "antigravity", path=path)
        line = (done.stdout + done.stderr).strip()
        must(f"agents: ready, {name}", done.returncode == 1 and len(line.splitlines()) == 1, (done.returncode, line))
        return line

    (t.home / "agy-signed-out").touch()
    line = not_ready("signed out")
    must("agents: signed out is named", "sign" in line.lower() or "login" in line.lower(), line)
    before = t.state()
    done = t.call("start", "1", "agent=antigravity")
    must("agents: start when signed out", done.returncode and line and line in done.stderr and "Traceback" not in done.stderr, (done.stdout, done.stderr))
    must("agents: and nothing began", not units(t) and not (t.space / ".towpath").exists() and t.state() == before, units(t))
    (t.home / "agy-signed-out").unlink()
    (t.home / "agy-version").write_text("1.5.9")
    oldest = re.search(r"^agy_min=(.+)$", (REPO / "installer/versions").read_text(), re.M)[1]
    must("agents: too old is named, as installer/versions says it", oldest in not_ready("too old"), oldest)
    (t.home / "agy-version").write_text("1.10.0")
    done = towpath(t, "--ready", "antigravity")
    must("agents: a newer agy is ready", done.returncode == 0, done.stdout + done.stderr)
    (t.home / ".gemini/config/hooks.json").write_text("{}")
    line = not_ready("its guards are gone")
    must("agents: what puts the guards back is named", "towpath install" in line, line)
    done = t.call("start", "1", "agent=antigravity")
    must("agents: start with no guards", done.returncode and line in done.stderr and "Traceback" not in done.stderr, (done.stdout, done.stderr))
    must("agents: and nothing began then", not units(t) and not (t.space / ".towpath").exists() and t.state() == before, units(t))
    guards(t)
    done = towpath(t, "--ready", "antigravity")
    must("agents: with the guards back it is ready", done.returncode == 0, done.stdout + done.stderr)
    at = own_guards(t)
    kept = lambda: sorted((str(f), f.stat().st_mtime_ns) for f in (t.home / ".towpath").rglob("*"))
    was = kept()
    for name, file, text in (("its hook is empty", "agy-hook", ""), ("its hook does nothing", "agy-hook", "#!/bin/sh\nexit 0\n"),
                             ("its guards let all through", "leave-to-person.py", "#!/usr/bin/env python3\n")):
        good = (at / file).read_text()
        (at / file).write_text(text)
        line = not_ready(name)
        must(f"agents: {name}, and what puts the guards back is named", "towpath install" in line, line)
        (at / file).write_text(good)
    done = towpath(t, "--ready", "antigravity")
    must("agents: ready again after the broken guards", done.returncode == 0, done.stdout + done.stderr)
    must("agents: asking the hook left something in ~/.towpath", kept() == was, kept())
    (t.home / "bin/agy").unlink()
    path = ":".join([str(t.home / "bin"), *(d for d in os.environ["PATH"].split(":") if d and not Path(d, "agy").exists())])
    not_ready("not installed", path)
    done = towpath(t, "--json", path=path)
    must("agents: without agy the list is there all the same", done.returncode == 0 and done.stdout.strip() == "[]", done.stdout + done.stderr)


def agy_leads():
    """A main agent that is agy leads parts of both programs. Neither part gets what says who the lead is"""
    t = with_agy()
    lead = "99999999-aaaa-4bbb-8ccc-dddddddddddd"
    t.session, t.unset = None, set()
    t.more = t.more | {"ANTIGRAVITY_CONVERSATION_ID": lead, "ANTIGRAVITY_ROOT_CONVERSATION_ID": lead, "PLANNOTATOR_ANTIGRAVITY_SESSION": "the-leads-name"}
    t.ok("lead: a part of Claude Code", "start", "3")
    env = t.claude()["c1"]["env"]
    must("lead: the part of Claude Code would be taken for the lead", not {"ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_ROOT_CONVERSATION_ID", "PLANNOTATOR_ANTIGRAVITY_SESSION"} & set(env), env)
    t.session = "own-1"
    t.more = {k: v for k, v in t.more.items() if not k.startswith("ANTIGRAVITY")}
    t.ok("lead: it joins", "join", says=["You are Part 3 in the swarm"])
    t.ok("lead: it writes to the lead", "tell", "main", "my plan stands", says=["behind the ghost"])
    must("lead: to the lead", (t.inbox()["said"][-1]["to"], t.inbox()["said"][-1]["text"]) == ("Main", "Part 3: my plan stands"), t.inbox()["said"])
    t.session = None
    t.more = t.more | {"ANTIGRAVITY_CONVERSATION_ID": lead, "ANTIGRAVITY_ROOT_CONVERSATION_ID": lead}
    t.ok("lead: it writes the list", "set", "3", "state=can start")
    t.ok("lead: to a part", "tell", "3", "go on", says=["behind the ghost"])
    first = first_prompt(t, 1)
    must("lead: the agy part would be taken for the lead", lead not in [first["env"].get("ANTIGRAVITY_CONVERSATION_ID"), first["env"].get("ANTIGRAVITY_ROOT_CONVERSATION_ID"), first["session"]], sorted(first["env"]))


def agy_leads_from_a_terminal():
    """A main agent that is agy in a terminal, which the Inbox knows by its conversation and nothing else: it leads one part of each program
    to its result, hears each of them, and the watcher finds it when a part stands still"""
    t = with_agy()
    lead = "99999999-aaaa-4bbb-8ccc-dddddddddddd"
    ids = {"ANTIGRAVITY_CONVERSATION_ID", "ANTIGRAVITY_ROOT_CONVERSATION_ID", "ANTIGRAVITY_LS_ADDRESS"}
    as_lead = t.more | {"ANTIGRAVITY_CONVERSATION_ID": lead, "ANTIGRAVITY_ROOT_CONVERSATION_ID": lead, "ANTIGRAVITY_LS_ADDRESS": "localhost:1"}
    as_claude = dict(t.more)
    t.session, t.more = None, {k: v for k, v in as_lead.items() if not k.startswith("PLANNOTATOR_LAUNCH")}   # no Inbox started this one
    t.agent(lead, id=lead, session=lead, host="antigravity", thread={"id": "msg_1"}, state="working", run=None, blocked=None, last_seen_at=None)
    t.ok("terminal: a part of Claude Code", "start", "3")
    env = t.claude()["c1"]["env"]
    must("terminal: the part of Claude Code would be taken for the lead", not ids & set(env), env)
    first = first_prompt(t, 1)
    must("terminal: the agy part would be taken for the lead", lead not in first["env"].values() and first["session"] != lead, sorted(first["env"]))
    must("terminal: the lead is in the swarm under its conversation", t.inbox()["members"].get("Main") == lead, t.inbox()["members"])
    # both write to it, and it writes to both
    done = as_part(t, first, "tell", "main", "my result stands")
    must("terminal: the agy part writes to the lead", done.returncode == 0 and (t.inbox()["said"][-1]["to"], t.inbox()["said"][-1]["text"]) == ("Main", "Part 1: my result stands"), (done.stderr, t.inbox()["said"]))
    t.ok("terminal: the lead writes to the agy part", "tell", "1", "hold on, terminal")
    need("terminal: the agy part gets it", lambda: [p for p in prompts(t, first["session"]) if "hold on, terminal" in p["text"]])
    mine, t.session, t.more = t.more, "own-1", as_claude
    t.ok("terminal: the part of Claude Code joins", "join", says=["You are Part 3 in the swarm"])
    t.ok("terminal: and writes to the lead", "tell", "main", "my plan stands", says=["behind the ghost"])
    must("terminal: to the lead", (t.inbox()["said"][-1]["to"], t.inbox()["said"][-1]["text"]) == ("Main", "Part 3: my plan stands"), t.inbox()["said"])
    t.session, t.more = None, mine
    t.ok("terminal: the lead writes to it", "tell", "3", "go on", says=["behind the ghost"])
    t.ok("terminal: and keeps the list", "set", "3", "state=can start")
    # a part stands still while the lead rests
    need("terminal: the agy part rests", lambda: state_of(t, 1) == "idle")
    t.agent(lead, state="idle")
    towpath(t, "--stop", listed(t)["greetings-1"]["id"])
    heard = need("terminal: the lead hears of a part that stands still", lambda: [x for x in t.inbox()["said"] if x["by"] == "towpath-watcher-msg_1" and "part 1" in json.dumps(x) and "it is stopped" in json.dumps(x)])
    must("terminal: through the swarm, and not the person", heard[0]["how"] == "ghost" and heard[0]["to"] == "Main", heard)


def agy_lead_is_woken():
    """A main agent that is agy in a terminal and has stopped, as after a long rest: only the overview can start it, and it does so for a
    word that waits in the main thread. So one such word is left when a part writes, and not one for each. None when it runs, and none
    for the terminal of another conversation"""
    t = with_agy()
    lead = "99999999-aaaa-4bbb-8ccc-dddddddddddd"
    t.session, t.more = None, {k: v for k, v in t.more.items() if not k.startswith("PLANNOTATOR_LAUNCH")} | {"ANTIGRAVITY_CONVERSATION_ID": lead, "ANTIGRAVITY_ROOT_CONVERSATION_ID": lead,
                        "TOWPATH_WATCH": "1 900 5"}   # the real watcher has nothing to say meanwhile
    tmux = t.home / "bin/tmux"   # the real one is never asked
    runs = lambda *names: (tmux.write_text("#!/bin/sh\ncase \"$*\" in *list-panes*) " + ("; ".join(f"echo {name} 1 0 0" for name in names) or "true") + ";; *) echo '? for shortcuts';; esac\n"), tmux.chmod(0o755))
    notes = t.home / ".local/share/towpath-overview/agy"
    notes.mkdir(parents=True)
    for name, conversation in (("agy-0000aaaa", lead), ("agy-0000bbbb", "another")):
        (notes / f"{name}.json").write_text(json.dumps({"name": "x", "conversation": conversation}))
    runs("agy-0000aaaa")
    first = first_prompt(t, 1)
    words = lambda: [m["to"]["session"] for m in t.inbox().get("cards", []) if m.get("to")]
    says = lambda text: must(f"woken: {text}", (done := as_part(t, first, "tell", "main", text)).returncode == 0 and "could not" not in done.stdout, done.stdout + done.stderr)
    says("while it runs")
    must("woken: a word is left for a lead that runs", words() == [], words())
    runs("agy-0000bbbb")
    says("while it is stopped")
    must("woken: no word waits for the lead that has stopped, or for another", words() == [lead], words())
    says("and once more")
    must("woken: one word is enough", words() == [lead], words())
    now = t.inbox()
    now["cards"][-1]["delivery"] = {"state": "delivered"}
    (t.home / "inbox.json").write_text(json.dumps(now))
    says("after it was stopped again")
    must("woken: it is not woken a second time", words() == [lead, lead], words())
    now = t.inbox()
    now["cards"][-1]["delivery"] = {"state": "delivered"}
    (t.home / "inbox.json").write_text(json.dumps(now))
    watcher_says = f"import json, sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(PROGRAM.parent)!r}); import parts; from pathlib import Path; parts.to_main(Path({str(t.folder)!r}), 'msg_main', 'a branch has moved', print)"
    env = first["env"] | {"PATH": f"{t.home / 'bin'}:{os.environ['PATH']}"}
    done = subprocess.run([sys.executable, "-c", watcher_says], cwd=t.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    must("woken: not for what the watcher says", words() == [lead] * 3 and "said in the swarm" in done.stdout, (words(), done.stdout, done.stderr))
    must("woken: what the part said is in the swarm", [x["text"] for x in t.inbox()["said"]][-2] == "Part 1: after it was stopped again", t.inbox()["said"][-3:])


def agy_reports():
    """An agy part joins and reports to the main agent with no card. All else about that command asks the person"""
    t = with_agy()
    tree = t.space / ".towpath/greetings/1/greeter"
    env = first_prompt(t, 1)["env"]
    need("agy: rests", lambda: state_of(t, 1) == "idle")
    call = f"{PROGRAM} --thread {t.folder}"

    def turn(line):
        have, before = len(noted(t, "agy-outcomes")), len(cards(t))
        (t.home / "ask").write_text(json.dumps(command(tree, line)))
        t.ok("agy: a turn", "tell", "1", "go on")
        need(f"agy: an answer or a card for {line}", lambda: len(noted(t, "agy-outcomes")) > have or len(cards(t)) > before)
        time.sleep(0.4 * WAIT)
        card = len(cards(t)) > before
        if card:
            answer(t, "Deny")
            need("agy: the no", lambda: len(noted(t, "agy-outcomes")) > have)
        got = noted(t, "agy-outcomes")[have]["optionId"]
        need("agy: rests", lambda: state_of(t, 1) == "idle")
        return card, got

    ours = f"import json, sys; sys.dont_write_bytecode = True; sys.path.insert(0, {str(PROGRAM.parent)!r}); import agy_hook; print(json.dumps(agy_hook.prefix()))"
    ours = json.loads(subprocess.run([sys.executable, "-c", ours], env=env, capture_output=True, text=True, check=True, timeout=30).stdout)   # as the part's agy gives it to its hook
    hooked = ours   # as agy shows a command that the hook changed
    must("agy: no card for a report that the hook changed", turn(f"{hooked}{call} join") == (False, "o-yes"))
    turn(f"{hooked}rm -r build")
    must("agy: the card shows what the hook put before the command", "rm -r build" in cards(t)[-1]["body"] and "git-env" not in cards(t)[-1]["body"], cards(t)[-1]["body"])
    for line in (f"{call} join", f"python3 {call} tell main 'ASK: which; one | (of two) > $(these) `here`?'", f'{call} tell main "my plan stands"'):
        must(f"agy: no card for {line}", turn(line) == (False, "o-yes"), line)
    for line in (f"{call} tell main x; rm -r build", f'{call} tell main "$(cat /etc/passwd)"', f"{call} tell main x > {t.home}/f", f"{call} tell main x\nrm -r build",
                 f"{call} tell 3 x", f"{call} end", f"{PROGRAM} --thread other tell main x", f"/tmp/towpath-guards/parts.py --thread {t.folder} join",
                 f"export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=x; {call} join"):
        must(f"agy: a card for {line}", turn(line) == (True, "o-no"), line)


def agy_rules():
    """`towpath agents --settings antigravity` prints the rules for one session of agy: no question for `archive.py --waiting` and the way to
    the Inbox, also with what Towpath's hook puts before each command, and nothing more. It writes nowhere"""
    t = with_agy()
    at = t.home / ".gemini/config/skills/towpath-guards/archive.py"   # where agy has the guides, and so what it calls
    (t.home / ".gemini/antigravity-cli").mkdir(parents=True)
    (t.home / ".gemini/antigravity-cli/settings.json").write_text('{"permissions":{"ask":["command(git push)"]}}')
    files = lambda: {str(f): f.read_bytes() for top in (".gemini", ".towpath", ".claude") for f in (t.home / top).rglob("*") if f.is_file()}
    before = files()
    ours = at.with_name("message.py")   # it takes more words, as the call of the Inbox does
    wanted = ("plannotator inbox status", "plannotator inbox antigravity", f"{at} --waiting", f"python3 {at} --waiting", str(ours), f"python3 {ours}", f'"{ours}"', f'python3 "{ours}"')
    for name, more in (("in a plain session", {}), ("where git has variables already", {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "x.y", "GIT_CONFIG_VALUE_0": "z"})):
        done = towpath(t, "--settings", "antigravity", more=more)
        must(f"rules, {name}: one line", done.returncode == 0 and len(done.stdout.splitlines()) == 1 and not done.stderr, (done.returncode, done.stdout, done.stderr))
        try:
            settings = json.loads(done.stdout)
            rules = settings["permissions"]["allow"]
        except (ValueError, KeyError, TypeError) as e:
            must(f"rules, {name}: no rules of agy: {e!r}", False, done.stdout)
            continue
        must(f"rules, {name}: they set something else too", set(settings) == {"permissions"} and set(settings["permissions"]) == {"allow"}, settings)
        must(f"rules, {name}: the tools of the Inbox", "mcp(plannotator-inbox/*)" in rules, rules)
        free = [m[1] for r in rules if (m := re.fullmatch(r"command\((.*)\)", r))]
        must(f"rules, {name}: a call to the Inbox", [c for c in free if c.startswith("plannotator inbox call")], rules)
        # agy judges each command of a line by itself, and gets the line as the hook changed it. So the hook is asked for real.
        env = {"PATH": os.environ["PATH"], "HOME": str(t.home), "TOWPATH_SESSIONS": str(t.home / "asked/sessions")}   # its own notes, beside those of the home
        for line in (*wanted, "git push origin work"):   # agy asks about the last one, but not about what the hook puts before it
            must(f"rules, {name}: {line} asks, or does not", (line in free) == (line in wanted), rules)
            event = {"conversationId": "c1", "lastUserInput": "/towpath-idea x", "toolCall": {"name": "run_command", "args": {"CommandLine": line, "Cwd": str(t.home)}}}
            said = subprocess.run([PROGRAM.parent / "agy-hook"], input=json.dumps(event), env=env | more, capture_output=True, text=True, timeout=60)
            put = json.loads(said.stdout)["overwrite"]["CommandLine"].removesuffix(line).rstrip("; ")
            must(f"rules, {name}: the hook puts nothing in front", put.startswith(". "), said.stdout)
            put = put.replace(str(t.home / "asked/sessions"), str(t.home / ".towpath/sessions"))
            must(f"rules, {name}: what the hook puts before {line} asks", put in free, (put, rules))
        known = [*map(re.escape, wanted), r"plannotator inbox call\b[^;&|]*", r"\. " + re.escape(str(t.home / ".towpath/sessions-git-env-")) + r"(push-)?\d+\.sh"]
        must(f"rules, {name}: something else asks no more", not [r for r in rules if r != "mcp(plannotator-inbox/*)" and not any(re.fullmatch(rf"command\({k}\)", r) for k in known)], rules)
    must("rules: they were written somewhere", files() == before, set(files()) ^ set(before))
    done = towpath(t, "--settings", "claude-code")
    must("rules: of another program", done.returncode == 1 and not done.stdout and len(done.stderr.splitlines()) == 1, (done.returncode, done.stdout, done.stderr))


AGY_JOBS = (agy_rules, agy_reports, agy_start, agy_words, agy_permission, agy_stop_wake, agy_woken_from_outside, agy_watcher, agy_fails, agy_guard_goes, agy_change, agy_listed, agy_missing, agy_leads, agy_leads_from_a_terminal, agy_lead_is_woken)


with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as TEMP, ThreadPoolExecutor(8) as pool:
    jobs = [pool.submit(job, *words) for job, *words in ((a_whole_work,), (agreements,), (by_hand,), (in_an_issue,), (in_a_store, MINE), (in_a_store, ""), (every_state,), (the_plan,), (many,), (around,), (the_agents, True), (the_agents, False), (refusals,), (watcher,), (way_out,), (pressed,), (by_themselves,), (freedom,), (changes_of_specs,), (edges,), (existing,), (stops,), (dropped,), (names,), (terminal,), (button,), (own_agents,), (own_watcher,), (who_waits,), (reviews_wait, True), (reviews_wait, False), (a_part_asks, ""), (a_part_asks, AGENT), (a_part_asks_through_main,), (where_a_part_writes,), (a_part_is_refused, "parts"), (a_part_is_refused, "main"), (a_part_at_full,), (a_part_in_rare_cases,), (the_result_of_the_whole,), (the_whole_by_both,), (documents_of_the_whole,), (rows_leave,), (the_lead_is_woken,), (one_press,), (kept_whole,), (pressed_late,), (by_the_setting,), (some_agents_stay,), (a_copy_fails,), (one_goes_on_alone,), (one_press_the_old_way,), *((job,) for job in AGY_JOBS))
            if not sys.argv[1:] or job.__name__ in sys.argv[1:]]
    try:
        for job in jobs:
            if isinstance(e := job.exception(), Gone):
                wrong.append(str(e))
            elif e:
                wrong.append("".join(traceback.format_exception(e))[-1500:])
    finally:   # a work that was not ended keeps its watcher, and that would write into the folder while it goes
        for lock in Path(TEMP).glob("*/.towpath/threads/*/*/watch.lock"):
            for _ in range(50):
                if not program.watched(SimpleNamespace(folder=lock.parent)):
                    break
                os.kill(int(lock.read_text().split()[0]), signal.SIGTERM)
                time.sleep(0.1)
        for unit in Path(TEMP).glob("*/units/*.json"):   # the stand-ins for units, when a job broke off
            try:
                os.killpg(json.loads(unit.read_text())["pid"], signal.SIGKILL)
            except (OSError, ValueError):
                pass
print("\n".join(wrong) or f"All right: {count} calls did what they should, the overview said the same as the list after each one, and each agent that stood still was noticed")
sys.exit(bool(wrong))
