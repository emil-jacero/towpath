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

A large work has a workspace with several checkouts. Its Inbox and its Claude Code are the stand-ins of tests/parts.py, and the
work of each part is done here, in the worktree that parts.py made for it.
"""
import ast
import base64
import json
import os
import pty
import re
import shlex
import shutil
import signal
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Barrier, Thread, Timer

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import CACHE, REPO, judge, until  # noqa: E402
from ships import MERGE  # noqa: E402

GUARDS = REPO / "guides/towpath-guards"
FORGEJO, TOWPATH, PARTS, ARCHIVE, MESSAGE = (GUARDS / name for name in ("forgejo.py", "repo.py", "parts.py", "archive.py", "message.py"))
INSTALLER = REPO / "installer/towpath"   # the command `towpath`
VERSION = os.environ.get("FORGEJO", "15.0.15")
HOST = "127.0.0.1:3000"
AT = f"http://{HOST}"
FAR = "192.0.2.1"   # an address of this computer in that network too, and none that Towpath takes for this computer itself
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
[migrations]
ALLOW_LOCALNETWORKS = true
SKIP_TLS_VERIFY = true
[log]
LEVEL = Error
"""
TITLE = "feat: wash at night"
TEXT = 'The machines wash at night, für alle in the house. "Quiet" ones first.\n\n**In work.** A piece is ticked off when it was seen to work.\n\n- [ ] 1. `one`\n- [ ] 2. two\n'
TICKED = TEXT.replace("- [ ] 1.", "- [x] 1.")
KEPT = {"starAsk": {"answer": "not-now"}}   # what Plannotator has written into its file before
NOBODYS = "0" * 40   # a token that the forge does not know. It repeats it in its answer
TOKEN = {}   # by account: marta is the person and owns the forge, `agents` is the account of all agents. Two more of `agents` have too few rights, and some too many
TOO_MANY = ("write:organization", "write:user", "write:package")   # with the first an agent could make repos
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
    return {"PATH": os.environ["PATH"], "HOME": str(FORGE["folder"]), "USER": os.environ.get("USER", "git"), "FORGEJO_WORK_DIR": str(FORGE["folder"]),
            "SSL_CERT_FILE": str(FORGE["folder"] / "cert.pem")}   # it trusts the server that an import comes from. Its git does so by SKIP_TLS_VERIFY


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

    subprocess.run([forgejo, "cert", "--host", f"127.0.0.1,{FAR}"], env=env(), cwd=folder, check=True, capture_output=True)   # it makes cert.pem and key.pem
    up()
    try:
        for name, rights, *more in (("marta", "all", "--admin"), ("agents", "write:repository,write:issue")):
            admin("create", "--username", name, "--password", f"Try-{os.urandom(8).hex()}", "--email", f"{name}@example.org", "--must-change-password=false", *more)
            TOKEN[name] = token(name, rights)
        TOKEN["hers"] = token("marta", "write:repository,write:issue", "hers")
        TOKEN["reads"] = token("agents", "read:repository,read:issue", "reads")
        TOKEN["no-issues"] = token("agents", "write:repository", "no-issues")
        for right in TOO_MANY:
            TOKEN[right] = token("agents", f"write:repository,write:issue,{right}", right.partition(":")[2])
        TOKEN["all"] = token("agents", "all", "all")
        call("POST", "/orgs", {"username": "house", "visibility": "private"})
    except BaseException:
        FORGE["web"].kill()
        raise


class Between:
    """A server before the forge, as the gateway of a house is one. `act` gets each question, and gives the answer to it: `send()` is
    what the forge says, and None is no answer. `tls`: it speaks https"""

    def __init__(self, act=lambda ask, send: send(), tls=False):
        self.act, self.asked, self.logins, between = act, [], [], self

        class Door(BaseHTTPRequestHandler):
            def answer(self):
                body, ask = self.rfile.read(int(self.headers["Content-Length"] or 0)) or None, f"{self.command} {self.path}"
                between.asked.append(ask)
                between.logins += [login] if (login := self.headers["Authorization"]) else []

                def send():
                    question = urllib.request.Request(AT + self.path, body, {name: self.headers[name] for name in ("Authorization", "Content-Type", "Content-Encoding") if self.headers[name]}, method=self.command)
                    try:
                        with urllib.request.urlopen(question, timeout=30) as said:
                            return said.status, said.read(), said.headers
                    except urllib.error.HTTPError as e:
                        return e.code, e.read(), e.headers

                if got := between.act(ask, send):
                    code, text, *more = got
                    self.send_response(code)
                    for name in ("Content-Type", "WWW-Authenticate", "Location") if more else ():   # git asks for the first two
                        if more[0].get(name):
                            self.send_header(name, more[0][name])
                    self.send_header("Content-Length", str(len(text)))
                    self.end_headers()
                    self.wfile.write(text)

            def log_message(self, *_):
                pass

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = answer

        self.server = ThreadingHTTPServer(("", 0), Door)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.at = f"{'https' if tls else 'http'}://{self.host}"
        if tls:
            signs = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            signs.load_cert_chain(FORGE["folder"] / "cert.pem", FORGE["folder"] / "key.pem")
            self.server.socket = signs.wrap_socket(self.server.socket, server_side=True)

    def __enter__(self):
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()


AWAY = '#!/bin/sh\necho "gh $*" >> "$HOME/called"\necho "error connecting to api.github.com" >&2\nexit 1\n'   # GitHub cannot be reached


class Repo:
    """A repo on the forge, and what the person and others do there on its page.

    `settings`: its towpath.toml, or none, and then the person ships. `way`: how it merges. `of`: it is imported from that repo, with
    its pull requests, as from another server"""

    def __init__(self, name, settings=MERGE, way="squash", of=None):
        self.name, self.repo = name, f"/repos/house/{name}"
        if of:
            def act(ask, send):
                code, said, headers = send()
                return code, said.replace(AT.encode(), door.at.encode()) if "/api/v1/" in ask else said, headers

            with Between(act, tls=True) as door:   # Forgejo 17 imports over https only, also what the answers of the other server point to
                call("POST", "/repos/migrate", {"clone_addr": f"{door.at}/house/{of.name}", "service": "forgejo", "auth_token": TOKEN["marta"], "repo_owner": "house", "repo_name": name, "private": True, "issues": True, "pull_requests": True})
        else:
            call("POST", "/orgs/house/repos", {"name": name, "private": True, "auto_init": True, "default_branch": "main"})
        call("PUT", f"{self.repo}/collaborators/agents", {"permission": "write"})
        call("PATCH", self.repo, {"default_merge_style": way})
        if settings and not of:
            self.by_marta("towpath.toml", settings)
        call("POST", f"{self.repo}/branch_protections", {"rule_name": "main", "enable_push": True, "enable_push_whitelist": True, "push_whitelist_usernames": ["marta"], "enable_merge_whitelist": True, "merge_whitelist_usernames": ["agents"]})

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


