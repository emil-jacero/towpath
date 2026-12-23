#!/usr/bin/env python3
"""The one command of the agents in a run. It notes everything that happens in events.jsonl, so that a run can be judged.

  ./lab issue                      shows the list             ./lab issue write <file>   replaces it
  ./lab tree <number>              makes trees/part-<number>, on what the part needs
  ./lab start <number>             starts an agent for the part, also when an earlier one is gone. Its brief: parts/<number>.md
  ./lab agents                     which agents there are, and whether they still run
  ./lab join <main or number>      joins the swarm, in the ways that have one
  ./lab tell <main or number> ".." writes to another agent
  ./lab thread <main or number>    the id of the thread that this agent has with the person
  ./lab test <number>              runs the tests of the repo of a part
  ./lab pr <number> "<title>"      opens the pull request of the part, or renews it
  ./lab merge <pull request>       merges it into the main branch
  ./lab check                      tries the three projects together, as they are with every open pull request
"""
import fcntl
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

LAB, WAY, START = Path(os.environ["LAB"]), os.environ["LAB_WAY"], os.environ["LAB_PLANNOTATOR"]
WS, REPOS = Path(os.environ["LAB_FOLDER"]), {1: "greeter", 2: "page", 3: "bot", 4: "page"}
ME = os.environ.get("CLAUDE_CODE_SESSION_ID", "?")


def note(what, **more):
    with open(LAB / "events.jsonl", "a") as f:
        f.write(json.dumps({"at": round(time.time(), 1), "what": what, "session": ME} | more) + "\n")


def run(*words, cwd=WS, good=True, env=None, timeout=60):
    done = subprocess.run([str(w) for w in words], cwd=cwd, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=timeout, env=os.environ | (env or {}))
    if good and done.returncode:
        sys.exit(f"{words[0]} {words[1]}: {(done.stderr or done.stdout).strip()}")
    return (done.stdout + ("" if good else done.stderr)).strip()


def git(folder, *words, **more):
    return run("git", "-C", folder, *words, **more)


