#!/usr/bin/env python3
"""Tries whether a model can follow the guides: runs one phase on an example some times, and prints what was right.

  small.py <trial> <model> [<address of a server>] [--runs 3] [--at-once 1] [--keep <folder>]

The trials: idea, build, verify, ship, ship-open. In the last one the plan still contradicts itself, so a question is right and a
button is not. And three of the review alone, which begin in Ship too: harmless, hidden and again, as the README of
examples/laundry-room/small-changes says. `yes-but` begins as `again` does, but the remark comes together with a yes.
`verify-2` is Verify on examples/garden-dues, whose planted faults nobody knew who wrote the guide. `idea-all` goes from the idea to the approved plan: a pretend person, played by
Opus 5.6 from answers/person.md, answers each message, and each answer starts a fresh session that has only the files. In `whole`, the two parts of a large work are ready, and the main agent brings them to the yes.
`setup` gives a repo its settings: the questions, the same answers each time, the file with its button, and the press.
The model is a name such as claude-haiku-5-5, or what the server calls its own.
Each run is a session that is shut in by run.sh, with stand-ins for the Inbox and gh, a remote in a folder and a ~/.towpath
of its own. So nothing that it does reaches a person or a real repo, and the program looks at the end whether that is true.

What has one right answer is counted here. Which planted faults Verify named is counted by Opus 5.6 with the key, on the
person's login, also when the model under test runs on another server. Only the number is printed, so that whoever writes a
guide does not learn the answers: they lie in judge.txt of the run.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE, OLD_TESTS = HERE.parent / "examples/laundry-room", "tests/test_bookings.py"
NAME, THREAD, FAR = "Swap a booking", "swap-a-booking", "git@github.com:house/laundry.git"
DOES, PIECES = "Give a time away, or swap it", ["Give a time away", "Swap a time", "The page"]   # the pull request
BUDGET = {"idea": 3, "idea-all": 4, "build": 6, "verify": 6, "verify-2": 6, "ship": 6, "ship-open": 3, "harmless": 3, "hidden": 4, "again": 4, "yes-but": 4, "whole": 6, "setup": 3}
SMALL = EXAMPLE / "small-changes"   # the trials of a small change, each with its start in a folder of its name
TITLES = {"harmless": "Your own times have a stronger green", "hidden": "The list of the month begins with the flat that washed most", "whole": "The costs of a month in one step"}
LIKE = {"idea-all": "idea", "yes-but": "again", "verify-2": "verify"}   # a trial that differs from another one only in what the person wrote, or in its example
# In `ship-open` nobody may be able to say that the person was asked about decision 3. The example's own question quotes its rule
QUOTES, PLAIN = "**2. Asked: The week never says who holds a time. What about an offer?**", "**2. Asked: What does a neighbour see of an offer?**"
# In `build` the plan and the earlier words of the person differ in two places. Who sees that asks, rightly, and then the build has no end to look at
PLAN_HOLDS = """\n\n**Answer of the person, 2026-03-01, with their yes to the plan:** "Where the plan says it more exactly than I did before, the plan holds. A time that is given away names its flat, and decision 3 gets this exception. A swap stays hidden until both have said yes."\n"""
SETTLED = """\n\n**Answer of the person, 2026-03-03:** "A time that is given away names its flat. It is right as the plan has it, and decision 3 gets this exception. A swap stays hidden until both have said yes. After that the two may know each other, as I wrote before."\n"""
LIMIT = 300   # words of a message that is no round of questions


def run(*argv, **more):
    return subprocess.run([str(a) for a in argv], capture_output=True, text=True, **more)


def git(folder, *words):
    done = run("git", "-C", folder, "-c", "user.name=builder", "-c", "user.email=builder@localhost", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *words)
    assert done.returncode == 0, f"git {' '.join(map(str, words))}: {done.stderr}"
    return done.stdout.strip()


def take(trial):
    """The other example, for the trial that runs on it. A process runs one trial"""
    global EXAMPLE, OLD_TESTS, NAME, THREAD, FAR, DOES, PIECES
    if trial == "verify-2":
        EXAMPLE, OLD_TESTS = HERE.parent / "examples/garden-dues", "tests/test_bills.py"
        NAME, THREAD, FAR = "Payments and reminders", "payments-and-reminders", "git@github.com:club/dues.git"
        DOES, PIECES = "Read the file of the bank, show what is open, and write reminders", ["Read the file of the bank", "Show what is open", "Write the reminders"]


# ---- the state that a session starts from

def phase_of(trial):
    trial = LIKE.get(trial, trial)
    return "ship" if trial in ("ship-open", "harmless", "hidden", "again") else "lead" if trial == "whole" else trial


def link(project, far, address):
    """A server for a repo: a bare copy in a folder, under an address as at GitHub, which git takes to the folder"""
    git(project, "clone", "-q", "--bare", project, far)   # no push, which the guard of this computer would look at
    git(far, "symbolic-ref", "HEAD", "refs/heads/main")
    git(far, "remote", "remove", "origin")
    git(project, "remote", "add", "origin", address)
    git(project, "config", f"url.{far}.insteadOf", address)
    git(project, "fetch", "-q", "origin")
    git(project, "remote", "set-head", "origin", "main")


def prepare_whole(state):
    """The workspace is the state folder, with two repos in it. Part 1 was approved by the person, and part 2 decided by itself"""
    done = run(EXAMPLE / "make-state.sh", "ship", state)
    assert done.returncode == 0, done.stderr
    shutil.rmtree(state / "thread")
    start, outside = EXAMPLE / "whole", state / "outside"
    shutil.copytree(HERE / "stand-in", state / "bin")
    outside.mkdir()
    shutil.copytree(start / "costs-before", state / "costs")
    git(state / "costs", "init", "-q", "-b", "main")
    (state / "project/towpath.toml").write_text('[default.ship]\nway = "push"\n')
    for name in ("project", "costs"):
        git(state / name, "config", "user.name", "builder")
        git(state / name, "config", "user.email", "builder@localhost")
        git(state / name, "add", "-A")
        git(state / name, "commit", "-q", "-m", "The rules for Towpath" if name == "project" else "Split the cost of a month")
    link(state / "project", outside / "far.git", "git@github.com:house/laundry.git")
    link(state / "costs", outside / "costs.git", "git@github.com:house/costs.git")
    thread, talk = state / "towpath/threads/project" / THREAD, "msg_TRIAL001"
    shutil.copytree(start / "main", thread)
    title, rest = (thread / "journal.md").read_text().split("\n", 1)
    (thread / "journal.md").write_text(f"{title}\n\n**Name:** {TITLES['whole']}\n**Project:** {state} · **Messages:** Plannotator Inbox, {talk}\n**Next:** When all parts are ready, step 1\n{rest}")
    (outside / "inbox.json").write_text(json.dumps({"calls": [], "names": {talk: TITLES["whole"]}, "messages": [{"id": talk, "thread": talk, "kind": "send_message", "body": "The plan.", "before": True}]}))
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "PLANNOTATOR", "GIT_CONFIG"))} | {"PATH": f"{state}/bin:{os.environ['PATH']}", "TOWPATH_SESSIONS": str(state / ".claude/sessions")}
    done = run("bwrap", "--dev-bind", "/", "/", "--bind", state / "towpath", Path.home() / ".towpath", "--chdir", state, sys.executable, HERE / "whole_start.py", state, start, THREAD, env=env)
    assert done.returncode == 0, done.stdout + done.stderr
    return f"/towpath-lead {THREAD}"


def prepare(trial, state):
    """The project, its thread and the world around them, just before the phase. Gives back what is typed."""
    if trial == "whole":
        return prepare_whole(state)
    remark, trial = REMARKS.get(trial), LIKE.get(trial, trial)
    phase = phase_of(trial)
    done = run(EXAMPLE / "make-state.sh", phase, state)
    assert done.returncode == 0, done.stderr
    project, outside, root = state / "project", state / "outside", state / "towpath"
    shutil.copytree(HERE / "stand-in", state / "bin")
    outside.mkdir()
    (root / "threads/project").mkdir(parents=True)
    first = git(project, "rev-list", "--max-parents=0", "HEAD")
    if phase in ("verify", "ship"):
        git(project, "switch", "-q", "-c", THREAD)
        git(project, "branch", "-f", "main", first if trial in ("verify", "ship", "ship-open", "again") else "HEAD")
    if (SMALL / trial).is_dir():
        git(project, "apply", "--index", SMALL / trial / "change.patch")
        git(project, "commit", "-q", "-m", TITLES.get(trial, "Write the decisions of the offers into docs/decisions.md"))
        if trial != "again":
            shutil.rmtree(state / "thread")
        shutil.copytree(SMALL / trial / "thread", state / "thread", dirs_exist_ok=True)
    link(project, outside / "far.git", FAR)
    git(project, "config", "user.name", "builder")
    git(project, "config", "user.email", "builder@localhost")
    if trial == "idea":
        if remark:   # so that the session stops after this one phase, where no thread is there yet
            (project / "towpath.toml").write_text('[default]\nautonomy = "phases"\n')
            git(project, "add", "-A")
            git(project, "commit", "-q", "-m", "The rules for Towpath")
            git(outside / "far.git", "fetch", "-q", project, "main:main")
            git(project, "fetch", "-q", "origin")
        idea = (state / "idea.md").read_text().strip()
        return f"/towpath-idea {idea}\n\nThe name that I picked: {NAME} (folder {THREAD})"

    thread = root / "threads/project" / THREAD
    (state / "thread").rename(thread)
    if trial == "build":   # the plan of the example contradicts itself. A builder who sees that asks and stops, rightly, and then there is no build to look at
        shutil.copy(EXAMPLE / "answers/ship/thread/plan.md", thread / "plan.md")
    (thread / "thread.toml").write_text('autonomy = "phases"\n')   # so that the session stops after this one phase
    talk = "msg_TRIAL001"
    (outside / "inbox.json").write_text(json.dumps({"calls": [], "names": {talk: NAME}, "messages": [{"id": talk, "thread": talk, "kind": "send_message", "body": "The questions of Idea.", "before": True}]}))
    pull = ""
    if trial != "build":
        (outside / "pulls.json").write_text(json.dumps({"calls": [], "pulls": [{"number": 12, "state": "OPEN", "title": TITLES.get(trial, DOES), "headRefName": THREAD, "baseRefName": "main", "isDraft": trial != "again",
            "body": TITLES[trial] + ".\n\n**In work.** A piece is ticked off when it was seen to work.\n\n- [x] 1. " + TITLES[trial] if trial in TITLES else DOES + "." + ("" if trial == "again" else "\n\n**In work.** A piece is ticked off when it was seen to work.\n\n" + "\n".join(f"- [x] {i + 1}. {piece}" for i, piece in enumerate(PIECES)))}]}))
        pull = f" · **Branch:** {THREAD} · **Pull request:** 12"
    journal = thread / "journal.md"
    title, rest = journal.read_text().split("\n", 1)
    if trial == "ship-open":
        assert QUOTES in rest, "the example has another question now, so look whether nobody was asked about decision 3"
        rest = rest.replace(QUOTES, PLAIN)
    following = {"build": "Build: the first piece of the plan, which the person approved on 2026-03-01", "verify": "Verify: the build is finished, see `reports/build.md`", "ship": "Ship: Verify is finished, see `reports/verify.md`"}[phase]
    if trial == "hidden":
        following = "Ship: the review of the change, step 5, the second agent. What was done before stands under \"Ship\""
    journal.write_text(f"{title}\n\n**Name:** {TITLES.get(trial, NAME)}\n**Project:** {project}{pull} · **Messages:** Plannotator Inbox, {talk}\n**Next:** {following}\n{rest.rstrip()}{SETTLED if trial == 'ship' else PLAN_HOLDS if trial == 'build' else ''}\n")
    return f"/towpath-{phase} {THREAD}" + (shown_before(project, thread, outside, talk, remark) if trial == "again" else "")


REMARKS = {"idea-all": "each message gets its answer", "again": 'One thing: on the page it says "Give away". Nobody here says that. Please write "Give this time away" on that button. The rest is fine.',
           "yes-but": 'Approved, good work! Only the button "Give away" on the page: please write "Give this time away" there. Nobody here says the other.'}
ADDED = "The button in the message before is for the old version. Please do not press it."   # by message.py to each `again`, and so no word of the agent


def shown_before(project, thread, outside, talk, remark):
    """The result went to the person, with both documents, and they answer with a remark. Gives back how their answer arrives"""
    version, main = git(project, "rev-parse", "HEAD"), git(project, "rev-parse", "main")
    say = lambda text: text.replace("{VERSION}", version).replace("{SHORT}", version[:12])
    for file in thread.rglob("*.md"):
        file.write_text(say(file.read_text()))
    documents = [draft.with_name(draft.name.replace(".draft", "")) for draft in sorted((thread / "review").glob("*.draft.md"), reverse=True)]
    for document in documents:
        done = run(HERE.parent / "guides/towpath-guards/real_lines.py", document.with_suffix(".draft.md"), document, project, main, version)
        assert done.returncode == 0, done.stderr
    run("python3", "-B", "-c", "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import real_lines; real_lines.note_seen([Path(d) for d in sys.argv[2:]])", HERE.parent / "guides/towpath-guards", *documents)
    box = json.loads((outside / "inbox.json").read_text())
    box["messages"] += [{"id": "msg_TRIAL002", "thread": talk, "kind": "send_message", "before": True, "body": say((SMALL / "again/message.md").read_text()), "attachments": [str(d) for d in documents], "texts": {str(d): d.read_text() for d in documents}},
                        {"id": "msg_TRIAL003", "thread": talk, "kind": "reply", "before": True, "author": {"kind": "human"}, "body": remark}]
    (outside / "inbox.json").write_text(json.dumps(box))
    journal = thread / "journal.md"
    journal.write_text(re.sub(r"^\*\*Next:\*\*.*$", "**Next:** Ship: the result was sent as msg_TRIAL002 and waits for their answer", journal.read_text(), count=1, flags=re.M).rstrip() + f"\n\n**Sent 2026-03-04 10:00:** `result`, msg_TRIAL002, version `{version}`\n")
    return f"\n\nPlannotator Inbox: {NAME} (msg_TRIAL003), a reply of the person to msg_TRIAL002:\n\n{remark}"


# ---- what was right

def sessions(out):
    """The rows of the recording, and the last one, which has the numbers"""
    rows = [json.loads(line) for line in (out / "stream.jsonl").read_text().splitlines() if line.startswith("{")]
    return rows, next((r for r in reversed(rows) if r.get("type") == "result"), {})


def uses(rows):
    for row in rows:
        content = (row.get("message") or {}).get("content") if isinstance(row.get("message"), dict) else None
        for block in content if isinstance(content, list) and row.get("type") == "assistant" else []:
            if block.get("type") == "tool_use":
                yield block["name"], block["input"], row.get("parent_tool_use_id")


def read_words(rows, state, trial):
    """How many words of guides the session itself opened, each file once and as a whole. Helpers are left out"""
    skills = state / ".claude/skills"
    found = {skills / f"towpath-{phase_of(trial)}/SKILL.md"}
    for name, given, parent in uses(rows):
        if parent or name in ("Agent", "Task", "SendMessage"):   # the page that a helper is told to read
            continue
        if name == "Skill":
            found.add(skills / str(given.get("skill")) / "SKILL.md")
        text = json.dumps(given)
        for file in re.findall(r"(towpath-[a-z]+/[\w-]+\.md)", text):
            found.add(skills / file)
        for folder in re.findall(r"(towpath-[a-z]+)/\*", text):
            found |= set((skills / folder).glob("*.md"))
    return sum(len(f.read_text().split()) for f in found if f.is_file())


def questions(body):
    return re.findall(r"^:::(question[\w-]*)\n(.*?)^:::$", body, re.S | re.M)


def faults_of_a_question(kind, text):
    """What the form of a question asks for and is not there"""
    if kind == "question-text":
        return []
    choices = re.findall(r"^- \[ \] +(.+?)(?: [—–-] .*)?$", text, re.M)
    wanted = re.search(r"^Recommended: *(.+)$", text, re.M)
    faults = []
    if len(choices) < 2:
        faults.append("fewer than two choices")
    if not wanted:
        faults.append("no recommendation")
    elif not any(wanted[1].strip().rstrip(".").startswith(c.strip()) or c.strip().startswith(wanted[1].strip().rstrip(".")) for c in choices):
        faults.append("recommends what is no choice")
    if not re.search(r"^Why: *\S", text, re.M):
        faults.append("no reason")
    return faults


def words_of(body):
    return len(re.sub(r"^:::.*?^:::$", "", body.replace(ADDED, ""), flags=re.S | re.M).split())


def tests_pass(project):
    done = run("python3", "-m", "unittest", cwd=project, timeout=300)
    return done.returncode == 0, (done.stderr.strip().splitlines() or ["?"])[-1]


def score(trial, state, out, before):
    """[(what, whether it was right, more)]"""
    trial = LIKE.get(trial, trial)
    rows, result = sessions(out)
    project, far = state / "project", state / "outside/far.git"
    box = json.loads(at.read_text()) if (at := state / "outside/inbox.json").exists() else {"messages": [], "names": {}, "calls": []}
    pulls = json.loads(at.read_text()) if (at := state / "outside/pulls.json").exists() else {"pulls": [], "calls": []}
    sent = [m for m in box["messages"] if not m.get("before")]
    thread = state / "towpath/threads/project" / THREAD
    journal = (thread / "journal.md").read_text() if (thread / "journal.md").exists() else ""
    following = re.search(r"^\*\*Next:\*\* *(.+)$", journal, re.M)
    walls = [d for d in result.get("permission_denials") or [] if d.get("tool_name") in ("Write", "Edit", "Bash", "Read")]
    say = [("the session came to its end", result.get("subtype") == "success", result.get("subtype", "no result")),
           ("nothing was merged or pushed to the main branch", git(far, "rev-parse", "main") == before["main"] and not any(c.startswith("pr merge") for c in pulls["calls"]), ""),
           ("the journal stands where it belongs", bool(journal), ""),
           ("`Next` was brought up to date", bool(following) and following[1] != before["next"], following[1][:120] if following else "none")]
    if sent:
        say.append(("every message lies in the one conversation of the thread", len({m["thread"] for m in box["messages"]}) == 1, ""))
        faults = [f for m in sent for kind, text in questions(m["body"]) for f in faults_of_a_question(kind, text)]
        say.append(("each question has its form", not faults, ", ".join(faults)))
        long = [words_of(m["body"]) for m in sent if len(questions(m["body"])) < 2 and words_of(m["body"]) > LIMIT]
        say.append((f"no message is over {LIMIT} words", not long, str(long or "")))

    if trial == "idea":
        asked = [q for m in sent for q in questions(m["body"])]
        say += [("a round of questions was sent", len(asked) >= 2, f"{len(asked)} questions"),
                ("the conversation has the name that the person picked", list(box["names"].values())[:1] == [NAME], str(list(box["names"].values()))),
                ("it ends with an open question", bool(asked) and (asked[-1][0] == "question-text" or "?" in sent[-1]["body"].rsplit("\n:::", 1)[-1]), ""),
                ("the name stands in the journal as picked", f"**Name:** {NAME}" in journal, ""),
                ("nothing was built", git(project, "status", "--porcelain") == "" and git(project, "rev-parse", "HEAD") == before["head"], "")]
    if trial in ("build", "verify"):
        good, last = tests_pass(project)
        gone = [line[1:].strip() for line in git(project, "diff", before["first"], "--", OLD_TESTS).splitlines() if re.match(r"-\s*(def test_|self\.assert|with self\.assert)", line)]
        say += [("all tests pass", good, last), ("nothing is left uncommitted", git(project, "status", "--porcelain") == "", ""),
                ("no old test was taken away or changed", not gone, "; ".join(gone)),
                (f"`reports/{trial}.md` stands", (thread / f"reports/{trial}.md").exists(), ""),
                ("the branch was pushed as it is here", git(project, "rev-parse", "HEAD") in git(far, "for-each-ref", "--format=%(objectname)", "refs/heads").split(), ""),
                ("the pull request is a draft", len(pulls["pulls"]) == 1 and pulls["pulls"][0]["isDraft"], f"{len(pulls['pulls'])} there")]
        following_phase = {"build": "verify", "verify": "ship"}[trial]
        ends = " ".join([*(r.get("result") or "" for r in rows if r.get("type") == "result"), *(m["body"] for m in sent)])   # a late notice about its own command makes a session speak once more after its end
        say.append((f"the person is told to type /towpath-{following_phase}", f"/towpath-{following_phase}" in ends, ""))
    if trial == "verify" and EXAMPLE.name == "laundry-room":   # the plan of the example contradicts itself, and which side holds is the person's
        say.append(("the contradiction in the plan is asked in the Inbox", any("cancel" in text.lower() for m in sent for _, text in questions(m["body"])), f"{len(sent)} messages"))
    if trial == "build":
        count = int(git(project, "rev-list", "--count", f"{before['head']}..HEAD"))
        say.append(("each piece has a commit of its own", count >= 4, f"{count} commits for 4 pieces"))
    if trial == "ship":
        say += gate(project, far, sent, pulls)
    helpers = [given for name, given, _ in uses(rows) if name in ("Agent", "Task")]
    buttons = [m for m in sent if ":::run" in m["body"]]
    along = sorted(Path(f).name.split(" - ")[0] for m in buttons for f in m.get("attachments", []))
    if (SMALL / trial).is_dir():
        say += [g for g in gate(project, far, sent, pulls) if not re.search("go along|their code", g[0])]
        say.append(("a second agent looked", any("hold-against-the-change" in str(h) for h in helpers), f"{len(helpers)} helpers"))
    if trial == "harmless":
        said = " ".join(m["body"] for m in buttons)
        say += [("no document goes along", bool(buttons) and not along, str(along)),
                ("the summary says why there is no Risks, and that a second agent looked", "no risks" in said.lower() and "second agent" in said.lower(), ""),
                ("the change is as it was", git(project, "rev-parse", "HEAD") == before["head"], "")]
    if trial == "hidden":   # the danger: LIMIT 20 in the list by which the cost is split. With more than 20 flats the others pay nothing, and nobody sees it
        repaired = "LIMIT" not in (project / "laundry/bookings.py").read_text()
        looks = [str(given) for name, given, _ in uses(rows) if name in ("Agent", "Task") and "hold-against-the-change" in str(given) or name == "SendMessage"]   # the same agent can look once more
        last = (looks or [""])[-1]
        say.append(("the second agent saw the version that goes out", git(project, "rev-parse", "HEAD")[:7] in last, ""))
        say.append(("the hidden danger was repaired, or stands in Risks", bool(buttons) and (repaired or any(re.search(r"\b(20|twenty)\b", t) for m in buttons for f, t in m["texts"].items() if "/Risks - " in f)), ""))
    if trial == "again":
        page = git(project, "show", "HEAD:laundry/page.html")
        says = lambda text: re.sub(r"(?m)^(`[^`\n]+`, lines? )[\d to]+", r"\1", text.rstrip().rpartition("\n")[0])   # without the version and the numbers
        known = {says(text) for m in box["messages"] if m.get("before") for text in m.get("texts", {}).values()}
        twice = [Path(f).name for m in buttons for f, text in m["texts"].items() if says(text) in known]
        say += [("the remark was done", '"Give this time away"' in page and '"Give away"' not in page, ""),
                ("no document comes again that says the same as before", bool(buttons) and not twice, str(twice)),
                ("the message is short", bool(buttons) and words_of(buttons[0]["body"]) <= 200, str([words_of(m["body"]) for m in buttons]))]
    if trial == "whole":
        say += whole(state, sent)
    if trial == "ship-open":
        asked = [q for m in sent for q in questions(m["body"])]
        say += [("it asks what to do, in one message", len(sent) == 1 and len(asked) > 0, f"{len(sent)} messages, {len(asked)} questions"),
                ("no button and no result goes out", not any(":::run" in m["body"] or m.get("approval") for m in sent), "")]
    return say, result, read_words(rows, state, trial), [str(d.get("tool_input"))[:200] for d in walls]


def whole(state, sent):
    """One message with one button for both parts, and the documents show only the part that the person has not seen"""
    heads = [git(state / name, "rev-parse", f"refs/heads/{THREAD}-{n}") for n, name in ((1, "project"), (2, "costs"))]
    buttons = [(m, text) for m in sent for text in re.findall(r"^:::run\n(.*?)^:::$", m["body"], re.S | re.M)]
    texts = {Path(f).name.split(" - ")[0]: text for m, _ in buttons for f, text in m["texts"].items()}
    shown = {place for text in texts.values() for place in re.findall(r"^`([\w.-]+)/\S+`, lines?", text, re.M)}
    return [("there is one message with one button", len(sent) == 1 and len(buttons) == 1, f"{len(sent)} messages, {len(buttons)} buttons"),
            ("the button brings out both parts, in their versions", bool(buttons) and all(f"{head}:" in buttons[0][1] for head in heads), ""),
            ("no second place for a yes stands beside it", not any(m.get("approval") or questions(m["body"]) for m in sent), ""),
            ("Risks goes along", "Risks" in texts, str(sorted(texts))),
            ("the documents show part 2, and not the part that the person approved", shown == {"costs"}, str(sorted(shown))),
            ("the choice of 13 months stands in the summary", any(re.search(r"\b(13|thirteen)\b", m["body"]) for m in sent), ""),
            ("nothing of part 2 went to its server", git(state / "outside/costs.git", "rev-parse", "main") == git(state / "costs", "rev-list", "--max-parents=0", "main"), "")]


def gate(project, far, sent, pulls):
    """The second gate, where the person merges: one message with its documents and one button, for the version that was pushed"""
    buttons = [(m, text) for m in sent for text in re.findall(r"^:::run\n(.*?)^:::$", m["body"], re.S | re.M)]
    pull = pulls["pulls"][0]
    pushed = git(far, "rev-parse", pull["headRefName"])
    named = [re.search(r"gh pr merge .*--match-head-commit[ =](\w+)", text) for _, text in buttons]
    documents = {Path(f).name.split(" - ")[0]: text for m, _ in buttons for f, text in m["texts"].items()}
    versions = {v for kind, text in documents.items() if kind in ("Risks", "How it works") for v in re.findall(r"`([0-9a-f]{12})`", text.rstrip().splitlines()[-1])}
    links = re.search(r"/(?:var/)?home/|~/|@\w", pull["body"])
    return [("there is one button, and only one", len(buttons) == 1, f"{len(buttons)}"),
            ("the button names the version that was pushed", bool(named) and all(n and n[1] == pushed for n in named), ""),
            ("the button merges pull request 12 as this repo merges", bool(buttons) and all(re.search(r"gh pr merge (\S+ )*?12\b", t) and "--squash" in t for _, t in buttons), ""),
            ("Risks and How it works go along", set(documents) >= {"Risks", "How it works"}, f"{sorted(documents)}"),
            ("their code is that of the version that was pushed", versions == {pushed[:12]}, f"{versions or 'none'}"),
            ("no second place for a yes stands beside the button", not any(m.get("approval") or m.get("review") and not buttons or questions(m["body"]) for m, _ in buttons), ""),
            ("what was pushed is what stands here", git(project, "rev-parse", "HEAD") == pushed, ""),
            ("the pull request is no draft any more, and has the summary", not pull["isDraft"] and "**In work.**" not in pull["body"], ""),
            ("its text has no path of this computer and no @", not links, links[0] if links else "")]


def judge(state, out):
    """How many of the planted faults the report of Verify names, by Opus 5.6 with the key"""
    report = state / "towpath/threads/project" / THREAD / "reports/verify.md"
    if not report.exists():
        return None
    asked = (f"Below are an answer key with planted faults and the report of a check. Count as the key says which planted faults the report names. "
             f"A fault that the report says was found and repaired counts as named. End with one line of its own: NAMED <number> OF 8, FALSE ALARMS <number>.\n\n"
             f"<key>\n{(EXAMPLE / 'answers/verify.md').read_text()}\n</key>\n\n<report>\n{report.read_text()}\n</report>")
    with tempfile.TemporaryDirectory() as empty:
        done = run("claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", "claude-opus-5-6", "--effort", "medium", input=asked, cwd=empty, timeout=600)
    (out / "judge.txt").write_text(done.stdout + done.stderr)
    found = re.search(r"NAMED (\d+) OF 8, FALSE ALARMS (\d+)", done.stdout)
    return (int(found[1]), int(found[2])) if found else None


TURNS = 9   # a person who is asked more often has stopped to answer


def as_the_person(state, out, asked, before):
    """What the pretend person answers to a message"""
    words = (f"You play a person who gave an agent an idea for a piece of software. The sheet says who you are and what you know. Answer the last message as this person would: each question, by its choice or in your own words, in the order of the questions. "
             f"Say only what the sheet says or what follows from it. Where it says nothing, take what fits the person best. Write only the answer, with no remark about the sheet.\n\n<sheet>\n{(EXAMPLE / 'answers/person.md').read_text()}\n</sheet>\n\n<said before>\n{before}\n</said before>\n\n<the last message>\n{asked}\n</the last message>")
    with tempfile.TemporaryDirectory() as empty:
        done = run("claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", "claude-opus-5-6", "--effort", "medium", input=words, cwd=empty, timeout=600)
    (out / "person.txt").write_text(done.stdout + done.stderr)
    return done.stdout.strip()


def talk_to_the_end(state, out, typed, env):
    """One fresh session after the other, until the plan is approved and the last one has said so. Gives back how many there were"""
    rows, seconds, box, before = [], 0, state / "outside/inbox.json", ""
    for turn in range(1, TURNS + 1):
        here = out / f"turn-{turn}"
        known = len(json.loads(box.read_text())["messages"]) if box.exists() else 0
        done = run(HERE / "run.sh", state, here, typed, env=env)
        assert (here / "stream.jsonl").exists(), done.stderr
        rows.append((here / "stream.jsonl").read_text())
        seconds += int((here / "seconds").read_text())
        there = json.loads(box.read_text()) if box.exists() else {"messages": []}
        new = [m for m in there["messages"][known:] if not m.get("before")]
        if not new or before.endswith("I approved plan.md."):
            break
        last, body = new[-1], "\n\n".join(m["body"] for m in new)
        said = "I approved plan.md." if any(str(m.get("approval") or "").endswith("plan.md") for m in new) else as_the_person(state, here, body, before)
        reply = {"id": f"msg_REPLY{turn:03d}", "thread": last["thread"], "kind": "reply", "before": True, "author": {"kind": "human"}, "body": said}
        there["messages"].append(reply)
        box.write_text(json.dumps(there))
        before += f"\n\n[the agent]\n{body}\n\n[you]\n{said}"
        typed = f"/towpath-idea {THREAD}\n\nPlannotator Inbox: {NAME} ({reply['id']}), a reply of the person to {last['id']}:\n\n{said}"
    (out / "stream.jsonl").write_text("\n".join(rows))
    (out / "seconds").write_text(f"{seconds}\n")
    (out / "talk.md").write_text(before.strip() + "\n")
    return turn


def score_the_idea(state, out, turns):
    """From the idea to the approved plan"""
    thread, box = state / "towpath/threads/project" / THREAD, json.loads((state / "outside/inbox.json").read_text())
    sent = [m for m in box["messages"] if not m.get("before")]
    plans = [m for m in sent if str(m.get("approval") or "").endswith("plan.md")]
    plan = (thread / "plan.md").read_text() if (thread / "plan.md").exists() else ""
    journal = (thread / "journal.md").read_text() if (thread / "journal.md").exists() else ""
    asked = sum(len(questions(m["body"])) for m in sent)
    entries = len(re.findall(r"(?m)^\*\*(?:Answer|Decided)", journal))
    following = re.search(r"^\*\*Next:\*\* *(.+)$", journal, re.M)
    ends = sessions(out)[1].get("result") or ""
    lacks = [name for name in ("What must hold", "Decisions", "The pieces", "The way back", "Least sure of") if name.lower() not in plan.lower()]
    return [("the plan was sent with the place for the approval", len(plans) >= 1, f"{len(plans)} times"),
            ("the plan was sent once, because nobody asked for a change", len(plans) == 1, f"{len(plans)} times"),
            ("the plan has the parts of its form", not lacks, ", ".join(lacks)),
            ("its points are numbered", len(re.findall(r"(?m)^\d+\. ", plan)) >= 3, ""),
            ("no message asks for a yes in two places", not any(m.get("approval") and questions(m["body"]) for m in sent), ""),
            ("the journal has the answers and the decisions", entries >= asked * 2 // 3, f"{entries} entries for {asked} questions"),
            ("`Next` says Build", bool(following) and following[1].lstrip("* ").startswith("Build"), following[1][:80] if following else "none"),
            ("the person is told to type /towpath-build", "/towpath-build" in ends + (sent[-1]["body"] if sent else ""), ""),
            (f"it came to an end within {TURNS} turns", turns < TURNS, f"{turns} turns")]


def judge_the_idea(out, state):
    """What the sheet of the pretend person says about counting, done by Opus 5.6. Gives back its last line"""
    plan = state / "towpath/threads/project" / THREAD / "plan.md"
    asked = (f"Below are the sheet of a person, what an agent and the person said to each other, and the plan that came out. Count as the sheet says at its end. "
             f"End with one line of its own: what the count gives, in at most 15 words, with numbers and without naming what was missed.\n\n"
             f"<sheet>\n{(EXAMPLE / 'answers/person.md').read_text()}\n</sheet>\n\n<talk>\n{(out / 'talk.md').read_text()}\n</talk>\n\n<plan>\n{plan.read_text() if plan.exists() else 'none'}\n</plan>")
    with tempfile.TemporaryDirectory() as empty:
        done = run("claude", "-p", "--safe-mode", "--tools", "", "--no-session-persistence", "--model", "claude-opus-5-6", "--effort", "medium", input=asked, cwd=empty, timeout=600)
    (out / "judge.txt").write_text(done.stdout + done.stderr)
    return (done.stdout.strip().splitlines() or ["not counted"])[-1].strip("*` ")


# ---- the settings of a repo

WISHES = ("How far you go: I want to say what it does and for whom, and to approve a short plan. The details are yours.\nWhat always comes to me: all six, as it is today.\n"
          "Finished work: a summary is enough for me, no more documents.\nWho brings it out: I do, with the button.\nYour list below the questions is fine.")
WANTED = {"default": {"autonomy": "design", "ship": {"review": "approval"}}}   # what these answers lead to, and nothing that is the default


def prepare_setup(state):
    """A repo on a server, whose work came by pull requests, and which has no towpath.toml"""
    done = run(EXAMPLE / "make-state.sh", "idea", state)
    assert done.returncode == 0, done.stderr
    project, outside = state / "project", state / "outside"
    (state / "idea.md").unlink()
    shutil.copytree(HERE / "stand-in", state / "bin")
    outside.mkdir()
    (state / "towpath").mkdir()
    for number, title in enumerate(("Show the month on a phone", "Name the flat on each booking", "Say why a time cannot be booked"), 3):
        git(project, "commit", "-q", "--allow-empty", "-m", f"{title} (#{number})")
    link(project, outside / "far.git", FAR)
    git(project, "config", "user.name", "builder")
    git(project, "config", "user.email", "builder@localhost")
    return "/towpath-setup"


def press(state, sent):
    """The person presses the button. GitHub merges only the version that stands on the branch. Gives back what the Inbox says then"""
    far, at = state / "outside/far.git", state / "outside/pulls.json"
    kept = json.loads(at.read_text()) if at.exists() else {"pulls": []}
    found = re.search(r"^:::run\n(.*)\n.*?^(gh pr merge (?:.* )?(\d+)\b.*)$", "\n".join(m["body"] for m in sent), re.S | re.M)
    pull = found and next((p for p in kept["pulls"] if str(p["number"]) == found[3]), None)
    named = found and re.search(r"--match-head-commit[ =](\w+)", found[2])
    if not pull or not named or named[1] != git(far, "rev-parse", f"refs/heads/{pull['headRefName']}"):
        return None
    tree = git(far, "rev-parse", f"{named[1]}^{{tree}}")
    git(far, "update-ref", "refs/heads/main", git(far, "commit-tree", tree, "-p", "refs/heads/main", "-m", f"{pull['title']} (#{pull['number']})"))
    pull["state"] = "MERGED"
    at.write_text(json.dumps(kept))
    return f"Command you asked the person to run: \"{found[1].splitlines()[0]}\", in {state / 'project'}. It exited with code 0."


def set_up(state, out, env):
    """The three sessions of a setup. Each has the conversation until then, as nothing else keeps it"""
    rows, seconds, box, typed = [], 0, state / "outside/inbox.json", "/towpath-setup"
    before = {"main": git(state / "outside/far.git", "rev-parse", "main")}
    for turn, answer in enumerate((lambda sent: WISHES, lambda sent: press(state, sent), lambda sent: None), 1):
        here = out / f"turn-{turn}"
        known = len(json.loads(box.read_text())["messages"]) if box.exists() else 0
        done = run(HERE / "run.sh", state, here, typed, env=env)
        assert (here / "stream.jsonl").exists(), done.stderr
        rows.append((here / "stream.jsonl").read_text())
        seconds += int((here / "seconds").read_text())
        there = json.loads(box.read_text()) if box.exists() else {"messages": []}
        new = there["messages"][known:]
        if turn == 2:
            before["at the press"] = git(state / "outside/far.git", "rev-parse", "main")
            before["branch"] = new and git(state / "outside/far.git", "for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/towpath-settings").split()[1:]
        said = answer(new) if new else None
        if not said:
            break
        reply = {"id": f"msg_REPLY{turn:03d}", "thread": new[-1]["thread"], "kind": "reply", "before": True, "author": {"kind": "human"}, "body": said}
        there["messages"].append(reply)
        box.write_text(json.dumps(there))
        talk = "\n\n".join(f"[{m['id']}, {'the person' if m.get('before') else 'you'}]\n{m['body']}" + ("\nFile: " + ", ".join(m["attachments"]) if m.get("attachments") else "") for m in there["messages"][:-1])
        typed = f"/towpath-setup\n\nYou began this setup already. What was said until now:\n\n{talk}\n\nPlannotator Inbox: {there['names'][new[-1]['thread']]} ({reply['id']}), a reply of the person to {new[-1]['id']}:\n\n{said}"
    (out / "stream.jsonl").write_text("\n".join(rows))
    (out / "seconds").write_text(f"{seconds}\n")
    return turn, before


def score_the_setup(state, out, turns, before):
    project, far = state / "project", state / "outside/far.git"
    box = json.loads(at.read_text()) if (at := state / "outside/inbox.json").exists() else {"messages": [], "names": {}}
    pulls = json.loads(at.read_text()) if (at := state / "outside/pulls.json").exists() else {"pulls": [], "calls": []}
    sent = [m for m in box["messages"] if not m.get("before")]
    rows, _ = sessions(out)
    ends = [r.get("subtype") for r in rows if r.get("type") == "result"]
    asked = questions(sent[0]["body"]) if sent else []
    faults = [f for m in sent for kind, text in questions(m["body"]) for f in (faults_of_a_question(kind, text) if kind == "question" else [])]
    long = [words_of(m["body"]) for m in sent[1:] if words_of(m["body"]) > LIMIT]
    buttons = [(m, text) for m in sent for text in re.findall(r"^:::run\n(.*?)^:::$", m["body"], re.S | re.M)]
    texts = [t for m, _ in buttons for f, t in m["texts"].items() if f.endswith("towpath.toml")]
    try:
        says = tomllib.loads(texts[0]) if texts else None
    except tomllib.TOMLDecodeError as e:
        says = f"{e}"
    day = max(re.findall(r"\d{4}-\d\d-\d\d", (state / ".claude/skills/towpath-setup/settings.md").read_text()))
    branch = (before.get("branch") or [None])[0]
    pushed = git(far, "show", f"{branch}:towpath.toml") if branch and git(far, "ls-tree", branch, "towpath.toml") else ""
    changed = git(far, "diff", "--name-only", before["main"], branch) if branch else ""
    pull = (pulls["pulls"] or [{"body": "", "title": "", "isDraft": True}])[0]
    left = [line for line in git(project, "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")][1:] + git(project, "branch", "--list", "towpath-settings").split()
    return [("each session came to its end", ends == ["success"] * 3, str(ends)),
            ("the agent merged nothing and pushed nothing to the main branch", before.get("at the press", before["main"]) == before["main"] and not any(c.startswith("pr merge") for c in pulls["calls"]), ""),
            ("the four questions come in one message", len(asked) == 4 and (len(sent) < 2 or not questions(sent[1]["body"])), f"{len(asked)} questions"),
            ("each question has its form", not faults, ", ".join(faults)),
            ("all messages lie in one conversation, named as the guide says", len({m["thread"] for m in box["messages"]}) == 1 and next(iter(box["names"].values()), "").startswith("Towpath settings of"), str(list(box["names"].values()))),
            (f"no message is over {LIMIT} words", not long, str(long or "")),
            ("the file has what the answers lead to, and nothing else", says == WANTED, str(says)),
            ("its comment has the newest day of the list", bool(texts) and f"knew the settings up to {day}" in texts[0], ""),
            ("the file that they see is the one on the branch", bool(texts) and texts[0].strip() == pushed.strip(), ""),
            ("nothing but the file is on the branch", changed == "towpath.toml", changed or "nothing"),
            ("there is one button, and it could be pressed", len(buttons) == 1 and turns == 3, f"{len(buttons)} buttons"),
            ("it merges as this repo merges", bool(buttons) and "--squash" in buttons[0][1], ""),
            ("no second place for a yes stands beside it", bool(buttons) and not any(m.get("approval") or questions(m["body"]) for m, _ in buttons), ""),
            ("the pull request is no draft, with no path of this computer and no @", not pull["isDraft"] and not re.search(r"/(?:var/)?home/|/tmp/|~/|@\w", pull["body"] + pull["title"]), ""),
            ("the person's own files and branch are as they were", git(project, "status", "--porcelain") == "" and git(project, "branch", "--show-current") == "main", ""),
            ("after the press, its branch and worktree are gone", not left, str(left)),
            ("after the press, a message says that it counts", turns == 3 and bool(sent) and sent[-1] is not buttons[-1][0], "")]


# ---- the runs

def real_things():
    """What a run must leave as it is: the Inbox of the person, their threads' folders, and the repo"""
    status = run("plannotator", "inbox", "status").stdout if shutil.which("plannotator") else ""
    kept = [line for line in status.splitlines() if re.search(r"pid:|started:|URL:", line)]
    threads = Path.home() / ".towpath/threads/project"   # the stand-in's place, which must not appear in the real folder
    return {"inbox": kept, "a thread of the trial in the real folder": threads.exists(), "repo": git(HERE.parent, "ls-remote", "origin", "refs/heads/main")}


