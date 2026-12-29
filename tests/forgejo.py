#!/usr/bin/env python3
"""Tries Towpath in repos on a real Forgejo, while GitHub is out of reach.   python3 tests/forgejo.py [check ...]

The program Forgejo is taken out of its image and runs on this computer, in a network that holds nothing else. So it needs
Docker, but only for the first run of a version. FORGEJO=<version> takes another one than 15.0.15, and PROGRAM=<file> takes
the program from there.

Each check has a repo and a home folder of its own. A command of the agent goes to the guard first, as in Claude Code, and git
asks its own check before a push. `gh` is a stand-in that notes its calls and fails: in a repo on the forge none may come.
What the person does, and what the forge holds in the end, goes over the forge's own interface and never through the program
that is tried. Only branches are pushed. A merge by the program itself is a press of the person, so no guard is asked there.

The forge has its own SSH server, under a name that no DNS knows. The checks that stop the forge run at the end, one by one.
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
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import CACHE, REPO, judge, until  # noqa: E402
from ships import MERGE  # noqa: E402

GUARDS = REPO / "guides/towpath-guards"
FORGEJO, TOWPATH = GUARDS / "forgejo.py", GUARDS / "repo.py"
VERSION = os.environ.get("FORGEJO", "15.0.15")
HOST = "127.0.0.1:3000"
AT = f"http://{HOST}"
SSH = "ssh.house.example"   # another name than that of the page, as the forge of a house can have it
INI = f"""RUN_MODE = prod
[server]
HTTP_ADDR = 127.0.0.1
HTTP_PORT = 3000
ROOT_URL = {AT}/
START_SSH_SERVER = true
BUILTIN_SSH_SERVER_USER = git
SSH_DOMAIN = {SSH}
SSH_PORT = 22
SSH_LISTEN_HOST = 127.0.0.1
SSH_LISTEN_PORT = 2222
OFFLINE_MODE = true
[database]
DB_TYPE = sqlite3
[security]
INSTALL_LOCK = true
[repository]
USE_COMPAT_SSH_URI = false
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
TOKEN = {}   # by account: marta is the person and owns the forge, `agents` is the account of all agents. Two more of `agents` have too few rights
FORGE = {}   # the program, its folder, and the process while it runs
SHIP = f"{TOWPATH} ship 1"
YES = f"{TOWPATH} note approved --thread night HEAD"
AGAIN = r"\b(again|later)\b"   # what to do while the forge does not answer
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


def env():
    return {"PATH": os.environ["PATH"], "HOME": str(FORGE["folder"]), "USER": os.environ.get("USER", "git"), "FORGEJO_WORK_DIR": str(FORGE["folder"])}


def up():
    """Starts the forge in its folder"""
    log = FORGE["folder"] / "web.log"

    def healthy():
        assert web.poll() is None, "Forgejo ended: " + log.read_text()[-1000:]
        try:
            return urllib.request.urlopen(f"{AT}/api/healthz", timeout=5).status == 200
        except OSError:
            return False

    with open(log, "w") as out:
        web = FORGE["web"] = subprocess.Popen(["setpriv", "--pdeathsig", "KILL", FORGE["program"], "web"],   # it ends with this test, also when that is killed
                                              env=env(), cwd=FORGE["folder"], stdout=out, stderr=out)
    try:
        assert until(healthy, 60, 0.1), "Forgejo does not come up: " + log.read_text()[-1000:]
    except BaseException:
        web.kill()
        raise


def down():
    FORGE["web"].send_signal(signal.SIGTERM)
    FORGE["web"].wait(30)


def start(forgejo, folder):
    """Starts the forge, with the two accounts and the organisation that has the repos"""
    FORGE.update(program=forgejo, folder=folder)
    (folder / "custom/conf").mkdir(parents=True)
    (folder / "custom/conf/app.ini").write_text(INI)
    admin = lambda *words: subprocess.run([forgejo, "admin", "user", *words], env=env(), cwd=folder, check=True, stdout=subprocess.PIPE, text=True).stdout

    def token(name, rights, as_="t"):
        return admin("generate-access-token", "--username", name, "--token-name", as_, "--scopes", rights, "--raw").split()[-1]

    up()
    try:
        for name, rights, *more in (("marta", "all", "--admin"), ("agents", "write:repository,write:issue")):
            admin("create", "--username", name, "--password", f"Try-{os.urandom(8).hex()}", "--email", f"{name}@example.org", "--must-change-password=false", *more)
            TOKEN[name] = token(name, rights)
        TOKEN["reads"] = token("agents", "read:repository,read:issue", "reads")
        TOKEN["no-issues"] = token("agents", "write:repository", "no-issues")
        call("POST", "/orgs", {"username": "house", "visibility": "private"})
    except BaseException:
        FORGE["web"].kill()
        raise


