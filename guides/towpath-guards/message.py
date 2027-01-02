#!/usr/bin/env python3
"""Sends a message into the conversation of a thread, with what has one right answer put in by this program.

  message.py <plan|result|again|questions|news> --thread <name> [--kind <name>] [--plan <path>] [--file <path>] [--show] <text file>
  message.py questions --new <subject> [--show] <text file>

  plan        the plan is ready: plan.md goes along with Approve on it
  result      the work is ready: the documents of its review go along, and the one place for the yes
  again       something changed after they saw it: the same for the new version, with the documents that were written for it
  questions   questions, each in a block `:::question`
  news        anything else that they should know

The text is yours, and what has one right answer is the program's: the files, the version, the button or Approve, and the
conversation. It refuses a text that lacks something, and says what to do. --show prints the message and sends nothing.
--file, as often as you like, sends one more file along, such as a picture. --plan, with `plan`, names the file that gets
Approve in place of plan.md, such as an OpenSpec change. --kind is the kind of work that this is, where the settings list some
and plan.md does not name it.

--new is for questions that belong to no thread, such as those of Setup. They begin a conversation with that subject.

A part of a large work and its main thread use the same command. A yes to a part brings nothing out, so there is no button.
Where a part asks through the main agent, its text goes there, with the command that sends it. In the main thread, `result`
is about the whole, and has the button of `parts.py button`. A part that decides by itself asks only what `ask` in its
settings names, and its question begins with that name, such as `security: ...`.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import archive  # noqa: E402
import forgejo  # noqa: E402
import real_lines  # noqa: E402
import repo  # noqa: E402
from repo import Stop  # noqa: E402

KINDS = ("plan", "result", "again", "questions", "news")
LIMIT = 300   # words, without the questions and what the program adds
PATTERN = """A question has this form, with one decision in it:

:::question
<the question>

<what happens today, and what the answer changes>

- [ ] <a few words> — <what it leads to>
- [ ] <a few words> — <what it leads to>

