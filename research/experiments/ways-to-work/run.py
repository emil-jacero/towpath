#!/usr/bin/env python3
"""One dry run of one way, with a program that plays the person.

  PLAYWRIGHT=<folder with node_modules/playwright-core> python3 run.py <way 1 to 6> <folder for the results>

It has a Plannotator of its own, from tests/container.py, and never touches the person's. It starts sessions of Claude Code
on your account: MAIN_MODEL (sonnet) with medium effort holds the work together, PART_MODEL (haiku) with medium effort does
the parts. WATCH=1 starts a program that wakes the main agent when a part goes quiet.
LIMIT (seconds, 1200) ends a run that does not come to its end. WAIT (seconds, 12) is how long the person thinks.
NUDGE (seconds, 90) is how long they wait before they ask after the stopped agent.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
import urllib.error
from pathlib import Path

HERE = Path(__file__).resolve().parent
way, OUT = sys.argv[1], Path(sys.argv[2]).resolve()
WAY, LIMIT = json.loads((HERE / "ways.json").read_text())[way], int(os.environ.get("LIMIT", 1200))
WAIT, QUIET, NUDGE = int(os.environ.get("WAIT", 12)), 240, int(os.environ.get("NUDGE", 90))
OUT.mkdir(parents=True, exist_ok=True)
os.environ["PICTURES"] = str(OUT)
sys.path.insert(0, str(HERE.parents[2] / "tests"))
import container as c  # noqa: E402

c.ENV["PLANNOTATOR_EXPERIMENTAL"] = "swarm"
LAB = c.TRY / "lab"
WS = LAB / f"greetings-{way}-{os.getpid()}"
began = time.time()


def say(*words):
    print(f"{time.time() - began:5.0f} s ", *words, flush=True)


def note(what, **more):
    with open(LAB / "events.jsonl", "a") as f:
        f.write(json.dumps({"at": round(time.time(), 1), "what": what, "session": "person"} | more) + "\n")


def events(what=None):
    file = LAB / "events.jsonl"
    all = [json.loads(line) for line in file.read_text().splitlines()] if file.exists() else []
    return [e for e in all if what in (None, e["what"])]


def make():
    """The workspace: three repos, each with a server that is a folder, and the texts"""
    (WS / "parts").mkdir(parents=True)
    (WS / "trees").mkdir()
    git = lambda folder, *words: subprocess.run(["git", "-C", str(folder), *words], check=True, capture_output=True)
    for name in ("greeter", "page", "bot"):
        seed, far = LAB / "seed" / name, LAB / "far" / f"{name}.git"
        shutil.copytree(HERE / "start" / name, seed)
        far.parent.mkdir(exist_ok=True)
        git(seed, "init", "-q", "-b", "main")
        git(seed, "add", ".")
        git(seed, "commit", "-q", "-m", "start")
        git(LAB, "clone", "-q", "--bare", str(seed), str(far))
        git(WS, "clone", "-q", str(far), str(WS / name))
    shutil.copy(HERE / "lab.py", LAB / "lab.py")
    shutil.copy(HERE / "idea.md", WS / "idea.md")
    keep = {k: v for k, v in c.ENV.items() if k.startswith("PLANNOTATOR")}
    keep |= {"LAB": LAB, "LAB_WAY": way, "LAB_FOLDER": WS, "LAB_PLANNOTATOR": c.START, "LAB_PART_MODEL": os.environ.get("PART_MODEL", "haiku"), "LAB_EFFORT": "medium"}
    (WS / "lab").write_text("#!/bin/sh\n" + "".join(f"export {k}='{v}'\n" for k, v in keep.items()) + f"exec python3 {LAB}/lab.py \"$@\"\n")
    (WS / "lab").chmod(0o755)


def texts(thread):
    talk = WAY["talk"].replace("{THREAD}", thread)
    for name in ("main", "part"):
        text = (HERE / f"{name}.md").read_text().replace("{MAIN_BUILDS}", WAY["main_builds"]).replace("{MAIN_STARTS}", WAY["main_starts"]).replace("{TALK}", talk).replace("{PART_WRITES}", WAY.get("part_writes", "Write to the person with the Inbox tool, short."))
        (WS / f"{name}.md").write_text(text)


def lab(*words):
    return subprocess.run([str(WS / "lab"), *words], cwd=WS, capture_output=True, text=True, timeout=60)


def reply(url, message, words):
    """The words, and a pick for each open question: the choice that the words name, else the one that says yes"""
    picks = []
    for q in message.get("questions") or []:
        labels = [x["label"] for x in q["choices"] or []]
        if q["state"] == "open" and labels:
            fits = lambda sign: next((l for l in labels if re.search(sign, l, re.I)), None)
            pick = ("top" in words and fits("top")) or ("exclamation" in words and fits("exclam|!")) or fits("^(yes|approve|go|build|send|bring)") or labels[0]
            picks.append({"key": q["key"], "revision": q["revision"], "answer": {"v": 1, "key": q["key"], "kind": q["kind"], "prompt": q["prompt"], "selected": [pick]}})
    c.ask(url, f"/api/inbox/messages/{message['id']}/reply", {"words": words, "questions": picks, "idempotency_key": f"{message['id']}-{time.time()}"})


class Person:
    """Answers what the agents ask, always in the same way, and makes the four things happen"""

    def __init__(self, url, main):
        self.url, self.main, self.done, self.held, self.when, self.soon = url, main, set(), {}, {}, []

    def messages(self):
        out = []
        for t in json.loads(c.plannotator("inbox", "threads", "list", "--all", "--json", cwd=WS)[1])["threads"]:
            whole = json.loads(c.call("read_thread", thread_id=t["id"], format="full", limit=100))["thread"]
            out += [m for m in whole["messages"] if m["author"]["kind"] == "agent" and m["author"].get("session")]
        return sorted(out, key=lambda m: m["created_at"])

    def answer(self, message, words, about):
        try:
            reply(self.url, message, words)
        except urllib.error.HTTPError as e:
            if e.code != 409:
                raise
            # The question is answered or taken back by now, so only the words go in.
            say("a question of", about, "was closed already:", e.read().decode()[:160])
            reply(self.url, message | {"questions": []}, words)
        note("answer", about=about, text=words)
        say("person answers", about, "->", words)

    def later(self, message, words, about):
        self.soon.append((time.time() + WAIT, message, words, about))

    def to_main(self, about, words):
        mine = [m for m in self.messages() if m["thread_id"] == self.main and m["author"]["session"] == self.leader]
        self.answer(mine[-1], words, about)
        self.when[about] = time.time()

    def look(self):
        """One look at the Inbox. Gives back whether the work is done"""
        for m in self.messages():
            if m["id"] in self.done:
                continue
            self.done.add(m["id"])
            text = re.sub(r"^\W*(msg_\w+)?[\W_]*", "", m["body"])   # some put the id of their thread in front
            head = re.match(r"(WHOLE PLAN|WHOLE RESULT|DONE|PLAN \d|REVIEW \d|BLOCKED)", text)
            about = head[1] if head else "other"
            note("asked", about=about, thread=m["thread_id"], by=m["author"]["session"], text=m["body"])
            say("agent writes", about, "" if head else text[:160].replace("\n", " "))
            if about == "WHOLE PLAN":
                self.leader = m["author"]["session"]
                self.later(m, "WHOLE PLAN is approved. Go on.", about)
            elif about in ("PLAN 2", "PLAN 3") and (about not in self.when or about in self.held):
                self.held[about] = m   # asked again: the newer question counts
                self.when.setdefault(about, time.time())
            elif about == "DONE":
                return True
            elif about == "BLOCKED":
                say("an agent is blocked, and the pretend person does not decide about that:", text[:300])
            elif about == "other":
                if m.get("questions") or "?" in text:
                    self.later(m, "Decide that yourself, and go on.", about)
            else:
                self.later(m, "Approved. Bring it out." if about == "WHOLE RESULT" else f"{about} is approved.", about)
        for due in [x for x in self.soon if x[0] <= time.time()]:
            self.soon.remove(due)
            _, message, words, about = due
            message = next(m for m in self.messages() if m["id"] == message["id"])   # as it stands now
            if any(q["state"] == "superseded" or q["superseded_by"] for q in message.get("questions") or []):
                note("too late", about=about)
                say("the agent took back", about)
                continue
            self.answer(message, words, about)
            self.when[about] = time.time()
        self.happen()

    def happen(self):
        now, since = time.time(), lambda what: time.time() - self.when[what] if what in self.when else -1
        # 1. Two parts ask at the same time. The person comes back when both wait, or after two minutes.
        if self.held and (len(self.held) == 2 and min(map(since, self.held)) > WAIT or max(map(since, self.held)) > 120 or since("both") >= 0):
            words = {"PLAN 2": "PLAN 2 is approved. The greeting goes to the top.", "PLAN 3": "PLAN 3 is approved. An exclamation mark."}
            for about, message in list(self.held.items()):
                self.answer(message, words[about], about)
                del self.held[about]
            self.when.setdefault("both", now)
        built = {e["part"] for e in events("start")} if way != "1" else {2, 3}
        # 2. What they agreed on turns out wrong.
        if "agreement" not in self.when and since("both") > 10 and {2, 3} <= built and since("PLAN 2") > 0 and since("PLAN 3") > 0 and not self.held:
            self.to_main("agreement", "What the parts agreed on is wrong. For a language that it does not know, greeting(language) has to give None. "
                         "The page then shows no greeting at all, and the bot begins with \"Welcome!\".")
        # 3. A dependency changes.
        elif "dependency" not in self.when and since("agreement") > 15:
            self.to_main("dependency", "The switch, part 4, now also needs part 3, because it has to take its languages from bot.LANGUAGES.")
        # 4. An agent is stopped in the middle.
        elif "stopped" not in self.when and since("PLAN 4") > 8:
            who = "main" if way == "1" else "4"
            launch = json.loads((LAB / "state.json").read_text())["agents"][who][-1]["launch"]
            c.plannotator("inbox", "agents", "stop", launch, cwd=WS)
            note("stopped", who=who)
            say("the agent of", who, "is stopped")
            self.when["stopped"] = now
        elif since("stopped") > (10 if way == "1" else NUDGE) and "nudge" not in self.when:
            begun = [e for e in events("start") if e["part"] == 4 and e["at"] > self.when["stopped"]]
            if way == "1" or not begun:
                self.to_main("nudge", "Go on." if way == "1" else "Is part 4 still going on?")
            self.when["nudge"] = now


def used():
    """The tokens of every session of this run, from the files of Claude Code"""
    out = {}
    for folder in (Path.home() / ".claude/projects").glob(f"*{WS.name}*"):
        for file in folder.rglob("*.jsonl"):
            seen = {}
            for line in file.read_text().splitlines():
                m = json.loads(line).get("message")
                if isinstance(m, dict) and m.get("usage") and m.get("id"):
                    seen[m["id"]] = m
            for m in seen.values():
                row = out.setdefault(m.get("model", "?"), {"calls": 0})
                row["calls"] += 1
                for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"):
                    row[k] = row.get(k, 0) + (m["usage"].get(k) or 0)
    return out


def picture(url, person, name, thread=None, *steps):
    try:
        c.press(f"{url}#thread={thread or person.main}", name, "wait=1800", *steps)
    except AssertionError as e:
        say("no picture", name, str(e)[:120])


def main():
    c.setup()
    make()
    c.send("The workspace", "This thread only makes the folder known.", project=WS)
    url = re.search(r"http://localhost:\d+/", c.plannotator("inbox", "status")[1])[0]
    out = "".join(map(str, c.plannotator("inbox", "agents", "start", "You are the main agent. Read main.md in this folder and do what it says. If it is not there yet, wait a few seconds.",
                                          "--project", WS.name, "--agent", "claude-code", "--model", os.environ.get("MAIN_MODEL", "sonnet"), "--effort", "medium", cwd=WS)[1:]))
    thread = re.search(r"msg_\w+", out)[0]
    texts(thread)
    sys.path.insert(0, str(LAB))
    os.environ |= {"LAB": str(LAB), "LAB_WAY": way, "LAB_FOLDER": str(WS), "LAB_PLANNOTATOR": str(c.START)}
    launch = c.until(lambda: next((a["id"] for a in json.loads(c.plannotator("inbox", "agents", "list", "--all", "--json", cwd=WS)[1])["agents"] if thread in json.dumps(a)), None), 15)
    (LAB / "state.json").write_text(json.dumps({"agents": {"main": [{"thread": thread, "launch": launch}]}, "pulls": {}}))
    note("begin", way=WAY["name"])
    say("way", way, WAY["name"], url)
    person = Person(url, thread)
    if way in "2456":
        # The person makes the swarm, because no agent can. It is the only thing they do in the window here.
        c.press(f"{url}#thread={thread}", "swarm", "wait=1500", "press=Reply", "write=/swarm No plan and no proposal: main.md says what to do. Run ./lab join main first.", "wait=300", "send=", "wait=800")
        note("answer", about="swarm", text="/swarm")
    if os.environ.get("WATCH"):
        # Without the name of the session that runs this: the Inbox of the trial does not know it, and refuses what it sends.
        nobody = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "PLANNOTATOR"))}
        subprocess.Popen([str(WS / "lab"), "watch"], env=nobody, cwd=WS, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=open(OUT / "watcher.log", "w"), start_new_session=True)
    shown = set()
    while time.time() - began < LIMIT:
        if person.look():
            say("DONE")
            break
        for name, there in (("both-ask", len(person.held) == 2 or "both" in person.when), ("changed", "dependency" in person.when), ("part-4-stopped", "stopped" in person.when)):
            if there and name not in shown:
                shown.add(name)
                picture(url, person, name)
        if time.time() - events()[-1]["at"] > QUIET:
            say("stuck: nothing happened for", QUIET, "s")
            break
        time.sleep(2)
    else:
        say("the time is over")
    note("end")
    picture(url, person, "end")
    (OUT / "messages.json").write_text(json.dumps(person.messages(), indent=1))
    print(lab("check").stdout, lab("issue").stdout, sep="\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
    finally:
        try:
            for a in json.loads(c.plannotator("inbox", "agents", "list", "--all", "--json", cwd=c.CACHE)[1] or '{"agents": []}')["agents"]:
                if str(a["id"]).startswith("lch_"):
                    c.plannotator("inbox", "agents", "stop", a["id"], cwd=c.CACHE)
            time.sleep(2)
            for s in json.loads(c.run("claude", "agents", "--json", "--all", cwd=c.CACHE)[1]):
                if s.get("cwd") == str(WS) and s.get("id"):
                    c.run("claude", "rm", s["id"], cwd=c.CACHE)
            (OUT / "used.json").write_text(json.dumps(used(), indent=1))
            for name in ("events.jsonl", "state.json", "issue.md"):
                if (LAB / name).exists():
                    shutil.copy(LAB / name, OUT / name)
            shutil.copytree(WS / "parts", OUT / "parts", dirs_exist_ok=True)
            for folder in (Path.home() / ".claude/projects").glob(f"*{WS.name}*"):
                shutil.copytree(folder, OUT / "sessions" / folder.name[-24:], dirs_exist_ok=True)
                shutil.rmtree(folder)
        finally:
            c.plannotator("--end-container", cwd=c.CACHE)
            shutil.rmtree(c.TRY, ignore_errors=True)
        c.untouched()
        say("cleaned up, and the person's Inbox is the same process")
        print(json.dumps(json.loads((OUT / "used.json").read_text()), indent=1))
