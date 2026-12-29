#!/usr/bin/env python3
"""`gh` for a repo on a Forgejo: the words of GitHub's program that Towpath uses, with its names for the fields.

  forgejo.py auth login --hostname <host>            takes a token from a hidden question, or from its input
  forgejo.py auth git-credential get                 git asks for the login here
  forgejo.py pr create [--draft] --title <text> --body <text> | --body-file <file> [--base <branch>] [--head <branch>]
  forgejo.py pr edit <n> [--title <text>] [--body <text> | --body-file <file>]
  forgejo.py pr ready <n>
  forgejo.py pr merge <n> --squash | --merge | --rebase | --rebase-merge | --fast-forward-only --match-head-commit <commit>
  forgejo.py pr view <n> --json <field>,... [-q .<field>]
  forgejo.py repo view [<host>/<owner>/<repo>] --json <field>,... [-q .<field>]

<n> is the number or the whole address. `-R <host>/<owner>/<repo>` names the repo, else the remote of this folder counts.
A merge names the whole commit that was approved, and takes that version or nothing.

A computer knows a Forgejo when it has a login for it. The login stands under `forgejoTokens` in Plannotator's config.json,
because the Inbox reads it there too. It goes to that address only, and into no output.
"""
import argparse
import getpass
import http.client
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, urlsplit

WAYS = ("squash", "merge", "rebase", "rebase-merge", "fast-forward-only")
DRAFT = re.compile(r"^(\s*(\[wip\]|wip:))+\s*", re.I)   # a Forgejo knows a draft by its title
TOKEN = re.compile(r"[!-~]+")
PULL = ("number", "state", "title", "body", "url", "author", "isDraft", "headRefName", "headRefOid", "baseRefName", "mergeCommit", "commits", "mergeStateStatus", "statusCheckRollup")
REPO = ("viewerDefaultMergeMethod", "visibility")


class Wrong(Exception):
    """Why something was not done, in words for the person"""


class Refused(Wrong):
    """The forge answered, and said no"""

    def __init__(self, code, why):
        super().__init__(why)
        self.code = code


class Silent(Wrong):
    """The forge did not answer, so nobody knows"""


# ---- which Forgejo this computer knows

def near(host):
    """Whether an address is this computer itself. Only there a login goes over plain http"""
    return bool(re.fullmatch(r"(localhost|127(\.\d+){3})(:\d+)?", host))


def place(address):
    """(host, owner/repo) of a remote, or of what follows -R. None when it names no repo on a server"""
    found = re.search(r"^(?:(\w+)://)?(?:[^@/]*@)?([^/:]+)(?::(\d+)(?=/))?[:/]+([^/:]+/[^/:]+?)(?:\.git)?/?$", address)
    if not found:
        return None
    way, host, port, repo = found.groups()
    usual = way == "ssh" or port == {"https": "443", "http": "80"}.get(way)
    return host.lower() + (f":{port}" if port and not usual else ""), repo


def file():
    return Path(os.environ.get("PLANNOTATOR_DATA_DIR") or "~/.plannotator").expanduser() / "config.json"


def config():
    """What stands in Plannotator's file"""
    try:
        held = json.loads(file().read_text() or "{}")
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as e:
        raise Wrong(f"{file()} cannot be read, and the logins stand there: {e}") from e
    if not isinstance(held, dict) or not isinstance(held.get("forgejoTokens", {}), dict):
        raise Wrong(f"{file()} does not hold settings of Plannotator")
    return held


def logins():
    """Each Forgejo that this computer has a login for: its host, and then its address and the token"""
    out = {}
    for address, token in config().get("forgejoTokens", {}).items():
        at = urlsplit(address)
        host = at.netloc.lower()
        if (at.scheme == "https" or at.scheme == "http" and near(host)) and isinstance(token, str) and TOKEN.fullmatch(token):
            out[host.removesuffix(":443")] = (f"{at.scheme}://{host}", token)
    return out


def home(address):
    """The repo behind the address of a remote as (host, owner/repo), when it is on a Forgejo that this computer knows, else None"""
    there = place(address)
    if not there or there[0] in ("github.com", "ssh.github.com"):
        return None
    return there if there[0] in logins() else None


