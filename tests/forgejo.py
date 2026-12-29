#!/usr/bin/env python3
"""Tries Towpath in repos on a real Forgejo, while GitHub is out of reach.   python3 tests/forgejo.py [check ...]

The program Forgejo is taken out of its image and runs on this computer, in a network that holds nothing else. So it needs
Docker, but only for the first run of a version. FORGEJO=<version> takes another one than 15.0.15, and PROGRAM=<file> takes
the program from there.

Each check has a repo and a home folder of its own. A command of the agent goes to the guard first, as in Claude Code, and git
asks its own check before a push. `gh` is a stand-in that notes its calls and fails: in a repo on the forge none may come.
What the person does, and what the forge holds in the end, goes over the forge's own interface and never through the program
that is tried. Only branches are pushed.
"""
import base64
import json
import os
import pty
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import CACHE, REPO, judge, until  # noqa: E402
from ships import MERGE  # noqa: E402

GUARDS = REPO / "guides/towpath-guards"
FORGEJO, TOWPATH = GUARDS / "forgejo.py", GUARDS / "repo.py"
VERSION = os.environ.get("FORGEJO", "15.0.15")
HOST = "127.0.0.1:3000"
AT = f"http://{HOST}"
INI = f"""RUN_MODE = prod
[server]
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3000
ROOT_URL = {AT}/
DISABLE_SSH = true
OFFLINE_MODE = true
[database]
DB_TYPE = sqlite3
[security]
INSTALL_LOCK = true
[service]
REQUIRE_SIGNIN_VIEW = true
[actions]
ENABLED = false
[log]
LEVEL = Error
"""
TITLE = "feat: wash at night"
TEXT = 'The machines wash at night, für alle in the house. "Quiet" ones first.\n\n**In work.** A piece is ticked off when it was seen to work.\n\n- [ ] 1. `one`\n- [ ] 2. two\n'
TICKED = TEXT.replace("- [ ] 1.", "- [x] 1.")
KEPT = {"starAsk": {"answer": "not-now"}}   # what Plannotator has written into its file before
NOBODYS = "0" * 40   # a token that the forge does not know. It repeats it in its answer
TOKEN = {}   # by account: marta is the person and owns the forge, `agents` is the account of all agents
TRY = None


# ---- the forge

def program():
    """The program Forgejo, out of its image. It stays in the cache for the next run"""
    kept = Path(os.environ.get("PROGRAM") or CACHE / f"forgejo-{VERSION}")
    if not kept.exists():
        docker = lambda *words: subprocess.run(["docker", *words], check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
        box, part = docker("create", f"code.forgejo.org/forgejo/forgejo:{VERSION}-rootless"), kept.with_name(f"{kept.name}.{os.getpid()}")
        try:
            docker("cp", f"{box}:/app/gitea/gitea", str(part))
            part.rename(kept)
        finally:
            docker("rm", box)
    return kept


def call(method, path, body=None, by="marta"):
    """The forge's own interface"""
    ask = urllib.request.Request(f"{AT}/api/v1{path}", None if body is None else json.dumps(body).encode(),
                                 {"Content-Type": "application/json", "Authorization": f"token {TOKEN[by]}"}, method=method)
    try:
        with urllib.request.urlopen(ask, timeout=30) as answer:
            return json.loads(answer.read() or "null")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"the forge refused {method} {path}: {e.code} {e.read().decode()[:300]}") from e


