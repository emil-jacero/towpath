#!/usr/bin/env python3
"""`gh` for a repo on a Forgejo: the words of GitHub's program that Towpath uses, with its names for the fields.

  forgejo.py auth login --hostname <host>            takes a token from a hidden question, or from its input
  forgejo.py auth logout --hostname <host>           forgets it. `--only-git`: git asks for no login here any more, and all of them stay
  forgejo.py auth status                             a line for each login: ok, differs or ?, its host, and why
  forgejo.py auth git-credential get                 git asks for the login here
  forgejo.py pr create [--draft] --title <text> --body <text> | --body-file <file> [--base <branch>] [--head <branch>]
  forgejo.py pr edit <n> [--title <text>] [--body <text> | --body-file <file>]
  forgejo.py pr ready <n>
  forgejo.py pr close <n> [--comment <text>]
  forgejo.py pr merge <n> --squash | --merge | --rebase | --rebase-merge | --fast-forward-only --match-head-commit <commit>
  forgejo.py pr view <n> --json <field>,... [-q .<field>]
  forgejo.py pr list [--state open | closed | merged | all] [--json <field>,...]
  forgejo.py issue create --title <text> --body <text> | --body-file <file>
  forgejo.py issue edit <n> [--title <text>] [--body <text> | --body-file <file>]
  forgejo.py issue close <n>
  forgejo.py issue view <n> --json <field>,... [-q .<field>]
  forgejo.py repo view [<host>/<owner>/<repo>] --json <field>,... [-q .<field>]

<n> is the number or the whole address. `-R <host>/<owner>/<repo>` names the repo, else the remote of this folder counts.
Without -R, only the pull request of the branch that is checked out is edited, made ready or closed: a forge that was set back
to a backup gives out its numbers again. A merge names the whole commit that was approved, and takes that version or nothing.

A computer knows a Forgejo when it has a login for it. The login stands under `forgejoTokens` in Plannotator's config.json,
because the Inbox reads it there too. It goes to that address only, and into no output.
"""
import contextlib
import functools
import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote, urlencode, urlsplit

WAYS = ("squash", "merge", "rebase", "rebase-merge", "fast-forward-only")
DRAFT = re.compile(r"^(\s*(\[wip\]|wip:))+\s*", re.I)   # a Forgejo knows a draft by its title
TOKEN = re.compile(r"[!-~]+")
LISTED = ("number", "state", "title", "body", "url", "author", "isDraft", "headRefName", "baseRefName", "mergeCommit")
PULL = (*LISTED, "headRefOid", "commits", "mergeStateStatus", "statusCheckRollup")
ISSUE = ("number", "state", "title", "body", "url")
REPO = ("viewerDefaultMergeMethod", "visibility")
GITHUB = {"github.com", "ssh.github.com"}


class Wrong(Exception):
    """Why something was not done, in words for the person"""


class Refused(Wrong):
    """The forge answered, and said no. `lacks`: the right that the login would need"""

    def __init__(self, code, why, lacks=None):
        super().__init__(why)
        self.code, self.lacks = code, lacks


class Silent(Wrong):
    """The forge did not answer, so nobody knows. `why` is that alone, without the word about what to do"""

    def __init__(self, why):
        super().__init__(f"{why}. Try again later")
        self.why = why


# ---- which Forgejo this computer knows

def near(host):
    """Whether an address is this computer itself. Only there a login goes over plain http"""
    return bool(re.fullmatch(r"(localhost|127(\.\d+){3})(:\d+)?", host))


def place(address):
    """(host, owner/repo) of a remote, or of what follows -R. None when it names no repo on a server"""
    found = re.search(r"^(?:(\w+)://)?(?:[^@/]*@)?([^/:.][^/:]*)(?::(\d+)(?=/))?[:/]+([^/:]+/[^/:]+?)(?:\.git)?/?$", address)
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


def names_of(host):
    """The names of a host for SSH: as it stands in an address, and as the person's own settings of ssh resolve it"""
    try:
        said = subprocess.run(["ssh", "-G", "--", host], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=10).stdout
    except (OSError, subprocess.TimeoutExpired):
        said = ""
    return {host, *re.findall(r"^hostname (\S+)$", said.lower(), re.M)}


