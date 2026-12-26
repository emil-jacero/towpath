#!/usr/bin/env python3
"""Stops what git cannot check: a merge or a release on GitHub, a push that goes round git's own check (pre-push.py), and
the press that lets a thread go further than its repo, which is the person's.

Claude Code calls it before a command runs (PreToolUse), only in a session in which a guide of Towpath was opened. The
guide brings it in, and it notes that session in ~/.towpath/sessions. From then on the settings of Claude Code call it too
(installer/settings), also in helpers and after a resume, and git asks pre-push.py before each push of the session.
It reads the text of the command. So it catches the usual ways, and stops a call of GitHub whose act it cannot see.
"""
import contextlib
import json
import os
import re
import subprocess
import sys
import time

BEFORE = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "nice", "stdbuf", "xargs", "if", "then", "else", "elif", "do", "while", "until", "!", "{"}
RUNS_TEXT = r"(?:^|[\s;&|(])(?:[^\s;&|(]*/)?(?:(?:ba|z|da|k|fi)?sh|eval|xargs|su|ssh|parallel|watch|tmux|screen|env\s+-S|script\s+-\S+|(?:python3?|node|perl|ruby)\s+-[ce])(?=[\s;&|)]|$)"
CALLS_WEB = {"curl", "wget", "http", "https", "xh"}
ELSEWHERE = {"sudo", "doas", "su", "runuser", "pkexec", "ssh", "docker", "podman", "distrobox", "toolbox", "flatpak-spawn", "nsenter", "systemd-run", "chroot", "jj", "tmux", "screen", "at", "batch", "crontab"}
FEEDS = r"\|\s*(?:{0})\b|(?:^|[\n;&|])\s*(?:{0})\b[^\n;&|]*<<".format("ssh|su|tmux|screen|at|batch|crontab")   # they take commands as text, and run them elsewhere


class Unclear(Exception):
    """The text is not shell as this program understands it"""


# ---- the text as the shell sees it