class Laundry(Repo):
    """A repo on the forge, and the home folder of a session of Claude Code that works in a clone of it, on the branch `night`.

    `login`: the login is there already, for Towpath and for git. Without it there is no clone either."""

    def __init__(self, name, login=True, **more):
        super().__init__(name, **more)
        self.home, self.at = TRY / name, TRY / name / name
        self.env = session(self.home, AWAY)
        self.config = self.home / ".plannotator/config.json"
        self.thread = self.home / ".towpath/threads" / name / "night"
        self.thread.mkdir(parents=True)
        (self.thread / "journal.md").write_text(f"# Wash at night\n\n**Project:** {self.at} · **Pull request:** none · **Messages:** none\n**Next:** Build\n")
        if login:
            self.connect()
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

    def connect(self, at=AT):
        """The login is there, for Towpath and for git. None of it comes from the program that is tried"""
        self.config.parent.mkdir()
        self.login(TOKEN["agents"], at)
        (self.home / "for-git").write_text(f"http://agents:{TOKEN['agents']}@{HOST}\n")
        self.do(f"git config --global credential.{AT}.helper 'store --file {self.home}/for-git'", cwd=self.home)

    def login(self, token, at=AT):
        """What this computer holds as its login, not by the program that is tried. None is no login"""
        self.config.write_text(json.dumps(KEPT | {"forgejoTokens": {at: token} if token else {}}))
        self.config.chmod(0o600)

    def towpath(self):
        """The guides and guards are in the home folder, as an install puts them there"""
        subprocess.run([REPO / "installer/guides"], env=self.env, check=True)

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


def over_https():
    """over https, as a real forge is reached: the login by the name of the host alone, git, a draft and the merge. A certificate that nobody vouches for stops it"""
    with Laundry("over-https", login=False) as l, Between(tls=True) as door:
        host = door.host.replace("127.0.0.1", FAR)
        ask = f"{FORGEJO} auth login --hostname {host}"
        assert "certificate" in (said := l.do(ask, give=TOKEN["agents"] + "\n", cwd=l.home, good=False)), said
        assert not door.logins and not l.config.exists(), "the login went to a server that can be anybody"
        l.env |= {"SSL_CERT_FILE": str(FORGE["folder"] / "cert.pem"), "GIT_SSL_CAINFO": str(FORGE["folder"] / "cert.pem")}
        l.do(ask, give=TOKEN["agents"] + "\n", cwd=l.home)
        assert l.logins() == {f"https://{host}": TOKEN["agents"]}, l.logins()
        l.do(f"git clone -q https://{host}/house/{l.name}.git", cwd=l.home)
        l.do("git switch -q -c night")
        l.commit("one")
        l.do("git push -q -u origin night")
        l.do(f"{FORGEJO} pr create --draft --title '{TITLE}' --body x")
        l.do(f"{FORGEJO} pr ready 1")
        l.do(YES)
        l.do(SHIP)
        assert l.pull()["merged"] and l.pull()["merged_by"]["login"] == "agents"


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
        said = l.do(make, good=False)
        assert len(call("GET", f"{l.repo}/pulls?state=all")) == 1, "the branch has a second one"
        assert f"{AT}/house/{l.name}/pulls/1" in said, f"it does not say which one there is: {said}"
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

def ready_or_not():
    """a draft is called one, at once, and not one with a conflict"""
    with Laundry("ready-or-not") as l:
        l.open()
        got = json.loads(l.do(f"{FORGEJO} pr view 1 --json isDraft,mergeStateStatus"))
        assert got == {"isDraft": True, "mergeStateStatus": "DRAFT"}, got
        l.do(f"{FORGEJO} pr ready 1")
        assert l.do(f"{FORGEJO} pr view 1 --json mergeStateStatus -q .mergeStateStatus") == "CLEAN"
        asked = []

        def act(ask, send):   # right after a push a forge still works out whether it fits
            code, text, *more = send()
            if ask.endswith("/pulls/1"):
                asked.append(ask)
                text = json.dumps(json.loads(text) | {"mergeable": len(asked) > 4}).encode()
            return code, text, *more

        with Between(act) as door:
            l.through(door)
            assert l.do(f"{FORGEJO} pr view 1 --json mergeStateStatus -q .mergeStateStatus") == "CLEAN"
            assert len(asked) == 5, asked


def lost_when_made():
    """when the answer to something new is lost, it says that it can be there already"""
    with Laundry("lost-when-made") as l, Between() as door:
        l.through(door)
        door.act = lambda ask, send: send() and None if ask.startswith("POST") else send()
        for words, path in (("pr create --draft", "pulls"), ("issue create", "issues")):
            said = l.do(f"{FORGEJO} {words} --title '{TITLE}' --body x", good=False)
            assert len(call("GET", f"{l.repo}/{path}?state=all&type=issues")) == 1, "it was not made, so this shows nothing"
            assert door.host in said and "not known" in said, f"{words}: {said}"
        door.act = lambda ask, send: (201, b"null") if ask.startswith("POST") else send()
        assert "not known" in (said := l.do(f"{FORGEJO} issue create --title x --body x", good=False)), said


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


def result():
    """the message with the result has the button of this forge, in the way of the repo, and its press merges that version"""
    with Laundry("result", settings=None) as l:
        call("PATCH", l.repo, {"default_merge_style": "rebase-merge"})
        address, head, talk = f"{AT}/house/{l.name}/pulls/{l.open(TITLE)}", l.head(), "msg_01TALK"
        shutil.copy(REPO / "evals/stand-in/plannotator", l.home / "bin")
        box = l.home / "outside/inbox.json"
        box.parent.mkdir()
        box.write_text(json.dumps({"calls": [], "names": {talk: "Night"}, "messages": [{"id": talk, "thread": talk, "body": "x"}]}))
        (l.thread / "journal.md").write_text(f"# Wash at night\n\n**Name:** Night\n**Project:** {l.at} · **Branch:** night · **Pull request:** {address} · **Messages:** Plannotator Inbox, {talk}\n**Next:** Ship\n")
        (l.thread / "text.md").write_text("The machines wash at night now.\n\nNo Risks document: nobody can get hurt. Nobody else looked.\n")
        said = l.do(f"{MESSAGE} result --thread night {l.thread}/text.md")
        sent = json.loads(box.read_text())["messages"][1:]
        assert len(sent) == 1 and sent[0]["thread"] == talk, f"{sent} {said}"
        commands = re.findall(r"^```\w*\n(.*?)^```$", sent[0]["body"], re.S | re.M)
        assert len(commands) == 1 and sent[0]["body"].count(":::run") == 1, sent[0]["body"]
        words = shlex.split(commands[0])
        assert Path(words[0]).resolve() == FORGEJO and "--rebase-merge" in words and words[words.index("--match-head-commit") + 1] == head, words
        before = l.main()
        l.press(commands[0])
        assert l.pull()["merged"] and l.main() != before, "the press merged nothing"
        l.do("git fetch -q")
        assert l.do("git show origin/main:one") == "one", "the work is not on the main branch"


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
        no(f"approvals.*{AT}/house/{l.name}/pulls/1")   # and says where to look
        rule(required_approvals=0, merge_whitelist_usernames=["marta"])
        no(f"not allowed to merge.*{AT}/house/{l.name}/pulls/1")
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


def many_checks():
    """a check that failed stops the merge, also when it is one of many"""
    with Laundry("many-checks") as l:
        l.open(TITLE)
        for name, state in (("first", "failure"), *((f"n{i:02}", "success") for i in range(60)), ("last", "failure")):
            call("POST", f"{l.repo}/statuses/{l.head()}", {"context": name, "state": state})
        l.do(YES)
        for said in (l.do(SHIP, good=False), l.press(l.button(), good=False)):
            assert "first" in said and "last" in said and not l.pull()["merged"], said


