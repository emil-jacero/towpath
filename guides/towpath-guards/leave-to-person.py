#!/usr/bin/env python3
"""Stops what git cannot check: a merge or a release on GitHub or on a Forgejo, a push that goes round git's own check (pre-push.py), and
the press that lets a thread go further than its repo, which is the person's.

Claude Code calls it before a command runs (PreToolUse), only in a session in which a guide of Towpath was opened. The
guide brings it in, and it notes that session in ~/.towpath/sessions. From then on the settings of Claude Code call it too
(installer/settings), also in helpers and after a resume, and git asks pre-push.py before each push of the session.
It reads the text of the command. So it catches the usual ways, and stops a call of GitHub or of a Forgejo whose act it
cannot see. Any address with /api/v1/repos/ counts as one of a Forgejo.
"""
import contextlib
import functools
import json
import os
import re
import subprocess
import sys
import time

BEFORE = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "nice", "stdbuf", "xargs", "if", "then", "else", "elif", "do", "while", "until", "!", "{"}
RUNS_TEXT = r"(?:^|[\s;&|(])(?:[^\s;&|(]*/)?(?:(?:ba|z|da|k|fi)?sh|eval|xargs|su|ssh|parallel|watch|tmux|screen|env\s+-S|script\s+-\S+|(?:python3?|node|perl|ruby)\s+-[ce])(?=[\s;&|)]|$)"
CALLS_WEB = {"curl", "wget", "http", "https", "xh"}
ITEMS = {"http", "https", "xh"}   # they take `put` as well, and what they send stands there as name=value
CHANGES, READS = {"PUT", "POST", "PATCH", "DELETE"}, {"GET", "HEAD"}
SENDS = {"--data", "--data-raw", "--data-binary", "--data-ascii", "--data-urlencode", "--json", "--form", "--form-string", "--upload-file", "--post-data", "--post-file", "--body-data", "--body-file"}
CURL_TAKES = "AbcCdDeEFHKmoPQrtTuUwxXyYz"   # its short options that take a value. It can stand right behind them: -XPOST
# What is left to the person on a Forgejo, by the program: its options that take a value, and then each group of words, the acts in it, and what they are
FORGE = {
    "forgejo.py": ({"-R", "--repo"}, [({"pr"}, {"merge"}, "a merge")]),
    "fj": ({"-H", "--host", "-C", "--cwd", "-R", "--remote", "-r", "--repo", "--style"}, [
        ({"pr"}, {"merge"}, "a merge"), ({"release"}, {"create", "edit", "delete", "asset"}, "a release on a Forgejo"), ({"tag"}, {"create", "delete"}, "a change to a tag on a Forgejo"), ({"repo"}, {"delete"}, "a change to the repo itself")]),
    "tea": ({"-r", "--repo", "-R", "--remote", "-l", "--login", "-o", "--output"}, [
        ({"pulls", "pull", "pr"}, {"merge", "m"}, "a merge"), ({"releases", "release", "r"}, {"create", "c", "edit", "e", "delete", "rm", "assets", "asset", "a"}, "a release on a Forgejo"),
        ({"branches", "branch", "b"}, {"protect", "P", "unprotect", "U", "rename", "rn"}, "a change to a branch on a Forgejo"), ({"repos", "repo"}, {"delete", "rm"}, "a change to the repo itself")]),
}
IN_A_REPO = {"releases": "a release on a Forgejo", "tags": "a change to a tag on a Forgejo", "tag_protections": "a change to a tag on a Forgejo",
             **dict.fromkeys(("contents", "diffpatch", "branches", "branch_protections", "sync_fork"), "a change to a branch on a Forgejo")}
ONE_OF = {"comments", "issues", "pulls", "reviews", "labels", "milestones", "assets"}   # after these stands a number, and no act
ELSEWHERE = {"sudo", "doas", "su", "runuser", "pkexec", "ssh", "docker", "podman", "distrobox", "toolbox", "flatpak-spawn", "nsenter", "systemd-run", "chroot", "jj", "tmux", "screen", "at", "batch", "crontab"}
FEEDS = r"\|\s*(?:{0})\b|(?:^|[\n;&|])\s*(?:{0})\b[^\n;&|]*<<".format("ssh|su|tmux|screen|at|batch|crontab")   # they take commands as text, and run them elsewhere