class Reader:
    """Takes comments, quotes and texts out of a piece of shell, and leaves the words that can be a command.

    `parts` holds the piece itself and then each command that stands inside another one, as in $(…). A quoted text with a
    space in it is an argument, such as the message of a commit. It becomes `_`, unless `keep` says that something in the
    piece runs texts as commands, or unless it goes to GitHub or into a variable.
    """

    def __init__(self, text, keep):
        self.s, self.keep, self.parts, self.waiting = text, keep, [], []
        self.parts.insert(0, self.read(0, "")[0])

    def inner(self, text):
        self.parts += Reader(text, self.keep).parts

    def quoted(self, content, out):
        segment = re.split(r"[\n;&|]", "".join(out))[-1]
        word = re.split(r"\s", segment)[-1]
        one = re.search(r"\bgh\b.*\bapi\b", segment) or (CALLS_WEB | ELSEWHERE) & {os.path.basename(w) for w in segment.split()}
        value = re.fullmatch(r"[\w.]+\+?=", word)
        if re.search(r"\s", content):
            if not (self.keep or one or value):
                return "_"
            content = " " + content if value and not one else content   # C='git push' holds a command, and $C runs it
        return content if self.keep and not one else re.sub(r"[\n;&|()]", " ", content)

    def until(self, i, end):
        """The text from i up to an unescaped `end`, and the place after it"""
        j = i
        while self.s[j:j + 1] != end:
            if j >= len(self.s):
                raise Unclear
            j += 2 if self.s[j] == "\\" else 1
        return self.s[i:j], j + 1

    def dollar(self, i):
        """What starts with $ at i: its stand-in, and the place after it"""
        s = self.s
        if s[i + 1:i + 2] == "(":
            text, j = self.read(i + 2, ")")
            self.parts.append(text)
            return "$_", j
        if s[i + 1:i + 2] == "{":
            depth, j = 1, i + 2
            while depth:
                if j >= len(s):
                    raise Unclear
                depth += (s[j] == "{") - (s[j] == "}")
                j += 1
            if "$(" in s[i + 2:j] or "`" in s[i + 2:j]:
                self.inner(s[i + 2:j - 1])
            return "$_", j
        return "$", i + 1

    def double(self, i, end='"'):
        """A text in double quotes from i on. With no end, all of a text that is fed to a command"""
        s, out = self.s, []
        while i < len(s) or end:
            if i >= len(s):
                raise Unclear
            if end and s[i] == end:
                return "".join(out), i + 1
            if s[i] == "\\":
                out.append("" if s[i + 1:i + 2] == "\n" else s[i + 1:i + 2])
                i += 2
            elif s[i] == "$":
                text, i = self.dollar(i)
                out.append(text)
            elif s[i] == "`":
                text, i = self.until(i + 1, "`")
                self.inner(re.sub(r"\\([\\$`])", r"\1", text))
                out.append("$_")
            else:
                out.append(s[i])
                i += 1
        return "".join(out), i

    def fed(self, i):
        """Takes in the texts that the line before i feeds to its commands (<<EOF)"""
        for name, tabs, plain in self.waiting:
            lines = []
            while True:
                if i > len(self.s) or (i == len(self.s) and self.s[-1:] != "\n") or not self.s[i:]:
                    raise Unclear
                stop = self.s.find("\n", i)
                line = self.s[i:] if stop < 0 else self.s[i:stop]
                i = len(self.s) if stop < 0 else stop + 1
                if (line.lstrip("\t") if tabs else line) == name:
                    break
                lines.append(line)
            text = "\n".join(lines)
            if self.keep:
                self.inner(text)
            elif not plain:
                other = Reader("", self.keep)
                other.s = text
                other.double(0, None)
                self.parts += other.parts[1:]
        self.waiting = []
        return i

    def read(self, i, end):
        s, out, depth = self.s, [], 0
        while i < len(s):
            c = s[i]
            if c == end and not depth:
                return "".join(out), i + 1
            if c == "\\":
                out.append("" if s[i + 1:i + 2] == "\n" else re.sub(r"\s", "_", s[i + 1:i + 2]))
                i += 2
            elif c == "'" or s.startswith("$'", i):
                if c == "'":
                    j = s.find("'", i + 1)
                    if j < 0:
                        raise Unclear
                    text, i = s[i + 1:j], j + 1
                else:
                    text, i = self.until(i + 2, "'")
                out.append(self.quoted(text, out))
            elif c == '"':
                text, i = self.double(i + 1)
                out.append(self.quoted(text, out))
            elif c == "$":
                text, i = self.dollar(i)
                out.append(text)
            elif c == "`":
                text, i = self.until(i + 1, "`")
                self.inner(re.sub(r"\\([\\$`])", r"\1", text))
                out.append("$_")
            elif c == "#" and (not out or not "".join(out[-1:]) or out[-1][-1:] in " \t\n;&|()"):
                stop = s.find("\n", i)
                i = len(s) if stop < 0 else stop
            elif s.startswith("<<", i) and not s.startswith("<<<", i):
                found = re.compile(r"<<(-?)[ \t]*((?:'[^'\n]*'|\"[^\"\n]*\"|\\.|[^\s;&|<>()'\"\\])+)").match(s, i)
                if not found:
                    raise Unclear
                name = re.sub(r"['\"\\]", "", found[2])
                self.waiting.append((name, bool(found[1]), name != found[2]))
                out.append(" ")
                i = found.end()
            elif s.startswith("<<<", i):
                out.append(" ")
                i += 3
            elif c in "<>":
                out.append(f" {c} ")
                i += 1
            elif c == "\n":
                out.append(c)
                i = self.fed(i + 1) if self.waiting else i + 1
            else:
                depth += (c == "(") - (c == ")")
                out.append(c)
                i += 1
        if end or self.waiting:
            raise Unclear
        return "".join(out), i


def commands(text):
    """The commands in a piece of shell, each as a list of words"""
    try:
        parts = Reader(text, False).parts
        if re.search(RUNS_TEXT, "\n".join(parts), re.M) or re.search(FEEDS, text):
            parts = Reader(text, True).parts
    except (Unclear, RecursionError):
        parts = [re.sub(r"['\"\\`]", " ", text.replace("\\\n", ""))]
    return [words for part in parts for segment in re.split(r"[\n;&|()]", part) if (words := segment.split())]


# ---- what stands in a command

def seen(word):
    """A word that stands there as it will be used"""
    return not re.search(r"[$`{}*?\[\]]", word)


