#!/usr/bin/env python3
"""Sends a message into the conversation of a thread, with what has one right answer put in by this program.

  message.py <plan|result|again|questions|news> --thread <name> [--kind <name>] [--file <path>] [--show] <text file>

  plan        the plan is ready: plan.md goes along with Approve on it
  result      the work is ready: the documents of its review go along, and the one place for the yes
  again       something changed after they saw it: the same for the new version, with the documents that were written for it
  questions   questions, each in a block `:::question`
  news        anything else that they should know

The text is yours, and what has one right answer is the program's: the files, the version, the button or Approve, and the
conversation. It refuses a text that lacks something, and says what to do. --show prints the message and sends nothing.
--file, as often as you like, sends one more file along, such as a picture. With `plan` the first one that is a text in
Markdown takes the place of plan.md. --kind is the kind of work that this is, where the settings list some.
"""
import hashlib
import json
import os
import re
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
BLOCK = re.compile(r"^:::([\w-]+)[^\n]*\n(.*?)^:::[ \t]*$", re.S | re.M)


# ---- the text

def choices(text):
    """The labels of a question: what stands before the dash"""
    return [re.split(r" [—–-] ", c, maxsplit=1)[0].strip() for c in re.findall(r"^- \[ \] +(.+?)[ \t]*$", text, re.M)]


def check_question(kind, text):
    asks = next((row.strip() for row in text.splitlines() if row.strip()), "")
    where = f"the question \"{asks[:60]}\""
    labels = choices(text)
    if kind == "question-text" or sorted(labels) == sorted(archive.CARD):   # one wants words in answer, the other is the card of the end
        return
    if len(labels) < 2:
        raise Stop(f"{where} has fewer than two choices. Write each one as `- [ ] <a few words> — <what it leads to>`")
    wanted = re.search(r"^Recommended:[ \t]*(\S.*)$", text, re.M)
    if not wanted:
        raise Stop(f"{where} has no line `Recommended: <one of the choices>`")
    if wanted[1].strip() not in labels:
        raise Stop(f"{where} recommends \"{wanted[1].strip()}\", and no choice has these words. Copy the words of a choice up to its dash: {' / '.join(labels)}")
    if not re.search(r"^Why:[ \t]*\S", text, re.M):
        raise Stop(f"{where} does not say the reason for what you recommend. Add a line `Why: <the reason>`")


def check(kind, text):
    """Raises Stop when the text cannot go out. Gives back its questions"""
    blocks = BLOCK.findall(text)
    if len(re.findall(r"^:::[\w-]", text, re.M)) != len(blocks):
        raise Stop("a block that begins with `:::` has no end. It ends with a line `:::`")
    for name, inside in blocks:
        if name == "run" and not re.search(r"repo\.py allow ", inside):   # the card for a looser setting is printed by a program, and sent as it is
            raise Stop("a button `:::run` stands in your text. Take it out: this program adds the button, with the right version. For anything that the person has to do by hand, write `:::action`")
    asked = [(name, inside) for name, inside in blocks if name.startswith("question")]
    for name, inside in asked:
        check_question(name, inside)
    words = len(BLOCK.sub("", text).split())
    if kind != "questions" and words > LIMIT:
        raise Stop(f"the text has {words} words, and {LIMIT} are the most. Leave out the least important, or put it into a file of the thread and name it")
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
        found = re.search(r"\bmsg_\w+", self.field("Messages") or "")
        self.id = found and found[0]

    def field(self, name):
        found = re.search(rf"\*\*{name}:\*\*[ \t]*(.*?)(?= · \*\*|$)", self.head, re.M)
        return found and found[1].strip()

    def note(self, kind, message, conversation, version):
        """Writes down what went out. Programs look for the last line of a thread that is closed, so that one stays the last"""
        line = f"**Sent {time.strftime('%Y-%m-%d %H:%M')}:** `{kind}`, {message}" + (f", version `{version}`" if version else "")
        text = self.text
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
            if not versions:
                raise Stop(f"{file.name} does not name its version, so real_lines.py did not write it. Write a draft, and let that program make the document")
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
        said = json.loads(self.ask(folder, "pr", "view", self.number, "--json", "state,isDraft,headRefOid,headRefName,baseRefName"))
        self.version, self.branch, self.main = said["headRefOid"], said["headRefName"], said["baseRefName"]
        name = f"pull request {self.number}"
        if said["state"] != "OPEN":
            raise Stop(f"{name} is not open, it is {said['state'].lower()}. Look at the number in the head of the journal")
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


def last_act(talk, values, folder):
    """The versions that would go out, and the button that brings them out"""
    back = "The way back is one more commit that undoes it."
    if values["ship.way"] == "push":
        remote = repo.the_remote(folder)
        if not remote:
            raise Stop("this repo has no server to push to")
        version, main = repo.git(folder, "rev-parse", "HEAD"), repo.server(folder, remote)[0]
        return [version], button(f"Push {talk.name or 'this work'} to the branch {main}\nVersion {version[:12]}. {back}", f"env -u GIT_CONFIG_COUNT git push {remote} {version}:{main}")
    named = archive.pulls_of(talk.head)
    if not named:
        raise Stop(f"the head of {talk.file} names no pull request, or something that is not clear. Write it as `**Pull request:** <its number>`, and on a Forgejo its whole address")
    pulls = [Pull(name, folder) for name in named]
    what = " and ".join(f"pull request {p.number}" + ("" if p.mine else f" of {p.where}") for p in pulls)
    return [p.version for p in pulls], button(f"Merge {what} into the main branch\n{' and '.join('Version ' + p.version[:12] for p in pulls)}. {back}", " && \\\n".join(p.merge(folder) for p in pulls))