class Between:
    """A server before the forge, as the gateway of a house is one. `act` gets each question, and gives the answer to it: `send()` is
    what the forge says, and None is no answer"""

    def __init__(self, act=lambda ask, send: send()):
        self.act, self.asked, between = act, [], self

        class Door(BaseHTTPRequestHandler):
            def answer(self):
                body, ask = self.rfile.read(int(self.headers["Content-Length"] or 0)) or None, f"{self.command} {self.path}"
                between.asked.append(ask)

                def send():
                    question = urllib.request.Request(AT + self.path, body, {name: self.headers[name] for name in ("Authorization", "Content-Type") if self.headers[name]}, method=self.command)
                    try:
                        with urllib.request.urlopen(question, timeout=30) as said:
                            return said.status, said.read()
                    except urllib.error.HTTPError as e:
                        return e.code, e.read()

                if got := between.act(ask, send):
                    self.send_response(got[0])
                    self.send_header("Content-Length", str(len(got[1])))
                    self.end_headers()
                    self.wfile.write(got[1])

            def log_message(self, *_):
                pass

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = answer

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Door)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.at = f"http://{self.host}"

    def __enter__(self):
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()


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
            self.login(TOKEN["agents"])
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

    def login(self, token, at=AT):
        """What this computer holds as its login, not by the program that is tried. None is no login"""
        self.config.write_text(json.dumps(KEPT | {"forgejoTokens": {at: token} if token else {}}))
        self.config.chmod(0o600)

    def through(self, door):
        """The clone knows the forge under the address of the server before it. git itself goes straight to the forge"""
        self.login(TOKEN["agents"], door.at)
        self.do(f"git config url.{AT}/.insteadOf {door.at}/ && git remote set-url origin {door.at}/house/{self.name}.git")

    def over_ssh(self):
        """git goes over SSH as the person, with a key of hers. The settings of ssh hold a name of its own for the forge, for GitHub and for
        another server. The real ssh reads them, which looks for its files by the account and not by HOME"""
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.home / "key"], check=True)
        call("POST", "/admin/users/marta/keys", {"title": self.name, "key": (self.home / "key.pub").read_text().strip()})
        (self.home / "ssh").write_text("".join(f"Host {name}\n  HostName {host}\n" for name, host in (("washing", SSH), ("hub", "github.com"), ("other", "git.example.org")))
                                       + f"Host *\n  IdentityFile {self.home}/key\n  IdentitiesOnly yes\n  UserKnownHostsFile {self.home}/known\n  StrictHostKeyChecking accept-new\n  LogLevel ERROR\n")
        (self.home / "bin/ssh").write_text(f'#!/bin/sh\nexec {shutil.which("ssh")} -F "$HOME/ssh" "$@"\n')
        (self.home / "bin/ssh").chmod(0o755)
        self.env["GIT_SSH_COMMAND"] = "ssh -o HostName=127.0.0.1 -o Port=2222"   # in place of a DNS, and for git only

    def do(self, command, give="", good=True, cwd=None):
        """Runs a command of the agent, as Claude Code does: the guard is asked first"""
        asked = subprocess.run([GUARDS / "leave-to-person.py"], input=json.dumps({"tool_name": "Bash", "session_id": "s1", "cwd": str(cwd or self.at), "tool_input": {"command": command}}),
                               capture_output=True, text=True, env=self.env)
        assert asked.returncode == 0 and not asked.stdout, f"the guard stopped {command}: {asked.stdout}{asked.stderr}"
        return self.press(command, give, good, cwd)

    def press(self, command, give="", good=True, cwd=None):
        """Runs a command as the button of the person does. Gives back what it prints, or all that it says when it has to fail, or can (None)"""
        done = subprocess.run(["bash", "-c", command], input=give, capture_output=True, text=True, cwd=cwd or self.at, env=self.env, timeout=120)
        said = done.stdout + done.stderr
        assert not any(token in said for token in (*TOKEN.values(), NOBODYS)), f"a token stands in what this says: {command}"
        assert "Traceback" not in said, f"{command}: {said}"
        assert good is None or (done.returncode == 0) == good, f"{'failed' if good else 'was not refused'}: {command}: {said.strip()}"
        return (done.stdout if good else said).strip()

    def button(self, commit=None, number=1):
        """The command that the person's press runs"""
        return f"{FORGEJO} pr merge {number} --squash --match-head-commit {commit or self.head()}"

    def commit(self, name):
        (self.at / name).write_text(name)
        self.do(f"git add {name} && git commit -qm 'feat: {name}'")

    def by_marta(self, file, text, **branch):
        """The person makes a file on the main branch, on the page of the forge. `branch`: on that one, `new_branch`: on a new one"""
        return call("POST", f"{self.repo}/contents/{file}", {"message": file, "content": base64.b64encode(text.encode()).decode(), "branch": "main"} | branch)

    def open(self, title="WIP: " + TITLE, branch="night"):
        """A pull request that is there already"""
        return call("POST", f"{self.repo}/pulls", {"title": title, "body": TEXT, "head": branch, "base": "main"}, by="agents")["number"]

    def merge(self, number):
        """Merges it on the page. After each change of the main branch the forge looks at all open ones anew, and says so to a merge meanwhile"""
        def goes():
            try:
                call("POST", f"{self.repo}/pulls/{number}/merge", {"Do": "squash"}, by="agents")
            except RuntimeError as e:
                if "try again later" not in str(e):
                    raise
                return False
            return True

        assert until(goes, 20), f"pull request {number} could not be merged"

    def pull(self, number=1):
        """What the forge holds of a pull request, its text with the ends of lines as they were written"""
        pull = call("GET", f"{self.repo}/pulls/{number}")
        return pull | {"body": pull["body"].replace("\r\n", "\n")}

    def held(self, number=1):
        """What nobody may have changed in a pull request"""
        pull = self.pull(number)
        return {name: pull[name] for name in ("title", "body", "draft", "state", "merged", "comments", "updated_at")}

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