def after(words, name):
    """What follows the program `name` in a command, and what stands before it. None when it is not there"""
    for i, word in enumerate(words):
        if os.path.basename(word) == name:
            return words[i + 1:], words[:i]
    return None, words


def acts(words, valued):
    """The words that are neither an option nor the value of one"""
    out, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word.startswith("-") and len(word) > 1:
            skip = word in valued
        else:
            out.append(word)
    return out


def wrong_with_path(path, method, fields):
    """A change over GitHub's interface at this address"""
    path = re.sub(r"^\w+://[^/]*", "", path).split("?")[0].strip("/")
    whole = "/" + path + "/"
    if re.search(r"/(merges?|merge-upstream|protection|rulesets)/|/git/(refs|tags)/|/contents/|/branches/", whole):
        return "a merge, or another change to a branch over GitHub's interface"
    if "/releases/" in whole:
        return "a release"
    steps = path.replace("{owner}", "o").replace("{repo}", "r").split("/")
    if re.fullmatch(r"repos/[^/]+/[^/]+", path) and (method == "DELETE" or "default_branch" in fields):
        return "a change to the repo itself"
    for i, step in enumerate(steps):
        if seen(step):
            continue
        whole_step = re.fullmatch(r"\$\w+", step)
        lists = {"comments", "issues", "pulls", "reviews", "labels", "milestones", "assets", "runs", "jobs", "repos"}
        if not whole_step or (i == len(steps) - 1 and (i == 0 or steps[i - 1] not in lists)):
            return "a call of GitHub whose act cannot be seen"
    return None


def wrong_with_query(text):
    """A question or a change in GitHub's query language"""
    if re.search(r"mergePullRequest|enqueuePullRequest|AutoMerge|mergeBranch|(update|create|delete)Refs?\b|createCommitOnBranch|(update|create|delete)(BranchProtection|RepositoryRuleset)|(create|update|delete)Release\b", text):
        return "a merge, or another change to a branch over GitHub's interface"
    if re.search(r"query=(\$|@|\s|$)|--input|=@", text) or "query" not in text:
        return "a call of GitHub whose act cannot be seen"
    return None


def wrong_with_api(words):
    method, fields, text = "", False, " ".join(words)
    for i, word in enumerate(words):
        named = re.fullmatch(r"(?:--method|-[a-zA-Z]*X)=?(.*)", word)
        if named:
            method = named[1] or "".join(words[i + 1:i + 2])
        fields = fields or bool(re.match(r"-[a-zA-Z]*[fF]|--(raw-)?field\b|--input\b", word)) and not word.startswith("--f0")
    if method.upper() in ("GET", "HEAD") or not (method or fields):
        return None
    if not seen(method):
        return "a call of GitHub whose act cannot be seen"
    path = acts(words, {"-X", "-f", "-F", "-H", "-q", "-t", "-p", "-iX", "--method", "--field", "--raw-field", "--header", "--jq", "--template", "--preview", "--cache", "--hostname", "--input"})
    if not path:
        return "a call of GitHub whose act cannot be seen"
    return wrong_with_query(text) if path[0].strip("/") == "graphql" else wrong_with_path(path[0], method.upper(), text)


def wrong_with_gh(words, before):
    if "--help" in words:
        return None
    act = acts(words, {"-R", "--repo", "--hostname"})
    group, name = (act + ["", ""])[:2]
    first = all(w in BEFORE or w.startswith("-") or re.match(r"\w+=|[\d.]+[smhd]?$", w) for w in before)
    if group == "api":
        return wrong_with_api(words[words.index("api") + 1:])
    if group == "pr" and name == "merge":
        return "a merge"
    if group == "alias" and name in ("set", "import", "delete"):
        return "a new name for a call of GitHub"
    if group == "release" and name in ("create", "new", "edit", "delete"):
        return "a release"
    if group == "repo" and (name == "delete" or (name == "sync" and len(act) > 2) or (name == "edit" and "--default-branch" in " ".join(words))):
        return "a change to the repo itself"
    if first and (not seen(group) or (group in ("pr", "release", "repo") and (not seen(name) or ("xargs" in before and not name)))) or (first and "xargs" in before and not group):
        return "a call of GitHub whose act cannot be seen"
    return None