@functools.cache
def home(address):
    """The repo behind the address of a remote as (host, owner/repo), when it is on a Forgejo that this computer knows, else None.

    An address for SSH can have another name than the forge. Then each forge is asked whether it has the repo and calls that address
    its own. When one gives no answer, nobody can say, and that is an error: a guess would send the work to another server."""
    there = place(address)
    if not there or there[0] in GITHUB:
        return None
    host, repo = there
    try:
        known = logins()
    except Wrong:
        if re.match(r"https?://", address) or not names_of(host) & GITHUB:
            raise
        return None
    if not known:
        return None
    if host in known:
        return there
    if re.match(r"https?://", address) or (names := names_of(host)) & GITHUB:
        return None
    open_question = None
    for name, (at, token) in known.items():
        try:
            found = ask(at, token, "GET", f"/repos/{quote(repo)}")
        except Refused as e:
            open_question = open_question or (None if e.code == 404 else e)
            continue
        except Silent as e:
            open_question = open_question or e
            continue
        by_ssh = place(found.get("ssh_url") or "")
        if names & {name.split(":")[0], by_ssh and by_ssh[0].split(":")[0]}:
            return name, repo
    if open_question:
        why = f"nobody can say now whose address {host} is: "
        raise Silent(why + open_question.why) if isinstance(open_question, Silent) else Wrong(why + str(open_question))
    return None


# ---- a question to it

# Every program of Towpath loads this file. What only a call to a forge needs is loaded there, so that no repo at GitHub waits for it.

def ask(at, token, method, path, body=None):
    """What the interface of a Forgejo answers"""
    import http.client
    import urllib.error
    import urllib.request

    class Stay(urllib.request.HTTPRedirectHandler):
        """The login goes to no other address, also when the forge points there"""

        def redirect_request(self, request, answer, code, words, headers, to):
            way, there = urlsplit(to)[:2]
            if (way, there) != urlsplit(at)[:2]:
                raise Refused(0, f"{host} points to another address, {clean(f'{way}://{there}')}, and the login does not go there")   # no code: it is no other name of the repo
            if method != "GET":   # it would go on as a question, and change nothing
                raise Refused(code, f"{host} points to another place")
            return super().redirect_request(request, answer, code, words, headers, to)

    host = urlsplit(at).netloc
    clean = lambda text: " ".join(str(text).replace(token, "…").split())   # a Forgejo repeats the token that it does not know
    question = urllib.request.Request(f"{at}/api/v1{path}", None if body is None else json.dumps(body).encode(), {"Authorization": f"token {token}", "Content-Type": "application/json"}, method=method)
    web = urllib.request.build_opener(Stay, *([urllib.request.ProxyHandler({})] if at.startswith("http:") else []))
    try:
        with web.open(question, timeout=15 if method == "GET" else 30) as answer:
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
            raise Refused(403, f"the login of this computer for {host} lacks the right {lacks[1]}. Make a token with write:repository and write:issue, and give it to `towpath login {host}`", lacks[1]) from None
        raise Refused(e.code, f"{host} refused it: {e.code} {said or e.reason}") from None
    except (OSError, http.client.HTTPException) as e:
        raise Silent(f"{host} does not answer: {clean(getattr(e, 'reason', None) or e or type(e).__name__)}") from None
    try:
        return json.loads(text or "null")
    except ValueError:
        raise Silent(f"{host} gave an answer that is not from a Forgejo") from None