def release():
    """a pull request for a release goes to the person, also where the repo leaves releases to the agent: a Forgejo does not say which account is a tool"""
    with Laundry("release", settings=MERGE + '\n[default.ship.release]\ndedicated = "agent"\nbranches = ["release/*"]\n') as l:
        l.do("git switch -q -c release/v1 origin/main && git config user.email agents@example.org && git config user.name agents")
        l.commit("v1")
        l.do("git push -q -u origin release/v1")
        number = l.open("chore: release v1", "release/v1")
        said = l.do(f"{TOWPATH} ship {number}", good=False)
        assert "release" in said and "the person's own act" in said and not l.pull(number)["merged"], said


def twice():
    """two presses at the same moment merge once, and both say that it is merged"""
    with Laundry("twice") as l:
        both = Barrier(2, timeout=30)

        def act(ask, send):
            if ask.endswith("/merge"):
                both.wait()
            return send()

        with Between(act) as door:
            l.through(door)
            l.open(TITLE)
            press = l.button()
            with ThreadPoolExecutor(2) as pool:
                said = [job.result() for job in [pool.submit(l.press, press, good=None) for _ in range(2)]]
            assert [ask for ask in door.asked if ask.endswith("/merge")][1:], "one of them came too late, so this shows nothing"
            assert l.pull()["merged"] and all(re.search(f"merged.*{l.main()}", one, re.I) and not re.search("not merged", one, re.I) for one in said), said
            door.act = lambda ask, send: send()
            assert "was merged already" in (later := l.press(press)) and l.main() in later, later


def went_on():
    """where a merge has to be a fast forward, it says that the main branch went on, and what to do"""
    with Laundry("went-on") as l:
        call("PATCH", l.repo, {"default_merge_style": "fast-forward-only"})
        l.open(TITLE)
        l.do(YES)
        l.by_marta("other", "x")
        l.do("git fetch -q")
        before, press = l.main(), l.button().replace("--squash", "--fast-forward-only")
        for said in (l.do(SHIP, good=False), l.press(press, good=False)):
            assert "Not merged" in said and "main" in said and "500" not in said and re.search("take (it|them|that) in|does not have", said, re.I), said
        assert (l.main(), l.pull()["merged"]) == (before, False)
        l.do("git merge -q -m 'chore: take in main' origin/main && git push -q")
        l.do(YES)
        l.do(SHIP)
        assert l.pull()["merged"] and l.main() == l.head(), "the main branch does not stand on the version that was approved"


def lost_and_unready():
    """when the answer to a merge is lost and it does not fit any more, that is said soon, and `repo.py` waits for it"""
    with Laundry("lost-and-unready") as l, Between() as door:
        l.through(door)
        l.open(TITLE)
        l.do(YES)

        def act(ask, send):
            if ask.endswith("/merge"):
                l.by_marta("one", "of marta")   # the same file
                assert until(lambda: not l.pull()["mergeable"], 20)
                return 504, b""
            return send()

        door.act = act
        for run in (lambda: l.do(SHIP, good=False), lambda: l.press(l.button(), good=False)):
            began = time.time()
            said = run()
            assert "not merged" in said.lower() and time.time() - began < 45, f"{time.time() - began:.0f} s: {said}"
            door.act = lambda ask, send: (504, b"") if ask.endswith("/merge") else send()


def renamed():
    """in a repo that got another name on the forge nothing is made or merged, and it says that the address has to change"""
    with Laundry("renamed") as l:
        l.open(TITLE)
        l.do(YES)
        l.do("git switch -q -c day")
        l.commit("two")
        l.do("git push -q -u origin day")
        l.do("git switch -q night")
        call("PATCH", l.repo, {"name": "renamed-since"})
        l.repo = "/repos/house/renamed-since"
        before = l.main()
        for said in (l.do(f"{FORGEJO} pr create --title x --body x --base main --head day", good=False), l.do(f"{FORGEJO} issue create --title x --body x", good=False), l.press(l.button(), good=False)):
            assert "has another name" in said and "address of the remote" in said, said
        assert "Not merged" in (said := l.do(SHIP, good=False)), said   # here git itself is refused first
        assert (l.main(), len(call("GET", f"{l.repo}/issues?state=all&type=issues")), len(call("GET", f"{l.repo}/pulls?state=all"))) == (before, 0, 1), "something was made or merged"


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
            if state["how"] == "late":
                Timer(2, send).start()
                return None
            if state["how"] != "never arrived":
                send()
            if state["how"] == "silent after it":
                state["how"] = "gone"
            return None

        door.act = act
        for who in ("agent", "button"):
            for branch, hows in ((f"{who}-1", ("never arrived", "arrived")), (f"{who}-2", ("silent after it",)), (f"{who}-3", ("late",))):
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
                    says = {"never arrived": "not merged|nothing was merged", "arrived": f"merged.*{now}", "late": f"merged.*{now}", "silent after it": "not known"}[how]
                    assert re.search(says, said, re.I), f"{who}, {how}: {said}"
                    if how == "never arrived":   # nobody can say that it will not happen yet
                        assert re.search("up to now|so far|yet", said) and f"{AT}/house/{l.name}/pulls/{number}" in said, f"{who}: it says too much, or not where to look: {said}"
                    else:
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
        said = l.press(l.button(), good=False)
        assert door.host in said and "Nothing was merged" in said, said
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
        l.login(NOBODYS)
        l.do(f"git config --global credential.{AT}.helper '!{FORGEJO} auth git-credential'")   # as `towpath login` puts it there
        for command, good in (("git fetch", False), ("git push origin night", False), (settings, True), (f"{TOWPATH} ship HEAD", False)):   # git itself brings the login
            said = l.do(f"{command} 2>&1", good=good)
            assert way_out in said and "did not answer" not in said, f"{command}: {said}"
        l.login(TOKEN["agents"])
        assert (l.main(), l.held()) == before, "something changed"
        for words in ("pr view 1 --json state", "pr list", "issue create --title x --body x", "pr create --title x --body x --base main"):
            said = l.do(f"{FORGEJO} {words} -R {HOST}/house/not-there", good=False)
            assert "has no repo house/not-there" in said, f"{words}: {said}"
        l.do("git remote set-url origin https://github.com/house/laundry.git")
        assert "towpath login" not in (said := l.do(settings)), said
        for address in (f"https://agents:{TOKEN['agents']}@git.example.org/house", f"https://{TOKEN['agents']}@git.example.org/one/two/three"):   # `do` and `press` look whether a token is said again
            l.do(f"git remote set-url origin {address}")
            l.do(SHIP, good=False)
            assert not (called := l.home / "called").exists() or TOKEN["agents"] not in called.read_text(), called.read_text()
            called.unlink(missing_ok=True)
            assert "is no host" in (said := l.press(f"{FORGEJO} auth login --hostname {address}", good=False)), said


def rights_at_login():
    """the login names each right that the token lacks"""
    with Laundry("rights", login=False) as l:
        for name, lacks in (("reads", {"write:repository", "write:issue"}), ("no-issues", {"write:issue"}), ("agents", set())):
            said = l.do(f"{FORGEJO} auth login --hostname {HOST}", give=TOKEN[name] + "\n", cwd=l.home, good=None if lacks else True)
            named = {right for right in ("write:repository", "write:issue") for line in said.splitlines() if right in line and re.search("lack|miss|without", line)}
            assert named == lacks, f"{name}: {named} and not {lacks}: {said}"