def wrong_with_web(words, whole):
    """A call of GitHub's interface without gh. Its address can stand in a variable: API=https://api.github.com"""
    held = [w for w in words if re.match(r"(\w+://)?\$", w)] if "api.github.com" in whole else []
    address = next((w for w in words if "api.github.com" in w), None) or next((w for w in held if "/" in w), None) or next(iter(held), None)
    if not address:
        return None
    text, plain = " ".join(words), {"http", "https", "xh"} & {os.path.basename(w) for w in words}   # these take `put` as well
    method = re.search(r"(?:^|\s|X|=)(PUT|POST|PATCH|DELETE|GET|HEAD)(?:\s|$)", text.upper() if plain else text)
    sends = re.search(r"\s(-d|--data\S*|--json|-F|--form|-T)(\s|=|$)", text)
    if (method and method[1] in ("GET", "HEAD")) or not (method or sends or re.search(r"\s(-\w*X|--request)", text)):
        return None
    address = address.split("api.github.com", 1)[-1]
    return wrong_with_query(text) if address.startswith("/graphql") else wrong_with_path(address, method[1] if method else "", text)


def may_release(words, whole_command):
    """Whether this is a plain `gh release create` of what the main branch has, in a repo that leaves releases to the agent"""
    if not whole_command or words[:3] != ["gh", "release", "create"] or not all(seen(w) for w in words):
        return False
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    sys.dont_write_bytecode = True
    import repo
    here = call.get("cwd") or "."
    options = {w.split("=")[0] for w in words[3:] if w.startswith("-")}
    # The same words can name another repo or another commit. gh takes the repo from the remotes, so there may be only one.
    if options & {"--target", "-R", "--repo"} or any(re.match(r"-[a-zA-Z]*R", w) for w in words):
        return False
    try:
        if len(repo.git(here, "remote").split()) != 1:
            return False
        now = repo.server(here, repo.the_remote(here))[1]
        return repo.is_here(here, now) and repo.values_of(repo.settings_in(here, now), "default", repo.session_thread(here, call.get("session_id")))["ship.release.dedicated"] == "agent"
    except repo.Stop:
        return False


PRESS = "the press that lets a thread go further than its repo"
SANDBOX = "a push inside agy's sandbox"


def wrong_with_press(words):
    """The person's press on the card of a thread, or a change of what was pressed"""
    for program in ("repo.py", "parts.py"):
        rest, _ = after(words, program)
        if rest is not None and acts(rest, {"--thread", "--kind", "--drop"})[:1] == ["allow"]:
            return PRESS
    place, line = ".towpath/allowed", " ".join(words)
    if place not in line:
        return None
    reads = os.path.basename(words[0]) in ("cat", "ls", "head", "tail", "grep", "rg", "jq", "stat", "wc", "diff", "test", "[", "echo", "git", "find", "sed", "sha256sum") or "json.tool" in words
    changes = any(word == ">" and place in after for word, after in zip(words, words[1:])) or re.search(r"\s(-delete|-exec\w*|-ok\w*|-fprint\w*|--in-place\S*|-[a-zA-Z]*i\S*)(\s|$)", line) and words[0] in ("find", "sed")
    return None if reads and not changes else PRESS


def git_asks():
    """Whether git will ask pre-push.py before a push"""
    here = call.get("cwd") or ""
    here = here if os.path.isdir(here) else "/"
    ask = lambda *words: subprocess.run(["git", *words], cwd=here, capture_output=True, text=True, timeout=5)
    return bool(ask("config", "--get", "hook.towpath.command").stdout.strip()) and ask("config", "--type=bool", "--get", "hook.towpath.enabled").stdout.strip() != "false" \
        and ask("hook", "list", "pre-push").returncode != 129   # an older git does not know the word