# ---- what is refused

def refused():
    """a draft, a failed check, a conflict and a version that nobody approved are not merged, by the agent or by the button. Then the same one goes"""
    with Laundry("refused") as l:
        l.open()
        check = lambda state: call("POST", f"{l.repo}/statuses/{l.head()}", {"context": "washes", "state": state})
        rule = lambda **new: call("PATCH", f"{l.repo}/branch_protections/main", new)

        def no(why):
            before = l.main()
            for command in (SHIP, l.button()):
                said = l.do(command, good=False) if command == SHIP else l.press(command, good=False)
                assert re.search(why, said, re.I), f"it does not say why, {why}: {command}: {said}"
                assert (l.main(), l.pull()["merged"]) == (before, False), f"merged all the same, {why}: {command}"

        assert "nobody has noted" in (said := l.do(SHIP, good=False)), said
        l.do(YES)
        no("draft")
        call("PATCH", f"{l.repo}/pulls/1", {"title": TITLE})
        for state in ("failure", "pending"):
            check(state)
            no("washes")   # the name of the check
        check("success")
        rule(required_approvals=1)   # only the merge itself tells of what the forge wants, and it does
        no("approvals")
        rule(required_approvals=0, merge_whitelist_usernames=["marta"])
        no("not allowed to merge")
        rule(merge_whitelist_usernames=["agents"])
        call("PATCH", f"{l.repo}/pulls/1", {"state": "closed"})
        no("closed")
        call("PATCH", f"{l.repo}/pulls/1", {"state": "open"})
        l.by_marta("one", "of marta")
        l.do("git fetch -q")
        no("conflict|dirty|does not fit")
        approved, before = l.head(), l.main()
        l.do("git merge -q -X ours -m 'chore: take in main' origin/main && git push -q")
        assert "nobody has noted" in (said := l.do(SHIP, good=False)), said
        for command in (l.button(approved), l.button(l.head()[:12]), l.button().partition(" --match")[0]):
            l.press(command, good=False)
        assert (l.main(), l.pull()["merged"]) == (before, False), "a version that is not the whole newest one was merged"
        l.do(YES)
        l.do(SHIP)
        assert l.pull()["merged"], "nothing speaks against it any more"


def meanwhile():
    """what is pushed between the look and the merge is not merged"""
    with Laundry("meanwhile") as l:
        def act(ask, send):
            if ask.endswith("/merge"):
                l.by_marta(f"late-{len(door.asked)}", "x", branch="night")
            return send()

        with Between(act) as door:
            l.through(door)
            l.open(TITLE)
            for run in (lambda: l.do(SHIP, good=False), lambda: l.press(l.button(), good=False)):
                l.do("git pull -q --ff-only")
                l.do(YES)
                looked, before = l.head(), l.main()
                run()
                assert l.pull()["head"]["sha"] != looked, "nothing was pushed meanwhile, so this shows nothing"
                assert (l.main(), l.pull()["merged"]) == (before, False), "merged all the same"


