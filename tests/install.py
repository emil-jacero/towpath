#!/usr/bin/env python3
"""Tries the installer in throwaway home folders.   python3 tests/install.py [check ...]

Needs Docker, Claude Code, gh and the network. Needs no agy: a small stand-in under that name is all the installer sees. Fetches Plannotator and its plugin several times. Nothing here may reach
the person's own Plannotator: each home has a PATH of its own without it, and the last check looks whether all is as before.
A Forgejo is a small stand-in here, on this computer. The login at a real one is tried in tests/forgejo.py.
"""
import base64
import hashlib
import json
import os
import pty
import re
import shlex
import shutil
import signal
import subprocess
import sys
import termios
import urllib.error
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import BUILDS, CACHE, REPO, VERSIONS, ask, judge, own_inbox, until  # noqa: E402

WANT = VERSIONS["plannotator"]
OLD = ("0.29.49", "a5e49946d553f98821007ebfc2a7adfacc0acc400947b7a18dcb8353485437c6")
# An older one that has the lock against sending and updating, and so can be installed in a container.
EARLIER = {"plannotator": "0.29.50", "plannotator_sha256": "15160841aebf60006c3a24cae44e3c6c155b18c19df989dba71dc1551b5efc58",
           "plannotator_commit": "592e22d3a103aeb1afd4531a33e134aa61fdfbd4"}
TRY = CACHE.resolve() / f"install-{os.getpid()}"
REAL = Path.home()
AGY_MIN = "1.6.4"  # the lowest agy that Towpath takes
AGY = re.compile(r"\bagy\b|Antigravity")  # not the lower case `antigravity`, which may stand in the name of a folder
MERGE = "gh pr merge 1 --squash"
TOWPATH = REPO / "installer/towpath"
SECRETS = []  # each token of these tests. No output may hold one

# The homes take turns when they build, see BUILDS. The first build of an image in a run is a real one, and the others find it made:
# if each home built it again, the last ones would wait for minutes.
DOCKER = """#!/bin/bash
[ "$1" = build ] || exec "{real}" "$@"
exec 9> "{builds}/lock"; flock 9
export BUILDX_CONFIG="{builds}"
name=; before=; for word in "$@"; do [ "$before" != -t ] || name=$word; before=$word; done
made="{made}-${{name//[^a-zA-Z0-9.-]/-}}"
[ -e "$made" ] && "{real}" image inspect "$name" > /dev/null 2>&1 && exit 0
"{real}" "$@" && touch "$made"
"""