def too_many():
    """`towpath login` says what a token may do, and warns of each right that is too many, such as the one with which an agent could make repos. The token is taken all the same"""
    with Laundry("too-many", login=False) as l:
        l.towpath()
        for name, more in (("agents", set()), *((right, {right}) for right in TOO_MANY), ("all", set(TOO_MANY))):
            said = l.press(f"{INSTALLER} login {HOST} 2>&1", give=TOKEN[name] + "\n", cwd=l.home)
            assert l.logins() == {AT: TOKEN[name]}, f"{name}: the token was not taken: {said}"
            assert "write:repository" in said and "write:issue" in said, f"{name}: it does not say what the token may do: {said}"
            assert (named := {right for right in TOO_MANY if right in said}) == more, f"{name}: {named} and not {more}: {said}"
            assert not more or re.search(r"(?i)too (many|much)|more than|not need|n't need|only needs|needs only|warning", said), f"{name}: it names the right, and does not say that it is too many: {said}"


def own_account():
    """`towpath login` warns when the account may change the settings of the repos, as the person's own one may, because then the agents may too"""
    with Laundry("own-account", login=False) as l:
        l.towpath()
        for name, own in (("agents", False), ("hers", True)):
            said = l.press(f"{INSTALLER} login {HOST} 2>&1", give=TOKEN[name] + "\n", cwd=l.home)
            assert l.logins() == {AT: TOKEN[name]}, f"{name}: the token was not taken: {said}"
            assert ("may change the settings" in said and "house/" in said) == own, f"{name}: {said}"
        with Between() as door:
            def act(ask, send):
                if "/repos/search" not in ask:
                    return send()
                page = int(re.search(r"[?&]page=(\d+)", ask)[1]) if "page=" in ask else 1
                return None if silent else (200, json.dumps({"data": [{"full_name": f"house/n{page}", "permissions": {"admin": page == 3}}]}).encode())

            door.act = act
            for silent in (False, True):
                said = l.press(f"{FORGEJO} auth login --hostname {door.host}", give=TOKEN["hers"] + "\n", cwd=l.home)
                assert ("house/n3" in said) == (not silent), f"only a warning hangs on it: {said}"


def by_towpath():
    """after `towpath login` git goes to the forge as the agents, `towpath check` says how the login is, and after `towpath logout` git goes as the person again"""
    with Laundry("by-towpath", login=False) as l:
        l.towpath()
        call("POST", "/orgs/house/repos", {"name": "of-marta", "private": True, "auto_init": True, "default_branch": "main"})   # only she may see it
        (l.home / ".git-credentials").write_text(f"http://marta:{TOKEN['marta']}@{HOST}\n")
        l.press("git config --global credential.helper store", cwd=l.home)
        hers, way_out = f"git ls-remote {AT}/house/of-marta.git", f"towpath login {HOST}"
        l.press(hers, cwd=l.home)

        def check():
            """The marks of the lines of `towpath check` about this forge, and what it says. Nothing else of Towpath is installed here, so it ends with 1"""
            said = l.press(f"{INSTALLER} check", good=False, cwd=l.home)
            (l.home / "called").unlink(missing_ok=True)   # it asks gh whether its reports are off
            return [line.split()[0] for line in said.splitlines() if HOST in line and re.match(r"(ok|differs)\s", line)], said

        assert HOST not in (said := check()[1]), said
        l.press(f"{INSTALLER} login {HOST}", give=TOKEN["agents"] + "\n", cwd=l.home)
        assert l.logins() == {AT: TOKEN["agents"]}, l.logins()
        l.do(f"git clone -q {AT}/house/{l.name}.git", cwd=l.home)
        l.do("git switch -q -c night")
        l.commit("one")
        l.do("git push -q -u origin night")
        assert call("GET", f"{l.repo}/branches/night")["commit"]["id"] == l.head(), "the push did not arrive"
        l.press(hers, good=False)
        assert check()[0] == ["ok"], f"not one line that is ok: {check()[1]}"
        l.press(f"false | {INSTALLER} login {HOST}", good=False)   # what makes the token failed, and nothing came
        assert l.logins() == {AT: TOKEN["agents"]}, l.logins()
        l.login(NOBODYS)
        marks, said = check()
        assert marks == ["differs"] and way_out in said, f"the forge does not know the login: {said}"
        l.login(TOKEN["agents"])

        l.press(f"{INSTALLER} logout {HOST}")
        assert not l.logins() and json.loads(l.config.read_text()).items() >= KEPT.items(), l.logins()
        l.press(hers)
        assert way_out in (said := l.do(f"{FORGEJO} pr list", good=False)), said
        assert HOST not in (said := check()[1]), said


def led_away():
    """the login goes to no other address when the forge points there, and over plain http to no other computer"""
    with Laundry("led-away") as l, Between() as door, Between() as other:
        l.through(door)
        l.open(TITLE)
        head = l.head()
        for code in (301, 302, 307, 308):
            door.act = lambda ask, send: (code, b"", {"Location": other.at + ask.partition(" ")[2]})
            for words in ("pr view 1 --json state", f"pr edit 1 --title x -R {door.host}/house/{l.name}", f"pr merge 1 --squash --match-head-commit {head}", f"auth login --hostname {door.host}"):
                said = l.press(f"{FORGEJO} {words}", TOKEN["agents"] + "\n", good=False)
                assert other.host in said and "another name" not in said, f"{code}, {words}: {said}"
        assert door.logins and not other.logins, f"the login went to another address: {other.asked}"
        assert l.logins() == {door.at: TOKEN["agents"]} and l.pull()["title"] == TITLE and not l.pull()["merged"]

        far = "http://git.example.org"
        l.login(TOKEN["agents"], far)   # by hand
        l.env |= {"http_proxy": other.at}   # so what goes to another computer arrives here
        other.act = lambda *_: (401, b"", {"WWW-Authenticate": 'Basic realm="x"'})
        l.press(f"git config --global credential.{far}.helper '!{FORGEJO} auth git-credential'")
        for command in (f"{FORGEJO} pr view {far}/house/x/pulls/1 --json state", f"{FORGEJO} auth login --hostname {far}", f"git ls-remote {far}/house/x.git"):
            said = l.press(command, TOKEN["agents"] + "\n", good=False)
            assert "does not answer" not in said, f"it was tried over plain http: {command}: {said}"
        assert other.asked and not other.logins, f"the login went over plain http, or git did not ask here and this shows nothing: {other.asked}"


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


def of_the_other_kind():
    """a pull request is not taken for the issue with its number, and who can read the repo is said as it is"""
    with Laundry("of-the-other-kind") as l:
        l.open()
        before = l.held()
        for words in ("edit 1 --body x", "close 1", "view 1 --json body"):
            assert "is a pull request" in (said := l.do(f"{FORGEJO} issue {words}", good=False)), f"{words}: {said}"
        assert l.held() == before, "it was changed as an issue"
        ask = f"{FORGEJO} repo view --json visibility -q .visibility"
        assert l.do(ask) == "PRIVATE"
        call("PATCH", l.repo, {"private": False})   # the organisation is a private one, so it is for those who are in it
        now = call("GET", l.repo)
        assert (got := l.do(ask)) == ("PRIVATE" if now["private"] else "INTERNAL" if now["internal"] else "PUBLIC") != "PRIVATE", (got, now["private"], now["internal"])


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
            hint = "towpath login" in said   # GitHub needs none, and what stands behind another server nobody here knows
            assert hint == ("hub" not in address), f"{address}: {said}"
            if hint:
                (l.home / "bin/gh").write_text(AWAY.replace("echo \"error", '[ "$1" != auth ] || exit 0\necho "error'))   # a GitHub of a company, that gh has a login for
                assert "towpath login" not in (said := l.do(f"{TOWPATH} settings --thread night")), f"{address}: {said}"
                (l.home / "bin/gh").write_text(AWAY)
                called.unlink(missing_ok=True)
        l.do(f"git remote set-url origin ../{repo}.git")   # a folder, and no server
        assert "login" not in (said := l.do(f"{TOWPATH} settings --thread night")), said
        assert set(door.asked) <= {f"GET /api/v1{l.repo}"}, door.asked
        held = l.config.read_text()
        l.config.write_text("{")   # a damaged file stops no repo at GitHub
        for address in (f"git@github.com:{repo}.git", f"git@hub:{repo}.git"):
            l.do(f"git remote set-url origin {address}")
            assert "error connecting to api.github.com" in (said := l.do(SHIP, good=False)), f"{address}: {said}"
            called.unlink()
        l.config.write_text(held)
        l.do(f"git remote set-url origin https://git.example.org/{repo}.git")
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