ASK = """:::question
Bring it out?

{what}

- [ ] Bring it out
- [ ] Not yet

Recommended: Bring it out
Why: {why}
:::"""


def result(kind, talk, values, folder, asked):
    """What goes along with a result: the files, the one that gets Approve, what stands below the text, and the version"""
    versions, act = last_act(talk, values, folder)
    there = documents(talk.thread) if values["ship.review"] == "guided" else []
    fits = [d for d in there if all(any(v.startswith(own) for v in versions) for own in d[2])]
    if kind == "result" and (old := [d for d in there if d not in fits]):
        raise Stop(f"{old[0][1].name} shows the code of {old[0][2][0]}, and {versions[0][:12]} would go out. Run real_lines.py again for this version. When line numbers moved, correct the draft first")
    files = [str(file) for _, file, _ in fits]
    risks = next((str(file) for name, file, _ in fits if name == "Risks"), None)
    person = values["ship.shipped_by"] == "person"
    if asked and (person or risks):
        raise Stop("a question stands beside the yes to the result, and then nobody knows what their answer means. Send it alone first, with `questions`, and send the result when it is settled")
    if person:
        return files, None, act, versions
    if risks:
        return files, risks, "", versions
    ask = ASK.format(what=f"Version {versions[0][:12]} is ready, and I bring it out when you say so.", why="nothing that is known speaks against it. What is not checked stands above.")
    return files, None, "" if asked else ask, versions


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
        raise Stop("Plannotator is not on this computer, so nothing was sent to an Inbox. Write the message in the chat, as `--show` prints it")
    said = repo.run(["plannotator", "inbox", "call", "send_message", json.dumps(fields)], Path.home(), timeout=120)[1]
    try:
        said = json.loads(said)
        return said["message_id"], said["thread_id"]
    except (ValueError, KeyError, TypeError) as e:
        raise Stop(f"the Plannotator Inbox gave an answer that cannot be read: {said}") from e


def main(words):
    named, rest, more, show, words = {}, [], [], False, list(words)
    while words:
        word = words.pop(0)
        name, is_there, value = word.partition("=")
        if word == "--show":
            show = True
        elif name in ("--thread", "--kind", "--file"):
            if not is_there and not words:
                raise Stop(f"{name} needs a value")
            value = value if is_there else words.pop(0)
            if name == "--file":
                more.append(Path(value).resolve())
            else:
                named[name] = value
        else:
            rest.append(word)
    if len(rest) != 2 or "--thread" not in named or rest[0] not in KINDS:
        sys.exit(__doc__)
    kind, file = rest
    try:
        text = Path(file).read_text().strip()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop(f"{file} cannot be read: {e}") from e
    if not text:
        raise Stop(f"{file} is empty")
    if gone := [f for f in more if not f.is_file()]:
        raise Stop(f"{gone[0]} is not a file")
    asked = check(kind, text)
    talk, folder = place(named["--thread"])
    work = named.get("--kind", "default")
    _, base, _ = repo.read(folder, work)
    values = talk.thread.over(base, work)[0]
    files, approve, below, versions = [], None, "", []
    if kind == "plan":
        plan = next((f for f in more if f.suffix == ".md"), talk.thread.at / "plan.md")
        if not plan.exists():
            raise Stop(f"there is no {plan}")
        files, approve = [str(plan)], str(plan) if values["autonomy"] != "full" else None   # there nobody waits for a yes
    elif kind in ("result", "again"):
        files, approve, below, versions = result(kind, talk, values, folder, asked)
    files += [str(f) for f in more if str(f) not in files]
    if not talk.id and not talk.name:
        raise Stop(f"the head of {talk.file} has no `**Name:**`, and the conversation begins with it")

    body = f"{text}\n\n{below}".strip() + "\n"
    fields = {"body": body} | ({"reply_to": talk.id} if talk.id else {"subject": talk.name, "project_path": str(repo.main_folder(folder))}) | ({"attachments": files} if files else {}) | ({"approval": approve} if approve else {})
    yes = f"Approve on {Path(approve).name}" if approve else "the button" if ":::run" in below else "a question" if asked or below else "none, it asks for nothing"
    if show:
        print(f"Not sent, only shown. Kind: {kind}. Conversation: {talk.id or 'a new one, ' + talk.name}\nFiles: {', '.join(files) or 'none'}\nThe place for their answer: {yes}\n\n{body}")
        return
    # The same message twice, as after an answer that got lost, is one message.
    key = hashlib.sha256(json.dumps([str(talk.thread.at), fields, [hashlib.sha256(Path(f).read_bytes()).hexdigest() for f in files], versions]).encode()).hexdigest()[:32]
    message, conversation = send(fields | {"idempotency_key": f"towpath-{key}"})
    if f"{message}" not in talk.text:
        talk.note(kind, message, conversation, versions[0] if versions else None)
    print(f"Sent: {message}. Files: {', '.join(Path(f).name for f in files) or 'none'}. The place for their answer: {yes}")
    print("Now write into the journal what you wait for, in the line `**Next:**`, and end your turn. Their reply starts the next one." if yes != "none, it asks for nothing" else "It asks for nothing, so go on.")


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(f"Nothing was sent: {e}")
    except forgejo.Wrong as e:
        sys.exit(f"Nothing was sent: {e}")
    except subprocess.TimeoutExpired as e:
        sys.exit(f"{e.cmd[0]} {e.cmd[1]} gave no answer in time. Run this again: a message that went out already is not sent twice")