def busy():
    """while the forge looks at its pull requests anew, as after another merge, a merge waits for it, and not without end"""
    with Laundry("busy") as l:
        left = []

        def act(ask, send):
            if ask.endswith("/merge") and left:
                left.pop()
                return 405, b'{"message": "Please try again later"}'
            return send()

        with Between(act) as door:
            l.through(door)
            l.open(TITLE)
            l.do(YES)
            left[:], before = [1] * 1000, l.main()
            for run in (lambda: l.do(SHIP, good=False), lambda: l.press(l.button(), good=False)):
                assert re.search("not merged", said := run(), re.I) and re.search(AGAIN, said), said
                assert (l.main(), l.pull()["merged"]) == (before, False)
            left[:] = [1] * 3
            l.do(SHIP)
            assert l.pull()["merged"] and not left


def lost():
    """when the answer to a merge is lost, it says whether the work is merged, and that nobody knows when that is so"""
    with Laundry("lost") as l, Between() as door:
        l.through(door)
        state = {}

        def act(ask, send):
            if state["how"] == "gone":
                return None
            if not ask.endswith("/merge"):
                return send()
            if state["how"] != "never arrived":
                send()
            if state["how"] == "silent after it":
                state["how"] = "gone"
            return None

        door.act = act
        for who in ("agent", "button"):
            for branch, hows in ((f"{who}-1", ("never arrived", "arrived")), (f"{who}-2", ("silent after it",))):
                l.do("git fetch -q")
                l.do(f"git switch -q --no-track -c {branch} origin/main")
                l.commit(branch)
                l.do(f"git push -q -u origin {branch}")
                number = l.open(f"feat: {branch}", branch)
                l.do(YES)
                for how in hows:
                    state["how"], before = how, l.main()
                    said = l.do(f"{TOWPATH} ship {number}", good=None) if who == "agent" else l.press(l.button(number=number), good=None)
                    pull, now = l.pull(number), l.main()
                    assert pull["merged"] == (how != "never arrived") == (now != before), f"this shows nothing: {how}"
                    says = {"never arrived": "not merged|nothing was merged", "arrived": f"merged.*{now}", "silent after it": "not known"}[how]
                    assert re.search(says, said, re.I), f"{who}, {how}: {said}"
                    if how != "never arrived":
                        assert not re.search("not merged|nothing was merged", said, re.I), f"{who}, {how}, and it is merged: {said}"


def no_answer():
    """what stands before the forge does not speak for it, and a remote over SSH does not go to GitHub because of that"""
    with Laundry("no-answer") as l, Between() as door:
        l.through(door)
        l.open(TITLE)
        l.do(YES)
        before = l.main()
        for answer in (None, (502, b"<html>Bad Gateway</html>"), (503, b""), (200, b"<html>Sign in, please</html>")):
            door.act = lambda *_: answer
            for said in (l.do(SHIP, good=False), l.press(l.button(), good=False), l.do(f"{FORGEJO} pr view 1 --json state", good=False), l.do(f"{FORGEJO} pr ready 1", good=False)):
                assert door.host in said and re.search(AGAIN, said), f"{answer}: it does not say who gave no answer and what to do: {said}"
                assert "html" not in said, said
        l.over_ssh()
        l.do(f"git remote set-url origin git@{SSH}:house/{l.name}.git")
        door.act = lambda *_: None
        for command, good in ((SHIP, False), (f"{TOWPATH} settings --thread night", True), (f"{FORGEJO} pr view 1 --json state", False)):
            said = l.do(command, good=good)
            assert door.host in said and "does not answer" in said, f"{command}: {said}"
        assert (l.main(), l.pull()["merged"]) == (before, False)


def logins():
    """no login, one that the forge does not know, and one with too few rights: it says which, and what to do, and nothing is merged"""
    with Laundry("logins") as l:
        l.open(TITLE)
        l.do(YES)
        before, view, settings = (l.main(), l.held()), f"{FORGEJO} pr view 1 --json state", f"{TOWPATH} settings --thread night"
        way_out, seen = f"towpath login {HOST}", {}
        for token in (None, NOBODYS):
            l.login(token)
            for command in (view, SHIP, *([] if token else [settings])):   # with a login that is wrong, the settings of the repo are read all the same
                said = l.do(command, good=command == settings)
                assert way_out in said, f"{command} with {'a wrong login' if token else 'no login'}: {said}"
                assert "does not answer" not in said, said
                seen.setdefault(command, []).append(said)
        assert seen[view][0] != seen[view][1], f"it does not say whether there is a login: {seen[view][0]}"
        (l.home / "called").unlink(missing_ok=True)   # a server that nobody knows here can be one of gh, so gh may be asked
        l.over_ssh()
        l.do(f"git remote set-url origin git@{SSH}:house/{l.name}.git")
        for command in (SHIP, view):   # with the wrong login nobody can say whose address this is, and GitHub is not asked for it
            assert way_out in (said := l.do(command, good=False)), f"{command} over SSH with a wrong login: {said}"
        l.do(f"git remote set-url origin {AT}/house/{l.name}.git")
        l.login(TOKEN["reads"])
        for run in (lambda: l.do(SHIP, good=False), lambda: l.press(l.button(), good=False), lambda: l.do(f"{FORGEJO} pr edit 1 --title 'feat: x'", good=False)):
            said = run()
            assert "write:repository" in said and way_out in said, said
        l.login(TOKEN["no-issues"])
        said = l.do(f"{FORGEJO} pr close 1 --comment 'Too loud.'", good=False)
        assert "write:issue" in said and way_out in said, said
        l.login(TOKEN["agents"])
        assert (l.main(), l.held()) == before, "something changed"
        said = l.do(f"{FORGEJO} pr view 1 --json state -R {HOST}/house/not-there", good=False)
        assert "house/not-there" in said, said
        l.do("git remote set-url origin https://github.com/house/laundry.git")
        assert "towpath login" not in (said := l.do(settings)), said