class Forge:
    """One repo on a Forgejo"""

    def __init__(self, there):
        self.host, self.repo = there
        known = logins().get(self.host)
        if self.host in GITHUB:
            raise Wrong(f"{self.repo} is on GitHub, and `gh` speaks to that")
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
            if e.code == 404:
                with contextlib.suppress(Silent):
                    self.call("GET")   # says it, when it is the repo that is not there
            raise

    def all(self, path, within=None, **more):
        """All pages of a list. How long one is, the forge decides, so only an empty one is the end"""
        out, page = [], 1
        while True:
            part = self.call("GET", f"{path}?{urlencode(more | {'limit': 50, 'page': page})}")
            if within:
                part = (part or {}).get(within)
            if not part:
                return out
            out, page = out + part, page + 1

    def raw(self, n, kind="pulls"):
        """A pull request or an issue, as the forge says it"""
        what = {"pulls": "pull request", "issues": "issue"}[kind]
        try:
            found = self.call("GET", f"/{kind}/{n}")
        except Refused as e:
            if e.code == 404 and "has no repo" not in str(e):
                raise Refused(404, f"{self.repo} has no {what} {n} on {self.host}") from None
            raise
        if kind == "issues" and found.get("pull_request"):   # the two share their numbers
            raise Refused(404, f"{n} is a pull request in {self.repo} on {self.host}, and no issue")
        return found

    def pull(self, n, fields):
        """A pull request, with the names that gh has for its fields"""
        p = self.raw(n)
        is_open = p["state"] == "open"
        for _ in range(20):   # right after a push the forge still works out whether it can be merged
            if "mergeStateStatus" not in fields or not is_open or p["mergeable"] or p["draft"]:
                break
            time.sleep(0.25)
            p = self.raw(n)
        out, head = plain(p), p["head"]["sha"]
        if not is_open and set(fields) - set(LISTED):   # a Forgejo names the newest commit of the branch, also one that came after the merge
            head = next(ref["object"]["sha"] for ref in self.call("GET", f"/git/refs/pull/{p['number']}/head"))
        out["headRefOid"] = head
        if {"statusCheckRollup", "mergeStateStatus"} & set(fields):
            checks = [{"name": c["context"], "state": c["status"].upper()} for c in self.all(f"/commits/{head}/status", "statuses")]
            out["statusCheckRollup"] = checks
            out["mergeStateStatus"] = "DRAFT" if p["draft"] else "DIRTY" if not p["mergeable"] else "UNSTABLE" if failed(checks) else "CLEAN"
        if "commits" in fields:
            out["commits"] = [{"oid": c["sha"], "authors": [{"login": (c.get("author") or {}).get("login"), "email": c["commit"]["author"]["email"]}]} for c in self.all(f"/pulls/{n}/commits")]
        return out

    def merge(self, n, way, commit):
        """Merges this version or nothing, and says what became of it"""
        look = lambda *more: self.pull(n, ("state", "headRefOid", *more))
        try:
            pull = look("mergeStateStatus")
        except Silent as e:
            raise Silent(f"{e.why}. Nothing was merged") from None
        already = lambda: pull["state"] == "MERGED" and pull["headRefOid"] == commit and f"Pull request {n} was merged already, in the version {commit}, as {pull['mergeCommit']['oid']}"
        if already():
            return already()
        why = f"it is {pull['state'].lower()}" if pull["state"] != "OPEN" else "it is still a draft" if pull["isDraft"] else \
            f"it stands at {pull['headRefOid']}, and not at {commit}" if pull["headRefOid"] != commit else \
            f"these checks did not end well: {', '.join(failed(pull['statusCheckRollup']))}" if failed(pull["statusCheckRollup"]) else \
            "it does not fit onto the main branch as that is now" if pull["mergeStateStatus"] == "DIRTY" else \
            f"{pull['baseRefName']} has work that it does not have, and this repo takes only what comes after that. Take it in, check it again, and have it approved again" if way == "fast-forward-only" and self.went_on(n) else None
        if why:
            raise Wrong(f"Not merged: {why}")
        lost, tries = None, 20
        while tries:
            try:
                self.call("POST", f"/pulls/{n}/merge", {"Do": way, "head_commit_id": commit})
                tries = 0
            except Refused as e:
                tries -= 1
                if "try again later" not in str(e) or not tries:   # it says that after another merge, while it looks at all open ones anew
                    with contextlib.suppress(Wrong):
                        pull = look()   # another press can have been faster
                    if already():
                        return already()
                    raise Refused(e.code, f"Not merged: {e}. The page of the pull request shows what it waits for: {pull['url']}" if e.code == 405 else f"Not merged: {e}") from None
                time.sleep(0.5)
            except Silent as e:   # it can have done it all the same
                lost, tries = e, 0
        for _ in range(10 if lost else 1):   # what stands before the forge can give up while the forge still merges
            try:
                pull = look()
            except Wrong as e:
                raise Silent(f"{getattr(lost or e, 'why', e)}. Whether pull request {n} was merged is not known. Look at {pull['url']}") from None
            if pull["state"] == "MERGED":
                break
            time.sleep(0.5)
        else:
            raise Wrong(f"{lost.why if lost else f'{self.host} took the merge, and has not done it'}. Pull request {n} is not merged up to now: {pull['url']}. The same command again merges it once at most")
        return f"Merged: pull request {n} in the version {pull['headRefOid']}, as {pull['mergeCommit']['oid']}"

    def went_on(self, n):
        """Whether the branch that a pull request goes to has work that this one does not have"""
        p = self.raw(n)
        return self.call("GET", f"/branches/{quote(p['base']['ref'], safe='')}")["commit"]["id"] != p["merge_base"]

    def make(self, path, new):
        """Something new. Gives back its address"""
        try:
            return self.call("POST", path, new)["html_url"]
        except (Silent, KeyError, TypeError) as e:
            raise Silent(f"{getattr(e, 'why', f'{self.host} gave an answer that is not from a Forgejo')}. Whether it was made is not known. Look there before you do it again") from None