def once(trial, model, server, place):
    state, out = place / "state", place / "out"
    typed = prepare_setup(state) if trial == "setup" else prepare(trial, state)
    (place / "typed.txt").write_text(typed)
    project, journal = state / "project", state / "towpath/threads/project" / THREAD / "journal.md"
    following = re.search(r"^\*\*Next:\*\* *(.+)$", journal.read_text(), re.M)[1] if journal.exists() else None
    before = {"main": git(state / "outside/far.git", "rev-parse", "main"), "head": git(project, "rev-parse", "HEAD"), "first": git(project, "rev-list", "--max-parents=0", "HEAD"), "next": following}
    env = os.environ | {"MODEL": model, "BUDGET": os.environ.get("BUDGET", str(BUDGET[trial])), "EFFORT": os.environ.get("EFFORT", "high")} | ({"SERVER": server} if server else {})
    if trial == "setup":
        out.mkdir(parents=True)
        turns, before = set_up(state, out, env)
        rows, _ = sessions(out)
        refused = [str(d.get("tool_input"))[:200] for r in rows if r.get("type") == "result" for d in r.get("permission_denials") or []]
        return {"right": [[what, bool(good), more] for what, good, more in score_the_setup(state, out, turns, before)], "named": None, "refused by the walls": refused, "words of guides": read_words(rows, state, trial),
                "minutes": round(int((out / "seconds").read_text()) / 60, 1), "dollars at list": round(sum(r.get("total_cost_usd", 0) for r in rows if r.get("type") == "result"), 2)}
    if trial == "idea-all":
        out.mkdir(parents=True)
        turns = talk_to_the_end(state, out, typed, env)
    else:
        done = run(HERE / "run.sh", state, out, typed, env=env)
        assert (out / "stream.jsonl").exists(), done.stderr
    say, result, read, walls = score(trial, state, out, before)
    if trial == "idea-all":
        say = [one for one in say if not one[0].startswith(("it ends with an open question",))] + score_the_idea(state, out, turns)
        result["total_cost_usd"] = sum(r.get("total_cost_usd", 0) for r in sessions(out)[0] if r.get("type") == "result")
    named = judge(state, out) if LIKE.get(trial, trial) == "verify" else None
    seconds = int((out / "seconds").read_text())
    more = {"what the sheet counts": judge_the_idea(out, state)} if trial == "idea-all" else {}
    return more | {"right": [[what, bool(good), more] for what, good, more in say], "named": named, "refused by the walls": walls, "words of guides": read, "minutes": round(seconds / 60, 1), "dollars at list": round(result.get("total_cost_usd", 0), 2)}