def start(forgejo, folder):
    """Starts the forge, with the two accounts and the organisation that has the repos"""
    (folder / "custom/conf").mkdir(parents=True)
    (folder / "custom/conf/app.ini").write_text(INI)
    env = {"PATH": os.environ["PATH"], "HOME": str(folder), "USER": os.environ.get("USER", "git"), "FORGEJO_WORK_DIR": str(folder)}

    def healthy():
        assert web.poll() is None, "Forgejo ended: " + (folder / "web.log").read_text()[-1000:]
        try:
            return urllib.request.urlopen(f"{AT}/api/healthz", timeout=5).status == 200
        except OSError:
            return False

    def account(name, rights, *more):
        admin = lambda *words: subprocess.run([forgejo, "admin", "user", *words], env=env, cwd=folder, check=True, stdout=subprocess.PIPE, text=True).stdout
        admin("create", "--username", name, "--password", f"Try-{os.urandom(8).hex()}", "--email", f"{name}@example.org", "--must-change-password=false", *more)
        TOKEN[name] = admin("generate-access-token", "--username", name, "--token-name", "t", "--scopes", rights, "--raw").split()[-1]

    with open(folder / "web.log", "w") as log:
        web = subprocess.Popen(["setpriv", "--pdeathsig", "KILL", forgejo, "web"],   # it ends with this test, also when that is killed
                               env=env, cwd=folder, stdout=log, stderr=log)
    try:
        assert until(healthy, 60, 0.1), "Forgejo does not come up: " + (folder / "web.log").read_text()[-1000:]
        account("marta", "all", "--admin")
        account("agents", "write:repository,write:issue")
        call("POST", "/orgs", {"username": "house", "visibility": "private"})
    except BaseException:
        web.kill()
        raise
    return web


class Laundry:
    """A repo on the forge, and the home folder of a session of Claude Code that works in a clone of it, on the branch `night`.

    `login`: the login is there already, for Towpath and for git. Without it there is no clone either."""

    def __init__(self, name, login=True):
        self.name, self.home, self.at, self.repo = name, TRY / name, TRY / name / name, f"/repos/house/{name}"
        call("POST", "/orgs/house/repos", {"name": name, "private": True, "auto_init": True, "default_branch": "main"})
        call("PUT", f"{self.repo}/collaborators/agents", {"permission": "write"})
        call("PATCH", self.repo, {"default_merge_style": "squash"})
        self.by_marta("towpath.toml", MERGE)
        call("POST", f"{self.repo}/branch_protections", {"rule_name": "main", "enable_push": True, "enable_push_whitelist": True, "push_whitelist_usernames": ["marta"], "enable_merge_whitelist": True, "merge_whitelist_usernames": ["agents"]})
        self.env = session(self.home, '#!/bin/sh\necho "gh $*" >> "$HOME/called"\necho "error connecting to api.github.com" >&2\nexit 1\n')
        self.config = self.home / ".plannotator/config.json"
        self.thread = self.home / ".towpath/threads" / name / "night"
        self.thread.mkdir(parents=True)
        (self.thread / "journal.md").write_text(f"# Wash at night\n\n**Project:** {self.at} · **Pull request:** none · **Messages:** none\n**Next:** Build\n")
        if login:
            self.config.parent.mkdir()
            self.config.write_text(json.dumps(KEPT | {"forgejoTokens": {AT: TOKEN["agents"]}}))
            self.config.chmod(0o600)
            (self.home / "for-git").write_text(f"http://agents:{TOKEN['agents']}@{HOST}\n")   # not from the program that is tried
            self.do(f"git config --global credential.{AT}.helper 'store --file {self.home}/for-git'", cwd=self.home)
            self.do(f"git clone -q {AT}/house/{name}.git", cwd=self.home)
            self.do("git switch -q -c night")
            self.commit("one")
            self.do("git push -q -u origin night")

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        if not kind:
            called = self.home / "called"
            assert not called.exists(), "GitHub's program was called: " + called.read_text()

    def do(self, command, give="", good=True, cwd=None):
        """Runs a command of the agent, as Claude Code does. Gives back what it prints, or all that it says when it has to fail"""
        cwd = cwd or self.at
        asked = subprocess.run([GUARDS / "leave-to-person.py"], input=json.dumps({"tool_name": "Bash", "session_id": "s1", "cwd": str(cwd), "tool_input": {"command": command}}),
                               capture_output=True, text=True, env=self.env)
        assert asked.returncode == 0 and not asked.stdout, f"the guard stopped {command}: {asked.stdout}{asked.stderr}"
        done = subprocess.run(["bash", "-c", command], input=give, capture_output=True, text=True, cwd=cwd, env=self.env, timeout=120)
        said = done.stdout + done.stderr
        assert TOKEN["agents"] not in said and NOBODYS not in said, f"a token stands in what this says: {command}"
        assert (done.returncode == 0) == good, f"{'failed' if good else 'was not refused'}: {command}: {said.strip()}"
        return (done.stdout if good else said).strip()

    def commit(self, name):
        (self.at / name).write_text(name)
        self.do(f"git add {name} && git commit -qm 'feat: {name}'")

    def by_marta(self, file, text):
        """The person changes a file on the main branch, on the page of the forge"""
        return call("POST", f"{self.repo}/contents/{file}", {"message": file, "content": base64.b64encode(text.encode()).decode(), "branch": "main"})

    def open(self, title="WIP: " + TITLE, branch="night"):
        """A pull request that is there already"""
        return call("POST", f"{self.repo}/pulls", {"title": title, "body": TEXT, "head": branch, "base": "main"}, by="agents")["number"]

    def pull(self, number=1):
        """What the forge holds of a pull request, its text with the ends of lines as they were written"""
        pull = call("GET", f"{self.repo}/pulls/{number}")
        return pull | {"body": pull["body"].replace("\r\n", "\n")}

    def main(self):
        return call("GET", f"{self.repo}/branches/main")["commit"]["id"]

    def head(self):
        return self.do("git rev-parse HEAD")

    def logins(self):
        """The logins that stand in Plannotator's file"""
        assert self.config.exists(), "Plannotator's file is not there"
        assert self.config.stat().st_mode & 0o777 == 0o600, f"others can read the token: {self.config.stat().st_mode & 0o777:o}"
        return json.loads(self.config.read_text()).get("forgejoTokens")