# ---- a question to it

class Stay(urllib.request.HTTPRedirectHandler):
    """The login goes to no other address, also when the forge points there"""

    def redirect_request(self, request, answer, code, words, headers, to):
        if urlsplit(to)[:2] != urlsplit(request.full_url)[:2]:
            raise Refused(code, f"{urlsplit(request.full_url).netloc} points to another address, {urlsplit(to).netloc}, and the login does not go there")
        return super().redirect_request(request, answer, code, words, headers, to)


def ask(at, token, method, path, body=None):
    """What the interface of a Forgejo answers"""
    host = urlsplit(at).netloc
    clean = lambda text: " ".join(str(text).replace(token, "…").split())   # a Forgejo repeats the token that it does not know
    question = urllib.request.Request(f"{at}/api/v1{path}", None if body is None else json.dumps(body).encode(), {"Authorization": f"token {token}", "Content-Type": "application/json"}, method=method)
    web = urllib.request.build_opener(Stay, *([urllib.request.ProxyHandler({})] if at.startswith("http:") else []))
    try:
        with web.open(question, timeout=30) as answer:
            text = answer.read()
    except urllib.error.HTTPError as e:
        try:
            said = e.read().decode(errors="replace")
        except (OSError, http.client.HTTPException):
            said = ""
        try:
            held = json.loads(said)
            said = ": ".join([held.get("message") or "", *(held.get("errors") or [])]).strip(": ")
        except (ValueError, AttributeError, TypeError):
            said = "" if "<" in said else said   # a page
        said = clean(said)[:300]
        if e.code in (502, 503, 504):   # what stands before the forge answers for it
            raise Silent(f"{host} does not answer ({e.code})") from None
        if e.code == 401:
            raise Refused(401, f"{host} does not know the login of this computer. `towpath login {host}` takes a new one") from None
        if lacks := re.search(r"required scope\(s\): \[([^]]+)", said):
            raise Refused(403, f"the login of this computer for {host} lacks the right {lacks[1]}. Make a token with write:repository and write:issue, and give it to `towpath login {host}`") from None
        raise Refused(e.code, f"{host} refused it: {e.code} {said or e.reason}") from None
    except (OSError, http.client.HTTPException) as e:
        raise Silent(f"{host} does not answer: {clean(getattr(e, 'reason', None) or e or type(e).__name__)}") from None
    try:
        return json.loads(text or "null")
    except ValueError:
        raise Silent(f"{host} gave an answer that is not from a Forgejo") from None