def plain(p):
    """What a Forgejo says about a pull request, with the names that gh has"""
    branch = p["head"]["ref"]
    if branch.startswith("refs/pull/"):   # the branch is gone, and its name stands here
        branch = p["head"]["label"]
    return {
        "number": p["number"], "state": "MERGED" if p["merged"] else p["state"].upper(), "title": DRAFT.sub("", p["title"]) if p["draft"] else p["title"], "body": p["body"], "url": p["html_url"],
        "author": {"login": p["user"]["login"], "is_bot": False}, "isDraft": p["draft"], "headRefName": branch, "baseRefName": p["base"]["ref"], "mergeCommit": {"oid": p["merge_commit_sha"]} if p["merged"] else None,
    }


def failed(checks):
    return [f"{c['name']} ({c['state'].lower()})" for c in checks if c["state"] not in ("SUCCESS", "SKIPPED")]


# ---- the login

# A change to something that is not there. A Forgejo looks at the rights first, so its answer tells them, and nothing is written.
RIGHTS = {"write:repository": ("PATCH", "/repos/{0}/{0}"), "write:issue": ("PATCH", "/repos/{0}/{0}/issues/1")}
# With these an agent could make repos, change its own account, or worse
TOO_MANY = {"write:organization": ("PATCH", "/orgs/{0}"), "write:user": ("DELETE", "/user/following/{0}"), "write:package": ("DELETE", "/packages/{0}/generic/x/1"), "write:admin": ("DELETE", "/admin/users/{0}")}
ASKS = r"forgejo\.py'? auth git-credential$"   # how git's settings name this program


def has(at, token, method, path):
    """Whether a token has the right to such a change"""
    import secrets
    try:
        ask(at, token, method, path.format(f"nobody-{secrets.token_hex(8)}"), {})
    except Refused as e:
        if e.code != 404 and not e.lacks:
            raise
        return not e.lacks
    raise Wrong(f"{urlsplit(at).netloc} does not answer as a Forgejo does")


def may(at, token):
    """The rights that Towpath needs and this token lacks, and those that it has and Towpath does not need"""
    try:
        found = ask(at, token, "GET", "/version")
    except Refused as e:
        if e.code != 404:
            raise
        found = None
    if not isinstance(found, dict) or "version" not in found:   # any server can say that something is not there
        raise Wrong(f"{urlsplit(at).netloc} does not answer as a Forgejo does")
    more = []
    for right, change in TOO_MANY.items():
        with contextlib.suppress(Refused):   # such as an account that may not do it with any token
            more += [right] if has(at, token, *change) else []
    return [right for right, change in RIGHTS.items() if not has(at, token, *change)], more