def rights_at_login():
    """the login names each right that the token lacks"""
    with Laundry("rights", login=False) as l:
        for name, lacks in (("reads", {"write:repository", "write:issue"}), ("no-issues", {"write:issue"}), ("agents", set())):
            said = l.do(f"{FORGEJO} auth login --hostname {HOST}", give=TOKEN[name] + "\n", cwd=l.home, good=None if lacks else True)
            named = {right for right in ("write:repository", "write:issue") for line in said.splitlines() if right in line and re.search("lack|miss|need|without", line)}
            assert named == lacks, f"{name}: {named} and not {lacks}: {said}"


def unknown_words():
    """a word that it does not know is refused with those that it knows, and nothing is guessed"""
    with Laundry("words") as l:
        l.open()
        before = l.held()
        for words in ("", "pr", "pr checks 1", "pr view 1 --web", "pr edit 1 --titel x", "pr edit 1 --tit x", "pr edit 1 --title x --add-label y", "pr close 1 --delete-branch",
                      "pr ready 1 --undo", f"pr merge 1 --squash --auto --match-head-commit {l.head()}", "release create v1", "api /user", "pr edit night --title x", "pr edit 1x --title x"):
            said = l.press(f"{FORGEJO} {words}", good=False)
            assert re.search(r"night|1x", words) or all(known in said for known in ("pr create", "pr close", "pr list", "pr merge")), f"{words}: {said}"
        assert "mergeStateStatus" in (said := l.do(f"{FORGEJO} pr view 1 --json state,nothing", good=False)), said
        assert l.held() == before and l.head() == l.pull()["head"]["sha"], "something changed"


# ---- closing, looking, and every way to name a repo

def close():
    """a pull request is closed, with a word about why when there is one, and its branch stays"""
    with Laundry("close") as l:
        for number, comment in ((1, 'Too loud, "really".\n\nLater.'), (2, None)):
            assert l.open() == number
            (l.home / "why").write_text(comment or "")
            l.do(f"{FORGEJO} pr close {number}" + (' --comment "$(cat ~/why)"' if comment else ""))
            pull = l.pull(number)
            assert (pull["state"], pull["merged"], pull["title"], pull["body"].strip()) == ("closed", False, f"WIP: {TITLE}", TEXT.strip()), pull["state"]
            said = [(c["user"]["login"], c["body"].replace("\r\n", "\n")) for c in call("GET", f"{l.repo}/issues/{number}/comments")]
            assert said == ([("agents", comment)] if comment else []), said
            assert json.loads(l.do(f"{FORGEJO} pr view {number} --json state,mergeCommit")) == {"state": "CLOSED", "mergeCommit": None}
        assert call("GET", f"{l.repo}/branches/night")["commit"]["id"] == l.head()


def list_them():
    """the pull requests of a state are listed, each with its number, title and branch"""
    with Laundry("list") as l:
        l.open()
        for number, branch in ((2, "merged"), (3, "closed")):
            l.by_marta(branch, "x", new_branch=branch)
            assert l.open(f"feat: {branch} one", branch) == number
        l.merge(2)
        call("PATCH", f"{l.repo}/pulls/3", {"state": "closed"})
        about = {"1": (TITLE, "night"), "2": ("feat: merged one", "merged"), "3": ("feat: closed one", "closed")}
        for state, there, not_there in (("open", "1", "23"), ("merged", "2", "13"), ("closed", "3", "1"), ("all", "123", "")):   # gh counts a merged one among the closed ones too
            for where in ("", f" -R {HOST}/house/{l.name}"):
                lines = {re.match(r"#?(\d+)\b|", line)[1]: line for line in l.do(f"{FORGEJO} pr list --state {state}{where}", cwd=l.home if where else None).splitlines()}
                assert set(there) <= set(lines) and not set(not_there) & set(lines), f"{state}: {lines}"
                for number in there:
                    assert all(word in lines[number] for word in about[number]), lines[number]
        l.do(f"{FORGEJO} pr list --state gone", good=False)


