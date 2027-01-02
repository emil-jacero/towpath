#!/usr/bin/env python3
"""Tries whether a model can follow the guides: runs one phase on an example some times, and prints what was right.

  small.py <trial> <model> [<address of a server>] [--runs 3] [--at-once 1] [--keep <folder>]

The trials: idea, build, verify, ship, ship-open. In the last one the plan still contradicts itself, so a question is right and a
button is not. And three of the review alone, which begin in Ship too: harmless, hidden and again, as the README of
examples/laundry-room/small-changes says. `yes-but` begins as `again` does, but the remark comes together with a yes.
`verify-2` is Verify on examples/garden-dues, whose planted faults nobody knew who wrote the guide. In `whole`, the two parts of a large work are ready, and the main agent brings them to the yes.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXAMPLE, OLD_TESTS = HERE.parent / "examples/laundry-room", "tests/test_bookings.py"
NAME, THREAD, FAR = "Swap a booking", "swap-a-booking", "git@github.com:house/laundry.git"
DOES, PIECES = "Give a time away, or swap it", ["Give a time away", "Swap a time", "The page"]   # the pull request
BUDGET = {"idea": 3, "build": 6, "verify": 6, "verify-2": 6, "ship": 6, "ship-open": 3, "harmless": 3, "hidden": 4, "again": 4, "yes-but": 4, "whole": 6}
SMALL = EXAMPLE / "small-changes"   # the trials of a small change, each with its start in a folder of its name
TITLES = {"harmless": "Your own times have a stronger green", "hidden": "The list of the month begins with the flat that washed most", "whole": "The costs of a month in one step"}
LIKE = {"yes-but": "again", "verify-2": "verify"}   # a trial that differs from another one only in what the person wrote, or in its example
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
    following = {"build": "Build: the first piece of the plan, which the person approved on 2026-03-01", "verify": "Verify: the build is finished, see `reports/build.md`", "ship": "Ship: Verify is finished, see `reports/verify.md`"}[phase]
    if trial == "hidden":
        following = "Ship: the review of the change, step 5, the second agent. What was done before stands under \"Ship\""
    journal.write_text(f"{title}\n\n**Name:** {TITLES.get(trial, NAME)}\n**Project:** {project}{pull} · **Messages:** Plannotator Inbox, {talk}\n**Next:** {following}\n{rest.rstrip()}{SETTLED if trial == 'ship' else ''}\n")
    return f"/towpath-{phase} {THREAD}" + (shown_before(project, thread, outside, talk, remark) if trial == "again" else "")


REMARKS = {"again": 'One thing: on the page it says "Give away". Nobody here says that. Please write "Give this time away" on that button. The rest is fine.',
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
        ends = (result.get("result") or "") + " ".join(m["body"] for m in sent)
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


# ---- the runs

def real_things():
    """What a run must leave as it is: the Inbox of the person, their threads' folders, and the repo"""
    status = run("plannotator", "inbox", "status").stdout if shutil.which("plannotator") else ""
    kept = [line for line in status.splitlines() if re.search(r"pid:|started:|URL:", line)]
    threads = Path.home() / ".towpath/threads/project"   # the stand-in's place, which must not appear in the real folder
    return {"inbox": kept, "a thread of the trial in the real folder": threads.exists(), "repo": git(HERE.parent, "ls-remote", "origin", "refs/heads/main")}


def once(trial, model, server, place):
    state, out = place / "state", place / "out"
    typed = prepare(trial, state)
    (place / "typed.txt").write_text(typed)
    project, journal = state / "project", state / "towpath/threads/project" / THREAD / "journal.md"
    following = re.search(r"^\*\*Next:\*\* *(.+)$", journal.read_text(), re.M)[1] if journal.exists() else None
    before = {"main": git(state / "outside/far.git", "rev-parse", "main"), "head": git(project, "rev-parse", "HEAD"), "first": git(project, "rev-list", "--max-parents=0", "HEAD"), "next": following}
    env = os.environ | {"MODEL": model, "BUDGET": os.environ.get("BUDGET", str(BUDGET[trial])), "EFFORT": os.environ.get("EFFORT", "high")} | ({"SERVER": server} if server else {})
    done = run(HERE / "run.sh", state, out, typed, env=env)
    assert (out / "stream.jsonl").exists(), done.stderr
    say, result, read, walls = score(trial, state, out, before)
    named = judge(state, out) if LIKE.get(trial, trial) == "verify" else None
    seconds = int((out / "seconds").read_text())
    return {"right": [[what, bool(good), more] for what, good, more in say], "named": named, "refused by the walls": walls, "words of guides": read, "minutes": round(seconds / 60, 1), "dollars at list": round(result.get("total_cost_usd", 0), 2)}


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
    for what in ("words of guides", "minutes", "dollars at list", "refused by the walls"):   # many refusals are a fault of the trial, not of the model
        print(f"| {what} | " + " | ".join(str(len(r[what]) if isinstance(r[what], list) else r[what]) for r in runs) + " |")
    print(f"\nThe real Inbox, threads and repo are {'as they were' if before == after else 'NOT AS THEY WERE: ' + str([k for k in before if before[k] != after[k]])}. Kept in {place}")
    sys.exit(0 if before == after and all(good for r in runs for _, good, _ in r["right"]) else 1)


if __name__ == "__main__":
    main()