def owned(at, token):
    """A repo whose settings this account may change, or None when none is seen. That of the agents may only write into the repos"""
    with contextlib.suppress(Wrong, KeyError, TypeError):   # only a warning hangs on it
        for page in range(1, 11):   # a public forge can have very many
            found = ask(at, token, "GET", f"/repos/search?limit=50&page={page}")["data"]
            if its_own := [r["full_name"] for r in found or [] if (r.get("permissions") or {}).get("admin")]:
                return its_own[0]
            if not found:
                break
    return None


def bare(address):
    """The host in an address, also when it is only that"""
    return address.rpartition("://")[2].strip("/").lower().removesuffix(":443")


def host_of(text):
    """(https or http, host) of what somebody typed as a host"""
    way, name = text.rpartition("://")[0], bare(text)
    if way not in ("", "https", "http") or not re.fullmatch(r"[\w.-]+(:\d+)?", name):
        raise Wrong(f"{text.rpartition('@')[2]} is no host, such as git.example.org")   # a login can stand before the @
    return way or ("http" if near(name) else "https"), name


def new_login(text):
    import getpass
    way, name = host_of(text)
    if name in GITHUB:
        raise Wrong(f"{name} is GitHub, and gh has the login for that: gh auth login")
    if way == "http" and not near(name):
        raise Wrong(f"a login does not go over plain http. Take https://{name}")
    config()   # before the question, so that nobody types for nothing
    given = getpass.getpass(f"The token of the agents' account on {name} (it does not show): ") if sys.stdin.isatty() else sys.stdin.read()
    at, token = f"{way}://{name}", given.strip()
    if not TOKEN.fullmatch(token):
        raise Wrong(f"{'that is no token' if token else 'no token came'}. Nothing has changed")
    try:
        (lacks, more), its_own = may(at, token), owned(at, token)
    except Silent as e:
        raise Silent(f"{e.why}. Nothing has changed") from None
    except Wrong as e:
        raise Wrong(f"{f'{name} does not know this token' if getattr(e, 'code', None) == 401 else e}. Nothing has changed") from None
    if lacks:
        raise Wrong(f"this token lacks {' and '.join(lacks)}. Nothing has changed.\nThe rights of a token for Towpath: {' and '.join(RIGHTS)}")
    keep(lambda known: {address: old for address, old in known.items() if address == at or bare(address) != name} | {at: token})
    try:
        tell_git(at, token)
    except Wrong as e:
        raise Wrong(f"Towpath and the Inbox use this login from now on, and git does not: {e}") from None
    print(f"{name} knows this login. git, Towpath and the Inbox use it from now on. It has the rights {' and '.join(RIGHTS)}")
    if more:
        print(f"It also has {' and '.join(more)}. That is more than Towpath needs, and each agent can use it. Better make a token with the two rights alone, and call this again")
    if its_own:
        print(f"Its account may change the settings of repos there, such as {its_own}, and with this login each agent may too, also those that protect the main branch. When that is your own account, make a token as the account of the agents, and call this again")


def forget(text):
    """Takes out the login of one host, wherever it stands. It asks no forge, so it also works for one that is gone"""
    name = host_of(text)[1]
    held = any(bare(address) == name for address in config().get("forgejoTokens", {}))
    if held:
        keep(lambda known: {address: token for address, token in known.items() if bare(address) != name})
    if not forget_git(name) and not held:
        return print(f"this computer has no login for {name}. Nothing has changed")
    print(f"this computer has no login for {name} any more, and git goes there as before")
    if held:
        print("The token itself works until it is deleted there, in the settings of the agents' account")


def status():
    """One line for each login. Says whether all is well"""
    marks = []
    for host, (at, token) in logins().items():
        try:
            lacks = may(at, token)[0]
            mark, why = ("differs", f"it lacks {' and '.join(lacks)}") if lacks else ("ok", "the forge knows it, and git uses it") if git_uses(at, token) else ("differs", "git does not use it")
        except Silent as e:
            mark, why = "?", e.why
        except Wrong as e:
            mark, why = "differs", "the forge does not know it" if getattr(e, "code", None) == 401 else str(e)
        print(mark, host, why + (f". To put it right: towpath login {host}" if mark == "differs" else ""), sep="\t")
        marks.append(mark)
    return set(marks) <= {"ok"}