# ---- large work

LIST = """The machines wash and dry at night, für alle in the house.

## Parts

- [ ] 1. washer: washes when nobody needs hot water
  - State: designing · Needs: nothing
- [ ] 2. dryer: dries what was washed
  - Needs: 1
- [ ] 3. hall: says "quiet, please"
  - State: designing · Needs: nothing

## What passes between the parts
- 1 to 2: `washed` = the hour at which it is done
"""


def stand_in(name):
    """A stand-in of tests/parts.py. That test runs when it is imported, so its text is read"""
    lines = ast.parse((REPO / "tests/parts.py").read_text()).body
    return next(ast.literal_eval(line.value) for line in lines if isinstance(line, ast.Assign) and getattr(line.targets[0], "id", "") == name)


def workspace(home, place):
    """The folder that holds the checkouts, with the list in an issue of `place`, and the main thread `night` of a large work in it"""
    space, thread = home / "house", home / ".towpath/threads/house/night"
    space.mkdir()
    thread.mkdir(parents=True)
    (space / "towpath.toml").write_text(f'[workspace]\nlist = "issue"\nplace = "{place}"\n')
    (thread / "journal.md").write_text(f"# Wash and dry, für alle\n\n**Project:** {space} · **Pull request:** none · **Messages:** Plannotator Inbox, msg_1\n**Next:** Build\n\n## Idea\nx\n")
    (home / "text.md").write_text(LIST)
    for name, held in (("plannotator", "STAND_IN"), ("claude", "CLAUDE")):
        (home / "bin" / name).write_text(stand_in(held))
        (home / "bin" / name).chmod(0o755)
    (home / "inbox.json").write_text('{"swarm": true}')   # the person has sent /swarm
    return space, thread


class House(Laundry):
    """A workspace on the computer of a main agent. Its list stands in a repo on the forge that has no commit yet, with a name such as
    .github. `door`: the forge is known under the address of that server"""

    def __init__(self, name, door=None):
        self.name, self.repo, self.home = f".{name}", f"/repos/house/.{name}", TRY / name
        self.place = f"{door.host if door else HOST}/house/{self.name}"
        call("POST", "/orgs/house/repos", {"name": self.name, "private": True})
        call("PUT", f"{self.repo}/collaborators/agents", {"permission": "write"})
        self.env = session(self.home, AWAY) | {"TOWPATH_WATCH": "0.5 30 5"}
        self.config = self.home / ".plannotator/config.json"
        self.at, self.thread = workspace(self.home, self.place)
        self.connect(door.at if door else AT)
        self.repos = {}   # by the number of their part

    def __exit__(self, kind, *_):
        lock = self.thread / "watch.lock"   # the watcher of a work that has not ended would write into the folder while that goes
        pid = lock.read_text().split()[:1] if lock.exists() else []
        if pid and (runs := Path("/proc") / pid[0] / "cmdline").exists() and str(self.thread) in runs.read_text().split("\0"):
            os.kill(int(pid[0]), signal.SIGTERM)
        super().__exit__(kind)

    def parts(self, words, good=True):
        """The main agent calls parts.py"""
        return self.do(f"{PARTS} --thread night {words}", good=good)

    def issue(self):
        """The list as the forge holds it"""
        issue = call("GET", f"{self.repo}/issues/1")
        return issue | {"body": issue["body"].replace("\r\n", "\n").strip()}

    def by_hand(self, old, new):
        """The person changes the list on the page of the forge, which sends the ends of lines as a browser does"""
        body = self.issue()["body"]
        assert old in body, body
        call("PATCH", f"{self.repo}/issues/1", {"body": body.replace(old, new).replace("\n", "\r\n")})

    def begin(self, repos):
        """The list is made after the person's yes, and each part gets a worktree. `repos`: by the name of its checkout"""
        self.repos = dict(enumerate(repos.values(), 1))
        self.do(f"{TOWPATH} settings --thread night")
        for name, repo in repos.items():
            self.do(f"git clone -q {AT}/house/{repo.name}.git {name}")
        kept = LIST.split("\n## What")[0].splitlines()
        (self.home / "text.md").write_text("\n".join(kept[:4 + 2 * len(repos)]) + "\n")
        self.parts("make ~/text.md")
        self.parts("make ~/text.md approved=msg_yes")

    def ready(self, n, name, pull="{address}"):
        """The agent of a part does its work, and the person says yes to it. `pull`: how the list names the pull request"""
        repo = self.repos[n]
        self.parts(f"start {n}")
        tree = self.at / f".towpath/night/{n}/{name}"
        self.do(f"CLAUDE_CODE_SESSION_ID=own-{n} {PARTS} --thread night join", cwd=tree)   # so its session is known as that of the part
        there = [p["number"] for p in call("GET", f"{repo.repo}/pulls?state=open") if p["head"]["ref"] == f"night-{n}"]
        if there:   # it was opened before the repo was imported
            address = f"{AT}/house/{repo.name}/pulls/{there[0]}"
        else:
            (tree / name).write_text(f"of part {n}")
            self.do(f"git add . && git commit -qm 'feat: {name}'", cwd=tree)
            self.do(f"git push -q -u origin night-{n}", cwd=tree)
            address = self.do(f"{FORGEJO} pr create --title 'feat: {name}' --body 'For all.'", cwd=tree).splitlines()[-1]
        number = int(address.rpartition("/")[2])
        self.do(f"{TOWPATH} note approved --thread night-{n} HEAD", cwd=tree)
        self.parts(f"set {n} state='can start'")
        self.parts(f"set {n} state=ready pull={pull.format(address=address, name=repo.name, number=number)}")
        return number, self.do("git rev-parse HEAD", cwd=tree)

    def went(self, n, number, version):
        """Whether the pull request of a part is merged. When it is, then in this version, and by the agents' account"""
        pull = self.repos[n].pull(number)
        if pull["merged"]:
            got = call("GET", f"{self.repos[n].repo}/git/refs/pull/{number}/head")[0]["object"]["sha"]
            assert (got, pull["merged_by"]["login"]) == (version, "agents"), f"part {n} was merged in {got} by {pull['merged_by']['login']}, and not in {version}"
        return pull["merged"]

    def of_the_button(self, said):
        """The command for the person's button, as it is printed"""
        found = re.search(r"exactly this command:\n\n(.+?)(\n\n|$)", said, re.I | re.S)
        assert found, said
        return found[1]

    def press(self, command, give="", good=True, cwd=None):
        """A button of the Inbox holds nothing of the session, and stands in no repo"""
        if FORGEJO.name + " pr merge" in command:
            command, cwd = shlex.join(["env", "-i", f"HOME={self.home}", f"PATH={self.env['PATH']}", "bash", "-c", command]), self.home
        return super().press(command, give, good, cwd)


