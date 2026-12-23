#!/usr/bin/env python3
"""Tries the list of the parts, as the agent of a main thread uses it.   python3 tests/parts.py

Every call runs in a throwaway home folder, with a stand-in for Plannotator. It keeps the checklist that it is given, and
its agents do nothing. What it answers was copied from Plannotator 0.29.51 on 2026-12-23. After each call the checklist is
held against the list.
"""
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
PROGRAM = REPO / "guides/towpath-guards/parts.py"
sys.path.insert(0, str(PROGRAM.parent))
import parts as program  # noqa: E402

STAND_IN = r"""#!/usr/bin/env python3
import fcntl, json, os, sys
from datetime import datetime, timezone
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[2:]
if (home / "down").exists():
    sys.exit("no_inbox: Plannotator is not running")
lock = open(home / "inbox.lock", "w")
fcntl.flock(lock, fcntl.LOCK_EX)
file, me = home / "inbox.json", os.environ.get("PLANNOTATOR_SESSION_TAG", "").rpartition(":")[2]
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
    steps = json.loads(a[2])
    assert steps["thread_id"] == "msg_1" and len(steps["steps"]) <= 12, steps
    assert all(len(s["step"]) <= 80 and len(s.get("note", "")) <= 80 and s["status"] in ("todo", "doing", "done", "waiting", "dropped") for s in steps["steps"]), steps
    (home / "steps.json").write_text(json.dumps(steps["steps"]))
elif a[:2] == ["call", "read_thread"]:
    answer({"thread": {"messages": [{"id": "msg_plan", "author": {"kind": "agent"}}, {"id": "msg_yes", "author": {"kind": "person"}}]}})
elif a[:2] == ["call", "send_message"]:
    now["said"].append({"by": me, "how": "person", **json.loads(a[2])})
    answer({"ok": True})
elif a[:2] == ["call", "resolve_message"]:
    now["open"].pop(json.loads(a[2])["message_id"])
    answer({"ok": True})
elif a[:2] == ["projects", "list"]:
    answer({"projects": [{"id": "prj_1", "name": "house", "root": str(home / "house")}]})
elif a[:2] == ["agents", "list"]:
    answer({"agents": list(now["agents"].values())})
elif a[:2] == ["agents", "show"]:
    found = [x for x in now["agents"].values() if a[2] in (x["id"], x["session"])]
    answer({"agent": found[0]}) if found else stop("agent_not_found: No agent " + a[2])
elif a[:2] == ["agents", "stop"]:
    now["agents"][a[2]] |= {"state": "idle", "run": "stopped"}
    answer({"ok": True})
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
elif a[0] == "swarm" and not now["swarm"]:
    stop("not_a_swarm: Thread msg_1 is not a swarm. The person starts a swarm from New message.")
elif a[:2] == ["swarm", "join"]:
    if now["members"].get(option("--as"), me) != me:
        stop("name_taken: that name is taken in this swarm: pick another with --as.")
    now["members"][option("--as")] = me
    answer({"ok": True})
elif a[:2] == ["swarm", "say"]:
    if option("--to") not in now["members"]:
        stop("member_not_found: No member is named so.")
    now["said"].append({"by": me, "how": "ghost", "to": option("--to"), "text": a[2]})
    answer({"ok": True})
else:
    stop(f"unknown: {a}")
"""
GH = r"""#!/usr/bin/env python3
# GitHub for several repos. It merges for real, in the folder of the server, in the way that a repo has as its default.
import json, os, subprocess, sys
from pathlib import Path
home, a = Path(os.environ["HOME"]), sys.argv[1:]
where = (a[a.index("-R") + 1] if "-R" in a else a[2]).split("/")[-1]
far = home / f"{where}.git"
file = home / "pulls.json"
all = json.loads(file.read_text())
WHO = {f"GIT_{r}_{f}": "g@localhost" for r in ("AUTHOR", "COMMITTER") for f in ("NAME", "EMAIL")}
git = lambda *w: subprocess.run(["git", "-C", str(far), *w], check=True, capture_output=True, text=True, env=os.environ | WHO).stdout.strip()
if a[:2] == ["repo", "view"]:
    print(json.dumps({"viewerDefaultMergeMethod": all[where].get("method", "SQUASH")}))
    sys.exit()
pull = all[where]["pulls"][a[2]]
head = pull.get("merged") or git("rev-parse", "refs/heads/" + pull["branch"])
if a[1] == "merge":
    with open(home / "merges", "a") as log:
        log.write(where + "#" + a[2] + "\n")
    assert a[a.index("--match-head-commit") + 1] == head, "Head branch was modified. Review and try the merge again."
    if pull.get("breaks"):
        sys.exit("GraphQL: something went wrong on our side")
    tree = subprocess.run(["git", "-C", str(far), "merge-tree", "--write-tree", "main", head], capture_output=True, text=True)
    if tree.returncode:
        sys.exit("Pull request is not mergeable: the merge commit cannot be cleanly created")
    new = git("commit-tree", tree.stdout.split()[0], "-p", "main", *(["-p", head] if "--merge" in a else []), "-m", "merged")
    git("update-ref", "refs/heads/main", new)
    pull |= {"merged": head, "commit": new}
    file.write_text(json.dumps(all))
elif a[1] == "view":
    person = {"login": "marta"}
    said = {"number": int(a[2]), "state": "MERGED" if pull.get("merged") else "OPEN", "headRefOid": head, "headRefName": pull["branch"], "title": "x", "baseRefName": "main", "author": {"is_bot": False, "login": "marta"},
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

    def __init__(self, text=TEXT, settings="", inbox="msg_1"):
        self.home = Path(tempfile.mkdtemp(dir=TEMP))
        (self.home / "bin").mkdir()
        (self.home / "bin/plannotator").write_text(STAND_IN)
        (self.home / "bin/plannotator").chmod(0o755)
        (self.home / "bin/gh").write_text(GH)
        (self.home / "bin/gh").chmod(0o755)
        (self.home / "gitconfig").write_text(f'[url "{self.home}/"]\n\tinsteadOf = git@github.invalid:house/\n')
        self.space = self.home / "house"
        self.space.mkdir()
        if settings:
            (self.space / "towpath.toml").write_text(settings)
        self.folder = self.home / ".towpath/threads/house/greetings"
        self.folder.mkdir(parents=True)
        (self.folder / "journal.md").write_text(f"# Greetings\n\n**Project:** {self.space} · **Messages:** Plannotator Inbox, {inbox}\n\n## Idea\n")
        (self.home / "text.md").write_text(text)
        self.list, self.session = self.folder / "parts.md", None

    def call(self, *words):
        if words[0] == "make" and len(words) == 2:
            words = (*words, "approved=msg_yes")
        env = {"PATH": f"{self.home / 'bin'}:{os.environ['PATH']}", "HOME": str(self.home), "GIT_CONFIG_GLOBAL": str(self.home / "gitconfig"), "TOWPATH_WATCH": "0.1 0.5 60 2"}
        if self.session:
            env |= {"CLAUDE_CODE_SESSION_ID": self.session, "PLANNOTATOR_SESSION_TAG": f"claude-code:{self.session}", "PLANNOTATOR_SESSION_PROJECT": "x"}
        return subprocess.run([PROGRAM, "--thread", "greetings", *words], cwd=self.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)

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

    def agent(self, which, **new):
        self.inbox(agent={which: new})

    def repos(self, *names):
        """Each with a server beside it, and one commit that this computer has not fetched yet"""
        for name in names:
            sh(self.space, f"git init -q --bare -b main ../{name}.git; git clone -q ../{name}.git {name}; cd {name}; git switch -q -c main; echo a > a; git add .; git commit -qm a; git push -q origin main; git remote set-head origin -a; "
               f"cd ../..; git clone -q {name}.git {name}-2; cd {name}-2; echo b > b; git add .; git commit -qm b; git push -q origin main")

    def build(self, n, text, noted=True):
        """Work in the worktree of a part, committed and on the server"""
        sh(self.tree[n], f"echo {text} >> work; git add .; git commit -qm '{text}'; GIT_CONFIG_GLOBAL={self.home}/gitconfig git push -q origin HEAD:greetings-{n}; git -C {self.home}/{self.tree[n].name}.git update-ref refs/pull/{n}/head refs/heads/greetings-{n}")
        if noted:
            self.note(n)

    def note(self, n):
        sh(self.tree[n], f"GIT_CONFIG_GLOBAL={self.home}/gitconfig {PROGRAM.parent}/repo.py note approved --thread greetings-{n} HEAD")

    def server(self, name):
        return sh(self.home, f"git -C {name}.git show main:work 2> /dev/null || true")

    def until(self, name, true, seconds=10):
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
    t.ok("the words of the person", "make", str(t.home / "text.md"), "approved=Yes, go on")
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
    t.ok("one asks elsewhere", "set", "3", "questions=main", says=["Its questions come in the main thread"])
    looked = t.ok("look", "look")
    if looked.count("asks in the thread of the part") != 3 or "msg_part3" not in looked or looked.count("agent: working") != 4:
        wrong.append(f"look: {looked}")

    # who says what to whom
    t.ok("to a part that has not called yet", "tell", "2", "state=x is no option here", says=["Written into the thread of part 2", "is no swarm" if not swarm else "not in the swarm yet"])
    t.session = "s-2"
    t.ok("from a part", "tell", "main", "my plan is written", says=["behind the ghost" if swarm else "Written into the main thread, where the person sees it too, because the main thread is no swarm"])
    if (t.inbox()["said"][-1]["text"], t.inbox()["said"][-1]["to"]) != ("Part 2: my plan is written", "Main" if swarm else "msg_1"):
        wrong.append(f"what the part said: {t.inbox()['said'][-1]}")
    t.no("a part writes the list", "set", "2", "state=ready", says="only the main agent does that, and you are the agent of part 2")
    t.no("a part starts another one", "start", "3", says="only the main agent")
    t.list.write_text(t.list.read_text() + "\nby hand\n")
    t.ok("a part reads the list", "show", says=["by hand"])
    t.session = "s-main"
    t.no("and what it read counts as unread for the main agent", "set", "2", "state=can start", says="changed the list by hand")
    t.ok("show", "show")
    t.ok("to a part", "tell", "2", "go on", says=["behind the ghost" if swarm else "Written into the thread of part 2"])
    t.no("to a part that is not there", "tell", "9", "go on", says="part 9 has no agent yet")
    if not {"s-main", "s-2"} <= {f.name for f in (t.home / ".towpath/sessions").iterdir()}:
        wrong.append("the guards do not know the sessions")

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

    # the end
    t.no("not all are out", "end", says="part 2, 3 and 4 is not out and not dropped")
    for n in "234":
        t.ok("out", "set", n, "state=out")
    t.no("work that is not committed", "end", says="the worktree of part 1 holds work that is not committed")
    (tree / "half").unlink()
    t.ok("end", "end", says=["4 worktrees are removed"])
    if (t.space / ".towpath").exists() or any(a["run"] != "stopped" and a["state"] != "ended" for a in t.inbox()["agents"].values()) or "greetings-1" not in sh(t.space / "greeter", "git branch"):
        wrong.append(f"after the end: {t.inbox()['agents']}")
    t.until("the watcher ends", lambda: not program.watched(t))


MINE = '[default.ship]\nshipped_by = "agent"\nreview = "approval"\n'


def ready(settings, needs=("nothing", "1", "1", "2, 3"), method="SQUASH"):
    """Four parts in three repos, all of them built, approved and ready. Part 4 stands on the branch of part 2, in the same repo.
    `settings`: the towpath.toml of each repo that has one"""
    text = "x\n\n## Parts\n\n" + "".join(f"- [ ] {n}. {r}: x\n  - State: designing · Needs: {need}\n" for n, r, need in zip((1, 2, 3, 4), ("greeter", "page", "bot", "page"), needs))
    t = Try(text)
    t.repos("greeter", "page", "bot")
    for name in ("greeter", "page", "bot"):
        sh(t.space / name, f"git pull -q origin main; printf '%s' '{settings.get(name, '')}' > towpath.toml; git add .; git commit -qm settings; git push -q origin main; git remote set-url origin git@github.invalid:house/{name}.git")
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
        t.build(n, f"part {n}")
        t.ok("ready", "set", str(n), "state=ready", f"pull=house/{t.tree[n].name}#{n}")
    return t


def way_out():
    """Everything by the agent, in both ways to merge"""
    for method in ("SQUASH", "MERGE"):
        t = ready({name: MINE for name in ("greeter", "page", "bot")}, method=method)
        t.no("nobody has checked it", "out", "approved=msg_yes", says="nobody has checked the whole")
        t.ok("check", "check", says=["with part 2 at", "with part 3 at"])
        whole = t.space / ".towpath/greetings/whole"
        if [(whole / r / "work").read_text() for r in ("greeter", "page", "bot")] != ["part 1\n", "part 2\npart 4\n", "part 3\n"]:
            wrong.append("the versions do not lie beside each other")
        t.no("without a yes to the whole", "out", says="with the yes of the person")
        t.no("with a yes of the agent", "out", "approved=msg_plan", says="is no message of the person")
        t.ok("out", "out", "approved=msg_yes", says=["Part 1 is out", "Part 2 is out: within part 4", "Part 3 is out", "Part 4 is out"])
        if (t.home / "merges").read_text().split() != ["greeter#1", "bot#3", "page#4"] or t.server("page") != "part 2\npart 4\n":
            wrong.append(f"{method}: merged {(t.home / 'merges').read_text().split()}, and the page has {t.server('page')}")
        t.ok("nothing is left", "out", "approved=msg_yes", says=["Every part is out already"])
        t.ok("end", "end")
        if (t.space / ".towpath").exists() or "whole" in sh(t.space / "page", "git worktree list"):
            wrong.append("the check of the whole left something behind")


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


def button():
    """The person ships one repo, and the agent the others. The button is pressed as it stands"""
    def press(t, said):
        command = said.split("Exactly this command:\n\n")[1].split("\n\n")[0]
        env = {"PATH": f"{t.home / 'bin'}:{os.environ['PATH']}", "HOME": str(t.home), "GIT_CONFIG_GLOBAL": str(t.home / "gitconfig")}
        done = subprocess.run(["bash", "-c", command], cwd=t.home, env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        return done.returncode, done.stderr

    t = ready({"greeter": MINE, "bot": MINE})
    t.ok("check", "check")
    said = t.ok("the agent's parts go, and the button is for the rest", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "The person brings out part 2 and 4, with one button"])
    if said.count("gh pr merge") != 1 or "gh pr merge 4 -R github.invalid/house/page --squash --match-head-commit" not in said:
        wrong.append(f"the button: {said}")
    if press(t, said)[0]:
        wrong.append(f"the button does not run: {press(t, said)}")
    t.ok("after the press", "out", "approved=msg_yes", says=["Part 4 is out", "Part 2 is out"])

    t = ready({"page": MINE, "bot": MINE})
    t.ok("check", "check")
    said = t.ok("the person's part is first", "out", "approved=msg_yes", says=["The person brings out part 1, with one button", "goes on with part 3 and 4"])
    if (t.home / "merges").exists():
        wrong.append("a part went out before what it needs")
    press(t, said)
    t.ok("then the agent goes on", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "Part 4 is out"])

    t = ready({})
    t.ok("check", "check")
    said = t.ok("all by the person, and their press is the yes", "out", says=["part 1, 2, 3 and 4, with one button"])
    if re.findall(r"merge (\d) ", said) != ["1", "3", "4"]:
        wrong.append(f"the order of the button: {said}")
    t.pulls["bot"]["pulls"]["3"]["breaks"] = True
    (t.home / "pulls.json").write_text(json.dumps(t.pulls))
    if not press(t, said)[0] or t.server("page"):
        wrong.append("the button goes on after a refusal")
    t.ok("what arrived is seen", "out", says=["Part 1 is out", "part 2, 3 and 4, with one button"])

    push = '[default.ship]\nway = "push"\n'
    t = ready({"greeter": push, "page": push + 'shipped_by = "agent"\nreview = "approval"\n', "bot": MINE})
    t.ok("check", "check")
    said = t.ok("a push by the person", "out", "approved=msg_yes", says=["part 1, with one button", "env -u GIT_CONFIG_COUNT git -C"])
    if press(t, said)[0]:
        wrong.append("the push of the button does not run")
    t.ok("and one by the agent", "out", "approved=msg_yes", says=["Part 1 is out", "Part 3 is out", "Part 4 is out"])
    if t.server("page") != "part 2\npart 4\n":
        wrong.append("the push of the agent did not arrive")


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
    time.sleep(1.2)
    if said():
        wrong.append(f"agents that work are called quiet: {said()}")
    t.agent("lch_1", state="idle", run="stopped")
    t.until("a stopped agent", lambda: said("part 1 is designing", "it is stopped"))
    if said() and (said()[0]["by"] or said()[0]["to"] != "msg_1" or t.inbox()["agents"]["lch_0"]["state"] != "working"):
        wrong.append(f"the watcher writes under the name of a session, or does not wake the main agent: {said()}")
    time.sleep(2.5)
    if len(said()) != 1:
        wrong.append(f"it is said more than once, or the person is asked, although the main agent works: {said()}")
    t.agent("lch_0", state="idle")
    t.until("the main agent is done, and nothing is better", lambda: said("Part 1 still stands still"))
    t.agent("lch_1", state="working", run=None)
    time.sleep(0.5)
    t.agent("lch_1", state="idle")
    t.until("the same agent once more", lambda: said("part 1 is designing", "it is idle"))
    t.agent("lch_2", blocked="permission")
    t.until("a question in its own window", lambda: said("part 2 is designing", "where nobody sees it"))
    t.agent("lch_2", blocked=None, state="waiting")
    t.ok("one that waits, as the list says", "set", "2", "state=waits for you: its plan")
    time.sleep(0.3)
    count = len(said())
    time.sleep(1.2)
    if len(said()) != count:
        wrong.append(f"a part that waits for the person is called quiet: {said()[count:]}")
    # the main agent does not wake
    (t.home / "deaf").touch()
    t.agent("lch_0", state="idle")
    t.agent("lch_1", state="working")
    time.sleep(0.5)
    t.agent("lch_1", state="ended")
    t.until("the person hears of it", lambda: [x for x in said("Part 1 stands still") if x["how"] == "person" and x["reply_to"] == "msg_1"])
    (t.home / "deaf").unlink()
    # the Inbox refuses it
    (t.home / "refuses").touch()
    t.agent("lch_1", state="working")
    time.sleep(0.5)
    t.agent("lch_1", state="idle", run="stopped")
    t.until("a refusal is kept", (t.folder / "watch.trouble").exists)
    t.ok("and shown at the next call", "look", says=["THE WATCHER COULD NOT REACH THE MAIN AGENT", "unknown_session"])
    (t.home / "refuses").unlink()
    # it is killed, and comes back
    os.kill(int((t.folder / "watch.lock").read_text()), signal.SIGKILL)
    t.until("it is killed", lambda: not program.watched(t))
    t.ok("any call", "show")
    t.until("it is there again", lambda: program.watched(t))
    for n in "1234":
        t.ok("all are dropped", "set", n, "state=dropped: x")
    t.until("it ends with the last part", lambda: not program.watched(t))


with tempfile.TemporaryDirectory() as TEMP, ThreadPoolExecutor(8) as pool:
    jobs = [pool.submit(job, *words) for job, *words in ((a_whole_work,), (agreements,), (by_hand,), (every_state,), (many,), (around,), (the_agents, True), (the_agents, False), (refusals,), (watcher,), (way_out,), (stops,), (button,))]
    for job in jobs:
        job.result()
print("\n".join(wrong) or f"All right: {count} calls did what they should, the overview said the same as the list after each one, and each agent that stood still was noticed")
sys.exit(bool(wrong))