def wrong_with(text):
    """The act in a piece of shell that has to be left to the person, in words, or None"""
    pushes, inside, all_words = False, False, commands(text)
    whole = "\n".join(" ".join(words) for words in all_words)
    for words in all_words:
        if wrong_with_press(words):
            return PRESS
        names = {os.path.basename(w) for w in words}
        rest, before = after(words, "gh")
        found = wrong_with_gh(rest, before) if rest is not None else None
        if rest is None and re.search(r"(^|\s)\$\S+(\s+-\S+)*\s+pr(\s+-\S+)*\s+merge(\s|$)", " ".join(words)):
            found = "a merge"
        if not found and CALLS_WEB & names:
            found = wrong_with_web(words, whole)
        if found and not (found == "a release" and may_release(words, len(all_words) == 1)):
            return found
        rest, before = after(words, "git")
        act = acts(rest or [], {"-C", "-c", "--git-dir", "--work-tree", "--namespace"})[:1]
        line = " ".join(words)
        inside = inside or bool(act) and (act[0] == "push" or not seen(act[0]))
        if act and (act[0] in ("send-pack", "http-push") or (not seen(act[0]) and act[0].endswith("-pack"))):
            return "a push that git does not check"
        if re.search(r"\bpush\b", line) and act != ["stash"] and not (ELSEWHERE & names and rest is None and "jj" not in names):
            pushes = True
            ahead = " ".join(before)
            if ELSEWHERE & {os.path.basename(w) for w in before} or re.search(r"\benv\b.*\s(-\w*i\w*|-|--ignore-environment)(\s|$)|\bexec\s+-\w*c", ahead) or re.search(r"\s--no-veri", line):
                return "a push that git does not check"
    if pushes and re.search(r"\bgit\b", whole):   # without it, it is another push: docker, npm, or a list in JavaScript
        if re.search(FEEDS, text) or re.search(r"hook\.towpath|\bGIT_CONFIG|CLAUDE_CODE_SESSION_ID|ANTIGRAVITY_(ROOT_)?CONVERSATION_ID|\.towpath/sessions|\bunset\b.*\$|(^|\s)\w+=--no-veri", whole):
            return "a push that git does not check"
        if not git_asks():
            return "a push, and git does not ask Towpath here before it pushes. It does in a new session of Claude Code, once `towpath install` has run and git is 2.54 or newer"
    if inside and call.get("agy_sandbox"):   # only agy_hook.py says so
        return SANDBOX
    return None


def note_session():
    """Git asks pre-push.py only in the sessions that are noted here"""
    folder = os.environ.get("TOWPATH_SESSIONS") or os.path.expanduser("~/.towpath/sessions")
    name = os.path.basename(call.get("session_id") or "")
    if not name:
        return
    os.makedirs(folder, exist_ok=True)
    if not os.path.exists(os.path.join(folder, name)):
        for old in os.scandir(folder):
            with contextlib.suppress(FileNotFoundError):   # another session clears here too
                if old.stat().st_mtime < time.time() - 60 * 86400:
                    os.remove(old.path)
    with open(os.path.join(folder, name), "a"):
        os.utime(os.path.join(folder, name))


try:
    call = json.load(sys.stdin)
    note_session()
    tool = call.get("tool_name", "")
    if tool.startswith("mcp__"):
        found = "a merge" if "merge" in tool else "a change to a branch over GitHub's interface"   # no other tool is named where this is called
    else:
        found = wrong_with(call.get("tool_input", {}).get("command") or "")
except Exception as e:  # noqa: BLE001  whatever went wrong, the command does not run unchecked
    found = f"something that made the check itself fail ({type(e).__name__}: {e})"
if found:
    guards = os.path.dirname(os.path.realpath(__file__))
    form = os.path.join(os.path.dirname(guards), "towpath-forms", "message.md")
    if found == PRESS:
        instead = ("That is only ever the person's own act, whatever they said in words. Send them the card that `repo.py settings --thread <name>` prints, as it stands, "
                   "and go on with the values that count without it.")
    else:
        instead = ("A merge, a release and a push to the main branch are the person's own act, unless the repo or this thread leaves it to you: then "
                   f"`{os.path.join(guards, 'repo.py')} ship` does it. Else give them the exact command on a button, "
                   f"as {form} shows under the two gates, and go on with what does not need it.")
    if found == SANDBOX:
        instead = ("In there an older git runs, which does not ask Towpath, so nobody would check it. Run the push again in a command of its own with `BypassSandbox` true.")
    if found == "a release":
        instead += (" Where releases are left to you (`ship.release.dedicated = agent`), a release goes out with one plain `gh release create <tag>`, in a command of its own, "
                    "with `--notes-file <file>` or `--generate-notes`, and with each file by its name.")
    if found == "a push that git does not check":
        instead += " Your own branch is not meant: a plain `git push origin <branch>`, in a command of its own, goes out."
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"Towpath stopped this command before any of it ran, because it holds {found}. {instead}",
    }}))