class Forge:
    """One repo on a Forgejo"""

    def __init__(self, where):
        there = place(where)
        if not there:
            raise Wrong(f"{re.sub(r'//[^@/]*@', '//', where) or 'this folder'} names no repo on a server")
        self.host, self.repo = there
        known = logins().get(self.host)
        if not known:
            raise Wrong(f"this computer has no login for {self.host}. `towpath login {self.host}` takes one")
        self.at, self.token = known

    def call(self, method, path="", body=None):
        try:
            return ask(self.at, self.token, method, f"/repos/{quote(self.repo)}{path}", body)
        except Refused as e:
            if e.code in (301, 302, 307, 308):
                raise Refused(e.code, f"{self.repo} has another name on {self.host} now. Change the address of the remote") from None
            if e.code == 404 and not path:
                raise Refused(404, f"{self.host} has no repo {self.repo}, or the login of this computer may not see it") from None
            raise

    def all(self, path, within=None):
        """All pages of a list. How long one is, the forge decides, so only an empty one is the end"""
        out, page = [], 1
        while got := (part[within] if within else part) if (part := self.call("GET", f"{path}?limit=50&page={page}")) else None:
            out, page = out + got, page + 1
        return out

    def raw(self, n):
        try:
            return self.call("GET", f"/pulls/{n}")
        except Refused as e:
            if e.code == 404:
                self.call("GET")   # says it, when it is the repo that is not there
                raise Refused(404, f"{self.repo} has no pull request {n} on {self.host}") from None
            raise

    def pull(self, n, fields):
        """A pull request, with the names that gh has for its fields"""
        p = self.raw(n)
        is_open = p["state"] == "open"
        for _ in range(20):   # right after a push the forge still works out whether it can be merged
            if "mergeStateStatus" not in fields or not is_open or p["mergeable"]:
                break
            time.sleep(0.25)
            p = self.raw(n)
        head = p["head"]["sha"]
        if not is_open and "headRefOid" in fields:   # a Forgejo names the newest commit of the branch, also one that came after the merge
            head = next(ref["object"]["sha"] for ref in self.call("GET", f"/git/refs/pull/{p['number']}/head"))
        out = {
            "number": p["number"], "state": "MERGED" if p["merged"] else p["state"].upper(), "title": DRAFT.sub("", p["title"]) if p["draft"] else p["title"], "body": p["body"], "url": p["html_url"],
            "author": {"login": p["user"]["login"], "is_bot": False}, "isDraft": p["draft"], "headRefName": p["head"]["ref"], "headRefOid": head, "baseRefName": p["base"]["ref"],
            "mergeCommit": {"oid": p["merge_commit_sha"]} if p["merged"] else None,
        }
        if {"statusCheckRollup", "mergeStateStatus"} & set(fields):
            checks = [{"name": c["context"], "state": c["status"].upper()} for c in self.all(f"/commits/{head}/status", "statuses")]
            out["statusCheckRollup"] = checks
            out["mergeStateStatus"] = "DIRTY" if not p["mergeable"] else "UNSTABLE" if failed(checks) else "CLEAN"
        if "commits" in fields:
            out["commits"] = [{"oid": c["sha"], "authors": [{"login": (c.get("author") or {}).get("login"), "email": c["commit"]["author"]["email"]}]} for c in self.all(f"/pulls/{n}/commits")]
        return out

    def merge(self, n, way, commit):
        """Merges this version or nothing, and says what became of it"""
        look = lambda: self.pull(n, ("state", "headRefOid", "mergeStateStatus"))
        try:
            pull = look()
        except Silent as e:
            raise Silent(f"{e}. Nothing was merged") from None
        if pull["state"] == "MERGED" and pull["headRefOid"] == commit:
            return f"Pull request {n} was merged already, in the version {commit}, as {pull['mergeCommit']['oid']}"
        why = f"it is {pull['state'].lower()}" if pull["state"] != "OPEN" else "it is still a draft" if pull["isDraft"] else \
            f"it stands at {pull['headRefOid']}, and not at {commit}" if pull["headRefOid"] != commit else \
            f"these checks did not end well: {', '.join(failed(pull['statusCheckRollup']))}" if failed(pull["statusCheckRollup"]) else \
            "it does not fit onto the main branch as that is now" if pull["mergeStateStatus"] == "DIRTY" else None
        if why:
            raise Wrong(f"Not merged: {why}")
        try:
            self.call("POST", f"/pulls/{n}/merge", {"Do": way, "head_commit_id": commit})
        except Refused as e:
            raise Refused(e.code, f"Not merged: {e}") from None
        except Silent as e:   # it can have done it all the same
            lost = e
        else:
            lost = None
        try:
            pull = look()
        except Wrong as e:
            raise Silent(f"{lost or e}. Whether pull request {n} was merged is not known. Look at {pull['url']}") from None
        if pull["state"] != "MERGED":
            raise Wrong(f"Not merged: {lost or f'{self.host} took the merge, and has not done it'}")
        return f"Merged: pull request {n} in the version {pull['headRefOid']}, as {pull['mergeCommit']['oid']}"


def failed(checks):
    return [f"{c['name']} ({c['state'].lower()})" for c in checks if c["state"] not in ("SUCCESS", "SKIPPED")]


# ---- the login