Recommended: <the few words of one choice, and nothing more>
Why: <the reason>
:::"""
CARD = re.compile(r"\b(?:repo|parts)\.py['\"]? (?:--thread (?:'[^'\n]*'|\S+) )?allow ")   # the card for a looser setting is printed by a program, and sent as it is
BLOCK = re.compile(r"^:::([\w-]+)[^\n]*\n(.*?)^:::[ \t]*$", re.S | re.M)


# ---- the text

def choices(text):
    """The labels of a question: what stands before the dash"""
    return [re.split(r" [—–-] ", c, maxsplit=1)[0].strip() for c in re.findall(r"^- \[ \] +(.+?)[ \t]*$", text, re.M)]


def recommends(kind, words, labels):
    """Whether the words are those of a choice, or of several where several can be picked"""
    if words in labels or kind != "question-multi":
        return words in labels
    for label in sorted(labels, key=len, reverse=True):
        words = words.replace(label, "\0")
    return "\0" in words and not re.sub(r"\0|,|;|&|\band\b|\s", "", words)


def check_question(kind, text):
    asks = next((row.strip() for row in text.splitlines() if row.strip()), "")
    where = f"the question \"{asks[:60]}\""
    labels = choices(text)
    if kind == "question-text" or sorted(labels) == sorted(archive.CARD):   # one wants words in answer, the other is the card of the end
        return
    wanted, wrong = re.search(r"^Recommended:[ \t]*(\S.*)$", text, re.M), []
    if len(labels) < 2:
        wrong.append("has fewer than two choices")
    if not wanted:
        wrong.append("has no line `Recommended: <one of the choices>`")
    elif labels and not recommends(kind, wanted[1].strip(), labels):
        wrong.append(f"recommends \"{wanted[1].strip()}\", and no choice has these words. Copy the words of a choice up to its dash: {' / '.join(labels)}")
    if not re.search(r"^Why:[ \t]*\S", text, re.M):
        wrong.append("does not say the reason for what you recommend, in a line `Why:`")
    if wrong:   # all at once and with the pattern: a small model else repairs one and sends the next
        raise Stop(f"{where} {'. It '.join(wrong)}\n\n{PATTERN}")


def check(kind, text):
    """Raises Stop when the text cannot go out. Gives back its questions"""
    blocks = BLOCK.findall(text)
    if len(re.findall(r"^:::[\w-]", text, re.M)) != len(blocks):
        raise Stop("a block that begins with `:::` has no end. It ends with a line `:::`")
    for name, inside in blocks:
        if name == "run" and not CARD.search(inside):
            raise Stop("a button `:::run` stands in your text. Take it out: this program adds the button, with the right version. For anything that the person has to do by hand, write `:::action`")
    asked = [(name, inside) for name, inside in blocks if name.startswith("question")]
    for name, inside in asked:
        check_question(name, inside)
    if any(name == "run" for name, _ in blocks) and (kind in ("plan", "result", "again") or asked):
        raise Stop("the card for a looser setting stands beside another place for an answer. Then they would answer one and miss the other. Send the card alone first, with `news`")
    if kind in ("result", "again") and asked:
        raise Stop("a question stands beside the yes to the result, and then nobody knows what their answer means. Send it alone first, with `questions`, and send the result when it is settled. The card of the end comes after their yes")
    if kind == "plan" and asked:
        raise Stop("a question stands beside Approve on the plan, and then nobody knows what their yes means. Send it alone first, with `questions`, and send the plan when it is settled")
    words, most = len(BLOCK.sub("", text).split()), 200 if kind == "again" else LIMIT
    if kind != "questions" and words > most:
        raise Stop(f"the text has {words} words, and {most} are the most{' where only what changed since is said' if kind == 'again' else ''}. Leave out the least important, or put it into a file of the thread and name it")
    if kind == "questions" and not asked:
        raise Stop("there is no question in the text. Write each one in a block `:::question`, or send the text as `news`")
    return asked


# ---- the thread

class Talk:
    """The journal of a thread: its name, its pull requests and its conversation"""

    def __init__(self, thread):
        self.thread, self.file = thread, thread.at / "journal.md"
        try:
            self.text = self.file.read_text()
        except OSError as e:
            raise Stop(f"{self.file} cannot be read: {e.strerror}") from e
        self.head = self.text.split("\n## ", 1)[0]
        self.name = self.field("Name")
        self.part, self.main = None, None   # the number of the part, and the folder of its main thread
        beside = thread.at / "part-of.md"   # of a thread that was there before it became a part. What it says counts
        for text in [beside.read_text() if beside.exists() else "", self.head]:
            if not self.part and (found := re.search(r"\*\*Part of:\*\*[ \t]*part (\d+) of the main thread `?(/[^`\n]*?)`?(?:\. |\.?$)", text, re.M)):
                self.part, self.main = int(found[1]), Path(found[2])
        named = [re.search(r"\*\*Messages:\*\*[^\n]*?\b(msg_\w+)", text) for text in ([beside.read_text()] if beside.exists() else []) + [self.head]]
        self.id = next((found[1] for found in named if found), None)
        if self.part and not self.id:
            self.id = Talk(repo.Thread(".", str(self.main))).id
            if not self.id:
                raise Stop(f"the head of {self.main}/journal.md names no conversation, and the parts ask there")
        branch = [re.search(r"\*\*Branch:\*\*[ \t]*`?([^\s`,·]+)", text) for text in ([beside.read_text()] if beside.exists() else []) + [self.head]]
        self.branch = next((found[1] for found in branch if found and found[1] != "none"), None)
        kept = thread.at / "parts.json"
        self.leads = kept.exists() and bool(json.loads(kept.read_text()).get("parts"))

    def field(self, name):
        found = re.search(rf"\*\*{name}:\*\*[ \t]*(.*?)(?= · \*\*|$)", self.head, re.M)
        return found and found[1].strip()

    def version(self, folder):
        """The commit of the branch of this thread. The folder where this runs can have another one checked out"""
        if not self.branch:
            raise Stop(f"the head of {self.file} names no branch, so nobody knows which version would go out. Write it as `**Branch:** <its name>`")
        code, found = repo.run(["git", "rev-parse", "--quiet", "--verify", f"refs/heads/{self.branch}^{{commit}}"], folder, good=(0, 1, 128))
        if code:
            raise Stop(f"the head of {self.file} names the branch {self.branch}, and there is none in {Path(folder).resolve()}")
        return found

    def sent(self):
        """What this program wrote down: [the kind, the message, whether it asks for a yes that is no button]"""
        return [(kind, message, "Their answer: " in rest) for kind, message, rest in re.findall(r"^\*\*Sent [^\n]*?:\*\* `(\w+)`, (msg_\w+)([^\n]*)", self.text, re.M)]

    def seen(self):
        """The version of the last result that they got"""
        found = re.findall(r"^\*\*Sent [^\n]*?:\*\* `(?:result|again)`, msg_\w+, version `(\w+)`", self.text, re.M)
        return found[-1] if found else None

    def waits(self, message, asked):
        """Says in the line `Next` what this thread waits for, so that a new session can start from it. What stood there comes after the answer"""
        text, own = self.file.read_text(), r"Wait for their answer to msg_\w+(?: \([^)]*\))?\. Then: "
        text = re.sub(r"(?m)^(\*\*Next:\*\*)[ \t]*(.*)$", lambda m: f"{m[1]} Wait for their answer to {message} ({asked}). Then: {re.sub(own, '', m[2])}", text, count=1)
        repo.replace(self.file, text)

    def note(self, kind, message, conversation, versions, yes):
        """Writes down what went out. Programs look for the last line of a thread that is closed, so that one stays the last"""
        line = f"**Sent {time.strftime('%Y-%m-%d %H:%M')}:** `{kind}`, {message}" + (f", version {' and '.join(f'`{v}`' for v in versions)}" if versions else "") + (f". Their answer: {yes}" if yes else "")
        text = self.file.read_text()   # as it is now: somebody can have written into it while the server and the Inbox were asked
        if not self.id:
            to = f"**Messages:** Plannotator Inbox, {conversation}"
            text, done = re.subn(r"\*\*Messages:\*\*[^\n]*?(?= · \*\*|$)", lambda _: to, text, count=1, flags=re.M)
            if not done:
                text = re.sub(r"\A(#[^\n]*\n)", lambda m: f"{m[1]}\n{to}\n", text, count=1) if text.startswith("#") else f"{to}\n\n{text}"
        text = text.rstrip("\n")
        body, _, last = text.rpartition("\n")
        text = f"{body.rstrip()}\n\n{line}\n\n{last}\n" if re.search(r"\bthe thread is closed\b", last, re.I) else f"{text}\n\n{line}\n"
        repo.replace(self.file, text)


# ---- the result

def documents(thread):
    """Those of the review, Risks first, each with the versions that it names"""
    out = []
    for kind in real_lines.KINDS:
        found = [f for f in sorted((thread.at / "review").glob(f"{kind} - *.md")) if not f.name.endswith(".draft.md")]
        if len(found) > 1:
            raise Stop(f"there are {len(found)} documents that begin with \"{kind}\" in {thread.at / 'review'}: {', '.join(f.name for f in found)}. Keep the one of this change, under the name that it had in the first round")
        for file in found:
            last = file.read_text().rstrip().rpartition("\n")[2]
            versions = re.findall(r"`([0-9a-f]{7,40})`", last) if last.startswith(real_lines.VERSION) else []
            if not versions or not real_lines.as_written(file):
                raise Stop(f"{file.name} is not as real_lines.py wrote it. Put what you want to change into the draft, and let that program make the document again")
            out.append((kind, file, versions))
    return out


class Pull:
    """A pull request of the thread, as its server has it now"""

    def __init__(self, named, folder):
        found = re.search(r"([\w.:-]+/)?([\w.-]+/[\w.-]+)(?:#|/pulls?/)(\d+)$", named)
        self.number, self.own = re.search(r"\d+$", named)[0], repo.repo_of(folder)
        where = found and (found[1] or "") + found[2]
        self.where = self.own if not where or where.removeprefix("github.com/") == self.own.removeprefix("github.com/") else where
        self.mine = self.where == self.own
        said = json.loads(self.ask(folder, "pr", "view", self.number, "--json", "state,isDraft,title,headRefOid,headRefName,baseRefName"))
        self.version, self.branch, self.main, self.title = said["headRefOid"], said["headRefName"], said["baseRefName"], said["title"]
        name = f"pull request {self.number}"
        if said["state"] != "OPEN":
            raise Stop(f"{name} is not open, it is {said['state'].lower()}. Look at the number in the head of the journal. When your work is out already, its summary goes as `news`")
        if said["isDraft"]:
            raise Stop(f"{name} is a draft, and a draft cannot be merged. Give it the summary as its text, then run `{' '.join(repo.program(self.where))} pr ready {self.number}`")
        if self.mine:
            self.is_here_too(folder, name)

    def ask(self, folder, *words):
        return repo.gh(folder, *words) if self.mine else repo.ask_server(self.where, [*words, "-R", self.where], folder)

    def is_here_too(self, folder, name):
        """What stands on this computer is what was pushed"""
        code, here = repo.run(["git", "rev-parse", "--quiet", "--verify", f"refs/heads/{self.branch}"], folder, good=(0, 1))
        if code or here == self.version:
            return
        if not repo.is_here(folder, self.version) or not repo.contains(folder, here, self.version):
            raise Stop(f"somebody else pushed to the branch {self.branch}: {name} has the version {self.version[:12]}, and here it is {here[:12]}. Fetch it, look at what is new, and check the work again")
        raise Stop(f"the version {here[:12]} was not pushed, and {name} still has {self.version[:12]}. Push the branch {self.branch}, then run this again")

    def merge(self, folder):
        field = ["repo", "view", self.where, "--json", "viewerDefaultMergeMethod"]
        how = json.loads(repo.gh_repo(folder, "viewerDefaultMergeMethod") if self.mine else repo.ask_server(self.where, field, folder))["viewerDefaultMergeMethod"].lower()
        return " ".join([*repo.program(self.where), "pr", "merge", self.number, "-R", self.where, f"--{how}", "--match-head-commit", self.version])


def button(says, command):
    return f":::run\n{says}\n\n```sh\n{command}\n```\n:::"


def the_whole(talk):
    """Of a main thread: the versions that were checked together, the button for what the person ships, and whether the agent ships some"""
    import parts   # noqa: PLC0415  only here, because it takes the lock of the list
    thread = parts.Thread(str(talk.thread.at))
    thread.only_main()
    with contextlib.redirect_stdout(io.StringIO()) as said:
        left = parts.bring_out(thread, ship=False)
    if not left or not left.button and not left.agent:
        raise Stop("nothing is left to bring out. " + said.getvalue().strip())
    top = Path(thread.project).expanduser().resolve() / ".towpath" / thread.folder.name / "whole"
    laid = [repo.git(at, "rev-parse", "HEAD") for at in sorted(top.glob("*")) if (at / ".git").exists()]
    act = left.button and button(f"Bring out part {parts.said(left.person)}\nAs they were checked together. It stops at the first one that is refused.", left.button)
    return list(left.versions.values()), laid, act, left.agent


NOTHING = "nothing to bring out"


def titles_of(folder, version):
    """The titles of the commits that would go out. None where the version or the main branch is not on this computer"""
    now = repo.server(folder, repo.the_remote(folder))[1]
    return repo.git(folder, "log", "--format=%s", f"{now}..{version}").splitlines() if repo.is_here(folder, now) and repo.is_here(folder, version) else []


def last_act(talk, values, folder):
    """The versions that would go out, the button that brings them out, and the titles of this work. No button when nothing goes out: no git, no server, or the journal says so"""
    back = "The way back is one more commit that undoes it."
    inside = repo.in_git(folder)
    remote, named = inside and repo.the_remote(folder), archive.pulls_of(talk.head)
    if not named and (not remote or (talk.field("Pull request") or "").strip("`").lower().startswith(NOTHING)):
        return [talk.version(folder)] if inside and talk.branch else [], "", []
    if values["ship.way"] == "push":
        version, (main, now) = talk.version(folder), repo.server(folder, remote)
        if repo.is_here(folder, now) and repo.contains(folder, now, version):
            raise Stop(f"the version {version[:12]} of the branch {talk.branch} is on the branch {main} of the server already, so there is nothing to push. Look at the branch in the head of the journal, and at whether all is committed. When your work is out already, its summary goes as `news`")
        return [version], button(f"Push {talk.name or 'this work'} to the branch {main}\nVersion {version[:12]}. {back}", f"env -u GIT_CONFIG_COUNT git push {remote} {version}:{main}"), titles_of(folder, version)
    if not named:
        raise Stop(f"the head of {talk.file} names no pull request, or something that is not clear. Write it as `**Pull request:** <its number>`, and on a Forgejo its whole address. When this work changed nothing in git, write `**Pull request:** {NOTHING}`")
    pulls = [Pull(name, folder) for name in named]
    if talk.branch and (own := [p for p in pulls if p.mine]) and talk.branch not in [p.branch for p in own]:
        raise Stop(f"the head of {talk.file} names the branch {talk.branch}, and pull request {own[0].number} is that of the branch {own[0].branch}. Look at which of the two is wrong")
    into = " and ".join(dict.fromkeys(p.main for p in pulls))
    what = " and ".join(f"pull request {p.number}" + ("" if p.mine else f" of {p.where}") for p in pulls)
    return [p.version for p in pulls], button(f"Merge {what} into the branch {into}\n{' and '.join('Version ' + p.version[:12] for p in pulls)}. {back}", " && \\\n".join(p.merge(folder) for p in pulls)), [t for p in pulls for t in [p.title, *(titles_of(folder, p.version) if p.mine else [])]]


ASK = """:::question
Bring it out?