def session(home, gh):
    """A throwaway home folder, and what the environment of a session of Claude Code holds there, with the guards of this version"""
    (home / "bin").mkdir(parents=True)
    (home / "bin/gh").write_text(gh)
    (home / "bin/gh").chmod(0o755)
    (home / ".gitconfig").write_text("[user]\n\tname = T\n\temail = t@example.org\n")
    subprocess.run([REPO / "installer/settings", home / "settings.json", "guards", "put", GUARDS, home / "sessions"], check=True)
    # What stands in the environment of this test, such as a session of Claude Code, stays out.
    return {"PATH": f"{home}/bin:{os.environ['PATH']}", "HOME": str(home), "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1", "GIT_TERMINAL_PROMPT": "0",
            "CLAUDE_CODE_SESSION_ID": "s1", "TOWPATH_SESSIONS": str(home / "sessions")} | json.loads((home / "settings.json").read_text())["env"]


# ---- the login

def login():
    """the login is tried, and stands in Plannotator's file for this user alone"""
    with Laundry("login", login=False) as l:
        ask = f"{FORGEJO} auth login --hostname {HOST}"
        l.do(ask, give=TOKEN["agents"] + "\n", cwd=l.home)
        assert l.logins() == {AT: TOKEN["agents"]}, l.logins()
        # Once more, into the file as Plannotator writes it: others can read that one, and it holds more
        l.config.write_text(json.dumps(KEPT | {"forgejoTokens": {"https://git.example.org": "another"}}))
        l.config.chmod(0o644)
        for _ in range(2):
            l.do(ask, give=TOKEN["agents"] + "\n", cwd=l.home)
            assert l.logins() == {"https://git.example.org": "another", AT: TOKEN["agents"]}, l.logins()
            assert json.loads(l.config.read_text()).items() >= KEPT.items(), "what Plannotator had written is gone"
        before = l.config.read_text()
        for what, token in (("a token that the forge does not know", NOBODYS), ("no token", "")):
            l.do(ask, give=token + "\n", cwd=l.home, good=False)
            assert l.config.read_text() == before, f"{what} changed the login that was there"