class Unclear(Exception):
    """The text is not shell as this program understands it"""


# ---- the text as the shell sees it

class Written(list):
    """What a reader has written up to now, in pieces. `begin`: the piece in which the command begins that it is writing"""
    begin = 0

    def append(self, piece):
        if re.search(r"[\n;&|]", piece):
            self.begin = len(self)
        super().append(piece)

    def command(self):
        """That command, and of a very long one its two ends: this is asked at every quote"""
        long = len(self) - self.begin > 2000
        return re.split(r"[\n;&|]", "".join([*self[self.begin:self.begin + 1000], " ", *self[-1000:]] if long else self[self.begin:]))[-1]

    def last(self):
        """The last letter, or an empty text"""
        return next((piece for piece in reversed(self) if piece), "")[-1:]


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
        segment = out.command()
        word = re.split(r"\s", segment)[-1]
        names = {w.rpartition("/")[2] for w in set(segment.split())}
        one = re.search(r"\b(gh|tea)\b.*\bapi\b", segment) or (CALLS_WEB | ELSEWHERE) & names
        value = re.fullmatch(r"[\w.]+\+?=", word)
        if CALLS_WEB & names and not ELSEWHERE & names and not re.search(RUNS_TEXT, segment):   # one argument of a web call. The words in it are none of the command
            return re.sub(r"[\s;&|()]+", ",", content)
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
            named = re.match(r"\w+(?=[}%#:/])", s[i + 2:j])
            return f"${named[0]}" if named and not re.match(r"\w", s[j:j + 1]) else "$_", j   # a letter right behind it would become a part of the name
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

    def word(self, texts):
        """A whole word, put together from its texts: '…'"$N"'…' is one. Something may run it, so it is read as shell too"""
        content = "".join(texts)
        texts.clear()
        if self.keep and re.search(r"\s", content) and len(content) < 50000:   # a longer one would take too long
            with contextlib.suppress(Unclear):
                self.parts += pieces(content)

    def read(self, i, end):
        s, out, depth, texts = self.s, Written(), 0, []
        alone = lambda text, i: not text and out.last() in ("", *" \t\n;&|(") and s[i:i + 1] in ("", *" \t\n;&|)")   # an empty argument, and not a part of a word
        while i < len(s):
            c = s[i]
            if c in " \t\n;&|()<>":
                self.word(texts)
            if c == end and not depth:
                self.word(texts)
                return "".join(out), i + 1
            if c == "\\":
                out.append("" if s[i + 1:i + 2] == "\n" else re.sub(r"\s", "_", s[i + 1:i + 2]))
                texts.append(s[i + 1:i + 2].strip("\n"))
                i += 2
            elif c == "'" or s.startswith("$'", i):
                if c == "'":
                    j = s.find("'", i + 1)
                    if j < 0:
                        raise Unclear
                    text, i = s[i + 1:j], j + 1
                else:
                    text, i = self.until(i + 2, "'")
                    text = re.sub(r"\\(['\"\\])", r"\1", text)
                texts.append(text)
                out.append("_" if alone(text, i) else self.quoted(text, out))
            elif c == '"':
                text, i = self.double(i + 1)
                texts.append(text)
                out.append("_" if alone(text, i) else self.quoted(text, out))
            elif c == "$":
                text, i = self.dollar(i)
                texts.append(text)
                out.append(text)
            elif c == "`":
                text, i = self.until(i + 1, "`")
                self.inner(re.sub(r"\\([\\$`])", r"\1", text))
                texts.append("$_")
                out.append("$_")
            elif c == "#" and (not out or not out[-1] or out[-1][-1:] in " \t\n;&|()"):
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
                if c not in " \t;&|()":
                    texts.append(c)
                i += 1
        if end or self.waiting:
            raise Unclear
        self.word(texts)
        return "".join(out), i