def by_name():
    """-R and a whole address name a pull request from any folder, and the one of this folder with that number stays as it is"""
    with Laundry("here") as l, Laundry("there") as other:
        l.open()
        other.open()
        before, there, address = l.held(), f"-R {HOST}/house/there", f"{AT}/house/there/pulls/1"
        for words in (f"1 {there}", address):
            for cwd in (l.home, l.at):
                got = json.loads(l.do(f"{FORGEJO} pr view {words} --json url,headRefOid", cwd=cwd))
                assert got == {"url": address, "headRefOid": other.head()}, (words, got)
        l.do("git switch -q -c elsewhere")   # -R says which one is meant, so the branch of this folder does not count
        l.do(f"{FORGEJO} pr edit 1 {there} --title 'feat: by name'")
        assert (other.pull()["title"], other.pull()["draft"]) == ("WIP: feat: by name", True), other.pull()["title"]
        l.do(f"{FORGEJO} pr ready 1 {there}", cwd=l.home)
        assert (other.pull()["title"], other.pull()["draft"]) == ("feat: by name", False), other.pull()["title"]
        l.do(f"{FORGEJO} pr close 1 {there} --comment 'By name.'", cwd=l.home)
        assert (other.pull()["state"], other.pull()["comments"]) == ("closed", 1)
        other.by_marta("day", "x", new_branch="day")
        assert l.do(f"{FORGEJO} pr create {there} --head day --title 'feat: by day' --body x", cwd=l.home) == f"{AT}/house/there/pulls/2"
        assert other.pull(2)["head"]["ref"] == "day"
        l.do(f"{FORGEJO} pr view 1 --json state", cwd=l.home, good=False)   # no repo here, and none is named
        for where in ("http://127.0.0.1:3001", "https://git.example.org"):
            said = l.do(f"{FORGEJO} pr view {where}/house/there/pulls/1 --json state", good=False)
            assert f"towpath login {where.partition('//')[2]}" in said, said
        l.do(f"{FORGEJO} pr view https://github.com/house/there/pull/1 --json state", good=False)
        assert l.held() == before, "the one of this folder was changed"


def known(l, *addresses):
    """Each of these is an address of the repo at the forge, for repo.py and for forgejo.py. The pull request 1 has no note yet"""
    for address in addresses:
        l.do(f"git remote set-url origin {address} && git fetch -q")
        assert str(FORGEJO) in (said := l.do(f"{TOWPATH} settings --thread night")), f"{address}: {said}"
        assert (said := l.do(f"{FORGEJO} pr view 1 --json title -q .title")) == TITLE, f"{address}: {said}"
        assert "nobody has noted" in (said := l.do(SHIP, good=False)), f"{address}: {said}"


def by_ssh():
    """a clone over SSH is known as one of the forge by each form of its address, and a thread runs through in it"""
    with Laundry("by-ssh") as l:
        l.over_ssh()
        l.open(TITLE)
        named = call("GET", l.repo)["ssh_url"]
        assert named == f"git@{SSH}:house/{l.name}.git", named
        known(l, named, f"ssh://git@{SSH}/house/{l.name}.git", f"ssh://git@{SSH}:2222/house/{l.name}.git", f"git@washing:house/{l.name}.git", f"{AT}/house/{l.name}.git", named)
        l.commit("two")
        l.do("git push -q")
        l.do(YES)
        l.do(SHIP)
        l.do("git fetch -q")
        assert l.pull()["merged"] and l.pull()["merged_by"]["login"] == "agents", l.pull()["merged_by"]
        assert l.do("git show origin/main:two") == "two", "the work is not on the main branch"