@contextlib.contextmanager
def in_place_of(to, mode):
    """A file to fill, which then takes the place of `to` in one step. Until then nobody else can read it"""
    import tempfile
    part = None
    try:
        to.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        number, part = tempfile.mkstemp(dir=to.parent, prefix=f".{to.name}-")
        os.close(number)
        yield Path(part)
        os.chmod(part, mode)
        os.replace(part, to)
    except BaseException as e:
        if part:
            Path(part).unlink(missing_ok=True)
        if isinstance(e, OSError):
            raise Wrong(f"{to} cannot be written: {e.strerror}") from None
        raise


def keep(change):
    """Writes the logins anew into Plannotator's file, for this user alone. A link stays a link"""
    held = config()   # as it is now: Plannotator writes there too, also while somebody types a token
    known = change(held.get("forgejoTokens", {}))
    held = held | {"forgejoTokens": known} if known else {name: value for name, value in held.items() if name != "forgejoTokens"}
    with in_place_of(file().resolve(), 0o600) as part:
        part.write_text(json.dumps(held, indent=2, ensure_ascii=False) + "\n")


def git_config(*words):
    done = subprocess.run(["git", "config", *words], capture_output=True, text=True)
    if done.returncode not in (0, 1):   # 1: there is none
        raise Wrong(f"git's settings could not be read or changed: {done.stderr.strip()}")
    return done.stdout


def git_uses(at, token):
    """Whether git goes to this address with this login. git itself says it, and it asks nobody for that"""
    way, host = at.split("://")
    alone = {"GIT_TERMINAL_PROMPT": "0", "GIT_ASKPASS": "", "GCM_INTERACTIVE": "never"}
    try:
        said = subprocess.run(["git", "credential", "fill"], input=f"protocol={way}\nhost={host}\n\n", capture_output=True, text=True, env=os.environ | alone, cwd="/", timeout=30).stdout
    except subprocess.TimeoutExpired:
        return False
    return f"password={token}" in said.splitlines()


def tell_git(at, token):
    """git asks this program for the login of this address, and none that it would ask else. The empty entry makes it forget those"""
    if git_uses(at, token):
        return
    forget_git(bare(at))
    for value in ("", f"!{shlex.quote(os.path.abspath(__file__))} auth git-credential"):
        git_config("--global", "--add", f"credential.{at}.helper", value)
    if not git_uses(at, token):
        raise Wrong("something else in its settings comes first. To see them: git config --show-origin --get-regexp '^credential'")


def forget_git(host=None):
    """Takes out what `tell_git` put there, for one host or for all, and gives back the hosts. What the person has there stays as it stands"""
    import secrets
    found, hosts = git_config("--global", "--show-origin", "-z", "--get-regexp", r"^credential\..+\.helper$", ASKS).split("\0"), []
    for path, name in dict.fromkeys((path, entry.partition("\n")[0]) for path, entry in zip(found[::2], found[1::2])):
        of = bare(name.removeprefix("credential.").removesuffix(".helper"))
        if host in (None, of):
            hosts.append(of)
            to, mark = Path(path.removeprefix("file:")).resolve(), f"towpath-{secrets.token_hex(8)}"
            with in_place_of(to, to.stat().st_mode & 0o777) as part:
                part.write_bytes(to.read_bytes())
                git_config("--file", str(part), "--replace-all", name, mark, ASKS)
                # The empty entry before ours. git can take out all empty ones or none, and one of them may be the person's
                part.write_bytes(re.sub(rb"(?m)^[ \t]*helper[ \t]*=[ \t]*\n(?=.*%s)" % mark.encode(), b"", part.read_bytes()))
                git_config("--file", str(part), "--unset-all", name, mark)
    return hosts