class Home:
    """A home folder with programs of its own"""

    def __init__(self, name, without=(), settings=None, linked=False):
        self.at = TRY / name / "home"
        self.bin = self.at / ".local/bin"
        self.tools = TRY / name / "tools"
        for folder in (self.bin, self.tools, self.at / ".claude", self.at / "a project"):
            folder.mkdir(parents=True)
        self.called = self.at  # the home folder as the environment names it: on some computers that is a link
        if linked:
            self.called = TRY / name / "link"
            self.called.symlink_to(self.at)
        path = os.environ["PATH"]
        for tool in ("claude", "gh", "docker", "git", "jq", "python3", "curl", "flock", "systemd-run"):
            if tool not in without:
                (self.tools / tool).symlink_to(os.path.realpath(shutil.which(tool, path=path)))
        if "docker" not in without:
            real = (self.tools / "docker").readlink()
            (self.tools / "docker").unlink()
            (self.tools / "docker").write_text(DOCKER.format(real=real, builds=BUILDS, made=TRY / "made"))
            (self.tools / "docker").chmod(0o755)
        rest = "/usr/bin:/bin"
        if without:  # the usual folders without these programs
            links = TRY / name / "rest"
            links.mkdir()
            for tool in Path("/usr/bin").iterdir():
                if tool.name not in without:
                    (links / tool.name).symlink_to(tool)
            rest = str(links)
        keep = {k: v for k, v in os.environ.items() if k in ("USER", "LANG", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS")}
        self.env = keep | {"HOME": str(self.called), "TERM": "dumb", "SHELL": "/bin/bash", "PLANNOTATOR_BROWSER": "none", "DISABLE_AUTOUPDATER": "1",
                           "NO_ANON_PING": "1", "PLANNOTATOR_UPDATE_CHECK": "0",  # for the older one, which has no lock
                           "PATH": f"{self.called}/.local/bin:{self.tools}:{rest}"}
        self.settings = self.at / ".claude/settings.json"
        self.settings.write_text(json.dumps(settings or {"theme": "dark", "env": {"KEEP": "ä 1"}, "last": [1, 2.50]}, indent=4, ensure_ascii=False))
        self.settings.chmod(0o600)

    def run(self, *argv, give=None, **more):
        done = subprocess.run([str(a) for a in argv], env=self.env, cwd=more.pop("cwd", self.at), text=True, **({"stdin": subprocess.DEVNULL} if give is None else {"input": give}),
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=170, **more)
        assert "command not found" not in done.stdout, done.stdout
        assert not any(secret in done.stdout for secret in SECRETS), f"a token stands in what this says: {argv}"
        return done.returncode, done.stdout

    def install(self, *argv, repo=REPO):
        return self.run(repo / "install.sh", *argv)

    def press(self, *argv):
        """Runs a command as the Run button of Plannotator does: in a unit with the name that its way out gives"""
        unit = ["systemd-run", "--user", "--pipe", "--wait", "--collect", "--quiet", f"--unit=plannotator-1-ends-{os.getpid()}-{time.time_ns()}"]
        return self.run(*unit, *(f"--setenv={k}={v}" for k, v in self.env.items()), f"--working-directory={self.at}", *argv)

    def answer(self, word, repo=REPO):
        """Runs the installer in a terminal and answers its question"""
        ours, theirs = pty.openpty()
        process = subprocess.Popen([repo / "install.sh"], env=self.env, cwd=self.at, stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
        os.close(theirs)
        said = ""
        while True:
            try:
                part = os.read(ours, 4096).decode()
            except OSError:
                break
            said += part
            if part.rstrip().endswith("[y/N]"):
                os.write(ours, f"{word}\n".encode())
            if not part:
                break
        os.close(ours)
        assert "command not found" not in said, said
        return process.wait(), said

    def types(self, text, *argv):
        """Runs a command in a terminal, and types a text at its question, once the screen shows nothing that is typed"""
        ours, theirs = pty.openpty()
        process = subprocess.Popen([str(a) for a in argv], env=self.env, cwd=self.at, stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
        os.close(theirs)
        said, typed = "", False
        try:
            while part := os.read(ours, 4096).decode(errors="replace"):
                said += part
                if not typed:
                    until(lambda: not termios.tcgetattr(ours)[3] & termios.ECHO, 5, 0.05)
                    os.write(ours, f"{text}\n".encode())
                    typed = True
        except OSError:  # so a terminal ends
            pass
        os.close(ours)
        return process.wait(30), said

    def notes(self, *tools):
        """From now on each call of these programs is noted with its words, which every user of the computer can see. Gives back the file"""
        file = self.tools.with_name("words")
        for tool in tools:
            real = (self.tools / tool).readlink()
            (self.tools / tool).unlink()
            (self.tools / tool).write_text(f'#!/bin/sh\nprintf "%s\\n" "$*" >> "{file}"\nexec "{real}" "$@"\n')
            (self.tools / tool).chmod(0o755)
        return file

    def files(self, without=()):
        """Each file with its content, and each link with its target"""
        found = {}
        for path in sorted(self.at.rglob("*")):
            name = str(path.relative_to(self.at))
            # Claude Code, Docker and the login scripts of the computer write their own notes here.
            if name.startswith((".docker/", ".config/autostart", ".config/glow", ".claude.json", ".claude/.", ".claude/backups", ".cache", ".local/state", *without)):
                continue
            if path.is_symlink():
                found[name] = os.readlink(path)
            elif path.is_file():
                found[name] = hashlib.sha256(path.read_bytes()).hexdigest() + oct(path.stat().st_mode)
        return found

    def plugins(self):
        file = self.at / ".claude/plugins/installed_plugins.json"
        return [(e["scope"], e["version"]) for e in json.loads(file.read_text())["plugins"].get("plannotator@plannotator", [])] if file.exists() else []

    def inbox(self):
        file = self.at / ".plannotator/inbox/inbox.json"
        return json.loads(file.read_text()) if file.exists() else {}

    def complete(self):
        """Everything is as installer/versions says"""
        assert self.run("plannotator", "--version")[1].strip() == f"plannotator {WANT}"
        assert self.plugins() and all(v == WANT for _, v in self.plugins()), self.plugins()
        env = json.loads(self.settings.read_text())["env"]
        assert all(env.get(k) == "1" for k in ("DISABLE_TELEMETRY", "DISABLE_ERROR_REPORTING", "CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY")), env
        asks = subprocess.run(["git", "config", "--get", "hook.towpath.command"], env=self.env | env, capture_output=True, text=True).stdout
        program = Path(shlex.split(asks)[-1])
        assert str(self.called / ".towpath/sessions") in asks and program.name == "pre-push.py" and os.access(program, os.X_OK), asks
        calls = json.loads(self.settings.read_text())["hooks"]["PreToolUse"][-1]["hooks"][0]["command"]
        assert os.access(shlex.split(calls)[-1], os.X_OK) and calls.endswith("/leave-to-person.py"), calls
        rules = json.loads(self.settings.read_text())["permissions"]["allow"]
        assert [r for r in rules if "towpath" in r] == ["Skill(towpath-build)", "Skill(towpath-verify)", "Skill(towpath-ship)", "Skill(towpath-lead)"], rules
        assert self.run("gh", "config", "get", "telemetry")[1].strip() == "disabled"
        seen = json.loads((self.at / ".plannotator/config.json").read_text())
        assert seen["starAsk"]["answer"] == "not-now" and seen["inboxReveals"]["personal_agents"]["shownAt"], seen  # what it is for: `pictures` in container.py
        helper = (self.at / ".claude/agents/towpath-worker.md").read_text()
        assert "SKILLS_FOLDER" not in helper and all(os.access(shlex.split(c)[0], os.X_OK) for c in re.findall(r"command: '(.*)'", helper)), helper
        for guide in (self.at / ".claude/skills").glob("towpath-*/**/*.md"):
            text = guide.read_text()
            gone = [c for c in re.findall(r'^"(/[^"]+)"', text, re.M) if not os.access(c, os.X_OK)]
            assert "SKILLS_FOLDER" not in text and not gone, f"{guide} names no folder, or a program that is not there: {gone}"
        assert (self.at / ".claude/skills/towpath-idea/SKILL.md").exists() and (self.bin / "towpath").exists()
        if not self.inbox():
            message(self, "Wake")  # a stopped Inbox is started by the first call
        inbox = self.inbox()
        assert inbox["version"] == WANT and "docker" in Path(f"/proc/{inbox['pid']}/cgroup").read_text(), inbox
        code, said = self.install()
        assert code == 0 and "Everything is as Towpath" in said, said
        return True

    def agy(self, version=AGY_MIN, folder=".local/bin"):
        """An `agy` of this home, in the PATH of a login and of each call"""
        (self.at / folder).mkdir(parents=True, exist_ok=True)
        program = self.at / folder / "agy"
        program.write_text(f'#!/bin/sh\n[ "$1" != --version ] || exec echo {version}\necho "agy got $*"\n')
        program.chmod(0o755)
        (self.at / ".profile").write_text(f'PATH="$HOME/{folder}:$HOME/.local/bin:$PATH"\n')
        return program

    def gemini(self, name):
        return self.at / ".gemini/config" / name

    def for_agy(self):
        """What stands in the home for agy"""
        return {n: v for n, v in self.files().items() if n.startswith(".gemini/") or n == ".local/bin/towpath-agy"}

    def end(self):
        if (self.bin / "plannotator").exists() and b"Towpath" in (self.bin / "plannotator").read_bytes()[:400]:
            self.run("plannotator", "--end-container")
        elif (self.bin / "plannotator").exists() and (pid := self.inbox().get("pid")):
            self.run("plannotator", "inbox", "stop")
            until(lambda: not Path(f"/proc/{pid}").exists(), 10)


def copy_of_repo(name, **changed):
    """A Towpath with other entries in its file of versions"""
    to = TRY / name
    shutil.copytree(REPO, to, ignore=shutil.ignore_patterns(".git", "research", "mocks"))
    text = (to / "installer/versions").read_text()
    for key, value in changed.items():
        text = re.sub(rf"(?m)^{key}=.*$", f"{key}={value}", text)
    (to / "installer/versions").write_text(text)
    return to


def documented(words):
    """The commands that docs/installer.md gives after these words"""
    return (REPO / "docs/installer.md").read_text().split(words)[1].split("```sh\n")[1].split("```")[0]


def container_of(home):
    box = home.at / ".local/share/plannotator-container"
    return "plannotator-" + home.run("sh", "-c", f"printf %s '{box}' | cksum")[1].split()[0]


def message(home, subject):
    body = json.dumps({"subject": subject, "body": f"The words of {subject}.", "project_path": str(home.at / "a project")})
    done = subprocess.run(["plannotator", "inbox", "call", "send_message", "-"], env=home.env | {"PLANNOTATOR_SESSION_TAG": "claude-code:11111111-2222-4333-8444-555555555555"},
                          cwd=home.at, text=True, input=body, capture_output=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr


# ---- the checks

def empty():
    """In an empty home: a no changes nothing, a yes installs all, a second run changes nothing, other settings stay"""
    home = Home("empty")
    try:
        before = home.files()
        code, said = home.answer("n")
        assert code == 2 and "Nothing was changed" in said and home.files() == before, said
        code, said = home.install()
        assert code == 2 and "Without a terminal" in said and home.files() == before, said
        code, said = home.answer("y")
        assert code == 0 and "http://localhost" in said, said
        home.complete()
        settings = json.loads(home.settings.read_text())
        assert (settings["theme"], settings["env"]["KEEP"], settings["last"]) == ("dark", "ä 1", [1, 2.5]), settings
        assert home.settings.stat().st_mode & 0o777 == 0o600
        first = home.files(without=(".plannotator/", ".config/gh/state"))
        assert "Everything is as Towpath" in home.answer("y")[1]
        assert home.files(without=(".plannotator/", ".config/gh/state")) == first
        code, said = home.run(REPO / "install.sh", TRY / "only-guides")
        assert code == 0 and (TRY / "only-guides/towpath-build/SKILL.md").exists(), said
        assert str(TRY / "only-guides") in (TRY / "only-guides/towpath-build/SKILL.md").read_text(), "the hooks do not name the folder"
    finally:
        home.end()


def older():
    """Over an older Plannotator that is in use: messages stay and are copied. The way back in docs/installer.md leads to it again"""
    program = CACHE / f"plannotator-{OLD[0]}"
    if not program.exists():
        subprocess.run(["curl", "-fsSL", "-o", program, f"https://github.com/backnotprop/plannotator/releases/download/v{OLD[0]}/plannotator-linux-x64"], check=True)
    assert hashlib.sha256(program.read_bytes()).hexdigest() == OLD[1]
    home = Home("older", linked=True)
    try:
        shutil.copy(program, home.bin / "plannotator")
        (home.bin / "plannotator").chmod(0o755)
        (home.at / ".claude/skills/plannotator-review").mkdir(parents=True)
        (home.at / ".claude/skills/plannotator-review/SKILL.md").write_text("mine\n")
        # The marketplace is a folder on the computer, and one project has the plugin for itself.
        folder = home.at / "source"
        subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", f"v{OLD[0]}", "https://github.com/backnotprop/plannotator", folder], check=True, capture_output=True)
        home.run("claude", "plugin", "marketplace", "add", folder)
        home.run("claude", "plugin", "install", "plannotator@plannotator")
        home.run("claude", "plugin", "install", "plannotator@plannotator", "--scope", "project", cwd=home.at / "a project")
        assert home.plugins() == [("user", OLD[0]), ("project", OLD[0])], home.plugins()
        old = subprocess.Popen(["plannotator", "inbox", "--no-open", "--no-connect"], env=home.env, cwd=home.at,
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        assert until(lambda: home.inbox().get("version") == OLD[0], 15)
        message(home, "Before")
        code, said = home.install("--yes")
        assert code == 0 and f"{OLD[0]} -> {WANT}" in said, said
        assert until(lambda: old.poll() is not None, 10), "the old Inbox still runs"
        home.complete()
        assert home.plugins() == [("user", WANT), ("project", WANT)], home.plugins()
        message(home, "After")
        threads = home.run("plannotator", "inbox", "threads", "list")[1]
        assert "Before" in threads and "After" in threads, threads
        box = home.at / ".local/share/plannotator-container"
        assert OLD[0] in home.run(box / "before/plannotator", "--version")[1]
        assert (box / "before/commands/plannotator-review/SKILL.md").read_text() == "mine\n"
        kept = [p for p in box.glob("messages/*") if p.name.endswith(OLD[0])]
        assert len(kept) == 1 and "The words of Before" in "".join(p.read_text(errors="ignore") for p in kept[0].rglob("*.jsonl")), kept

        back = documented("**To the Plannotator that you had before Towpath:**").replace("plannotator inbox --open", "true")  # opens a browser
        folder.rename(home.at / "away")
        code, said = home.run("sh", "-ec", back)
        assert code == 1 and "could not be reached" in said and not home.plugins(), said
        (home.at / "away").rename(folder)
        code, said = home.run("sh", "-ec", back)
        assert code == 0 and OLD[0] in home.run("plannotator", "--version")[1], said
        assert home.plugins() == [("user", OLD[0]), ("project", OLD[0])], f"{home.plugins()} {said}"
        assert (home.at / ".claude/skills/plannotator-review/SKILL.md").read_text() == "mine\n"
        assert OLD[0] in home.run(home.called / ".local/share/plannotator-container/plannotator", "--version")[1], "an agent connected meanwhile finds nothing"
        message(home, "Back")
        threads = home.run("plannotator", "inbox", "threads", "list")[1]
        assert all(w in threads for w in ("Before", "After", "Back")) and home.inbox()["version"] == OLD[0], threads
    finally:
        home.end()


def newer():
    """Over a newer Plannotator the list says that this one is older, and a no leaves it"""
    home = Home("newer")
    (home.bin / "plannotator").write_text("#!/bin/sh\necho plannotator 0.99.0\n")
    (home.bin / "plannotator").chmod(0o755)
    before = home.files()
    code, said = home.answer("n")
    assert code == 2 and f"0.99.0 -> {WANT}" in said and "OLDER than yours" in said, said
    assert home.files() == before


def refused():
    """Without Docker or gh, with an old Claude Code, a wrong checksum or a recipe that fails: it says so, and nothing changed"""
    def one(case):
        name, without, changed, words = case
        home = Home(name, without)
        repo = copy_of_repo(f"{name}/towpath", **changed) if changed else REPO
        before = home.files()
        code, said = home.install("--yes", repo=repo)
        assert code in (1, 2) and all(w in said for w in words) and "Nothing was changed" in said, f"{name}: {said}"
        after = home.files(without=(".local/share/plannotator-container/",))
        assert after == before, f"{name}: {set(after.items()) ^ set(before.items())}"

    cases = [("no-docker", ("docker",), {}, ["Docker is missing"]), ("no-gh", ("gh",), {}, ["gh is missing", VERSIONS["gh_min"]]),
             ("old-claude", (), {"claude_min": "99.1.0"}, ["claude is", "99.1.0"]),
             ("checksum", (), {"plannotator_sha256": "0" * 64}, ["could not be fetched"]),
             ("no-lock", (), {"plannotator": OLD[0], "plannotator_sha256": OLD[1], "plannotator_commit": "3e9f4c41b2349e93bbd370d759f1def3357e07e7"}, ["has no lock"]),
             ("tag", (), {"plannotator_commit": "0" * 40}, ["not the one that Towpath was tried with"]),
             ("recipe", (), {"base_image": "towpath-test/none:1"}, ["image could not be built"])]
    with ThreadPoolExecutor(7) as pool:
        list(pool.map(one, cases))


# Killed right before the command of the installer that holds these words. Most are in the takeover, where it matters.
MOMENTS = ["recipe/build", "cp -a --reflink=auto", "flock 9", "echo .*plannotator:.*-", "mv .*before/plannotator.part", "chmod 755 .*bin/plannotator.new",
           "mv .*bin/plannotator.new", "before/plannotator inbox stop", "mv .*messages/20.*-first", "rm -rf .*-first", "mv .*/messages/part .* twice", "find .*/messages", "mv .*before/commands",
           "settings.json set .*env.DISABLE", "plugin marketplace add", "plugin install", "gh config set", "mv .*bin/towpath.new", "guards put", "inbox --background"]


def cut_off():
    """Killed at any of its delicate moments: a Plannotator still works, the messages were copied first, and the next run finishes"""
    # One home in which all is fetched. The others are copies of it.
    first = Home("cut-off")
    shutil.copy(CACHE / f"plannotator-{OLD[0]}", first.bin / "plannotator")
    (first.bin / "plannotator").chmod(0o755)
    (first.at / ".plannotator/inbox").mkdir(parents=True)
    (first.at / ".plannotator/inbox/turned-on").write_text('{"on":true}\n')
    (first.at / ".plannotator/inbox/a-note").write_text("mine")
    (first.at / ".claude/skills/plannotator-review").mkdir(parents=True)

    def killed_at(home, words):
        process = subprocess.Popen(["sh", "-x", REPO / "installer/towpath", "install", "--yes"], env=home.env, cwd=home.at, text=True, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        said, left = [], 2 if words.endswith(" twice") else 1
        for line in process.stdout:
            said.append(line)
            if line.startswith("+") and re.search(words.removesuffix(" twice"), line):
                left -= 1
            if not left:
                os.killpg(process.pid, signal.SIGKILL)
                break
        process.stdout.close()
        assert process.wait() == -signal.SIGKILL, f"{words}: never came to it. {''.join(said[-12:])}"

    first.run("claude", "plugin", "marketplace", "add", f"backnotprop/plannotator#v{WANT}")
    first.run("claude", "plugin", "install", "plannotator@plannotator")
    assert first.plugins() == [("user", WANT)], first.plugins()
    killed_at(first, "mkdir .*/recipe")

    def one(numbered):
        n, words = numbered
        time.sleep(n % 6)
        home = Home(f"cut-off-{n}")
        shutil.rmtree(home.at)
        subprocess.run(["cp", "-a", "--reflink=auto", first.at, home.at], check=True)
        box = home.at / ".local/share/plannotator-container"
        about = (box / "program.new").stat()
        (box / "program.new.checked").write_text(f"{VERSIONS['plannotator_sha256']} {about.st_ino} {int(about.st_mtime)} {about.st_size}\n")
        if "plugin" in words:
            shutil.rmtree(home.at / ".claude/plugins")
        try:
            if "inbox stop" in words:  # here the old one is in use
                subprocess.Popen(["plannotator", "inbox", "--no-open", "--no-connect"], env=home.env, cwd=home.at,
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                assert until(lambda: home.inbox().get("version") == OLD[0], 15)
            killed_at(home, words)
            code, said = home.run("plannotator", "--version")
            assert code == 0 and re.search(rf"{re.escape(OLD[0])}|{re.escape(WANT)}", said), f"{words}: {said}"
            if WANT in said:
                assert list(box.glob("messages/20*/inbox/a-note")), f"{words}: the new one runs, and there is no copy of the messages"
            code, said = home.install("--yes")
            assert code == 0, f"{words}: {said}"
            home.complete()
            assert OLD[0] in home.run(box / "before/plannotator", "--version")[1], f"{words}: the former program is lost"
            assert list(box.glob("messages/20*/inbox/a-note")), f"{words}: the copy of the messages is lost"
            assert not list(box.glob("new.*")) and not (box / "messages/part").exists(), f"{words}: something was left"
            assert not [c for c in subprocess.run(["docker", "ps", "-a", "--format", "{{.Mounts}}"], capture_output=True, text=True).stdout.splitlines() if f"cut-off-{n}/home/.local/share/plannotator-container/new" in c]
        finally:
            home.end()

    def told(numbered):
        try:
            return one(numbered)
        except Exception as e:  # noqa: BLE001  all moments are told, not only the first that fails
            return f"{numbered[1]}: {str(e)[-500:]}"

    with ThreadPoolExecutor(10) as pool:
        bad = [b for b in pool.map(told, enumerate(MOMENTS)) if b]
    assert not bad, "\n".join(bad)
    return f"{len(MOMENTS)} moments"


def moved_and_removed():
    """What has moved is one line at once, nothing is none. After a removal the messages and Plannotator are still there"""
    home = Home("moved", linked=True)
    try:
        code, said = home.install("--yes")
        assert code == 0, said
        short = lambda: home.run("towpath", "check", "--short")
        assert short() == (0, ""), short()
        assert home.run("towpath", "check")[0] == 0, home.run("towpath", "check")[1]
        box = home.at / ".local/share/plannotator-container"
        running = lambda: [m for m in subprocess.run(["docker", "ps", "--no-trunc", "--format", "{{.Mounts}}"], capture_output=True, text=True).stdout.splitlines() if str(home.at) in m]
        assert WANT in home.run(home.called / ".local/share/plannotator-container/plannotator", "--version")[1] and len(running()) == 1, running()
        # From the button, by its real way out of the container: a Towpath with another Plannotator would end itself half way.
        other = copy_of_repo("moved/other", **EARLIER)
        code, said = home.run("docker", "exec", container_of(home), "bash", "-c", f"PATH='{home.env['PATH']}' {other}/install.sh --yes")
        assert code == 2 and "Run it in a terminal" in said and len(running()) == 1, said
        config = home.at / ".config/gh/config.yml"
        cases = [(home.at / ".claude/plugins/installed_plugins.json", lambda t: t.replace(f'"version": "{WANT}"', '"version": "0.30.2"'),
                  f"Plannotator's plugin is 0.30.2, Towpath was tried with {WANT}. To put it back: towpath install"),
                 (box / "version", lambda t: "0.30.1\n", f"Plannotator is 0.30.1, Towpath was tried with {WANT}. To put it back: towpath install"),
                 (home.bin / "plannotator", lambda t: "#!/bin/sh\necho plannotator 0.31.0\n", f"Plannotator is 0.31.0, Towpath was tried with {WANT}. To put it back: towpath install"),
                 (home.settings, lambda t: t.replace("DISABLE_ERROR_REPORTING", "OTHER"), "Some reports of Claude Code or Plannotator are on. To put it back: towpath install"),
                 (config, lambda t: t.replace("telemetry: disabled", "telemetry: enabled"), "The reports of gh are on. To put it back: towpath install"),
                 (home.settings, lambda t: t.replace("hook.towpath.event", "hook.other.event"), "The guards of Towpath are not switched on. To put it back: towpath install")]
        slowest = 0
        for file, change, line in cases:
            was = file.read_text()
            assert change(was) != was, file
            file.write_text(change(was))
            times = []
            for _ in range(3):  # other checks run beside this one, so the quickest of three counts
                began = time.time()
                code, said = short()
                times.append(time.time() - began)
            slowest = max(slowest, min(times))
            assert (code, said.strip()) == (0, line), said
            assert home.run("towpath", "check")[0] == 1
            file.write_text(was)
        assert short() == (0, "") and slowest < 1, slowest
        (home.tools / "claude").unlink()
        (home.tools / "claude").write_text("#!/bin/sh\necho 2.0.1\n")
        (home.tools / "claude").chmod(0o755)
        assert short()[1].strip() == f"claude is 2.0.1. Towpath needs {VERSIONS['claude_min']} or newer.", short()
        (home.tools / "claude").unlink()
        (home.tools / "claude").symlink_to(os.path.realpath(shutil.which("claude")))

        # A git that cannot ask yet is said, and is no reason to refuse.
        real = os.path.realpath(home.tools / "git")
        (home.tools / "git").unlink()
        (home.tools / "git").write_text(f'#!/bin/sh\n[ "$1" != --version ] || exec echo git version 2.50.1\nexec {real} "$@"\n')
        (home.tools / "git").chmod(0o755)
        code, said = home.run("towpath", "check")
        assert code == 1 and "git is 2.50.1. Before 2.54 it cannot ask Towpath" in said and home.install("--yes")[0] == 0, said
        (home.tools / "git").unlink()
        (home.tools / "git").symlink_to(real)

        message(home, "Kept")
        thread = home.at / ".towpath/threads/x/y/journal.md"
        thread.parent.mkdir(parents=True)
        thread.write_text("mine")
        before = home.files(without=(".plannotator/", ".local/share/towpath/", ".claude/skills/towpath-", ".claude/agents/towpath-", ".local/bin/towpath", ".local/share/plannotator-container/lock", ".claude/settings.json"))
        held = json.loads(home.settings.read_text())
        clone = home.at / ".local/share/towpath/clone"
        clone.write_text(f"{home.at}/gone\n")
        assert short()[0] == 0 and "Run ./install.sh" in short()[1] and home.run("towpath", "check")[0] == 1, short()
        clone.write_text(f"{REPO}\n")

        assert home.run("towpath", "remove")[0] == 2 and (home.bin / "towpath").exists()
        code, said = home.run(REPO / "install.sh", "--remove", "--yes")
        assert code == 0 and "gh config set telemetry enabled" in said, said
        assert documented("**To remove Plannotator as well").splitlines()[0] in said, said
        after = home.files(without=(".plannotator/", ".local/share/plannotator-container/lock", ".claude/settings.json"))
        held["env"] = {k: v for k, v in held["env"].items() if not k.startswith("GIT_CONFIG")}
        del held["hooks"], held["permissions"]  # this home had none of its own
        assert json.loads(home.settings.read_text()) == held, "a guard stayed in the settings, or more went"
        assert after == before, set(after.items()) ^ set(before.items())
        message(home, "Later")
        threads = home.run("plannotator", "inbox", "threads", "list")[1]
        assert "Kept" in threads and "Later" in threads, threads

        # Its image is gone, under a name that only this check uses: the others need the real one.
        again = f"localhost:9/towpath-test-{os.getpid()}:1"
        home.run("plannotator", "--end-container")
        for file in ("image", "recipe/name"):
            (box / file).write_text(again + "\n")
        code, said = home.run("plannotator", "--version")
        assert code == 1 and "recipe/build" in said, said
        code, said = home.run(box / "recipe/build")
        assert code == 0 and WANT in home.run("plannotator", "--version")[1], said
        code, said = home.run("sh", "-c", documented("**To remove Plannotator as well"))
        left = [n for n in home.files() if "plannotator" in n and not n.startswith((".plannotator/", ".claude/plugins/"))]
        assert not left and not home.plugins(), f"{left} {home.plugins()} {said}"
        assert not Path(f"/proc/{home.inbox().get('pid', 0)}").exists(), "its Inbox still runs"
        assert again not in subprocess.run(["docker", "image", "ls", "--format", "{{.Repository}}:{{.Tag}}"], capture_output=True, text=True).stdout
        return f"the slowest line took {slowest:.1f} s"
    finally:
        home.end()


def updated():
    """`towpath update` goes to the newest main and its versions, refuses over own changes, and an older commit goes back.
    From the Run button it refuses what would restart Plannotator, and does the rest"""
    home, was = Home("updated"), EARLIER["plannotator"]
    git = lambda *argv, at: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *argv], cwd=at, check=True, capture_output=True, text=True).stdout
    origin = copy_of_repo("origin", **EARLIER)
    git("init", "-q", "-b", "main", at=origin)
    git("add", "-A", at=origin)
    git("commit", "-qm", "older", at=origin)
    clone = home.at / "towpath"
    git("clone", "-q", origin, clone, at=TRY)
    older = git("rev-parse", "HEAD", at=clone).strip()
    versions = lambda: (home.run("plannotator", "--version")[1].split()[-1], home.plugins())
    try:
        code, said = home.install("--yes", repo=clone)
        assert code == 0, said
        assert versions() == (was, [("user", was)]), versions()
        newer = lambda: home.run("towpath", "check", "--newer")
        assert newer() == (0, ""), newer()
        message(home, "First")

        # The button in the window. The way out is shut first, so that a mistake here cannot run an install script.
        subprocess.run(["docker", "exec", "-u", "0", container_of(home), "ln", "-sf", "/bin/false", "/usr/bin/bash"], check=True)
        url = home.inbox()["url"]
        ask(url, "/api/inbox/update/check", {})
        try:
            said = ask(url, "/api/inbox/update", {})
        except urllib.error.HTTPError as e:
            said = e.read().decode()
        assert "can't update itself" in said and not list((home.at / ".plannotator").rglob("update.log")), said
        shutil.copy(REPO / "installer/versions", origin / "installer/versions")
        git("commit", "-qam", "newer", at=origin)
        as_it_was = {p: p.read_bytes() for p in (clone / ".git").rglob("*") if p.is_file()}
        code, said = newer()
        assert code == 0 and len(said.splitlines()) == 1 and said.endswith("To get it: towpath update\n") and git("rev-parse", "--short=7", "HEAD", at=origin).strip() in said, said
        assert {p: p.read_bytes() for p in (clone / ".git").rglob("*") if p.is_file()} == as_it_was, "to ask changed the clone"
        origin.rename(TRY / "away")
        code, said = newer()
        assert code == 1 and "nobody knows" in said and "There is a newer" not in said, said
        (TRY / "away").rename(origin)

        (clone / "README.md").write_text("mine")
        code, said = home.run("towpath", "update", "--yes")
        assert code == 2 and "not committed" in said and versions()[0] == was, said
        git("checkout", "README.md", at=clone)
        code, said = home.run("towpath", "update")
        assert code == 2 and f"{was} -> {WANT}" in said and git("rev-parse", "HEAD", at=clone).strip() == older, said
        code, said = home.press(home.bin / "towpath", "update", "--yes")
        assert code == 2 and "Run it in a terminal" in said and "Nothing was changed" in said and versions()[0] == was, said
        assert git("rev-parse", "HEAD", at=clone).strip() == older, "refused, and the clone was changed"
        kept, secret = home.at / ".plannotator/config.json", os.urandom(20).hex()
        kept.write_text(json.dumps(read(kept) | {"forgejoTokens": {"https://git.example.org": secret}}))
        code, said = home.run("towpath", "update", "--yes")
        assert code == 0 and versions() == (WANT, [("user", WANT)]), said
        copies = list((home.at / ".local/share/plannotator-container/messages").glob("*/config.json"))
        # A file that is damaged is no reason to keep the login, and the person's own one stays as it is
        part = home.at / "try/messages/part"
        part.mkdir(parents=True)
        (part / "config.json").write_text(f'{{"forgejoTokens": {{"https://git.example.org": "{secret}"')
        no_logins = re.search(r"(?ms)^no_logins\(\) \{.*?^\}", (REPO / "installer/towpath").read_text())[0]
        subprocess.run(["sh", "-c", f'setting() {{ "{REPO}/installer/settings" "$@"; }}\n{no_logins}\nbox=$1; no_logins', "sh", part.parent.parent], check=True)
        assert copies and holding(home, secret) == {".plannotator/config.json"}, f"a login stands in more than one file: {holding(home, secret)}"
        code, said = home.run("towpath", "update")
        assert code == 0 and "is the newest" in said and "Everything is as Towpath" in said and newer() == (0, ""), said

        guide, runs = "guides/towpath-idea/SKILL.md", home.inbox()["pid"]
        (origin / guide).write_text((origin / guide).read_text() + "\nA new sentence.\n")
        git("commit", "-qam", "a guide", at=origin)
        code, said = home.press(home.bin / "towpath", "update", "--yes")
        assert code == 0 and "A new sentence." in (home.at / ".claude/skills/towpath-idea/SKILL.md").read_text(), said
        assert home.inbox()["pid"] == runs and Path(f"/proc/{runs}").exists(), "the Inbox did not run on"

        git("checkout", "-q", older, at=clone)
        code, said = home.install("--yes", repo=clone)
        assert code == 0 and "OLDER than yours" in said and versions() == (was, [("user", was)]), said
        assert "First" in home.run("plannotator", "inbox", "threads", "list")[1]
        assert len(list((home.at / ".local/share/plannotator-container/messages").iterdir())) == 2
    finally:
        home.end()


# ---- what is there for agy

def read(file):
    return json.loads(file.read_text() or "{}") if file.exists() else {}


def guides_of_repo():
    return sorted(str(p.relative_to(REPO / "guides")) for p in (REPO / "guides").glob("towpath-*/**/*") if p.is_file() and "__pycache__" not in p.parts)


def inbox_entry(home):
    """The entry as `plannotator inbox` names it for Antigravity"""
    return {"command": str(home.called / ".local/share/plannotator-container/plannotator"), "args": ["inbox", "mcp"]}


def asked_by_agy(home, tool, command, said, conversation):
    """What the hook in agy's hooks.json answers about one tool, run as agy runs it"""
    groups = [g for g in read(home.gemini("hooks.json"))["towpath"]["PreToolUse"] if g.get("matcher", "") in ("", "*") or re.fullmatch(g["matcher"], tool)]
    hooks = [h for g in groups for h in g["hooks"]]
    assert len(hooks) == 1, f"{tool}: {len(hooks)} hooks of Towpath are asked"
    assert hooks[0].get("timeout", 0) > 17, f"agy's time limit ends before the hook's own, and then agy runs the tool: {hooks[0]}"
    call = {"toolCall": {"id": "t1", "name": tool, "args": {"CommandLine": command, "BypassSandbox": True} if command else {}},
            "conversationId": conversation, "workspacePaths": [str(home.at / "a project")], "cwd": str(home.at / "a project"),
            "lastUserInput": said, "hookEventName": "PreToolUse"}
    done = subprocess.run(["sh", "-c", hooks[0]["command"]], env=home.env | {"ANTIGRAVITY_CONVERSATION_ID": conversation}, cwd="/",
                          input=json.dumps(call), capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, f"the hook ended with {done.returncode}: {done.stderr[-300:]}"
    return json.loads(done.stdout)


def agy_row(said):
    return [line.split()[0] for line in said.splitlines() if re.match(r"(ok|differs)\s+agy\s", line)]


def complete_for_agy(home):
    """All that the installer puts there for agy is there, and works"""
    launcher = home.bin / "towpath-agy"
    assert launcher.exists() and os.access(launcher, os.X_OK), "no towpath-agy"
    code, said = home.run(launcher, "models", "a b")
    assert code == 0 and said == "agy got models a b\n", f"towpath-agy does not become agy: {code} {said}"

    skills = home.gemini("skills")
    missing = [n for n in guides_of_repo() if not (skills / n).is_file()]
    assert not missing, f"not in agy's skills: {missing}"
    helper = home.gemini("agents/towpath-worker.md")
    assert helper.is_file() and "SKILLS_FOLDER" not in helper.read_text(), "the helper is not there, or names no folder"
    assert "hooks:" not in helper.read_text().split("---")[1] and "name: towpath-worker" in helper.read_text(), "agy does not load a helper with hooks in its head"
    assert "run_command" in helper.read_text().split("---")[1], "agy gives a helper that names no tools no shell"

    for tool in ("run_command", "call_mcp_tool", "invoke_subagent", "manage_task"):
        asked_by_agy(home, tool, "", "go on", "nobody")
    guard = str(home.called / ".claude/skills/towpath-guards/agy-hook")
    command = read(home.gemini("hooks.json"))["towpath"]["PreToolUse"][0]["hooks"][0]["command"]
    assert guard in command, f"the hook does not name the one set of guards under ~/.claude/skills: {command}"
    assert asked_by_agy(home, "run_command", MERGE, "go on", "other") == {"decision": "allow"}, "a session without Towpath is held"
    answer = asked_by_agy(home, "run_command", MERGE, "/towpath-build swap", "ours")
    assert answer["decision"] == "deny" and "Towpath" in answer["reason"], f"a merge is not refused: {answer}"

    entry = read(home.gemini("mcp_config.json")).get("mcpServers", {}).get("plannotator-inbox", {})
    assert Path(entry.get("command", "")).name == "plannotator" and entry.get("args") == ["inbox", "mcp"], f"agy's way to the Inbox: {entry}"
    assert shutil.which(entry["command"], path=home.env["PATH"]), f"there is no {entry['command']}"

    code, said = home.run("towpath", "check")
    assert code == 0 and agy_row(said) == ["ok"], said
    assert home.run("towpath", "check", "--short") == (0, ""), home.run("towpath", "check", "--short")[1]
    code, said = home.install()
    assert code == 0 and "Everything is as Towpath" in said, said


def stand_in_for_agy(home):
    """Whether Plannotator's container can start an agy"""
    return subprocess.run(["docker", "exec", container_of(home), "test", "-L", "/opt/outside/bin/agy"], capture_output=True).returncode == 0


def only_told(home, words):
    """`check` and `check --short` say that something of agy differs, the latter in one line with these words"""
    code, said = home.run("towpath", "check")
    assert code == 1 and agy_row(said) == ["differs"], said
    code, said = home.run("towpath", "check", "--short")
    assert code == 0 and len(said.splitlines()) == 1 and AGY.search(said) and all(w in said for w in words), f"check --short: {said!r}"


def with_agy():
    """With agy: a no changes nothing, a yes puts all there for agy too and says to switch its reports off, a second run changes nothing"""
    home = Home("whole")  # no `agy` in the name: the output names the folder
    home.agy()
    try:
        before = home.files()
        code, said = home.answer("n")
        assert code == 2 and AGY.search(said) and home.files() == before, f"the list says nothing of agy, or a no changed something: {said}"
        code, said = home.answer("y")
        assert code == 0, said
        assert [line for line in said.splitlines() if AGY.search(line) and "report" in line.lower()], f"nothing about agy's reports: {said}"
        complete_for_agy(home)
        home.complete()
        assert stand_in_for_agy(home), "the Inbox cannot start an agy"
        first = home.for_agy()
        assert "Everything is as Towpath" in home.answer("y")[1] and home.for_agy() == first
        complete_for_agy(home)
    finally:
        home.end()


def without_agy():
    """Without agy nothing is listed, written or checked for it, and the person's files in ~/.gemini stay as they are"""
    home = Home("plain")
    try:
        home.gemini("").mkdir(parents=True)
        home.gemini("mcp_config.json").write_text("")
        home.gemini("hooks.json").write_text('{"mine": {"Stop": [{"type": "command", "command": "true"}]}}')
        before = home.for_agy()
        for code, said in (home.answer("n"), home.install("--yes"), home.run("towpath", "check"), home.run("towpath", "check", "--short"), home.install()):
            assert not AGY.search(said), said
        assert home.run("towpath", "check")[0] == 0 and home.for_agy() == before, set(home.for_agy().items()) ^ set(before.items())
        code, said = home.run("towpath", "remove", "--yes")
        assert code == 0 and not AGY.search(said) and home.for_agy() == before, said
    finally:
        home.end()


def agy_later():
    """An agy that comes after the install is said by `check`, and the next install adds it and restarts the Inbox, but not from its Run button.
    An agy that is too old is said too, and a newer one is fine"""
    home = Home("later")
    try:
        code, said = home.install("--yes")
        assert code == 0 and not stand_in_for_agy(home), said
        # Only a login finds this one.
        program = home.agy(folder="own programs")
        login = home.env["PATH"]
        only_told(home, ["towpath install"])
        was = home.inbox()["pid"]
        code, said = home.press(home.bin / "towpath", "install", "--yes")
        assert code == 2 and "Run it in a terminal" in said and home.inbox()["pid"] == was and not home.for_agy(), said
        home.env["PATH"] = f"{program.parent}:{login}"
        code, said = home.install("--yes")
        assert code == 0 and stand_in_for_agy(home), f"the Inbox cannot start the agy that is there now: {said}"
        complete_for_agy(home)

        home.agy("1.0.0", folder="own programs")
        only_told(home, [AGY_MIN, "1.0.0"])
        assert AGY_MIN in home.run("towpath", "check")[1]
        home.agy("9.1.0", folder="own programs")
        code, said = home.run("towpath", "check")
        assert code == 0 and agy_row(said) == ["ok"] and home.run("towpath", "check", "--short") == (0, ""), said
    finally:
        home.end()


def agy_guard_gone():
    """A guard of agy that is gone, changed or switched off is said by `check`, and the next install puts it back"""
    home = Home("guard-gone")
    home.agy()
    try:
        code, said = home.install("--yes")
        assert code == 0, said
        complete_for_agy(home)
        hooks = home.gemini("hooks.json")
        def entry(change):
            data = read(hooks)
            change(data)
            hooks.write_text(json.dumps(data))
        cases = {
            "no file": hooks.unlink,
            "no entry": lambda: entry(lambda d: d.pop("towpath")),
            "switched off": lambda: entry(lambda d: d["towpath"].update(enabled=False)),
            "no commands asked": lambda: entry(lambda d: d["towpath"]["PreToolUse"][0].update(matcher="view_file")),
            "another program": lambda: entry(lambda d: d["towpath"]["PreToolUse"][0]["hooks"][0].update(command="true")),
            "no launcher": (home.bin / "towpath-agy").unlink,
            "no guides": lambda: shutil.rmtree(home.gemini("skills/towpath-build")),
            "no helper": home.gemini("agents/towpath-worker.md").unlink,
            "empty hook": lambda: (home.at / ".claude/skills/towpath-guards/agy-hook").write_text(""),
            "guards let all through": lambda: (home.at / ".claude/skills/towpath-guards/leave-to-person.py").write_text("#!/usr/bin/env python3\n"),
        }
        bad = []
        for name, take_out in cases.items():
            try:
                take_out()
                only_told(home, ["towpath install"])
                code, said = home.install("--yes")
                assert code == 0, said
                complete_for_agy(home)
            except AssertionError as e:
                bad.append(f"{name}: {str(e)[:200]}")
        assert not bad, "; ".join(bad)
    finally:
        home.end()


def agy_own_entries():
    """The person's own hooks, servers, skills and helpers for agy stay through install and remove, and remove takes all of Towpath's,
    also when agy is gone by then"""
    home = Home("own-entries")
    program = home.agy()
    try:
        own = {"mine": {"enabled": False, "PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "true"}]}]}}
        servers = {"mcpServers": {"mine": {"command": "true", "args": ["ä 1"]}}, "last": [1, 2.5]}
        for name, text in (("hooks.json", json.dumps(own)), ("mcp_config.json", json.dumps(servers)),
                           ("skills/mine/SKILL.md", "mine\n"), ("agents/mine.md", "mine\n")):
            home.gemini(name).parent.mkdir(parents=True, exist_ok=True)
            home.gemini(name).write_text(text)
        home.gemini("hooks.json").chmod(0o600)
        before = home.for_agy()

        for _ in range(2):  # the second run must not forget what Towpath put there
            code, said = home.install("--yes")
            assert code == 0, said
        complete_for_agy(home)
        assert read(home.gemini("hooks.json"))["mine"] == own["mine"] and home.gemini("hooks.json").stat().st_mode & 0o777 == 0o600
        held = read(home.gemini("mcp_config.json"))
        assert held["mcpServers"]["mine"] == servers["mcpServers"]["mine"] and held["last"] == servers["last"], held

        program.unlink()
        code, said = home.run("towpath", "remove", "--yes")
        assert code == 0, said
        assert "no guard" in said, f"not said that open sessions of agy are unguarded now: {said}"
        assert read(home.gemini("hooks.json")) == own and home.gemini("hooks.json").stat().st_mode & 0o777 == 0o600, read(home.gemini("hooks.json"))
        assert read(home.gemini("mcp_config.json")) == servers, read(home.gemini("mcp_config.json"))
        after = home.for_agy()
        assert set(after) == set(before), set(after) ^ set(before)
        assert all(after[n] == before[n] for n in before if not n.endswith(".json")), after
    finally:
        home.end()


def agy_own_inbox_entry():
    """An entry `plannotator-inbox` that was there before, or that the person changed since, stays as it is, also after remove"""
    def one(name, there_before):
        home = Home(name)
        home.agy()
        try:
            file = home.gemini("mcp_config.json")
            file.parent.mkdir(parents=True)
            entry = inbox_entry(home) if there_before == "the same" else {"command": "my-own", "args": ["x"]}
            file.write_text(json.dumps({"mcpServers": {"plannotator-inbox": entry}} if there_before else {}))
            code, said = home.install("--yes")
            assert code == 0, said
            if not there_before:  # changed by hand after Towpath put it there
                assert read(file).get("mcpServers", {}).get("plannotator-inbox", {}).get("args") == ["inbox", "mcp"], f"{name}: no entry: {read(file)}"
                file.write_text(json.dumps({"mcpServers": {"plannotator-inbox": entry}}))
                assert home.install("--yes")[0] == 0
            assert read(file)["mcpServers"]["plannotator-inbox"] == entry, f"{name}: install changed it: {read(file)}"
            code, said = home.run("towpath", "remove", "--yes")
            assert code == 0 and read(file).get("mcpServers", {}).get("plannotator-inbox") == entry, f"{name}: remove took or changed it: {read(file)}"
            assert "towpath" not in read(home.gemini("hooks.json")) and not (home.bin / "towpath-agy").exists(), f"{name}: something stayed"
        finally:
            home.end()

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, ("entry-own", "entry-same", "entry-changed"), ("another", "the same", None)))


def agy_unreadable():
    """A file of agy that cannot be read as settings is named, and nothing is changed"""
    home = Home("unreadable")
    home.agy()
    for name in ("hooks.json", "mcp_config.json"):
        file = home.gemini(name)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('{"mine": ')
        before = home.files()
        code, said = home.install("--yes")
        after = home.files(without=(".local/share/plannotator-container/",))
        assert code != 0 and name in said, f"{name}: ended with {code}: {said[-600:]}"
        assert after == before, f"{name}: changed: {sorted(n for n, _ in set(after.items()) ^ set(before.items()))[:20]}"
        file.unlink()


# ---- the login of a Forgejo

PASSWORD = "of-marta"  # with which the person's own git goes to each forge
OWN = """# mine, für alle
[user]
\tname = Marta   ; short
[credential]
\thelper = store
[credential "https://github.com"]
\thelper =
\thelper = !gh auth git-credential
[credential "https://git.example.org"]
\tusername = marta
[alias]
\tst = status
"""


class Forge:
    """A stand-in for a Forgejo, with the answers that a real one gave. It knows its tokens with their rights, and one repo that git reads with
    a token or with the password of the person. `act` gives another answer, and None is no answer"""

    def __init__(self):
        self.tokens, self.asked, self.act, forge = {}, [], self.says, self

        class Door(BaseHTTPRequestHandler):
            def answer(self):
                self.rfile.read(int(self.headers["Content-Length"] or 0))
                way, _, given = (self.headers["Authorization"] or "").partition(" ")
                if way.lower() == "basic":
                    given = base64.b64decode(given).decode().partition(":")[2]
                forge.asked.append((f"{self.command} {self.path}", given))
                if got := forge.act(self.command, self.path, given):
                    code, said, *more = got
                    text = (said if isinstance(said, str) else json.dumps(said)).encode()
                    self.send_response(code)
                    for name, value in {"Content-Length": len(text), **dict(*more)}.items():
                        self.send_header(name, str(value))
                    self.end_headers()
                    self.wfile.write(text)

            def log_message(self, *_):
                pass

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = do_CONNECT = answer

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Door)
        self.host = f"127.0.0.1:{self.server.server_port}"
        self.at = f"http://{self.host}"

    def __enter__(self):
        Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *_):
        self.server.shutdown()
        self.server.server_close()

    def token(self, *rights):
        """A new token of the agents' account"""
        token = os.urandom(20).hex()
        SECRETS.append(token)
        self.tokens[token] = rights or ("write:repository", "write:issue")
        return token

    def says(self, method, path, given):
        rights = self.tokens.get(given)
        if path.startswith("/house/laundry.git/"):
            if rights is None and given != PASSWORD:
                return 401, "", {"WWW-Authenticate": 'Basic realm="Gitea"'}
            return {"info/refs": (200, "1" * 40 + "\trefs/heads/main\n"), "HEAD": (200, "ref: refs/heads/main\n")}.get(path.split(".git/")[1].partition("?")[0], (404, ""))
        if not path.startswith("/api/v1/"):
            return 404, "<html>Not found</html>"
        if rights is None:
            return (401, {"message": f"access token does not exist [sha: {given}]"}) if given else (403, {"message": "Only signed in user is allowed to call APIs."})
        first, *more = path.partition("?")[0].split("/")[3:]
        if first == "version":
            return 200, {"version": "15.0.15+gitea-1.22.0"}
        about = "issue" if first == "repos" and more[2:3] == ["issues"] else {"repos": "repository", "orgs": "organization", "users": "user", "packages": "package"}.get(first, first)
        if not {f"write:{about}", f"read:{about}" if method == "GET" else ""} & set(rights):
            return 403, {"message": f"token does not have at least one of required scope(s): [{'read' if method == 'GET' else 'write'}:{about}]"}
        if first == "repos" and more == ["search"]:
            return 200, {"ok": True, "data": []}
        return 404, {"message": "GetUserByName", "errors": [f"user redirect does not exist [name: {more[0] if more else ''}]"]}

    def read_by(self, home):
        """As whom git reads the repo of this forge. When it cannot, what it says"""
        code, said = home.run("git", "ls-remote", f"{self.at}/house/laundry.git")
        assert not re.search("not found|No such file", said), f"git looks for a program that is not there: {said}"
        return said if code else "marta" if self.asked[-1][1] == PASSWORD else "agents"


def housed(name, *forges, own=True):
    """A home with the guides and without Plannotator, which no login needs. `own`: the person has settings of git, and a password there for
    each forge, and Plannotator has written its file, with the login of another forge that they put in by hand"""
    home = Home(name)
    home.env["GIT_TERMINAL_PROMPT"] = "0"
    code, said = home.run(REPO / "installer/guides")
    assert code == 0, said
    if own:
        SECRETS.append(another := os.urandom(20).hex())
        (home.at / ".gitconfig").write_text(OWN)
        (home.at / ".git-credentials").write_text("".join(f"{at.replace('//', f'//marta:{PASSWORD}@')}\n" for at in ("https://git.example.org", *(f.at for f in forges))))
        (home.at / ".plannotator").mkdir()
        (home.at / ".plannotator/config.json").write_text(json.dumps({"starAsk": {"answer": "ä"}, "forgejoTokens": {"https://git.example.org": another}, "last": [1, 2.5]}))
        (home.at / ".plannotator/config.json").chmod(0o644)  # so Plannotator writes it
    return home


def of_git(home):
    """The settings of git that a login writes to, as git reads them and as they stand there"""
    file = home.at / ".gitconfig"
    return (home.run("git", "config", "--global", "--list")[1].splitlines(), [line for line in file.read_text().splitlines() if line.strip()]) if file.exists() else ([], [])


def held(home):
    """What stands in Plannotator's file: the logins, and the rest"""
    data = read(home.at / ".plannotator/config.json")
    return data.pop("forgejoTokens", {}), data


def bytes_of(home):
    return [file.read_bytes() for file in (home.at / ".gitconfig", home.at / ".plannotator/config.json")]


def holding(home, secret):
    """The files of a home that hold a token"""
    return {str(p.resolve().relative_to(home.at)) for p in home.at.rglob("*") if p.is_file() and secret.encode() in p.read_bytes()}


def login():
    """`towpath login` puts the token into one file, for this user alone. All else there and in git's settings stays, and is as before after `towpath logout`"""
    def one(name):
        with Forge() as forge:
            home = housed(f"login-{name}", forge, own=name != "new")
            file, mine = home.at / ".plannotator/config.json", home.at / ".gitconfig"
            if name == "links":  # as somebody has them who keeps the settings of all computers in one folder
                (home.at / "kept").mkdir()
                for link in (file, mine):
                    link.rename(home.at / "kept" / link.name)
                    link.symlink_to(home.at / "kept" / link.name)
            words, (listed, lines), (others, rest) = home.notes("python3", "git", "jq", "curl"), of_git(home), held(home)
            before, seen = "", []
            for token in (forge.token(), forge.token()):  # the second one takes the place of the first, as when the token of a computer is made anew
                code, said = home.run(TOWPATH, "login", forge.host, give=token + "\n")
                assert code == 0, f"{name}: {said}"
                assert held(home) == (others | {forge.at: token}, rest), f"{name}: the token is not where Plannotator looks for it, or something else there has changed"
                assert "write:repository" in said and "write:issue" in said, f"{name}: it does not say what the token may do: {said}"
                assert (got := forge.read_by(home)) == "agents", f"{name}: git does not read as the agents: {got}"
                assert holding(home, token) == {str(file.resolve().relative_to(home.at))}, f"{name}: the token stands in {holding(home, token)}"
                assert not before or not holding(home, before), f"{name}: the token from before still stands in {holding(home, before)}"
                assert file.stat().st_mode & 0o777 == 0o600, f"{name}: others can read the token: {file.stat().st_mode & 0o777:o}"
                assert "forgejo.py" in words.read_text() and token not in words.read_text(), f"{name}: the token stood among the words of a program, where every user of the computer sees it"
                now_listed, now_lines = of_git(home)
                assert [line for line in now_lines if line in lines] == lines, f"{name}: lines of the person are gone, or in another order: {now_lines}"
                assert all(line.startswith(f"credential.{forge.at}.") for line in now_listed if line not in listed), f"{name}: something else was written for git: {now_listed}"
                seen.append(now_listed)
                before = token
            assert seen[0] == seen[1], f"{name}: the second login added to git's settings: {seen[1]}"
            if others:
                said = home.run("git", "credential", "fill", give="protocol=https\nhost=git.example.org\n\n")[1]
                assert f"password={PASSWORD}" in said, f"git does not get the person's own password for another server: {said}"
            assert (file.is_symlink(), mine.is_symlink()) == (name == "links",) * 2, f"{name}: a link is a file now"

            code, said = home.run(TOWPATH, "logout", forge.host)
            assert code == 0 and not holding(home, token), f"{name}: the token still stands in {holding(home, token)}: {said}"
            assert held(home) == (others, rest) and file.stat().st_mode & 0o777 == 0o600, f"{name}: something else in Plannotator's file has changed"
            assert of_git(home) == (listed, lines), f"{name}: git's settings are not as before: {of_git(home)}"
            got = forge.read_by(home)
            assert got == "marta" if others else "could not read Username" in got, f"{name}: git does not ask as before: {got}"
            assert (file.is_symlink(), mine.is_symlink()) == (name == "links",) * 2, f"{name}: a link is a file now"

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, ("new", "own", "links")))


def login_typed():
    """Somebody who types the token at the question of `towpath login` does not see it on the screen, and no answer changes nothing"""
    with Forge() as forge:
        home, token = housed("login-typed", forge), forge.token()
        before = bytes_of(home)
        code, said = home.types("", TOWPATH, "login", forge.host)
        assert forge.host in said, f"it does not ask for the token of this forge: {said!r}"
        assert code != 0 and bytes_of(home) == before, f"no token was typed, and it ended with {code}: {said}"
        code, said = home.types(token, TOWPATH, "login", forge.host)
        assert token not in said, "the token stands on the screen"
        assert code == 0 and held(home)[0].get(forge.at) == token and forge.read_by(home) == "agents", said


def login_refused():
    """A login that does not work is not kept, the one from before stays, and it says why. A token goes to no other address, and to GitHub never"""
    with Forge() as forge, Forge() as other:
        home, good = housed("login-refused", forge, other), forge.token()
        code, said = home.run(TOWPATH, "login", forge.host, give=good + "\n")
        assert code == 0 and held(home)[0].get(forge.at) == good, f"there is no login, so this shows nothing: {said}"
        before, new = bytes_of(home), forge.token()
        other.tokens[new] = forge.tokens[new]
        SECRETS.append(unknown := os.urandom(20).hex())

        def no(why, says, *words, give=new + "\n", act=None):
            forge.act, other.asked[:] = act or forge.says, []
            code, said = home.run(*(words or (TOWPATH, "login", forge.host)), give=give)
            assert code != 0 and bytes_of(home) == before, f"{why}: ended with {code}, and what was there has {'not ' if bytes_of(home) == before else ''}changed: {said}"
            assert re.search(says, said), f"{why}: it does not say so: {said}"

        no("the command before the pipe failed", r"(?i)\bno(thing| token)\b", "sh", "-c", f"false | '{TOWPATH}' login {forge.host}")
        no("an empty line", r"(?i)\bno(thing| token)\b", give="\n")
        no("two words", r"(?i)\btoken\b", give="to ken\n")
        no("a token that the forge does not know", re.escape(forge.host), give=unknown + "\n")  # the forge repeats it
        no("a token that may too little", "write:issue", give=forge.token("write:repository", "read:issue") + "\n")
        no("no answer", f"{re.escape(forge.host)} does not answer", act=lambda *_: None)
        no("a gateway that does not know the forge", re.escape(forge.host), act=lambda *_: (404, "404 page not found\n"))
        no("another server that knows nothing", re.escape(forge.host), act=lambda *_: (404, {"error": "no route"}))
        no("the forge points to another address", re.escape(forge.host), act=lambda method, path, given: (307, "", {"Location": other.at + path}))
        assert new not in [given for _, given in other.asked], "the token went to the address that the forge points to"
        home.env |= {"http_proxy": other.at, "https_proxy": other.at}  # so what goes to another computer arrives here
        no("plain http to another computer", "https", TOWPATH, "login", "http://git.example.org")
        assert not other.asked, f"it was asked over plain http: {[ask for ask, _ in other.asked]}"
        no("GitHub", r"\bgh\b", TOWPATH, "login", "github.com")
        assert not other.asked, f"GitHub was asked with the token of a Forgejo: {[ask for ask, _ in other.asked]}"
        del home.env["http_proxy"], home.env["https_proxy"]
        no("no host", "towpath login", TOWPATH, "login")
        file = home.at / ".plannotator/config.json"
        file.write_text('{"mine": ')
        before, asked = bytes_of(home), len(forge.asked)
        no("Plannotator's file cannot be read", "config.json", act=forge.says)
        assert len(forge.asked) == asked, "it used the token before it looked whether it can keep it"
        file.write_text(json.dumps({"forgejoTokens": {forge.at: good}}))
        assert forge.read_by(home) == "agents", "the login from before does not work any more"


def logout():
    """`towpath logout` takes out this login and no other, also when the forge is gone, the login was taken out by hand, or it is called twice. What the person had for this address before is back"""
    with Forge() as forge, Forge() as other:
        home = housed("logout", other)
        with (home.at / ".gitconfig").open("a") as mine:  # the person's own way to this forge
            mine.write(f'[credential "{forge.at}"]\n\thelper = store --file={home.at}/by-hand\n\tusername = marta\n')
        (home.at / "by-hand").write_text(f"{forge.at.replace('//', f'//marta:{PASSWORD}@')}\n")
        assert (forge.read_by(home), other.read_by(home)) == ("marta", "marta"), "the person's own git does not work here, so this shows nothing"
        git_before, (others, rest) = of_git(home), held(home)
        for one in (forge, other):
            code, said = home.run(TOWPATH, "login", one.host, give=one.token() + "\n")
            assert code == 0 and one.read_by(home) == "agents", said
        there = bytes_of(home)

        code, said = home.run(TOWPATH, "logout")
        assert code != 0 and "towpath logout" in said and bytes_of(home) == there, f"no host: {said}"
        said = home.run(TOWPATH, "logout", "git.nobody.example")[1]
        assert "git.nobody.example" in said and bytes_of(home) == there, f"a host without a login: {said}"

        forge.act = lambda *_: None
        code, said = home.run(TOWPATH, "logout", f"{forge.at}/")  # as the browser shows it
        assert code == 0 and set(held(home)[0]) == {*others, other.at}, f"the forge is gone, and its login is not: {said}"
        forge.act = forge.says
        assert (got := forge.read_by(home)) == "marta", f"git does not go the person's own way to this forge again: {got}"
        assert other.read_by(home) == "agents", "the other login went too"
        there = bytes_of(home)
        said = home.run(TOWPATH, "logout", forge.host)[1]
        assert forge.host in said and bytes_of(home) == there, f"the second time: {said}"

        file = home.at / ".plannotator/config.json"
        file.write_text(json.dumps(rest | {"forgejoTokens": others}))  # by hand, and git still asks for the login
        said = home.run(TOWPATH, "logout", other.host)[1]
        assert (got := other.read_by(home)) == "marta", f"git still asks for a login that is gone: {got}: {said}"
        assert of_git(home) == git_before and held(home) == (others, rest), f"not as before: {of_git(home)}"


def login_odd_homes():
    """The login goes the same way where git's settings lie elsewhere, where the person cut off git's helpers for this address themself, and where the profile of the shell reads what comes in"""
    def cut_off(home, forge):
        """Their own empty entry stands before theirs, as the one of Towpath does"""
        (home.at / ".gitconfig").write_bytes(OWN.encode("latin-1") + f'[credential "{forge.at}"]\n\thelper =\n\thelper = store --file={home.at}/by-hand\n[pull]\n\trebase = true\n'.encode())
        (home.at / "by-hand").write_text(f"{forge.at.replace('//', f'//marta:{PASSWORD}@')}\n")
        (home.at / ".git-credentials").write_text(f"{forge.at.replace('//', '//marta:not-this-one@')}\n")
        return home.at / ".gitconfig"

    def elsewhere(home, forge):
        file = home.at / ".config/git/config"
        file.parent.mkdir(parents=True)
        return (home.at / ".gitconfig").rename(file)

    def reads(home, forge):
        (home.at / ".profile").write_text("cat > /dev/null\n")
        return home.at / ".gitconfig"

    def one(make):
        name = make.__name__
        with Forge() as forge:
            home, token = housed(f"login-{name}", forge), forge.token()
            home.env["SHELL"] = "/bin/sh"
            file = make(home, forge)
            before = file.read_bytes()
            assert forge.read_by(home) == "marta", f"{name}: the person's own git does not work here, so this shows nothing"
            code, said = home.run(TOWPATH, "login", forge.host, give=token + "\n")
            assert code == 0 and forge.read_by(home) == "agents", f"{name}: {said}"
            code, said = home.run(TOWPATH, "logout", forge.host)
            assert code == 0 and file.read_bytes() == before and forge.read_by(home) == "marta", f"{name}: not as before: {file.read_bytes()}: {said}"
            code, said = home.run(TOWPATH, "login", forge.host, "a-token")
            assert code != 0 and "a-token" not in said, f"{name}: a token among the words: {said}"

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one, (cut_off, elsewhere, reads)))


def login_and_remove():
    """After `towpath remove` no setting of git names a program that is gone, also for a login that was taken out by hand. git goes as the person again"""
    with Forge() as forge, Forge() as other:
        home = housed("login-remove", forge, other)
        before, (others, rest) = of_git(home), held(home)
        for one in (forge, other):
            code, said = home.run(TOWPATH, "login", one.host, give=one.token() + "\n")
            assert code == 0 and one.read_by(home) == "agents", said
        file = home.at / ".plannotator/config.json"
        file.write_text(json.dumps(rest | {"forgejoTokens": others | {forge.at: held(home)[0][forge.at]}}))
        code, said = home.run(TOWPATH, "remove", "--yes")
        assert code == 0 and not (home.at / ".claude/skills/towpath-guards").exists(), said
        assert of_git(home) == before, f"git's settings are not as before the login: {of_git(home)}"
        assert (forge.read_by(home), other.read_by(home)) == ("marta", "marta")
        now, still = held(home)
        assert still == rest and now.items() >= others.items() and set(now) <= {*others, forge.at}, "something else in Plannotator's file has changed"


def login_in_use():
    """`towpath check` has one line for each login, and says when the forge does not know it, does not answer, or git does not use it. An install leaves it as it is, and a removal leaves a git that works"""
    with Forge() as forge, Forge() as other:
        home = Home("in-use", linked=True)
        home.env["GIT_TERMINAL_PROMPT"] = "0"
        (home.at / ".gitconfig").write_text(OWN)
        (home.at / ".git-credentials").write_text("".join(f"{one.at.replace('//', f'//marta:{PASSWORD}@')}\n" for one in (forge, other)))

        def check(one):
            """How `towpath check` ends, the marks of its lines about a login, and all that it says"""
            code, said = home.run("towpath", "check")
            return code, [line.split()[0] for line in said.splitlines() if one.host in line and re.match(r"(ok|differs)\s", line)], said

        try:
            code, said = home.install("--yes")
            assert code == 0, said
            before, (_, rest) = of_git(home), held(home)
            assert check(forge)[0] == 0, check(forge)[2]
            for one in (forge, other):
                code, said = home.run("towpath", "login", one.host, give=one.token() + "\n")
                assert code == 0 and one.read_by(home) == "agents", said
            for one in (forge, other):
                code, marks, said = check(one)
                assert (code, marks) == (0, ["ok"]), f"{one.host} is not one line that is ok: {said}"
            assert home.run("towpath", "check", "--short") == (0, ""), home.run("towpath", "check", "--short")[1]
            there = bytes_of(home)
            code, said = home.install("--yes")
            assert code == 0 and "Everything is as Towpath" in said and bytes_of(home) == there, said

            known = dict(forge.tokens)
            forge.tokens.clear()  # taken away on the page of the forge
            code, marks, said = check(forge)
            assert (code, marks) == (1, ["differs"]) and f"towpath login {forge.host}" in said and "does not answer" not in said, f"the forge does not know the login: {said}"
            assert check(other)[1] == ["ok"], f"the other login: {check(other)[2]}"
            forge.tokens, forge.act = known, lambda *_: None
            _, marks, said = check(forge)
            assert "ok" not in marks and [line for line in said.splitlines() if forge.host in line and "does not answer" in line], f"the forge does not answer: {said}"
            forge.act = forge.says
            home.run("git", "config", "--global", "--remove-section", f"credential.{forge.at}")
            assert forge.read_by(home) == "marta"
            code, marks, said = check(forge)
            assert (code, marks) == (1, ["differs"]) and f"towpath login {forge.host}" in said, f"git does not use the login: {said}"
            code, said = home.run("towpath", "login", forge.host, give=next(iter(known)) + "\n")
            assert code == 0 and check(forge)[:2] == (0, ["ok"]) and bytes_of(home)[1] == there[1], said

            code, said = home.run("towpath", "remove", "--yes")
            assert code == 0 and of_git(home) == before and held(home)[1] == rest, f"not as before the login: {of_git(home)}: {said}"
            assert (forge.read_by(home), other.read_by(home)) == ("marta", "marta")
        finally:
            home.end()


def real_files():
    """Fingerprints of what the installer would change for the person who runs this test"""
    names = [".local/bin/plannotator", ".local/bin/towpath", ".config/gh/config.yml",
             ".claude/skills/plannotator-review/SKILL.md", ".claude/skills/towpath-idea/SKILL.md",
             ".local/bin/towpath-agy", ".gemini/config/hooks.json", ".gemini/config/mcp_config.json",
             ".gemini/config/agents/towpath-worker.md", ".gemini/config/skills/towpath-idea/SKILL.md"]
    marks = {n: hashlib.sha256((REAL / n).read_bytes()).hexdigest() if (REAL / n).exists() else None for n in names}
    for name in ("known_marketplaces", "installed_plugins"):  # running sessions refresh other entries by themselves
        file = REAL / f".claude/plugins/{name}.json"
        held = json.loads(file.read_text()) if file.exists() else {}
        marks[name] = json.dumps([v for k, v in held.get("plugins", held).items() if "plannotator" in k])
    file = REAL / ".claude/settings.json"  # the same: only the entries that the installer sets
    held = json.loads(file.read_text()) if file.exists() else {}
    marks["settings"] = json.dumps([held.get("env"), held.get("extraKnownMarketplaces", {}).get("plannotator"), held.get("enabledPlugins", {}).get("plannotator@plannotator")])
    asks = subprocess.run(["git", "config", "--global", "--get-regexp", "^credential"], capture_output=True).stdout  # the same: what a login sets. No token goes into a fingerprint
    file = REAL / ".plannotator/config.json"
    marks["logins"] = [hashlib.sha256(asks).hexdigest(), sorted(json.loads(file.read_text()).get("forgejoTokens", {})) if file.exists() else []]
    return marks | {"boxes": [(REAL / n).exists() for n in (".local/share/plannotator-container", ".local/share/towpath")], "inbox": own_inbox()}


BEFORE = real_files()


def untouched():
    """The person's own Plannotator, its Inbox and their settings are as before"""
    now = real_files()
    assert now == BEFORE, [k for k in now if now[k] != BEFORE[k]]


CHECKS = [empty, older, newer, refused, moved_and_removed, updated, cut_off,
          with_agy, without_agy, agy_later, agy_guard_gone, agy_own_entries, agy_own_inbox_entry, agy_unreadable,
          login, login_typed, login_refused, logout, login_odd_homes, login_and_remove, login_in_use]

if __name__ == "__main__":
    wanted = sys.argv[1:]
    TRY.mkdir(parents=True)
    try:
        with ThreadPoolExecutor(len(CHECKS)) as pool:
            good = list(pool.map(judge, [c for c in CHECKS if not wanted or c.__name__ in wanted]))
    finally:
        shutil.rmtree(TRY)
    good.append(judge(untouched))
    sys.exit(not all(good))