def elsewhere():
    """a repo of the same name on another server is not taken for the one of the forge, and about GitHub the forge is not even asked"""
    with Laundry("elsewhere") as l, Between() as door:
        l.open(TITLE)
        l.do(YES)
        l.over_ssh()
        l.login(TOKEN["agents"], door.at)
        called, repo = l.home / "called", "house/elsewhere"
        for address, where in ((f"git@github.com:{repo}.git", f"github.com/{repo}"), (f"ssh://git@ssh.github.com:443/{repo}.git", f"ssh.github.com/{repo}"), (f"git@hub:{repo}.git", repo), (f"https://github.com/{repo}.git", f"github.com/{repo}"),
                               (f"git@git.example.org:{repo}.git", f"git.example.org/{repo}"), (f"ssh://git@git.example.org:2222/{repo}.git", f"git.example.org/{repo}"), (f"git@other:{repo}.git", repo), (f"https://git.example.org/{repo}.git", f"git.example.org/{repo}")):
            l.do(f"git remote set-url origin {address}")
            l.do(SHIP, good=False)
            assert called.exists() and called.read_text().splitlines()[0].endswith(f"-R {where}"), f"{address}: gh was not asked as before"
            called.unlink()
            assert str(FORGEJO) not in (said := l.do(f"{TOWPATH} settings --thread night")), f"{address}: {said}"
            called.unlink(missing_ok=True)
            assert "hub" not in address or not door.asked, f"the forge was asked about {address}: {door.asked}"
        assert set(door.asked) <= {f"GET /api/v1{l.repo}"}, door.asked
        said = l.do(f"{FORGEJO} pr view 1 --json state", good=False)
        assert "towpath login git.example.org" in said, said
        assert not l.pull()["merged"]


# ---- the same number twice

INBOX = """#!/usr/bin/env python3
import json, sys
about = {"id": "msg_1", "name": "Wash at night", "project": "x", "state": "quiet", "unread": False, "questions": 0, "action_items": 0, "picked": 0, "messages": 1}
said = [{"id": "m1", "author": {"kind": "agent", "host": "claude-code", "session": "s0"}, "body": "a plan"}]
print(json.dumps({("threads", "list"): {"threads": [about]}, ("threads", "show"): {"thread": about, "messages": said, "total": 1}}.get(tuple(sys.argv[2:4]), {"thread": {"messages": said}})))
"""


def not_its_own():
    """a thread is merged when the pull request that its journal names is, and that one is of the branch of the thread"""
    with Laundry("not-its-own") as l:
        for name, text in (("plannotator", INBOX), ("claude", "#!/bin/sh\necho []\n")):   # one conversation, that of the thread, and no agent that could go on
            (l.home / "bin" / name).write_text(text)
            (l.home / "bin" / name).chmod(0o755)
        l.by_marta("day", "x", new_branch="day")
        for number, branch in ((1, "day"), (2, "night")):
            assert l.open(f"feat: {branch}", branch) == number
            l.merge(number)
        for field in ("night", f"night, in the worktree {l.at}"):
            for number, its_own in ((1, False), (2, True)):
                for form in (f"{AT}/house/{l.name}/pulls/{number}", f"{number}", f"house/{l.name}#{number}"):
                    shutil.rmtree(l.home / ".towpath/merged", ignore_errors=True)
                    (l.thread / "journal.md").write_text(f"# Wash at night\n\n**Project:** {l.at} · **Branch:** {field} · **Pull request:** {form} · **Messages:** Plannotator Inbox, msg_1\n**Next:** Ship\n\n## Idea\nx\n")
                    said = l.do(f"{GUARDS}/archive.py --waiting")
                    assert ("The thread night is merged" in said) == its_own, f"{form} is {'its own' if its_own else 'of the branch day'}, {l.pull(number)['head']['ref']}, and it says: {said or 'nothing'}"
            for branch in ("day", "night") if field == "night" else ():   # the second time the branches are gone, as after many a merge
                call("DELETE", f"{l.repo}/branches/{branch}")
                assert until(lambda: l.pull(1 if branch == "day" else 2)["head"]["ref"] != branch, 20), "the forge still names a branch that is gone"


# ---- the checks that stop the forge

def stopped():
    """while the forge is down everything says so, nothing is merged and the login stays, and a later press goes"""
    with Laundry("stopped") as l:
        l.open(TITLE)
        l.do(YES)
        before, held, login = l.main(), l.held(), l.config.read_text()
        (l.home / "text.md").write_text(TICKED)
        down()
        try:
            for command in (SHIP, l.button(), *(f"{FORGEJO} {words}" for words in ("pr view 1 --json state", "pr list --state open", "pr edit 1 --body-file ~/text.md", "pr ready 1", "pr close 1 --comment x", "pr create --title x --body x",
                                                                                   "repo view --json visibility", f"auth login --hostname {HOST}"))):
                said = l.press(command, TOKEN["agents"] + "\n", good=False)
                assert HOST in said and "does not answer" in said and re.search(AGAIN, said), f"it does not say who does not answer and what to do: {command}: {said}"
                assert command not in (SHIP, l.button()) or re.search("nothing was merged|not merged", said, re.I), said
            assert l.config.read_text() == login, "the login changed"
            assert str(FORGEJO) in (said := l.do(f"{TOWPATH} settings --thread night")), said
            # From here on the forge has another port for SSH, and so names its address in the other form
            ini = FORGE["folder"] / "custom/conf/app.ini"
            ini.write_text(ini.read_text().replace("SSH_PORT = 22\n", "SSH_PORT = 2222\n"))
        finally:
            up()
        assert (l.main(), l.held()) == (before, held), "something changed"
        l.over_ssh()
        assert (named := call("GET", l.repo)["ssh_url"]) == f"ssh://git@{SSH}:2222/house/{l.name}.git", named
        l.do("git update-ref -d $(git for-each-ref --format='%(refname)' refs/towpath/notes)")
        known(l, named, f"git@{SSH}:house/{l.name}.git", f"{AT}/house/{l.name}.git")
        l.do(YES)
        l.do(SHIP)
        assert l.pull()["merged"]