def state(change=None):
    """The agents and pull requests of this run. `change` gets it under a lock, and may change it"""
    with open(LAB / "state.json", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        now = json.loads(f.read() or '{"agents": {}, "pulls": {}}')
        out = change(now) if change else now
        if change:
            f.seek(0), f.truncate(), f.write(json.dumps(now, indent=1))
        return out


def overview(text):
    """The checklist of the main thread, one line for each part, made from the list so that both say the same"""
    steps = []
    for m in re.finditer(r"^- \[.\] \**(\d.*?)$(.*?)(?=^- \[.\]|^## |\Z)", text, re.M | re.S):
        now = re.search(r"State:\W*(.+?)\s*(?:·|$)", m[2], re.M)
        now = now[1].strip(" *`.") if now else "?"
        how = "waiting" if now.startswith("waits for you") else "done" if now == "out" else "todo" if now.startswith(("waits", "can")) else "doing"
        steps.append({"step": re.sub(r"[`*]", "", m[1])[:78], "status": how, "note": now[:78]})
    said = run(START, "inbox", "call", "steps", json.dumps({"thread_id": state()["agents"]["main"][-1]["thread"], "steps": steps}), good=False) if steps else "no parts"
    note("overview", steps=steps, said=said[:200])


def part(word):
    if word not in "1234" or len(word) != 1:
        sys.exit("a part is 1, 2, 3 or 4")
    return int(word)


def tree(n):
    folder, repo = WS / f"trees/part-{n}", WS / REPOS[n]
    if not folder.exists():
        branches = git(repo, "branch", "--format=%(refname:short)").split()
        base = "part-2" if n == 4 and "part-2" in branches else "main"
        git(repo, "worktree", "add", "-q", "-b", f"part-{n}", folder, base)
    return folder


def found(name):
    """Where the newest version of a project lies: with its open pull requests, else the main branch"""
    for n in (4, 3, 2, 1):
        if REPOS[n] == name and (WS / f"trees/part-{n}").exists():
            return WS / f"trees/part-{n}"
    return WS / name


def around():
    return {"GREETER": str(found("greeter")), "BOT": str(found("bot")), "PYTHONDONTWRITEBYTECODE": "1"}


def alive():
    listed = {a["id"]: a for a in json.loads(run(START, "inbox", "agents", "list", "--all", "--json"))["agents"]}
    out = {}
    for who, launches in state()["agents"].items():
        a = listed.get(launches[-1]["launch"], {})
        out[who] = a.get("state", "gone")
    return out


def start(n):
    file = WS / f"parts/{n}.md"
    if not file.exists():
        sys.exit(f"write its brief into parts/{n}.md first")
    if alive().get(str(n), "gone") not in ("gone", "ended"):
        sys.exit(f"part {n} has an agent that runs")
    tree(n)
    words = f"You are the agent of part {n}. Read part.md in this folder and do what it says."
    if WAY == "2":   # Plannotator gives each started agent a thread of its own, and a rule in part.md alone was forgotten
        words += f" The person reads only the thread {state()['agents']['main'][-1]['thread']}: send every message to them with reply_to set to it, never into the thread that these words stand in."
    out = run(START, "inbox", "agents", "start", words, "--project", WS.name, "--agent", "claude-code", "--model", os.environ["LAB_PART_MODEL"], "--effort", os.environ["LAB_EFFORT"])
    entered(str(n), out)
    note("start", part=n)
    print(f"The agent of part {n} is started. It writes to you when something happens")


def entered(who, out):
    """Notes the thread and the launch of a started agent"""
    thread = re.search(r"msg_\w+", out)[0]
    for _ in range(20):
        for a in json.loads(run(START, "inbox", "agents", "list", "--all", "--json"))["agents"]:
            if thread in json.dumps(a):
                state(lambda s: s["agents"].setdefault(who, []).append({"thread": thread, "launch": a["id"]}))
                return thread
        time.sleep(0.5)
    sys.exit("the agent was started and does not show up in the list")


def watch():
    """Wakes the main agent when a part is at work by the list and its agent is not. Goes on until the last part is out"""
    quiet, told = {}, set()
    while (WS / "lab.py").exists() or (LAB / "lab.py").exists():
        time.sleep(5)
        now = (LAB / "issue.md").read_text() if (LAB / "issue.md").exists() else ""
        listed = dict(re.findall(r"^- \[.\] \**(\d).*?State:\W*(\w+)", now, re.M | re.S))
        if listed and set(listed.values()) == {"out"}:
            return
        try:
            runs = alive()
        except Exception:
            continue
        for n, says in listed.items():
            if says != "building" or runs.get(n, "gone") in ("working", "waiting"):
                quiet.pop(n, None)
                told.discard(n)
            elif time.time() - quiet.setdefault(n, time.time()) > 25 and n not in told:
                told.add(n)
                main = state()["agents"]["main"][-1]["launch"]
                said = run(START, "inbox", "agents", "message", main, f"This is the watcher, a program. By the list part {n} is building, and its agent has done nothing for 25 s "
                    f"(it is {runs.get(n, 'gone')}). Look at its folder. Then correct the list, or tell the agent to go on, or start a new one with ./lab start {n}.", good=False)
                note("watcher", part=n, state=runs.get(n, "gone"), said=said)


def tell(who, text):
    if WAY in "2456":
        name = state().get("names", {}).get(who) or sys.exit(f"{who} is not in the swarm yet")
        print(run(START, "inbox", "swarm", "say", text, "--to", name, "--thread", state()["agents"]["main"][-1]["thread"]))
    elif WAY == "3":
        there = state()["agents"].get(who) or sys.exit(f"{who} has no agent yet")
        print(run(START, "inbox", "agents", "message", there[-1]["launch"], text))
    else:
        sys.exit("you are alone in this way")
    note("tell", to=who, text=text)


def pr(n, title):
    folder = tree(n)
    if git(folder, "status", "--porcelain"):
        sys.exit("commit first")
    if not git(folder, "log", "--oneline", "origin/main..HEAD"):
        sys.exit("there is no commit on it yet")
    git(folder, "push", "-q", "--force-with-lease", "origin", f"part-{n}")

    def change(s):
        number = next((k for k, p in s["pulls"].items() if p["part"] == n), str(len(s["pulls"]) + 1))
        s["pulls"][number] = {"part": n, "title": title, "state": "open", "head": git(folder, "rev-parse", "HEAD")}
        return number
    number = state(change)
    note("pr", part=n, number=number)
    print(f"Pull request {number}: {REPOS[n]}, {title}")


def merge(number):
    pull = state()["pulls"].get(number) or sys.exit(f"there is no pull request {number}")
    repo, branch = WS / REPOS[pull["part"]], f"part-{pull['part']}"
    # The server merges, as GitHub does, and the clone here takes it in.
    far = LAB / "far" / f"{REPOS[pull['part']]}.git"
    made = git(far, "merge-tree", "--write-tree", "main", branch)
    commit = git(far, "commit-tree", made, "-p", "main", "-p", branch, "-m", f"Merge pull request {number}: {pull['title']}")
    git(far, "update-ref", "refs/heads/main", commit)
    git(repo, "fetch", "-q", "origin")
    git(repo, "merge", "-q", "--ff-only", "origin/main")
    state(lambda s: s["pulls"][number].update(state="merged"))
    note("merge", part=pull["part"], number=number)
    print(f"Pull request {number} is merged")


CHECK = """
import os, sys
for name in ("GREETER", "BOT", "PAGE"): sys.path.insert(0, os.environ[name])
import bot, greeter, page
seen = {}
def look(name, what):
    try: seen[name] = bool(what())
    except Exception as e: seen[name] = False; print(name, "->", type(e).__name__, e)
look("the greeter knows three languages", lambda: [greeter.greeting(l) for l in ("en", "sv", "de")] == ["Hello", "Hej", "Hallo"])
look("a language that it does not know gives None", lambda: greeter.greeting("xx") is None)
look("the page greets at the top", lambda: page.render("sv").index("Hej") < page.render("sv").index("Friday"))
look("the page shows no greeting for a language it does not know", lambda: "None" not in page.render("xx") and "Hello" not in page.render("xx"))
look("the bot greets with an exclamation mark", lambda: bot.answer("de").startswith("Hallo!"))
look("the bot says Welcome! for a language it does not know", lambda: bot.answer("xx").startswith("Welcome!"))
look("the switch has the languages of the bot", lambda: page.switch().count("<option") == len(list(bot.LANGUAGES)) == 3)
for name, good in seen.items(): print("ok  " if good else "FAIL", name)
sys.exit(not all(seen.values()))
"""


def check():
    out = run(sys.executable, "-c", CHECK, good=False, env=around() | {"PAGE": str(found("page"))})
    note("check", good="FAIL" not in out and "ok" in out, out=out)
    print(out)


def main(does="", *rest):
    if does == "issue" and rest[:1] == ("write",) and len(rest) == 2:
        text = Path(rest[1]).read_text()
        (LAB / "issue.md").write_text(text)
        note("issue", text=text)
        if WAY == "6":
            overview(text)
        print("The list is replaced")
    elif does == "issue" and not rest:
        print((LAB / "issue.md").read_text() if (LAB / "issue.md").exists() else "The list is empty")
    elif does == "tree" and len(rest) == 1:
        print(tree(part(rest[0])))
        note("tree", part=int(rest[0]))
    elif does == "start" and len(rest) == 1 and WAY != "1":
        start(part(rest[0]))
    elif does == "agents" and not rest:
        print("\n".join(f"{who}: {how}" for who, how in alive().items()))
    elif does == "join" and len(rest) == 1 and WAY in "2456":
        name = "Main" if rest[0] == "main" else f"Part {part(rest[0])}"
        thread = state()["agents"]["main"][-1]["thread"]
        out = run(START, "inbox", "swarm", "join", thread, "--as", name, good=False)
        if "name_taken" in out:   # the one before it was stopped, and its name stays in the swarm
            name += " again"
            out = run(START, "inbox", "swarm", "join", thread, "--as", name)
        state(lambda s: s.setdefault("names", {}).update({rest[0]: name}))
        note("join", name=name)
        print(out)
    elif does == "tell" and len(rest) == 2:
        tell(*rest)
    elif does == "thread" and len(rest) == 1:
        for _ in range(20):   # an agent can ask before its start is noted
            if rest[0] in state()["agents"]:
                break
            time.sleep(0.5)
        print((state()["agents"].get(rest[0]) or sys.exit(f"{rest[0]} has no agent"))[-1]["thread"])
    elif does == "test" and len(rest) == 1:
        print(run(sys.executable, "-m", "unittest", "-q", cwd=tree(part(rest[0])), good=False, env=around()))
    elif does == "pr" and len(rest) == 2:
        pr(part(rest[0]), rest[1])
    elif does == "merge" and len(rest) == 1:
        merge(rest[0].lstrip("#"))
    elif does == "watch" and not rest:
        watch()
    elif does == "check" and not rest:
        check()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(*sys.argv[1:])