def login_by_hand():
    """somebody who types the token does not see it on the screen"""
    with Laundry("by-hand", login=False) as l:
        ours, theirs = pty.openpty()
        asks = subprocess.Popen([FORGEJO, "auth", "login", "--hostname", HOST], env=l.env, cwd=l.home, stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
        os.close(theirs)
        said, given = "", False
        try:
            while part := os.read(ours, 4096).decode():
                said += part
                if not given:
                    time.sleep(0.5)   # until the whole question stands there and the screen shows nothing that is typed
                    os.write(ours, TOKEN["agents"].encode() + b"\n")
                    given = True
        except OSError:   # so a terminal ends
            pass
        finally:
            os.close(ours)
            code = asks.wait(30)
        assert code == 0, f"ended with {code}: {said.replace(TOKEN['agents'], 'TOKEN')}"
        assert TOKEN["agents"] not in said, "the token stands on the screen"
        assert l.logins() == {AT: TOKEN["agents"]}, l.logins()


def git_uses_it():
    """after the login git clones and pushes without a question, and the token stands in no address"""
    with Laundry("git-uses-it", login=False) as l:
        l.do(f"{FORGEJO} auth login --hostname {HOST}", give=TOKEN["agents"] + "\n", cwd=l.home)
        l.do(f"git clone -q {AT}/house/{l.name}.git", cwd=l.home)
        l.do("git switch -q -c night")
        l.commit("one")
        l.do("GIT_TRACE=$HOME/trace git push -q -u origin night")
        assert call("GET", f"{l.repo}/branches/night")["commit"]["id"] == l.head(), "the push did not arrive"
        assert str(GUARDS / "pre-push.py") in (l.home / "trace").read_text(), "git did not ask Towpath before the push"
        assert l.do("git remote get-url origin") == f"{AT}/house/{l.name}.git"
        for file in (l.at / ".git/config", l.home / ".gitconfig"):
            assert TOKEN["agents"] not in file.read_text(), f"the token stands in {file.name}"


def git_asks():
    """git gets the login for this forge and for no other address, and cannot make it forget the login"""
    with Laundry("git-asks") as l:
        before = l.config.read_text()

        def ask(word, protocol, host, more=""):
            done = subprocess.run([FORGEJO, "auth", "git-credential", word], input=f"protocol={protocol}\nhost={host}\n{more}\n", capture_output=True, text=True, env=l.env, timeout=60)
            assert done.returncode == 0, f"{word} {protocol}://{host}: {done.stderr}"
            return dict(line.split("=", 1) for line in done.stdout.splitlines())

        got = ask("get", "http", HOST)
        assert got.get("password") == TOKEN["agents"] and got.get("username"), sorted(got)
        for protocol, host in (("https", "github.com"), ("http", "127.0.0.1:3001"), ("http", "127.0.0.1"), ("https", HOST), ("http", f"{HOST}.example.org")):
            assert not ask("get", protocol, host), f"{protocol}://{host} gets a login"
        for word in ("store", "erase"):   # git says `erase` after each refusal
            ask(word, "http", HOST, f"username=x\npassword={TOKEN['agents']}\n")
            assert l.config.read_text() == before, f"git said {word}, and the login has changed"


# ---- the pull request

def settings():
    """`repo.py settings` names the program to write in place of gh, in a repo on the forge and in no other"""
    with Laundry("settings") as l:
        said = l.do(f"{TOWPATH} settings --thread night")
        assert "ship.shipped_by = agent" in said, said   # so the file of the repo was read
        assert [line for line in said.splitlines() if str(FORGEJO) in line and re.search(r"\bgh\b", line)], f"no line says to write {FORGEJO} in place of gh"
        assert os.access(FORGEJO, os.X_OK), "it cannot be called by its path"
        l.do("git init -q ../other; git -C ../other remote add origin https://github.com/house/laundry.git")
        assert FORGEJO.name not in (said := l.do(f"{TOWPATH} settings", cwd=l.home / "other")), said


def draft():
    """a pull request is opened as a draft, by the agents' account, and once only"""
    with Laundry("draft") as l:
        (l.home / "text.md").write_text(TEXT)
        make = f"{FORGEJO} pr create --draft --title '{TITLE}' --body-file ~/text.md"
        said = l.do(make)
        assert said.splitlines()[-1] == f"{AT}/house/{l.name}/pulls/1", said
        pull = l.pull()
        got = (pull["draft"], pull["title"], pull["head"]["ref"], pull["base"]["ref"], pull["user"]["login"], pull["body"].strip())
        assert got == (True, f"WIP: {TITLE}", "night", "main", "agents", TEXT.strip()), got
        got = json.loads(l.do(f"{FORGEJO} pr view 1 --json number,state,isDraft,headRefName,baseRefName,headRefOid"))
        assert got == {"number": 1, "state": "OPEN", "isDraft": True, "headRefName": "night", "baseRefName": "main", "headRefOid": l.head()}, got
        l.do(make, good=False)
        assert len(call("GET", f"{l.repo}/pulls?state=all")) == 1, "the branch has a second one"
        assert l.do(f"{FORGEJO} pr view 99 --json state 2> /dev/null", good=False) == "", "one that is not there has a state"
        l.do("git switch -q -c day")
        l.commit("two")
        l.do("git push -q -u origin day")
        l.do(f"{FORGEJO} pr create --title 'feat: by day' --body 'By day.'")
        got = (l.pull(2)["draft"], l.pull(2)["title"], l.pull(2)["head"]["ref"], l.pull(2)["body"])
        assert got == (False, "feat: by day", "day", "By day."), got


def text():
    """a piece is ticked off in the text, and nothing else changes"""
    with Laundry("text") as l:
        l.open()
        (l.home / "text.md").write_text(TICKED)
        l.do(f"{FORGEJO} pr edit 1 --body-file ~/text.md")
        got = (l.pull()["body"].strip(), l.pull()["title"], l.pull()["draft"], l.pull()["state"])
        assert got == (TICKED.strip(), f"WIP: {TITLE}", True, "open"), got
        assert (got := l.do(f"{FORGEJO} pr view 1 --json body -q .body")) == TICKED.strip(), got
        l.do(f"{FORGEJO} pr edit 1 --body-file ~/not-there.md", good=False)
        assert l.pull()["body"].strip() == TICKED.strip(), "a file that is not there changed the text"


def ready():
    """a draft becomes ready with its title and text as they were, also when it is said twice"""
    with Laundry("ready") as l:
        for title in (f"WIP: {TITLE}", f"[WIP] {TITLE}"):   # the forge takes both for a draft, and the second is typed by hand
            number = call("PATCH", f"{l.repo}/pulls/1", {"title": title})["number"] if title.startswith("[") else l.open(title)
            assert l.pull(number)["draft"]
            for _ in range(2):
                l.do(f"{FORGEJO} pr ready {number}")
                got = (l.pull()["draft"], l.pull()["title"], l.pull()["body"].strip(), l.pull()["state"])
                assert got == (False, TITLE, TEXT.strip(), "open"), got
        assert json.loads(l.do(f"{FORGEJO} pr view 1 --json isDraft,title")) == {"isDraft": False, "title": TITLE}


# ---- the merge

def ship():
    """the agent merges the version that is noted, once, under the name of the agents' account"""
    with Laundry("ship") as l:
        l.open(TITLE)
        head, before = l.head(), l.main()
        call("POST", f"{l.repo}/statuses/{head}", {"context": "ci", "state": "success"})
        l.do(f"{TOWPATH} note approved --thread night HEAD")
        said = l.do(f"{TOWPATH} ship 1")
        pull, now = l.pull(), l.main()
        assert pull["merged"] and pull["merged_by"]["login"] == "agents", (pull["state"], pull["merged_by"])
        assert now != before and now == pull["merge_commit_sha"], (before, now, pull["merge_commit_sha"])
        assert head in said and now in said, f"it does not say which version was merged, and as which commit: {said}"
        assert call("GET", f"{l.repo}/git/refs/pull/1/head")[0]["object"]["sha"] == head, "another version than the noted one was merged"
        l.do("git fetch -q")
        assert l.do("git show origin/main:one") == "one", "the work is not on the main branch"
        assert (got := l.do("git log -1 --format=%s origin/main")) == f"{TITLE} (#1)", got
        said = l.do(f"{TOWPATH} ship 1", good=False)
        assert "it is merged" in said and l.main() == now, said


def ways():
    """a merge goes the way that the repo has as its own, in each of the five that a Forgejo knows"""
    # How many commits come onto the main branch, how many of them join two lines, and whether the noted version itself is there
    want = {"squash": (1, 0, False), "merge": (3, 1, True), "rebase": (2, 0, False), "rebase-merge": (3, 1, False), "fast-forward-only": (2, 0, True)}
    with Laundry("ways") as l:
        for way, shape in want.items():
            call("PATCH", l.repo, {"default_merge_style": way})
            l.do("git fetch -q")
            l.do(f"git switch -q --no-track -c {way} origin/main")
            l.commit(f"{way}-1")
            l.commit(f"{way}-2")
            l.do(f"git push -q -u origin {way}")
            if way != "fast-forward-only":   # somebody else was faster, so that the ways differ in what they make
                l.by_marta(f"{way}-by-marta", "x")
                l.do("git fetch -q")
            number, before = l.open(f"feat: {way}", way), l.main()
            l.do(f"{TOWPATH} note approved --thread night HEAD")
            l.do(f"{TOWPATH} ship {number}")
            l.do("git fetch -q")
            new = l.do(f"git rev-list --parents {before}..origin/main").splitlines()
            there = subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"], cwd=l.at, env=l.env).returncode == 0
            got = (len(new), sum(len(line.split()) > 2 for line in new), there)
            assert got == shape, f"{way}: {got} and not {shape}"
            assert l.do(f"git show origin/main:{way}-2") == f"{way}-2", f"{way}: the work is not on the main branch"


# ---- all of it

def whole():
    """one thread from the login to the merge, with nothing but what the guides say"""
    with Laundry("whole", login=False) as l:
        l.do(f"{FORGEJO} auth login --hostname {HOST}", give=TOKEN["agents"] + "\n", cwd=l.home)
        l.do(f"git clone -q {AT}/house/{l.name}.git", cwd=l.home)
        l.do(f"{TOWPATH} settings --thread night")
        l.do("git switch -q -c night")
        l.commit("one")
        l.do("git push -q -u origin night")
        (l.thread / "text.md").write_text(TEXT)
        number = re.search(r"/pulls/(\d+)$", l.do(f"{FORGEJO} pr create --draft --title '{TITLE}' --body-file {l.thread}/text.md"))[1]
        l.commit("two")
        l.do("git push -q")
        (l.thread / "text.md").write_text(TICKED.replace("- [ ]", "- [x]"))
        l.do(f"{FORGEJO} pr edit {number} --body-file {l.thread}/text.md")
        l.do(f"{TOWPATH} note verified --thread night HEAD")
        l.do(f"{TOWPATH} note approved --thread night HEAD")
        l.do(f"{FORGEJO} pr ready {number}")
        l.do(f"{TOWPATH} ship {number}")
        l.do("git fetch -q")
        pull = l.pull(number)
        assert pull["merged"] and pull["merge_commit_sha"] == l.main() == l.do("git rev-parse origin/main"), (pull["state"], pull["merge_commit_sha"])
        assert (l.do("git show origin/main:one"), l.do("git show origin/main:two")) == ("one", "two")
        assert (pull["title"], pull["body"].strip()) == (TITLE, TEXT.replace("- [ ]", "- [x]").strip()), (pull["title"], pull["body"])


def at_github():
    """in a repo at GitHub every call goes to gh with the same words, whether there is a login for a forge or not"""
    start = TRY / "at-github"
    start.mkdir()
    git = lambda words, cwd: subprocess.run(f"git -c user.name=T -c user.email=t@example.org {words}", shell=True, cwd=cwd, check=True, capture_output=True)
    git("init -q -b trunk on-main", start)
    (start / "on-main/towpath.toml").write_text(MERGE)
    for words in ("add .", "commit -qm settings", "switch -q -c work", "commit -q --allow-empty -m 'feat: one'", "switch -q trunk", "clone -q --bare . ../far"):
        git(words, start / "on-main")
    git("update-ref refs/pull/1/head work", start / "far")
    seen = []
    for name in ("without", "with"):
        home = TRY / f"at-github-{name}"
        env = session(home, (REPO / "tests/gh").read_text())
        shutil.copytree(start / "far", home / "far")
        (home / ".towpath/threads/laundry/t").mkdir(parents=True)
        if name == "with":
            (home / ".plannotator").mkdir()
            (home / ".plannotator/config.json").write_text(json.dumps({"forgejoTokens": {AT: TOKEN["agents"]}}))
        done = subprocess.run(["bash", "-c", f"""set -e
git config --global url."$HOME/far".insteadOf https://github.com/house/laundry.git
git clone -q https://github.com/house/laundry.git laundry; cd laundry; git switch -q work
{TOWPATH} settings --thread t; {TOWPATH} note approved --thread t work; {TOWPATH} ship 1"""], cwd=home, env=env, capture_output=True, text=True, timeout=120)
        said = re.sub(r"\b[0-9a-f]{40}\b", "COMMIT", (done.stdout + done.stderr).replace(str(home), "HOME"))
        assert done.returncode == 0 and "Merged: pull request 1" in said, f"{name}: {said}"
        seen.append((re.sub(r"\b[0-9a-f]{40}\b", "COMMIT", (home / "called").read_text()), said))
    assert seen[0] == seen[1], seen
    assert "pr merge 1 --squash --match-head-commit COMMIT -R github.com/house/laundry" in seen[0][0], seen[0][0]


CHECKS = [login, login_by_hand, git_uses_it, git_asks, settings, draft, text, ready, ship, ways, whole, at_github]


def inside(forgejo, wanted):
    """Runs the checks in the network that holds nothing but this computer itself"""
    global TRY
    near = [line.split(":")[0].strip() for line in Path("/proc/self/net/dev").read_text().splitlines()[2:]]
    assert near == ["lo"], f"GitHub may be in reach here, over {near}"
    with tempfile.TemporaryDirectory(prefix="forgejo-") as folder:
        TRY = Path(folder).resolve()
        web = start(forgejo, TRY / "forge")
        try:
            with ThreadPoolExecutor(6) as pool:
                good = list(pool.map(judge, [check for check in CHECKS if not wanted or check.__name__ in wanted]))
        finally:
            web.send_signal(signal.SIGTERM)
            web.wait(30)
    sys.exit(not all(good))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        inside(sys.argv[2], sys.argv[3:])
    unknown = set(sys.argv[1:]) - {check.__name__ for check in CHECKS}
    if unknown:
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(check.__name__ for check in CHECKS)}")
    sys.exit(subprocess.run(["unshare", "--net", "--map-current-user", "--keep-caps", "sh", "-c", 'ip link set lo up && exec "$@"', "sh",
                             sys.executable, __file__, "--inside", program(), *sys.argv[1:]]).returncode)