def restored():
    """after the forge was set back, a thread leaves the pull request alone that has its number now, and makes itself a new one"""
    with Laundry("restored") as l:
        folder, kept = FORGE["folder"], FORGE["folder"].with_name("backup")
        down()
        try:
            shutil.copytree(folder, kept, symlinks=True)
        finally:
            up()
        assert l.open() == 1
        l.do(YES)
        down()
        try:
            shutil.rmtree(folder)
            kept.rename(folder)
        finally:
            up()
        l.by_marta("day", "x", new_branch="day")
        assert l.open("WIP: feat: by day", "day") == 1, "the number was not given twice, so this shows nothing"
        held, before = l.held(), l.main()
        (l.home / "text.md").write_text(TICKED)
        for one in ("1", f"{AT}/house/{l.name}/pulls/1"):   # the journal names it by its address, and that one is the same again
            for words in (f"edit {one} --body-file ~/text.md", f"edit {one} --title 'feat: x'", f"ready {one}", f"close {one} --comment 'Done.'"):
                said = l.do(f"{FORGEJO} pr {words}", good=False)
                assert "day" in said and "night" in said, f"it does not say whose it is, {words}: {said}"
                assert l.held() == held, f"changed all the same: {words}"
        call("PATCH", f"{l.repo}/pulls/1", {"title": "feat: by day"})
        l.do(SHIP, good=False)
        l.press(l.button(), good=False)
        assert (l.main(), l.pull()["merged"]) == (before, False), "the work of another thread was merged"
        assert l.do(f"{FORGEJO} pr create --draft --title '{TITLE}' --body-file ~/text.md").endswith("/pulls/2")
        l.do(f"{FORGEJO} pr edit 2 --title '{TITLE}'")
        l.do(f"{FORGEJO} pr ready {AT}/house/{l.name}/pulls/2")
        assert (l.pull(2)["title"], l.pull(2)["draft"]) == (TITLE, False)
        l.do(f"{FORGEJO} pr close 2")
        assert l.pull(2)["state"] == "closed"


CHECKS = [refused, ways, lost, login, login_by_hand, git_uses_it, git_asks, settings, draft, text, ready, ship, whole, at_github,   # the long ones first
          meanwhile, busy, no_answer, logins, rights_at_login, unknown_words, close, list_them, by_name, by_ssh, elsewhere, not_its_own]
ALONE = [stopped, restored]


def inside(forgejo, wanted):
    """Runs the checks in the network that holds nothing but this computer itself"""
    global TRY
    near = [line.split(":")[0].strip() for line in Path("/proc/self/net/dev").read_text().splitlines()[2:]]
    assert near == ["lo"], f"GitHub may be in reach here, over {near}"
    with tempfile.TemporaryDirectory(prefix="forgejo-") as folder:
        TRY = Path(folder).resolve()
        start(forgejo, TRY / "forge")
        chosen = lambda checks: [check for check in checks if not wanted or check.__name__ in wanted]
        try:
            with ThreadPoolExecutor(6) as pool:
                good = list(pool.map(judge, chosen(CHECKS)))
            good += map(judge, chosen(ALONE))
        finally:
            down()
    sys.exit(not all(good))


if __name__ == "__main__":
    if sys.argv[1:2] == ["--inside"]:
        inside(sys.argv[2], sys.argv[3:])
    names = [check.__name__ for check in CHECKS + ALONE]
    if unknown := set(sys.argv[1:]) - set(names):
        sys.exit(f"There is no check {', '.join(sorted(unknown))}. There is: {', '.join(names)}")
    sys.exit(subprocess.run(["unshare", "--net", "--map-current-user", "--keep-caps", "sh", "-c", 'ip link set lo up && exec "$@"', "sh",
                             sys.executable, __file__, "--inside", program(), *sys.argv[1:]]).returncode)