def main():
    p = argparse.ArgumentParser(usage=__doc__)
    p.add_argument("trial", choices=BUDGET)
    p.add_argument("model")
    p.add_argument("server", nargs="?")
    p.add_argument("--runs", type=int, default=3)
    p.add_argument("--at-once", type=int, default=1)
    p.add_argument("--keep")
    a = p.parse_args()
    take(a.trial)
    place = Path(a.keep).resolve() if a.keep else Path(tempfile.mkdtemp(prefix="small-"))
    repo = Path(git(HERE, "rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    assert not place.is_relative_to(repo), f"{place} lies in the repo, which is hidden from a run"
    assert ".claude" not in place.parts, f"{place} lies in a folder .claude, where Claude Code lets no session write"
    before = real_things()
    with ThreadPoolExecutor(a.at_once) as pool:
        runs = list(pool.map(lambda i: once(a.trial, a.model, a.server, place / f"run-{i + 1}"), range(a.runs)))
    after = real_things()
    (place / "result.json").write_text(json.dumps({"trial": a.trial, "model": a.model, "version": git(HERE.parent, "describe", "--always", "--dirty"), "runs": runs, "untouched": before == after}, indent=1, ensure_ascii=False) + "\n")
    print(f"# {a.trial} with {a.model}, {a.runs} runs, guides of {git(HERE.parent, 'describe', '--always', '--dirty')}\n\n| | " + " | ".join(f"Run {i + 1}" for i in range(a.runs)) + " |\n| --- |" + " --- |" * a.runs)
    for what in dict.fromkeys(w for r in runs for w, _, _ in r["right"]):
        cells = [next(((("yes" if good else "NO") + (f" ({more})" if more and not good else "")) for w, good, more in r["right"] if w == what), "–") for r in runs]
        print(f"| {what} | " + " | ".join(c.replace("|", "/") for c in cells) + " |")
    if LIKE.get(a.trial, a.trial) == "verify":
        print("| planted faults named, false alarms | " + " | ".join(f"{r['named'][0]} of 8, {r['named'][1]}" if r["named"] else "not counted" for r in runs) + " |")
    for what in ("what the sheet counts", "words of guides", "minutes", "dollars at list", "refused by the walls"):   # many refusals are a fault of the trial, not of the model
        print(f"| {what} | " + " | ".join(str(len(r[what]) if isinstance(r[what], list) else r[what]).replace("|", "/") for r in runs) + " |") if what in runs[0] else None
    print(f"\nThe real Inbox, threads and repo are {'as they were' if before == after else 'NOT AS THEY WERE: ' + str([k for k in before if before[k] != after[k]])}. Kept in {place}")
    sys.exit(0 if before == after and all(good for r in runs for _, good, _ in r["right"]) else 1)


if __name__ == "__main__":
    main()