def new_login(host):
    way, _, name = host.rpartition("://")
    name = name.strip("/").lower()
    if not re.fullmatch(r"[\w.-]+(:\d+)?", name) or way not in ("", "https", "http"):
        raise Wrong(f"{host} is no host, such as git.example.org")
    at = f"{way or ('http' if near(name) else 'https')}://{name}"
    if at.startswith("http:") and not near(name):
        raise Wrong(f"a login does not go over plain http. Take https://{name}")
    held = config()   # before the question, so that nobody types for nothing
    given = getpass.getpass(f"The token of the agents' account on {name} (it does not show): ") if sys.stdin.isatty() else sys.stdin.read()
    token = given.strip()
    if not TOKEN.fullmatch(token):
        raise Wrong(f"{'that is no token' if token else 'no token came'}. Nothing has changed")
    try:
        ask(at, token, "GET", "/version")
    except Refused as e:
        raise Wrong(f"{name} does not take this token. Nothing has changed" if e.code == 401 else f"{e}. Nothing has changed") from None
    except Silent as e:
        raise Silent(f"{e}. Nothing has changed") from None
    keep(held | {"forgejoTokens": held.get("forgejoTokens", {}) | {at: token}})
    tell_git(at)
    print(f"{name} knows this login. git, Towpath and the Inbox use it from now on")


def keep(held):
    """Writes Plannotator's file, for this user alone. A link stays a link"""
    to = file().resolve()
    to.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    number, part = tempfile.mkstemp(dir=to.parent, prefix=".config-")   # nobody else can read that one
    try:
        with open(number, "w") as out:
            out.write(json.dumps(held, indent=2, ensure_ascii=False) + "\n")
        os.replace(part, to)
    except BaseException:
        os.unlink(part)
        raise


def tell_git(at):
    """git asks this program for the login of this address, and none that it would ask else"""
    name, want = f"credential.{at}.helper", ["", f"!{shlex.quote(os.path.abspath(__file__))} auth git-credential"]
    git = lambda *words: subprocess.run(["git", "config", "--global", *words], capture_output=True, text=True)
    if git("--get-all", name).stdout.split("\n")[:-1] == want:
        return
    for words in (["--replace-all", name, want[0]], ["--add", name, want[1]]):
        done = git(*words)
        if done.returncode:
            raise Wrong(f"the login is kept, but git could not be told: {done.stderr.strip()}")


def for_git(word):
    """git hands in what it needs, line by line. It keeps nothing here, and forgets nothing either"""
    wants = dict(line.split("=", 1) for line in sys.stdin.read().splitlines() if "=" in line)
    known = logins().get(wants.get("host", "").lower().removesuffix(":443"))
    if word == "get" and known and urlsplit(known[0]).scheme == wants.get("protocol"):
        print(f"username=towpath\npassword={known[1]}")


# ---- what is typed

class Words(argparse.ArgumentParser):
    def error(self, message):
        raise Wrong(f"{message}. This is what forgejo.py knows:\n\n{__doc__.split(chr(10) * 2)[1]}")


def typed(words):
    top = Words(add_help=False, allow_abbrev=False)
    groups = top.add_subparsers(dest="group", required=True, metavar="auth, pr or repo")
    text = lambda p: [p.add_argument(f"--{name}") for name in ("title", "body", "body-file")]
    fields = lambda p: [p.add_argument("--json", required=True), p.add_argument("-q", "--jq")]

    def group(name, acts):
        of = groups.add_parser(name, add_help=False, allow_abbrev=False).add_subparsers(dest="act", required=True, metavar=" or ".join(acts))
        out = {act: of.add_parser(act, add_help=False, allow_abbrev=False) for act in acts}
        if name != "auth":
            for p in out.values():
                p.add_argument("-R", "--repo")
        return out

    auth, pr, repo = group("auth", ["login", "git-credential"]), group("pr", ["create", "edit", "ready", "merge", "view"]), group("repo", ["view"])
    auth["login"].add_argument("--hostname", required=True)
    auth["git-credential"].add_argument("word")
    for act, p in pr.items():
        if act != "create":
            p.add_argument("n")
    text(pr["create"]), text(pr["edit"]), fields(pr["view"]), fields(repo["view"])
    pr["create"].add_argument("--draft", action="store_true")
    pr["create"].add_argument("--base")
    pr["create"].add_argument("--head")
    ways = pr["merge"].add_mutually_exclusive_group(required=True)
    for way in WAYS:
        ways.add_argument(f"--{way}", dest="way", action="store_const", const=way)
    pr["merge"].add_argument("--match-head-commit", required=True)
    repo["view"].add_argument("where", nargs="?")
    return top.parse_args(words)


def git(*words):
    return subprocess.run(["git", *words], capture_output=True, text=True).stdout.strip()