def for_git(word):
    """git hands in what it needs, line by line. It keeps nothing here, and forgets nothing either. `erase` comes when the forge did not take the login"""
    wants = dict(line.split("=", 1) for line in sys.stdin.read().splitlines() if "=" in line)
    known = logins().get(wants.get("host", "").lower().removesuffix(":443"))
    if word == "get" and known and urlsplit(known[0]).scheme == wants.get("protocol"):
        print(f"username=towpath\npassword={known[1]}")
    if word == "erase" and known and wants.get("password") == known[1]:
        host = bare(known[0])
        print(f"{host} does not know the login of this computer. `towpath login {host}` takes a new one", file=sys.stderr)


# ---- what is typed

def typed(words):
    import argparse

    class Words(argparse.ArgumentParser):
        def error(self, message):
            raise Wrong(f"{message}. This is what forgejo.py knows:\n\n{__doc__.split(chr(10) * 2)[1]}")

    top = Words(add_help=False, allow_abbrev=False)
    groups = top.add_subparsers(dest="group", required=True, metavar="auth, pr, issue or repo")
    text = lambda p: [p.add_argument(f"--{name}") for name in ("title", "body", "body-file")]
    fields = lambda p: [p.add_argument("--json", required=True), p.add_argument("-q", "--jq")]

    def group(name, acts):
        of = groups.add_parser(name, add_help=False, allow_abbrev=False).add_subparsers(dest="act", required=True, metavar=" or ".join(acts))
        out = {act: of.add_parser(act, add_help=False, allow_abbrev=False) for act in acts}
        if name != "auth":
            for p in out.values():
                p.add_argument("-R", "--repo")
        return out

    auth, repo = group("auth", ["login", "logout", "status", "git-credential"]), group("repo", ["view"])
    pr, issue = group("pr", ["create", "edit", "ready", "close", "merge", "view", "list"]), group("issue", ["create", "edit", "close", "view"])
    auth["login"].add_argument("--hostname", required=True)
    of = auth["logout"].add_mutually_exclusive_group(required=True)
    of.add_argument("--hostname")
    of.add_argument("--only-git", action="store_true")
    auth["git-credential"].add_argument("word")
    for act, p in [*pr.items(), *issue.items()]:
        if act not in ("create", "list"):
            p.add_argument("n")
    pr["close"].add_argument("--comment")
    pr["list"].add_argument("--state", choices=("open", "closed", "merged", "all"), default="open")
    pr["list"].add_argument("--json")
    for of in (pr, issue):
        text(of["create"]), text(of["edit"]), fields(of["view"])
    fields(repo["view"])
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
    """The repo of this folder as (host, owner/repo), or None"""
    sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
    sys.dont_write_bytecode = True
    import repo
    try:
        remote = repo.the_remote(".")
    except repo.Stop:   # no git repo
        return None
    address = git("config", "--get", f"remote.{remote}.url") if remote else ""
    return home(address) or place(address)


def which(o):
    """The repo and the number that are meant. `-R` and a whole address name the repo, else it is the one of this folder"""
    n, of = getattr(o, "n", None), None
    if n is not None:
        kind, what = ("issues", "an issue") if o.group == "issue" else ("pulls", "a pull request")
        found = re.fullmatch(rf"(?:(https?://.+)/{kind}/)?#?(\d+)/?", n)
        if not found:
            raise Wrong(f"{n} is no number and no address of {what} on a Forgejo")
        of, n = found.groups()
    named = o.repo or getattr(o, "where", None) or of
    there = place(named) if named else here()
    if not there:
        raise Wrong(f"{re.sub(r'//[^@/]*@', '//', named)} names no repo as <host>/<owner>/<repo>" if named else "this folder has no repo with a server. Name one with -R <host>/<owner>/<repo>")
    return Forge(there), n


def of_this_branch(forge, n, pull):
    """Refuses a pull request of another branch than the one checked out here. A number, and an address with it, can belong to another one since it was written down"""
    try:
        if here() != (forge.host, forge.repo):
            return
    except Silent:   # the forge answers, so this is about another one
        return
    ours, theirs = git("branch", "--show-current"), plain(pull)["headRefName"]
    if ours != theirs:
        raise Wrong(f"pull request {n} is of the branch {theirs}, and this folder stands on {ours or 'no branch'}. Look whether it is yours. When it is meant all the same, name the repo with -R {forge.host}/{forge.repo}")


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