{what}

- [ ] Bring it out
- [ ] Not yet

Recommended: Bring it out
Why: {why}
:::"""


RIGHT = """:::question
Is the result{of} right?

{what}

- [ ] It is right
- [ ] Not yet

Recommended: It is right
Why: it does what the plan says. What is known against it, and what was not checked, stands above.
:::"""


def main_of(folder):
    """The main branch of the server, as this computer knows it"""
    remote = repo.the_remote(folder)
    names = [f"refs/remotes/{remote}/{name}" for name in ("HEAD", "main", "master")] if remote else []
    return next((m for m in names if not repo.run(["git", "rev-parse", "--quiet", "--verify", m + "^{commit}"], folder, good=(0, 1, 128))[0]), None)


def only_main_came(folder, seen, version):
    """Whether the version is exactly what git makes of the one that they have seen and the main branch. Then this work has nothing new"""
    main = main_of(folder)
    if not main or not seen or not all(repo.is_here(folder, v) for v in (seen, version)):
        return False
    code, made = repo.run(["git", "merge-tree", "--write-tree", seen, real_lines.Repo(folder, main, version).base], folder, good=(0, 1, 128, 129))   # 1: a conflict. An older git does not know it
    return not code and made == repo.git(folder, "rev-parse", f"{version}^{{tree}}")


def looked(talk, versions, text, folder, seen):
    """Raises Stop when no second agent has seen what goes out, and the text does not say so"""
    if re.search(r"\bnobody else looked\b", text, re.I):
        return
    there = "\n".join(f.read_text(errors="replace") for f in (talk.thread.at / "evidence").glob("second-look*.md"))
    if missing := [v for v in versions if v[:7] not in there and not only_main_came(folder, seen, v)]:
        raise Stop(f"no report of a second agent names the version {missing[0][:12]}, which would go out. Start the second agent for it, as step 5 of the review form says, also for a small change, and keep its report as {talk.thread.at}/evidence/second-look.md, "
                   "with the version that it looked at. When `repo.py settings --phase ship` said that there is no second agent, write into your text: `Nobody else looked.`")


def old_entries(folder, version):
    """What this work changes in the decisions that the project had before, without new entries at the end: {(the file, the lines before, the lines now)}"""
    main, out = main_of(folder), set()
    if not main or not repo.is_here(folder, version):
        return out
    at = real_lines.Repo(folder, main, version)   # since this work left the main branch. What others brought there is none of its changes
    for f in repo.git(folder, "-c", "core.quotePath=false", "diff", "--name-only", "--no-renames", "--diff-filter=MD", at.base, version).splitlines():
        if re.search(r"(^|/)(adrs?|decisions?)/.*\.md$|(^|/)[^/]*decisions?[^/]*\.md$", f, re.I):
            old, new = at.lines(at.base, f), at.lines(version, f) or []
            out |= {(f, tuple(old[a - 1:a - 1 + n] if n else ()), tuple(new[b - 1:b - 1 + m] if m else ())) for a, n, b, m in at.hunks(f) if n or a < len(old)}
    return out


def result(kind, talk, values, folder, text):
    """What goes along with a result: the files, the one that gets Approve, what stands below the text, and the versions"""
    person, laid = values["ship.shipped_by"] == "person" and not talk.part, []
    if talk.leads:
        versions, laid, act, agent = the_whole(talk)
        person = not agent
    elif talk.part and values["ship.way"] == "push":   # nothing of it is pushed by this yes
        versions, act = [talk.version(folder)], ""
    else:
        versions, act, titles = last_act(talk, values, folder)
        person = bool(act) and (person or not talk.part and repo.releases(values, titles))   # a release stays with the person, also where the agent ships the rest
    which = f"Version {versions[0][:12]}" if versions else "The work"
    there = documents(talk.thread) if talk.leads or values["ship.review"] == "guided" else []
    fits = [d for d in there if all(any(v.startswith(own) for v in versions + laid) for own in d[2])]
    if kind == "result" and (old := [d for d in there if d not in fits]):
        raise Stop(f"{old[0][1].name} shows the code of {old[0][2][0]}, and {versions[0][:12] if versions else 'nothing'} would go out. Run real_lines.py again for this version. When line numbers moved, correct the draft first")
    if kind == "again":   # nobody reads a document twice because numbers moved
        fits = [d for d in fits if not real_lines.was_seen(d[1])]
    files = [str(file) for _, file, _ in fits]
    risks = next((str(file) for name, file, _ in fits if name == "Risks"), None)
    if kind == "result" and not risks and (act or talk.part) and not talk.leads and values["ship.review"] == "guided" and not re.search(r"\bno risks\b", text, re.I):
        raise Stop("no Risks document goes along, and your text does not say why. Write this line into it: `No Risks document: <why it cannot hurt, in a few words>. A second agent (<its model>) looked for a danger and found <none, or what it was, and that it is repaired>.` When there is no second agent, it ends with `Nobody else looked.` in place of that sentence. When the change could hurt, make the document, as the review form says")
    if values["ship.review"] == "guided" and (act or talk.part) and not talk.leads:
        looked(talk, versions, text, folder, talk.seen() if kind == "again" else None)
    if "decided" in values["ask"] and versions and not talk.leads and not re.search(r"\bdecision changed:", text, re.I) and (mine := old_entries(folder, versions[0]) - (old_entries(folder, talk.seen()) if kind == "again" and talk.seen() else set())):
        raise Stop(f"this work changes an entry that stood in {min(mine)[0]} before, and it is the person's. Look at each such change, and take the first line that fits:\n"
                   "- What stood there is still true in every case, and something new stands beside it: write into your text `Decision changed: <which entry, and what is new>. What stood there still holds.` An exception is not this, because then the old words are not true in every case.\n"
                   "- The person was asked about this entry, and said which one holds: write into your text `Decision changed: <which entry, and how>. You said so on <date>: \"<their words about it>\"`\n"
                   "- Else take the change of this entry back, send no result, and ask with `message.py questions` which one holds. Their idea, or their yes to the plan, is no answer to that: they may not know that the entry is there.")
    if person:
        older = "The button in the message before is for the old version. Please do not press it.\n\n" if kind == "again" else ""
        return files, None, older + act, versions
    if risks:
        return files, risks, "", versions
    if talk.part:
        return files, None, RIGHT.format(of=f" of part {talk.part}", what=f"It is version {versions[0][:12]}. Nothing goes out by your yes: all parts go out together, after a check of the whole."), versions
    if not act and not talk.leads:
        return files, None, RIGHT.format(of="", what=f"{which} is ready. Nothing goes out by your yes: the work stays where it is."), versions
    ask = ASK.format(what=f"{'The whole' if talk.leads else which} is ready, and I bring it out when you say so." + (" A button for the rest comes after that." if talk.leads and act else ""), why="it does what the plan says. What is known against it, and what was not checked, stands above.")
    return files, None, ask, versions


# ---- out it goes

def place(name):
    """The thread, and the folder of its work: where this runs when that is the project, else what the journal names"""
    thread = repo.Thread(".", name)
    if not thread.at.is_dir():
        others = [p for p in (repo.ROOT / "threads").glob(f"*/{thread.at.name}") if (p / "journal.md").exists()] if "/" not in name else []
        if len(others) != 1:
            raise Stop(f"there is no folder {thread.at}. --thread takes the name of the folder of the thread")
        thread = repo.Thread(".", str(others[0]))
    talk = Talk(thread)
    found = re.match(r"`?(/[^`·,\n]*)", talk.field("Project") or "")
    project = Path(found[1].strip()) if found else None
    if not project or not project.is_dir() or repo.main_folder(".") == repo.main_folder(project):
        return talk, "."
    return talk, str(project)


def send(fields):
    if not shutil.which("plannotator"):
        raise Stop("Plannotator is not on this computer, so nothing was sent to an Inbox. Run this again with --show, and write what it prints into the chat")
    try:
        said = repo.run(["plannotator", "inbox", "call", "send_message", json.dumps(fields)], Path.home(), timeout=120)[1]
    except Stop as e:
        if "supersedes" not in fields or "supersede" not in str(e):
            raise
        print("The place for a yes in your message before was not taken back, because they picked something there. When no answer to it has come, say in the next message that this one counts")   # a pick of theirs is never thrown away
        return send({k: v for k, v in fields.items() if k != "supersedes"} | {"idempotency_key": fields["idempotency_key"] + "-b"})
    try:
        said = json.loads(said)
        return said["message_id"], said["thread_id"]
    except (ValueError, KeyError, TypeError) as e:
        raise Stop(f"the Plannotator Inbox gave an answer that cannot be read: {said}") from e


def kind_of_work(talk, file, kind):
    """What plan.md says, where the repo lists kinds of work. Taking `default` in silence would give the work to the wrong one to review and ship"""
    others = [name for name in file.kinds if name != "default"]
    if not others or kind in ("questions", "news"):
        return "default"
    if (found := repo.kind_in_plan(talk.thread)) in file.kinds:
        return found
    if talk.leads:
        return "default"
    raise Stop(f"this repo lists kinds of work, and plan.md names none of them after `**Kind of work:**`. Say with --kind which one this is: {', '.join(file.kinds)}")


def by_part(talk, kind, again, asked, change):
    """For a part: what it tells the main agent, and whether the person hears it from the part itself"""
    import parts   # noqa: PLC0415  as above
    thread = parts.Thread(str(talk.main))
    itself = thread.questions(talk.part) == "parts"
    if not itself:
        talk.id = thread.inbox   # also in a work from before, where a part has a conversation that nobody reads then
    if thread.me == "main":   # the main agent sends it for the part
        return None, True
    if thread.me != str(talk.part):
        raise Stop(f"you are the agent of part {thread.me}, and this is the thread of part {talk.part}")
    first = next((row.strip() for row in asked[0][1].splitlines() if row.strip()), "") if asked else ""
    what = {"plan": "PLAN", "result": "RESULT", "again": "RESULT"}.get(kind) or first
    if kind == "news" and not asked:
        what = None
    how = parts.decides(thread, talk.part)
    if how and not change:   # an OpenSpec change that the person wants to approve goes to them all the same
        may = list(dict.fromkeys([*parts.own_way(thread, talk.part)[0]["ask"], *(["decided"] if how == "design" else [])]))
        if kind in ("plan", "result", "again"):
            raise Stop("you decide by yourself, so nobody is asked about a plan or a result. " + ("Say PLANNED: <path of plan.md> to the main agent" if kind == "plan" else "Note the version as verified, and say READY to the main agent"))
        if what and not re.match(rf"({'|'.join(may) or '$^'})\b", what):
            raise Stop(f"you decide by yourself, and the person hears only critical decisions. When it is one, the question begins with its name, such as `security: ...`: {', '.join(may) or 'there is none'}. Else decide it, and name it in reports/summary.md")
    if not itself:
        what = f"{what or 'news for the person'}. Look at the text, then send it with {again}"
    return (lambda: parts.tell(thread, "main", f"ASK: {what}")) if what else None, itself


def ask_alone(subject, text, show):
    """Questions that belong to no thread, in a conversation of their own"""
    if not subject:
        raise Stop("--new needs the words that the conversation begins with")
    here = Path.cwd()
    fields = {"subject": subject, "body": text + "\n", "project_path": str(repo.main_folder(here) if repo.in_git(here) else here)}
    if show:
        print(f"Not sent, only shown. Conversation: a new one, {subject}\n\n{text}")
        return
    key = hashlib.sha256(json.dumps(fields).encode()).hexdigest()[:32]   # the same message after an answer that got lost is one message
    message, _ = send(fields | {"idempotency_key": f"towpath-{key}"})
    print(f"Sent: {message}. End your turn. Their reply starts the next one.")


def main(words):
    named, rest, more, show, words = {}, [], [], False, list(words)
    while words:
        word = words.pop(0)
        name, is_there, value = word.partition("=")
        if word == "--show":
            show = True
        elif name in ("--thread", "--kind", "--plan", "--file", "--new"):
            if not is_there and not words:
                raise Stop(f"{name} needs a value")
            value = value if is_there else words.pop(0)
            if name == "--file":
                more.append(Path(value).resolve())
            else:
                named[name] = value
        else:
            rest.append(word)
    alone = set(named) == {"--new"} and not more and rest[:1] == ["questions"]
    if len(rest) != 2 or not alone and ("--thread" not in named or "--new" in named) or rest[0] not in KINDS or "--plan" in named and rest[0] != "plan":
        sys.exit(__doc__)
    kind, file = rest
    try:
        text = Path(file).read_text().strip()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop(f"{file} cannot be read: {e}") from e
    if not text:
        raise Stop(f"{file} is empty")
    other = Path(named["--plan"]).resolve() if "--plan" in named else None
    if gone := [f for f in [*more, *([other] if other else [])] if not f.is_file()]:
        raise Stop(f"{gone[0]} is not a file")
    asked = check(kind, text)
    if alone:
        return ask_alone(named["--new"].strip(), text, show)
    talk, folder = place(named["--thread"])
    work = named.get("--kind") or kind_of_work(talk, repo.read(folder, "default")[0], kind)
    _, base, _ = repo.read(folder, work)
    values = talk.thread.over(base, work)[0]
    files, approve, below, versions = [], None, "", []
    if kind == "plan":
        plan = other or talk.thread.at / "plan.md"
        if not plan.exists():
            raise Stop(f"there is no {plan}")
        change = other and values["build.openspec"] == "approve"   # the person wants to say yes to each, however far the agent goes by itself
        files, approve = [str(plan)], str(plan) if values["autonomy"] != "full" or talk.part or change else None   # at `full` nobody waits for a yes, but for the plan of a part
    elif kind in ("result", "again"):
        files, approve, below, versions = result(kind, talk, values, folder, text)
    files += [str(f) for f in more if str(f) not in files]
    if not talk.id and not talk.name:
        raise Stop(f"the head of {talk.file} has no `**Name:**`, and the conversation begins with it")

    tell, itself = None, True
    if talk.part:
        if not re.match(rf"\W*Part {talk.part}\b", text):
            text = f"**Part {talk.part}:**" + ("\n\n" if text.startswith(":::") else " ") + text   # a block begins a line
        again = shlex.join([os.path.realpath(__file__), kind, "--thread", str(talk.thread.at), *(["--plan", str(other)] if other else []), *(w for f in more for w in ("--file", str(f))), *(["--kind", work] if "--kind" in named else []), str(Path(file).resolve())])
        tell, itself = by_part(talk, kind, again, asked, kind == "plan" and change)
    body = f"{text}\n\n{below}".strip() + "\n"
    fields = {"body": body} | ({"reply_to": talk.id} if talk.id else {"subject": talk.name, "project_path": str(repo.main_folder(folder))}) | ({"attachments": files} if files else {}) | ({"approval": approve} if approve else {})
    before = talk.sent()
    if kind in ("result", "again") and (old := [(message, yes) for what, message, yes in before if what in ("result", "again")]) and old[-1][1]:
        fields["supersedes"] = [old[-1][0]]   # one place for the yes: the one for the version before goes
    hand = re.search(r"^:::(run|action)\b", text, re.M)
    yes = f"Approve on {Path(approve).name}" if approve else "the button" if ":::run" in below or hand and hand[1] == "run" else "a question" if asked or below else "what they do by hand" if hand else "none, it asks for nothing"
    if show:
        print(f"Not sent, only shown. Kind: {kind}. Conversation: {talk.id or 'a new one, ' + talk.name}\nFiles: {', '.join(files) or 'none'}\nThe place for their answer: {yes}\n\n{body}")
        return
    if not itself:
        tell()
        print("The person did not get it yet: you ask through the main agent, and it has the command that sends this. Their answer comes back through it. Write into the journal what you wait for, and end your turn.")
        return
    # The same message after an answer that got lost is one message. After something else went out it is a new one, such as the card of the end
    key = hashlib.sha256(json.dumps([str(talk.thread.at), fields, [hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files], versions, [message for _, message, _ in before[-1:]]]).encode()).hexdigest()[:32]
    message, conversation = send(fields | {"idempotency_key": f"towpath-{key}"})
    if f"{message}" not in talk.text:
        talk.note(kind, message, conversation, versions, yes if approve or asked or ":::question" in below else "")
    if not yes.startswith("none"):
        talk.waits(message, {"plan": "the plan", "result": "the result", "again": "the new version"}.get(kind, "a question"))
    if kind in ("result", "again"):
        real_lines.note_seen([Path(f) for f in files])
    print(f"Sent: {message}. Files: {', '.join(Path(f).name for f in files) or 'none'}. The place for their answer: {yes}")
    if kind == "again" and (left := [file.name for _, file, _ in documents(talk.thread) if str(file) not in files]):
        print(f"Not sent along, because they show the version before, or the same as they have seen: {', '.join(left)}. That is right when there is no new danger and the code in them is still the same")
    try:
        if tell:
            tell()
    except (Stop, subprocess.TimeoutExpired) as e:
        print(f"The person has it. But the main agent does not know that you wait: {e}. Say it again with parts.py tell main")
    print("It asks for nothing, so go on." if yes.startswith("none") else "The line `**Next:**` at the top of the journal says that you wait for it, and after `Then:` what comes next: correct that part when the work has gone on. Do what hangs on no answer, and end your turn. Their reply starts the next one." if hand or kind == "questions"
          else "The line `**Next:**` at the top of the journal says that you wait for it. End your turn. Their reply starts the next one.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(f"Nothing was sent: {e}")
    except forgejo.Wrong as e:
        sys.exit(f"Nothing was sent: {e}")
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time. Run this again: a message that went out already is not sent twice")