def issue():
    """an issue is made, read, changed and closed with the words of gh, also in a repo without a commit and from any folder"""
    with House("issue") as h:
        text = '- [ ] 1. one = "für alle"\n  - State: designing\n\n## `More`\n- $HOME & <b>\n'
        (h.home / "text").write_text(text)
        where, body = f"-R {h.place}", '--body "$(cat ~/text)"'
        said = h.do(f"{FORGEJO} issue create {where} --title 'Wash \"quiet\"' {body}")
        assert said.splitlines()[-1] == f"{AT}/house/.issue/issues/1", said
        got = h.issue()
        assert (got["title"], got["body"], got["user"]["login"], got["state"]) == ('Wash "quiet"', text.strip(), "agents", "open"), got
        got = json.loads(h.do(f"{FORGEJO} issue view 1 {where} --json number,title,body,state"))
        assert got | {"body": got["body"].strip()} == {"number": 1, "title": 'Wash "quiet"', "body": text.strip(), "state": "OPEN"}, got
        (h.home / "text").write_text(text := text.replace("- [ ]", "- [x]"))
        h.do(f"{FORGEJO} issue edit 1 {where} {body}")
        assert (h.issue()["title"], h.issue()["body"], h.issue()["state"]) == ('Wash "quiet"', text.strip(), "open"), h.issue()
        h.do(f"git clone -q {AT}/house/.issue.git here")
        for words, cwd in ((f"{AT}/house/.issue/issues/1", h.home), ("1", h.at / "here")):   # the whole address, and the remote of the folder
            assert (got := h.do(f"{FORGEJO} issue view {words} --json body -q .body", cwd=cwd)).strip() == text.strip(), got
        said = h.do(f"{FORGEJO} issue view 9 {where} --json body", good=False)
        assert "9" in said and HOST in said, said
        for words in ("issue", "issue delete 1", "issue edit 1 --add-label x", "issue close 1 --reason x"):
            said = h.do(f"{FORGEJO} {words}", good=False)
            assert all(known in said for known in ("issue create", "issue view", "issue edit", "issue close")), f"{words}: {said}"
        h.login(TOKEN["no-issues"])
        said = h.do(f"{FORGEJO} issue edit 1 {where} --body x", good=False)
        assert "write:issue" in said and f"towpath login {HOST}" in said, said
        h.login(TOKEN["agents"])
        for _ in range(2):   # `end` of a large work can be called again
            h.do(f"{FORGEJO} issue close 1 {where}")
            assert (h.issue()["state"], h.issue()["body"]) == ("closed", text.strip()), h.issue()
        assert json.loads(h.do(f"{FORGEJO} issue view 1 {where} --json state")) == {"state": "CLOSED"}


def place():
    """the settings of a workspace take a repo on a forge as the place of the list, with the host in front, and one at GitHub as before"""
    home = TRY / "place"
    env = session(home, AWAY)
    space, _ = workspace(home, "x/y")
    for place, good in (("git.house.example/house/.github", True), (f"{HOST}/house/list", True), ("house/list", True), ("house/.github", True), ("list", False), ("git.house.example/more/house/list", False), ("git.house.example/house/", False)):
        (space / "towpath.toml").write_text(f'[workspace]\nlist = "issue"\nplace = "{place}"\n')
        said = subprocess.run([TOWPATH, "settings"], cwd=space, env=env, capture_output=True, text=True, timeout=60)
        lines = said.stdout.splitlines()
        assert said.returncode == 0 and (f"workspace.list = {'issue' if good else 'file'}" in lines) and good == ("Not understood" not in said.stdout), f"{place}: {said.stdout}{said.stderr}"
        assert not good or f"workspace.place = {place}" in lines, said.stdout


def the_list():
    """the list of a large work stands in an issue on the forge. What the person changes there counts, and while the forge is away the work goes on here"""
    with Between() as door, House("the-list", door) as h:
        made = lambda: call("GET", f"{h.repo}/issues?state=all")
        want = LIST.replace("  - Needs: 1\n", "  - State: designing · Needs: 1\n").strip()
        said = h.parts("make ~/text.md")
        for words in ("Nothing is made yet", f"a new issue in {h.place}", '"Wash and dry, für alle"', "is private", want):
            assert words in said, f"before the yes it does not say {words}: {said}"
        h.login(None)
        said = h.parts("make ~/text.md approved=msg_yes", good=False)
        assert f"towpath login {door.host}" in said, said
        (h.home / "called").unlink(missing_ok=True)   # a server that nobody knows here can be one of gh, so gh may be asked
        assert made() == [], "an issue was made too early"
        h.login(TOKEN["agents"], door.at)
        said = h.parts("make ~/text.md approved=msg_yes")
        assert f"{h.place}#1" in said and "3 parts" in said and not (h.thread / "parts.md").exists(), said
        got = h.issue()
        assert (got["title"], got["user"]["login"], got["body"]) == ("Wash and dry, für alle", "agents", want), got
        h.parts("set 1 state='can start'")
        assert h.issue()["body"] == (want := want.replace("State: designing · Needs: nothing", "State: can start · Needs: nothing", 1)), h.issue()["body"]

        # the person
        h.by_hand("- 1 to 2: ", "- 1 to 2, by Marta: ")
        assert "changed the list by hand" in (said := h.parts("set 1 state=building", good=False)), said
        assert "by Marta" in h.issue()["body"] and "building" not in h.issue()["body"], h.issue()["body"]
        assert "- 1 to 2, by Marta: " in (said := h.parts("show")) and f"{h.place}#1" in said, said

        # the forge is away
        door.act = lambda *_: None
        said = h.parts("set 1 state=building")
        assert "Part 1: building" in said and door.host in said and "does not answer" in said and "OLDER THAN THE LIST" in said, said
        assert json.loads((h.home / "steps.json").read_text())[0]["note"] == "building", "the person sees an old state"
        assert "building" not in h.issue()["body"]
        door.act = lambda ask, send: send()
        said = h.parts("set 1 state=checking")
        assert "OLDER" not in said and "State: checking · Needs: nothing" in h.issue()["body"] and "by Marta" in h.issue()["body"], (said, h.issue()["body"])

        # only the first look fails, and the person was faster
        h.by_hand("by Marta", "by Marta, at two")
        fails = [1]
        door.act = lambda ask, send: None if fails and not fails.clear() else send()
        said = h.parts("set 1 state=ready", good=False)
        assert not fails and "by hand" in said and "by Marta, at two" in h.issue()["body"], f"the words of the person are gone: {said}"
        h.parts("show")

        # a login that may not write there
        h.login(TOKEN["no-issues"], door.at)
        said = h.parts("set 1 state='stopped: x'")
        assert "write:issue" in said and "stopped" not in h.issue()["body"], said
        h.login(TOKEN["agents"], door.at)

        for n in (1, 2, 3):
            h.parts(f"set {n} state='dropped: too loud'")
        assert re.findall(r"^- .*\d\. .*", h.issue()["body"], re.M)[:3] == [line.replace("[ ] ", "") for line in re.findall(r"^- \[ \].*", LIST, re.M)], h.issue()["body"]
        said = h.parts("end")
        assert f"{h.place}#1 is closed" in said and h.issue()["state"] == "closed" and len(made()) == 1, said