def pieces(text):
    """A piece of shell, and each command that stands inside another one. A quoted text counts as shell when something here runs texts.

    Then the piece itself stays as it is too, with its quotes off as far as they hold one word. A better reading comes beside a plain one, never in its place"""
    parts = Reader(text, False).parts
    if re.search(RUNS_TEXT, "\n".join(parts), re.M) or re.search(FEEDS, text):
        parts = [re.sub(r"(?<![^\s=;&|(])(['\"])([^\s'\"]+)\1(?![^\s;&|)<>])", r"\2", part) for part in Reader(text, True).parts]
    return parts


def commands(text):
    """The commands in a piece of shell, each as a list of words"""
    try:
        parts = pieces(text)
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
    path = re.sub(r"//+", "/", re.split(r"[?#]", re.sub(r"^\w+://[^/]*", "", path))[0]).strip("/")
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


def is_first(before):
    """Whether what stands before a program leaves it the program that runs"""
    return all(w in BEFORE or w.startswith("-") or re.match(r"\w+=|[\d.]+[smhd]?$", w) for w in before)


def wrong_with_gh(words, before):
    if "--help" in words:
        return None
    act = acts(words, {"-R", "--repo", "--hostname"})
    group, name = (act + ["", ""])[:2]
    first = is_first(before)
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


def web_call(words):
    """Whether a web call changes something, and its method as far as it names one"""
    names = [os.path.basename(word) for word in words]
    program = min((name for name in names if name in CALLS_WEB), key=ITEMS.__contains__)   # `http` can be a name that stands before curl
    rest = iter(words[names.index(program) + 1:])
    method, sends, reads = "", False, False
    for word in rest:
        name, _, value = word.partition("=")
        found = None
        if program in ITEMS:
            found = word if word.upper() in CHANGES | READS and not sends else None
            sends = sends or word == "<" or name == "--raw" or bool(re.match(r"[\w.[\]][\w.[\]-]*(:?=[^=]|@.)", word))
        elif name in ("--request", "--method"):
            found = value or next(rest, "")
        elif name in SENDS:
            sends = True
            value or next(rest, "")   # what is sent is no word of the call
        elif program == "curl" and re.match(r"-[^-]", word):
            for i, letter in enumerate(word[1:], 2):
                reads = reads or letter in "GI"
                if letter in CURL_TAKES:
                    value = word[i:] or next(rest, "")
                    sends, found = sends or letter in "dFT", value if letter == "X" else None
                    break
        else:
            reads = reads or word in ("--get", "--head")
            found = word if word in CHANGES else None
        method = found.upper() if found and method in ("", *READS) else method   # one call can hold several, and any that changes something counts
    return method not in READS if method else sends and not reads, method


def wrong_with_web(words, whole):
    """A call of GitHub's interface without gh. Its address can stand in a variable: API=https://api.github.com"""
    held = [w for w in words if re.match(r"(\w+://)?\$", w)] if "api.github.com" in whole else []
    address = next((w for w in words if "api.github.com" in w), None) or next((w for w in held if "/" in w), None) or next(iter(held), None)
    if not address:
        return None
    changes, method = web_call(words)
    if not changes:
        return None
    text = " ".join(words)
    address = address.split("api.github.com", 1)[-1]
    return wrong_with_query(text) if address.startswith("/graphql") else wrong_with_path(address, method, text)


def wrong_with_forge_path(path, method, text):
    """A change over the interface of a Forgejo at this address, which begins with <owner>/<repo>"""
    steps = re.sub(r"//+", "/", re.split(r"[?#]", path)[0]).strip("/").split("/")
    in_repo = steps[1 if not seen(steps[0]) and steps[1:2] and (steps[1] in ONE_OF or steps[1] in IN_A_REPO) else 2:]   # both can stand in one variable
    if not in_repo:
        return "a change to the repo itself" if method == "DELETE" or "default_branch" in text else None
    if in_repo[0] in IN_A_REPO:
        return IN_A_REPO[in_repo[0]]
    if in_repo[0] == "pulls" and in_repo[2:3] == ["merge"]:
        return "a merge"
    if any(not seen(step) and before not in ONE_OF for before, step in zip(["", *in_repo], in_repo)):
        return "a call of a Forgejo whose act cannot be seen"
    return None


