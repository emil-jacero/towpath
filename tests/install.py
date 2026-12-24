#!/usr/bin/env python3
"""Tries the installer in throwaway home folders.   python3 tests/install.py [check ...]

Needs Docker, Claude Code, gh and the network. Fetches Plannotator and its plugin several times. Nothing here may reach
the person's own Plannotator: each home has a PATH of its own without it, and the last check looks whether all is as before.
"""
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
import urllib.error
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from container import CACHE, REPO, VERSIONS, ask, judge, own_inbox, until  # noqa: E402

WANT = VERSIONS["plannotator"]
OLD = ("0.29.49", "a5e49946d553f98821007ebfc2a7adfacc0acc400947b7a18dcb8353485437c6")
# An older one that has the lock against sending and updating, and so can be installed in a container.
EARLIER = {"plannotator": "0.29.50", "plannotator_sha256": "15160841aebf60006c3a24cae44e3c6c155b18c19df989dba71dc1551b5efc58",
           "plannotator_commit": "592e22d3a103aeb1afd4531a33e134aa61fdfbd4"}
TRY = CACHE.resolve() / f"install-{os.getpid()}"
REAL = Path.home()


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

    def run(self, *argv, **more):
        done = subprocess.run([str(a) for a in argv], env=self.env, cwd=more.pop("cwd", self.at), text=True, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=170, **more)
        assert "command not found" not in done.stdout, done.stdout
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
        assert (self.at / ".claude/skills/towpath-idea/SKILL.md").exists() and (self.bin / "towpath").exists()
        if not self.inbox():
            message(self, "Wake")  # a stopped Inbox is started by the first call
        inbox = self.inbox()
        assert inbox["version"] == WANT and "docker" in Path(f"/proc/{inbox['pid']}/cgroup").read_text(), inbox
        code, said = self.install()
        assert code == 0 and "Everything is as Towpath" in said, said
        return True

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
        code, said = home.run("towpath", "update", "--yes")
        assert code == 0 and versions() == (WANT, [("user", WANT)]), said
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


def real_files():
    """Fingerprints of what the installer would change for the person who runs this test"""
    names = [".local/bin/plannotator", ".local/bin/towpath", ".config/gh/config.yml",
             ".claude/skills/plannotator-review/SKILL.md", ".claude/skills/towpath-idea/SKILL.md"]
    marks = {n: hashlib.sha256((REAL / n).read_bytes()).hexdigest() if (REAL / n).exists() else None for n in names}
    for name in ("known_marketplaces", "installed_plugins"):  # running sessions refresh other entries by themselves
        file = REAL / f".claude/plugins/{name}.json"
        held = json.loads(file.read_text()) if file.exists() else {}
        marks[name] = json.dumps([v for k, v in held.get("plugins", held).items() if "plannotator" in k])
    file = REAL / ".claude/settings.json"  # the same: only the entries that the installer sets
    held = json.loads(file.read_text()) if file.exists() else {}
    marks["settings"] = json.dumps([held.get("env"), held.get("extraKnownMarketplaces", {}).get("plannotator"), held.get("enabledPlugins", {}).get("plannotator@plannotator")])
    return marks | {"boxes": [(REAL / n).exists() for n in (".local/share/plannotator-container", ".local/share/towpath")], "inbox": own_inbox()}


BEFORE = real_files()


def untouched():
    """The person's own Plannotator, its Inbox and their settings are as before"""
    now = real_files()
    assert now == BEFORE, [k for k in now if now[k] != BEFORE[k]]


CHECKS = [empty, older, newer, refused, moved_and_removed, updated, cut_off]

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