def list_at_github():
    """a list that stands at GitHub stays there: with a login for a forge or without one, gh is called with the same words"""
    seen = []
    for name in ("without", "with"):
        home = TRY / f"list-{name}"
        env = session(home, '#!/bin/sh\necho "gh $*" >> "$HOME/called"\nexec python3 "$HOME/hub" "$@"\n')
        (home / "hub").write_text(stand_in("GH"))
        workspace(home, "house/list")
        if name == "with":
            (home / ".plannotator").mkdir()
            (home / ".plannotator/config.json").write_text(json.dumps({"forgejoTokens": {AT: TOKEN["agents"]}}))
        done = subprocess.run(["bash", "-c", "set -e\n" + "".join(f"{PARTS} --thread night {words}\n" for words in (
            "make ~/text.md", "make ~/text.md approved=msg_yes", "set 1 state='can start'", "show", *(f"set {n} state='dropped: x'" for n in (1, 2, 3)), "end"))], cwd=home, env=env, capture_output=True, text=True, timeout=120)
        assert done.returncode == 0 and "house/list#7 is closed" in done.stdout, f"{name}: {done.stdout}{done.stderr}"
        seen.append((home / "called").read_text())
    assert seen[0] == seen[1], seen
    assert "gh issue edit 7 --body " in seen[0] and "-R house/list" in seen[0], seen[0]


def large_work():
    """a large work from its list to its end: one part goes out by the agent, two by the person's button, one of them in an imported repo whose branch went on after the merge"""
    with House("large-work") as h:
        old = Repo("large-hall-before", settings=None)
        old.by_marta("hall", "of part 3", new_branch="night-3")
        assert old.open("feat: hall", "night-3") == 1
        h.begin({"washer": Repo("large-washer"), "dryer": Repo("large-dryer", settings=None, way="merge"), "hall": Repo("large-hall", way="rebase", of=old)})
        h.do("git branch -q --no-track night-3 origin/night-3", cwd=h.at / "hall")
        one, two, three = h.ready(1, "washer"), h.ready(2, "dryer", "house/{name}#{number}"), h.ready(3, "hall")
        assert f"State: ready · Needs: nothing · {AT}/house/large-washer/pulls/1" in h.issue()["body"], h.issue()["body"]
        h.parts("check")
        assert [(h.at / f".towpath/night/whole/{name}/{name}").read_text() for name in ("washer", "dryer", "hall")] == ["of part 1", "of part 2", "of part 3"]
        out = lambda: [h.went(1, *one), h.went(2, *two), h.went(3, *three)]

        said = h.parts("button")
        assert "Part 1 is brought out by you" in said and out() == [False] * 3, said
        said = h.parts("out approved=msg_yes")
        assert "Part 1 is out" in said and "part 2 and 3" in said and out() == [True, False, False], (said, out())
        command = h.of_the_button(said)
        assert "gh pr" not in command and set(re.findall(r"-R (\S+) --([\w-]+) ", command)) == {(f"{HOST}/house/large-dryer", "merge"), (f"{HOST}/house/large-hall", "rebase")}, command
        h.press(command)
        assert out() == [True] * 3, out()
        h.repos[3].by_marta("later", "x", branch="night-3")   # somebody goes on with the branch after the merge
        assert until(lambda: h.repos[3].pull(three[0])["head"]["sha"] != three[1], 20), "the forge names the version that was merged, so this shows nothing"
        said = h.parts("button")
        assert "Part 2 is out" in said and "Part 3 is out" in said, said
        assert "Every part is out already" in (said := h.parts("out approved=msg_yes")), said
        for n, name in enumerate(("washer", "dryer", "hall"), 1):
            assert base64.b64decode(call("GET", f"{h.repos[n].repo}/contents/{name}?ref=main")["content"]).decode() == f"of part {n}", f"the work of part {n} is not on the main branch"
        assert re.findall(r"^- \[(.)\] \d\.", h.issue()["body"], re.M) == ["x"] * 3 and h.issue()["state"] == "open", h.issue()["body"]

        # each thread is closed, the work ends, and then the main thread is closed too
        (h.home / "msg_1.json").write_text(json.dumps({"extra": [{"id": "msg_2", "author": {"kind": "agent", "host": "claude-code", "session": "s1"}, "body": "All parts are out."}]}))
        sessions = h.home / ".claude/projects/-house"
        sessions.mkdir(parents=True)
        threads = [h.home / f".towpath/threads/{name}/night-{n}" for n, name in enumerate(("washer", "dryer", "hall"), 1)]
        for session_of, thread in (("own-1", threads[0]), ("own-2", threads[1]), ("own-3", threads[2]), ("s1", h.thread)):
            (sessions / f"{session_of}.jsonl").write_text("x\n")
            if thread == h.thread:
                said = h.parts("end")
                assert f"{h.place}#1 is closed" in said and h.issue()["state"] == "closed" and not (h.at / ".towpath").exists(), said
            (thread / "journal.md").write_text((thread / "journal.md").read_text() + "\nThe thread is closed.\n")
            said = h.do(f"CLAUDE_CODE_SESSION_ID={session_of} {ARCHIVE} --thread {thread}" + (" --messages msg_1 --archive yes" if thread == h.thread else ""))
            assert "NOT COPIED" not in said, said
        assert json.loads((h.home / "msg_1.json").read_text())["state"] == "archived", said


def another_version():
    """a part that was merged on the page in another version than the checked one is not taken for out, and nothing else goes out then"""
    with House("another-version") as h:
        h.begin({"washer": Repo("another-washer", settings=None), "dryer": Repo("another-dryer")})
        (_, one), (number, two) = h.ready(1, "washer"), h.ready(2, "dryer")
        h.parts("check")
        h.repos[1].by_marta("late", "x", branch="night-1")
        assert until(lambda: h.repos[1].pull()["head"]["sha"] != one, 20), "nothing came after the check, so this shows nothing"
        late = h.repos[1].pull()["head"]["sha"]
        h.repos[1].merge(1)
        for words in ("button", "out approved=msg_yes"):
            said = h.parts(words, good=False)
            assert late[:12] in said and one[:12] in said, f"it does not say which version went out, and which one was checked: {words}: {said}"
        assert not h.went(2, number, two) and re.findall(r"State: (\w+)", h.issue()["body"]) == ["ready", "ready"], h.issue()["body"]