@functools.lru_cache(maxsize=4)
def values(whole):
    """What the command itself gives its variables, in its order: one can be made of others, or of itself"""
    held = {}
    for name, value in re.findall(r"(?:^|\s)(\w+)=(\S+)", whole):
        held[name] = with_values(value, held)[:2000]
    for name, value in held.items():   # and of others that come further down, as in a function that stands above its variables
        held[name] = with_values(value, {other: more for other, more in held.items() if other != name})[:2000]
    return held


def with_values(text, held):
    return re.sub(r"\$(\w+)", lambda m: held.get(m[1], m[0]), text)


def filled(word, whole):
    """A word with its variables in place. When it begins with one whose value cannot be seen, and goes on, that stands for the first that holds such an address"""
    held = values(whole)
    return re.sub(r"^\$\w+(?=/)", lambda m: next((v for v in held.values() if "/api/v1" in v), m[0]), with_values(word, held))


def wrong_with_forge_web(words, whole):
    """A web call that changes something on a Forgejo. Kubernetes and Prometheus have addresses with /api/v1/ too, and none with /repos/ after it"""
    paths = [found[1] for w in words if (found := re.match(r"(?:(?:\w+://)?[^\s'\"{}]*/api/v1|\$\w+)/+repos/(.+)", filled(w, whole)))]
    changes, method = web_call(words) if paths else (False, "")
    if not changes:
        return None
    return next(filter(None, (wrong_with_forge_path(path, method, " ".join(words)) for path in paths)), None)


def wrong_with_tea_api(words):
    method, sends = "", False
    for i, word in enumerate(words):
        if named := re.fullmatch(r"(?:--method=?|-X)(.*)", word):
            method = named[1] or "".join(words[i + 1:i + 2])
        sends = sends or bool(re.match(r"-[fFd]|--([fF]ield|data)\b", word))
    path = acts(words, {"-X", "--method", "-f", "--field", "-F", "--Field", "-d", "--data", "-H", "--header", "-r", "--repo", "-R", "--remote", "-l", "--login", "-o", "--output"})
    if not path or method.upper() in ("GET", "HEAD") or not (method or sends):
        return None
    found = re.search(r"(?:^|/)repos/(.+)", path[0].replace("{owner}", "o").replace("{repo}", "r"))
    return wrong_with_forge_path(found[1], method.upper(), " ".join(words)) if found else None if seen(path[0]) else "a call of a Forgejo whose act cannot be seen"


def wrong_with_forge(words):
    """What `forgejo.py`, `fj` and `tea` do on a Forgejo that is left to the person"""
    for program, (valued, left) in FORGE.items():
        rest, before = after(words, program)
        if rest is None or "--help" in rest:
            continue
        group, name, file = (acts(rest, valued) + ["", "", ""])[:3]
        if name in ("asset", "assets", "a") and file not in ("create", "c", "delete", "rm"):   # the files of a release, which can be read too
            continue
        if program == "tea" and group == "api":
            return wrong_with_tea_api(rest[rest.index("api") + 1:])
        if group and not seen(group) and is_first(before):
            return "a call of a Forgejo whose act cannot be seen"
        for groups, names, what in left:
            if group in groups and (name in names or program != "tea" and name and not seen(name)):   # after `tea pr` a number can stand
                return what if name in names else "a call of a Forgejo whose act cannot be seen"
        if group in ("repo", "repos") and any(w.startswith("--default-branch") for w in rest):
            return "a change to the repo itself"
    return None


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
        found = found or wrong_with_forge(words)
        if not found and CALLS_WEB & names:
            found = wrong_with_web(words, whole) or wrong_with_forge_web(words, whole)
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
    form = os.path.join(os.path.dirname(guards), "towpath-forms", "by-hand.md")
    if found == PRESS:
        instead = ("That is only ever the person's own act, whatever they said in words. Send them the card that `repo.py settings --thread <name>` prints, as it stands, "
                   "and go on with the values that count without it.")
    else:
        instead = ("A merge, a release and a push to the main branch are the person's own act, unless the repo or this thread leaves it to you: then "
                   f"`{os.path.join(guards, 'repo.py')} ship` does it. Else `{os.path.join(guards, 'message.py')} result` gives them the button. "
                   f"For a tag, a release on GitHub, and without a thread, write the button yourself, as {form} shows, and go on with what does not need it.")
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