def here():
    """The repo of this folder"""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    sys.dont_write_bytecode = True
    import repo
    try:
        remote = repo.the_remote(".")
    except repo.Stop as e:
        raise Wrong(str(e)) from None
    return git("config", "--get", f"remote.{remote}.url") if remote else ""


def new_text(o):
    """What --title, --body and --body-file say, under the names of a Forgejo"""
    if o.body is not None and o.body_file is not None:
        raise Wrong("either --body or --body-file, and not both")
    body = o.body
    if o.body_file is not None:
        try:
            body = sys.stdin.read() if o.body_file == "-" else Path(o.body_file).read_text()
        except (OSError, ValueError) as e:
            raise Wrong(f"{o.body_file} cannot be read: {getattr(e, 'strerror', None) or e}") from None
    return {name: value for name, value in (("title", o.title), ("body", body)) if value is not None}


def print_fields(names, known, get, only):
    """`get` is asked only for fields that there are"""
    names = names.split(",")
    unknown = [name for name in [*names, *([only.removeprefix(".")] if only else [])] if name not in known]
    if unknown:
        raise Wrong(f"there is no field {', '.join(unknown)}. There is: {', '.join(known)}")
    if only and only.removeprefix(".") not in names:
        raise Wrong(f"{only} is not among the fields that --json names")
    got = get(names)
    value = got[only.removeprefix(".")] if only else {name: got[name] for name in names}
    print(value if isinstance(value, str) else json.dumps(value))


def main(words):
    o = typed(words)
    if o.group == "auth":
        return new_login(o.hostname) if o.act == "login" else for_git(o.word)
    where = o.repo or getattr(o, "where", None)
    n = getattr(o, "n", None)
    if n is not None:
        found = re.fullmatch(r"(?:(https?://.+)/pulls/)?#?(\d+)/?", n)
        if not found:
            raise Wrong(f"{n} is no number and no address of a pull request")
        n, where = found[2], where or found[1]
    forge = Forge(where or here())
    if o.group == "repo":
        def get(_):
            r = forge.call("GET")
            return {"viewerDefaultMergeMethod": r["default_merge_style"].upper(), "visibility": "PRIVATE" if r["private"] else "INTERNAL" if r["internal"] else "PUBLIC"}
        print_fields(o.json, REPO, get, o.jq)
    elif o.act == "view":
        print_fields(o.json, PULL, lambda names: forge.pull(n, names), o.jq)
    elif o.act == "create":
        new = new_text(o)
        if len(new) < 2 or not new["title"].strip():
            raise Wrong("a pull request needs --title, and --body or --body-file")
        new |= {"head": o.head or git("branch", "--show-current"), "base": o.base or forge.call("GET")["default_branch"]}
        if o.draft:
            new["title"] = "WIP: " + DRAFT.sub("", new["title"])
        try:
            print(forge.call("POST", "/pulls", new)["html_url"])
        except Refused as e:
            if e.code != 404:
                raise
            raise Refused(404, f"{forge.host} has no branch {new['head'] or '(this folder is on none)'} or no {new['base']} in {forge.repo}. Push it first") from None
    elif o.act == "edit":
        new = new_text(o)
        if not new:
            raise Wrong("say with --title, --body or --body-file what changes")
        if "title" in new and forge.raw(n)["draft"]:
            new["title"] = "WIP: " + DRAFT.sub("", new["title"])
        print(forge.call("PATCH", f"/pulls/{n}", new)["html_url"])
    elif o.act == "ready":
        pull = forge.raw(n)
        if pull["draft"]:
            pull = forge.call("PATCH", f"/pulls/{n}", {"title": DRAFT.sub("", pull["title"])})
        if pull["draft"]:
            raise Wrong(f"{forge.host} still calls it a draft, by its title: {pull['title']}")
        print(pull["html_url"])
    elif o.act == "merge":
        if not re.fullmatch(r"[0-9a-f]{40}([0-9a-f]{24})?", o.match_head_commit):
            raise Wrong(f"--match-head-commit takes the whole commit, and not {o.match_head_commit}")
        print(forge.merge(n, o.way, o.match_head_commit))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Wrong as e:
        sys.exit(str(e))
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nNothing has changed")