def in_a_store():
    """a list that is an entry in a store gets a draft pull request in the repo of the store on the forge, and goes out there at the end, by the agent or by the button"""
    for name, settings in (("by-agent", MERGE), ("by-button", None)):
        with House(f"store-{name}") as h:
            store = Repo(f"designs-{name}", settings=settings)
            store.by_marta("openspec/config.yaml", "x")
            h.do(f"git clone -q {AT}/house/{store.name}.git store", cwd=h.home)
            (h.home / "bin/openspec").write_text(stand_in("OPENSPEC"))
            (h.home / "bin/openspec").chmod(0o755)
            (h.at / "towpath.toml").write_text('[workspace]\nlist = "store"\nplace = "designs"\n')
            said = h.parts("make ~/text.md")
            assert f"in a draft pull request to {HOST}/house/{store.name}. That repo is private" in said, said
            h.parts("make ~/text.md approved=msg_yes")
            assert (store.pull()["draft"], store.pull()["head"]["ref"], store.pull()["user"]["login"]) == (True, "night", "agents"), store.pull()
            for n in (1, 2, 3):
                h.parts(f"set {n} state='dropped: too loud'")
            store.by_marta("day", "x", new_branch="day")   # after the forge was set back, the number can be that of somebody else
            other = call("POST", f"{store.repo}/pulls", {"title": "WIP: by day", "head": "day", "base": "main"})["number"]
            kept = h.thread / "parts.json"
            held = json.loads(kept.read_text())
            assert held["away"]["pull"] == "1", held["away"]
            kept.write_text(json.dumps(held | {"away": held["away"] | {"pull": str(other)}}))
            call("PATCH", f"{store.repo}/pulls/1", {"state": "closed"})   # and its own one is not there
            said = h.parts("end approved=msg_yes", good=None)
            assert "IS NOT CLOSED" in said and "day" in said and "pr create" in said, said
            assert (store.pull(other)["draft"], store.pull(other)["merged"], store.pull()["draft"]) == (True, False, True), "it changed the pull request of another thread"
            call("PATCH", f"{store.repo}/pulls/{other}", {"title": "by day"})
            store.merge(other)
            assert "is merged" not in (said := h.parts("end", good=None)), f"it takes itself for merged by another one: {said}"
            call("PATCH", f"{store.repo}/pulls/1", {"state": "open"})   # the program finds it by its branch
            said, head = h.parts("end approved=msg_yes"), store.pull()["head"]["sha"]
            assert not store.pull()["draft"] and store.pull()["merged"] == (name == "by-agent"), said
            if name == "by-button":
                h.press(h.of_the_button(said))
            assert store.pull()["merged"] and call("GET", f"{store.repo}/git/refs/pull/1/head")[0]["object"]["sha"] == head, said
            entry = base64.b64decode(call("GET", f"{store.repo}/contents/openspec/changes/night/tasks.md?ref=main")["content"]).decode()
            assert entry.count("State: dropped: too loud") == 3, entry


def imported():
    """in a repo that was imported each pull request is read as before, an open one is merged by the agent, a draft by the button, and the thread is seen as merged"""
    with Laundry("imported") as l:
        for number, (branch, title) in enumerate((("gone", "feat: gone"), ("day", "WIP: feat: by day")), 1):
            l.by_marta(branch, "x", new_branch=branch)
            assert l.open(title, branch) == number
        l.merge(1)
        call("DELETE", f"{l.repo}/branches/gone")
        assert l.open(TITLE) == 3
        look = lambda: [json.loads(l.do(f"{FORGEJO} pr view {n} --json number,state,title,body,isDraft,baseRefName,headRefOid,mergeCommit{',headRefName,mergeStateStatus' if n > 1 else ''}")) for n in (1, 2, 3)]   # for a merged one these two say nothing
        before = look()
        assert [pull["state"] for pull in before] == ["MERGED", "OPEN", "OPEN"] and before[0]["mergeCommit"], before
        new = Repo("imported-new", of=l)
        l.do(f"git remote set-url origin {AT}/house/{new.name}.git && git fetch -q")
        l.repo = new.repo
        assert (got := look()) == before, [(a, b) for a, b in zip(before, got) if a != b]
        l.do(YES)
        l.do(f"{TOWPATH} ship 3")
        assert l.pull(3)["merged"] and l.pull(3)["merged_by"]["login"] == "agents" and call("GET", f"{l.repo}/git/refs/pull/3/head")[0]["object"]["sha"] == l.head(), l.pull(3)
        l.do("git fetch -q && git switch -q --no-track -c day origin/day")
        l.do(f"{FORGEJO} pr ready 2")
        l.press(f"{FORGEJO} pr merge 2 -R {HOST}/house/{new.name} --squash --match-head-commit {l.head()}", cwd=l.home)
        assert l.pull(2)["merged"] and l.pull(2)["title"] == "feat: by day", l.pull(2)
        for name, text in (("plannotator", INBOX), ("claude", "#!/bin/sh\necho []\n")):
            (l.home / "bin" / name).write_text(text)
            (l.home / "bin" / name).chmod(0o755)
        for gone in (False, True):
            if gone:
                call("DELETE", f"{l.repo}/branches/night")
                assert until(lambda: l.pull(3)["head"]["ref"] != "night", 20), "the forge still names the branch that is gone"
            shutil.rmtree(l.home / ".towpath/merged", ignore_errors=True)
            (l.thread / "journal.md").write_text(f"# Wash at night\n\n**Project:** {l.at} · **Branch:** night · **Pull request:** {AT}/house/{new.name}/pulls/3 · **Messages:** Plannotator Inbox, msg_1\n**Next:** Ship\n\n## Idea\nx\n")
            assert "The thread night is merged" in (said := l.do(f"{ARCHIVE} --waiting")), f"{'the branch is gone' if gone else 'the branch is there'}: {said or 'nothing'}"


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


def whole_stopped():
    """while the forge is down no part goes out and none is taken for out, by the agent or the button. The list goes on here, and later all of it arrives"""
    with House("whole-stopped") as h:
        h.begin({"washer": Repo("stopped-washer"), "dryer": Repo("stopped-dryer", settings=None)})
        h.parts("set 2 needs=nothing why='it can dry by itself'")
        one, two = h.ready(1, "washer"), h.ready(2, "dryer")
        h.parts("check")
        command, before = h.of_the_button(h.parts("button")), h.issue()["body"]
        down()
        try:
            for run in (lambda: h.parts("button", good=False), lambda: h.parts("out approved=msg_yes", good=False), lambda: h.press(command, good=False)):
                said = run()
                assert HOST in said and "does not answer" in said and re.search(AGAIN, said), f"it does not say who does not answer and what to do: {said}"
                assert "is out" not in said and "Merged: " not in said, said
            assert re.search("nothing was merged|not merged", said, re.I), said
            said = h.parts("agree 1 2 'the drum is empty at five'")
            assert "OLDER THAN THE LIST" in said and "does not answer" in said, said
        finally:
            up()
        assert h.issue()["body"] == before and not h.went(1, *one) and not h.went(2, *two), "something changed"
        said = h.parts("out approved=msg_yes")
        assert "Part 1 is out" in said and h.of_the_button(said) == command, said
        h.press(command)
        assert "Part 2 is out" in (said := h.parts("button")), said
        assert h.went(1, *one) and h.went(2, *two)
        assert "- 1 to 2: the drum is empty at five" in h.issue()["body"] and re.findall(r"^- \[(.)\] \d\.", h.issue()["body"], re.M) == ["x", "x"], h.issue()["body"]


CHECKS = [refused, large_work, in_a_store, ways, the_list, another_version, imported, lost, login, login_by_hand, git_uses_it, over_https, git_asks, settings, draft, text, ready, ready_or_not, ship, result, whole, at_github,   # the long ones first
          meanwhile, busy, many_checks, release, of_the_other_kind, twice, went_on, lost_and_unready, renamed, lost_when_made, own_account, no_answer, logins, rights_at_login, too_many, by_towpath, led_away, unknown_words, close, list_them, by_name, by_ssh, elsewhere, not_its_own, issue, place, list_at_github]
ALONE = [stopped, restored, whole_stopped]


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
    sys.exit(subprocess.run(["unshare", "--net", "--map-current-user", "--keep-caps", "sh", "-c", f'ip link set lo up && ip addr add {FAR}/32 dev lo && exec "$@"', "sh",
                             sys.executable, __file__, "--inside", program(), *sys.argv[1:]]).returncode)