def on_login(o):
    if o.act == "login":
        new_login(o.hostname)
    elif o.act == "status":
        sys.exit(not status())
    elif o.act == "git-credential":
        for_git(o.word)
    elif o.hostname is not None:
        forget(o.hostname)
    elif hosts := forget_git():
        print(f"git asks Towpath no more for its login on {' and '.join(hosts)}. The login itself stays in {file()}, because the Inbox uses it")


def on_issue(forge, n, o):
    if o.act == "view":
        found = forge.raw(n, "issues")
        return print_fields(o.json, ISSUE, lambda _: {"number": found["number"], "state": found["state"].upper(), "title": found["title"], "body": found["body"], "url": found["html_url"]}, o.jq)
    if o.act == "create":
        new = new_text(o)
        if len(new) < 2 or not new["title"].strip():
            raise Wrong("an issue needs --title, and --body or --body-file")
        return print(forge.make("/issues", new))
    forge.raw(n, "issues")
    new = {"state": "closed"} if o.act == "close" else new_text(o)
    if not new:
        raise Wrong("say with --title, --body or --body-file what changes")
    print(forge.call("PATCH", f"/issues/{n}", new)["html_url"])


def main(words):
    o = typed(words)
    if o.group == "auth":
        return on_login(o)
    try:
        forge, n = which(o)
    except Silent as e:
        raise Silent(f"{e.why}. Nothing was merged") if o.act == "merge" else e from None
    if o.group == "issue":
        return on_issue(forge, n, o)
    if o.act in ("edit", "ready", "close"):
        pull = forge.raw(n)
        if not o.repo:
            of_this_branch(forge, n, pull)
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
            print(forge.make("/pulls", new))
        except Refused as e:
            if e.code == 409 and (there := [p["html_url"] for p in forge.all("/pulls", state="open") if p["head"]["ref"] == new["head"]]):
                raise Refused(409, f"the branch {new['head']} has an open pull request already: {', '.join(there)}") from None
            if e.code != 404 or "has no repo" in str(e):
                raise
            raise Refused(404, f"{forge.host} has no branch {new['head'] or '(this folder is on none)'} or no {new['base']} in {forge.repo}. Push it first") from None
    elif o.act == "edit":
        new = new_text(o)
        if not new:
            raise Wrong("say with --title, --body or --body-file what changes")
        if "title" in new and pull["draft"]:
            new["title"] = "WIP: " + DRAFT.sub("", new["title"])
        print(forge.call("PATCH", f"/pulls/{n}", new)["html_url"])
    elif o.act == "ready":
        if pull["draft"]:
            pull = forge.call("PATCH", f"/pulls/{n}", {"title": DRAFT.sub("", pull["title"])})
        if pull["draft"]:
            raise Wrong(f"{forge.host} still calls it a draft, by its title: {pull['title']}")
        print(pull["html_url"])
    elif o.act == "close":
        if pull["merged"]:
            raise Wrong(f"pull request {n} is merged already")
        if pull["state"] == "open":
            if o.comment:
                forge.call("POST", f"/issues/{n}/comments", {"body": o.comment})
            forge.call("PATCH", f"/pulls/{n}", {"state": "closed"})
        print(pull["html_url"])
    elif o.act == "list":
        found = [plain(p) for p in forge.all("/pulls", state="closed" if o.state == "merged" else o.state) if o.state != "merged" or p["merged"]]
        if o.json:
            unknown = set(names := o.json.split(",")) - set(LISTED)
            if unknown:
                raise Wrong(f"a list has no field {', '.join(sorted(unknown))}. There is: {', '.join(LISTED)}")
            print(json.dumps([{name: p[name] for name in names} for p in found]))
        else:
            for p in found:
                print(p["number"], p["title"], p["headRefName"], "DRAFT" if p["isDraft"] and p["state"] == "OPEN" else p["state"], sep="\t")
            if not found:
                print(f"{forge.repo} has none", file=sys.stderr)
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
