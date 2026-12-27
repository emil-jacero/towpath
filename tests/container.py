#!/usr/bin/env python3
"""Tries Plannotator in its container, with throwaway messages beside the real ones.

  PLAYWRIGHT=<folder with node_modules/playwright-core> python3 tests/container.py [check ...]

Needs Docker, a browser of Playwright, Tailscale and Claude Code. The check `agents` starts AGENTS (5) short sessions of
Claude Code in this folder, on your account, and removes them. `tailnet` publishes an empty Inbox for some seconds.
PROGRAM=<file> takes Plannotator from there and does not download it. PICTURES=<folder> keeps the pictures.
"""
import fcntl
import hashlib
import json
import os
import pty
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CACHE = Path.home() / ".cache/towpath-tests"
VERSIONS = dict(l.split("=", 1) for l in (REPO / "installer/versions").read_text().splitlines() if l and l[0] != "#")
SESSION = "claude-code:11111111-2222-4333-8444-555555555555"
CACHE.mkdir(parents=True, exist_ok=True)
TRY = CACHE.resolve() / f"try-{os.getpid()}"
# Docker keeps a copy of the folder that it builds from, 219 MB, for each home folder that a build was started from, by an ID in the
# settings of buildx, for each last name of such a folder, and for each build that runs at the same time. So the builds of all tests on a
# computer share the settings in here, wait for their turn at its file `lock`, and build from a folder named `recipe`.
BUILDS = CACHE.resolve() / "buildx"
BUILDS.mkdir(exist_ok=True)
PICTURES = Path(os.environ.get("PICTURES", TRY))
HERE, PROJECT, START = TRY / "container", TRY / "project", TRY / "bin/plannotator"
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "PLANNOTATOR", "NO_ANON"))}
ENV |= {"PLANNOTATOR_CONTAINER_HOME": str(HERE), "PLANNOTATOR_CONTAINER_TRY": str(TRY),
        "PLANNOTATOR_DATA_DIR": str(TRY / "data"), "PLANNOTATOR_BROWSER": "none"}
IMAGE = f"towpath-test/plannotator:{VERSIONS['plannotator']}"


def run(*argv, cwd=PROJECT, env=None, stdin="", timeout=60):
    done = subprocess.run([str(a) for a in argv], cwd=cwd, env=ENV | (env or {}), input=stdin, text=True,
                          capture_output=True, timeout=timeout)
    return done.returncode, done.stdout, done.stderr


def plannotator(*argv, **more):
    return run(START, *argv, **more)


def container():
    return "plannotator-" + run("sh", "-c", f"printf %s '{HERE}' | cksum")[1].split()[0]


def call(tool, session=None, **fields):
    code, out, err = plannotator("inbox", "call", tool, "-", stdin=json.dumps(fields),
                                 env={"PLANNOTATOR_SESSION_TAG": session} if session else None)
    assert code == 0, f"{tool}: {out} {err}"
    return out


def send(subject, body, **more):
    out = call("send_message", SESSION, subject=subject, body=body, project_path=str(more.pop("project", PROJECT)), **more)
    return re.search(r"thread_id\W+(msg_\w+)", out)[1], re.search(r"http://localhost:\d+/", out)[0], out


def thread(id):
    return call("read_thread", thread_id=id, format="full")


def until(what, seconds, every=0.3):
    end = time.time() + seconds
    while time.time() < end:
        if found := what():
            return found
        time.sleep(every)
    return None


def press(address, name, *steps):
    code, out, err = run("node", REPO / "tests/press.mjs", address, PICTURES / f"{name}.png", *steps)
    assert code == 0, out + err


def ask(url, path, body=None):
    request = urllib.request.Request(url.rstrip("/") + path, None if body is None else json.dumps(body).encode(),
                                     {"Content-Type": "application/json", "Origin": url.rstrip("/")})
    return urllib.request.urlopen(request, timeout=5).read().decode()


def answers(url):
    try:
        with socket.create_connection(("127.0.0.1", int(re.search(r":(\d+)", url)[1])), 1):
            return True
    except OSError:
        return False


def opened(name, argv, **more):
    """Starts a call that opens a browser. A small program in place of the browser writes the address down."""
    browser, found = TRY / f"browser-{name}", TRY / f"address-{name}"
    browser.write_text(f'#!/bin/sh\necho "$1" > {found}.part && mv {found}.part {found}\n')
    browser.chmod(0o755)
    process = subprocess.Popen([str(a) for a in argv], cwd=PROJECT, text=True, env=ENV | {"PLANNOTATOR_BROWSER": str(browser)},
                               **{"stdin": subprocess.DEVNULL, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE} | more)
    assert until(found.exists, 15), f"{name}: no browser was opened"
    url = re.match(r"http://[^/\s]+", found.read_text())[0]
    assert until(lambda: answers(url), 5), f"{name}: nothing answers at {url}"
    return process, url


# ---- the checks. Each says in its first line what holds when it passes.

def version():
    """It shows the version that Towpath names, and `update` changes nothing"""
    assert VERSIONS["plannotator"] in plannotator("--version")[1]
    said = "".join(plannotator("update")[1:])
    assert "managed settings" in said, said
    assert VERSIONS["plannotator"] in plannotator("--version")[1]


def way_out():
    """A program outside gets its arguments, input, folder and variables, and gives back output and exit code"""
    inside = ["docker", "exec", "-i", "-w", str(PROJECT), "-e", "A_SECRET", container()]
    code, out, err = run(*inside, "bash", "-c", 'X=own; echo "$0|$1|${X}|$X|$A_SECRET|%h|$(pwd)|$(cat)|$(hostname)"; echo e >&2; exit 7',
                         "zero", "a 'b' \"c\" $d", stdin="in", env={"A_SECRET": "s 1"})
    assert out.strip() == f"zero|a 'b' \"c\" $d|own|own|s 1|%h|{PROJECT}|in|{socket.gethostname()}", out
    assert (code, err) == (7, "e\n"), (code, err)
    for program in ("claude", "gh", "xdg-open"):
        assert run(*inside, program, "--version")[1] == run(program, "--version")[1] != "", program
    # The setup took the stand-in away, see there. This one looks for something that no keyring has.
    run("docker", "exec", container(), "cp", "-P", "/opt/outside/bin/gh", TRY / "secret-tool")
    assert run(*inside, TRY / "secret-tool", "lookup", "service", "towpath-test") == (1, "", ""), "the keyring does not answer"


def agy_stand_in():
    """The stand-in for agy runs towpath-agy on the computer when that is there, and it stays. Only its owner can write to the folder of the stand-ins"""
    mode = run("docker", "exec", container(), "stat", "-c", "%a %u", "/opt/outside/bin")[1].split()
    wrong = [] if mode == ["755", str(os.getuid())] else [f"Plannotator passes over a folder that everybody can write to, and runs agy inside: {mode}"]
    home = TRY / "agy-home"
    programs, stand_in = home / ".local/bin", home / "stand-in/agy"
    programs.mkdir(parents=True)
    stand_in.parent.mkdir()

    def program(name):
        (programs / name).write_text(f'#!/bin/sh\necho "{name} $*"\ncat /proc/self/cgroup\n')
        (programs / name).chmod(0o755)

    # A copy of another stand-in under the name agy, so that the trial does not need agy on this computer.
    run("docker", "exec", container(), "cp", "-P", "/opt/outside/bin/gh", stand_in)
    call_it = lambda: run("docker", "exec", "-i", "-w", PROJECT, "-e", f"HOME={home}", "-e", f"PATH=/opt/outside/bin:{programs}:/usr/bin:/bin",
                          container(), stand_in, "acp", "a b")
    program("agy")
    for expected in ("agy", "towpath-agy"):
        program(expected)
        code, out, err = call_it()
        said = out.splitlines()
        assert code == 0 and said, (expected, code, out, err)
        if said[0] != f"{expected} acp a b":
            wrong.append(f"{expected} was to run, and it was: {said[0]}")
        if not re.search(r"/plannotator-\d+-stays-[0-9a-f-]+\.service$", said[-1]):
            wrong.append(f"{expected} does not stay, or does not run on the computer: {said[-1]}")
    assert not wrong, "; ".join(dict.fromkeys(wrong))


def run_button():
    """Run runs on the computer, in the project's folder, with its programs and the saved secret it names"""
    id, url, _ = send("Run", ":::secret\nTRIAL_KEY\nA trial.\n:::\n\n:::run\nSay where this runs\nA trial.\n\n```sh\n"
                      ". /etc/os-release; echo \"on $ID in $PWD with $(command -v gh) length $(printf %s \"$TRIAL_KEY\" | wc -c)\"\n```\n:::")
    press(f"{url}#thread={id}", "run", "wait=1500", "secret=four-and-more", "press=Save", "wait=1500", "press=Run", "wait=4000")
    host = run("sh", "-c", '. /etc/os-release; echo "on $ID in"')[1].strip()
    want = f"{host} {PROJECT} with {shutil.which('gh')} length 13"
    assert until(lambda: want in thread(id), 10), want + "\n" + thread(id)[-900:]


def on_the_computer(seconds):
    """Whether the command `sleep <seconds>` runs outside the container's own calls"""
    return run("pgrep", "-xf", f"sleep {seconds}")[1].split()


def run_stopped():
    """Stop in the window ends the command on the computer, with what it started"""
    seconds = 10**6 + os.getpid()
    id, url, _ = send("Stop", f":::run\nWait\nA trial.\n\n```sh\necho begun; sleep {seconds} & sleep {seconds}\n```\n:::")
    try:
        with ThreadPoolExecutor(1) as pool:
            pressed = pool.submit(press, f"{url}#thread={id}", "run-stopped", "wait=1500", "press=Run", "wait=5000", "press=Stop", "wait=1500")
            assert until(lambda: len(on_the_computer(seconds)) == 2, 12), "it never ran"
            pressed.result()
        assert until(lambda: not on_the_computer(seconds), 4), "it still runs"
    finally:
        for left in on_the_computer(seconds):
            os.kill(int(left), signal.SIGKILL)


def agents():
    """An agent started from the Inbox starts on the computer and answers, and a reply typed in the page wakes it"""
    count, name = int(os.environ.get("AGENTS", 5)), socket.gethostname()
    send("seed", "seed", project=REPO)
    began = time.time()

    def one(n):
        time.sleep(n)
        out = "".join(plannotator("inbox", "agents", "start", f"Trial {n} of {os.getpid()}. Answer in this thread with the output of the command hostname "
                                  "and nothing else. Do nothing more.", "--project", REPO.name, "--agent", "claude-code",
                                  "--model", "sonnet", "--effort", "low", cwd=REPO)[1:])
        found = re.search(r"msg_\w+", out)
        assert found, out
        id = found[0]
        mine = lambda: next((a for a in json.loads(plannotator("inbox", "agents", "list", "--json")[1])["agents"] if id in json.dumps(a)), {})
        try:
            assert until(lambda: name in thread(id), 100, 2), f"agent {n} was silent: {thread(id)[-600:]}"
            first = time.time() - began
            if n == 0:
                url = re.search(r"http://localhost:\d+/", plannotator("inbox", "status")[1])[0]
                press(f"{url}#thread={id}", "reply", "wait=1500", "press=Reply", "write=Now answer with 6 times 7, as a number only.", "send=", "wait=500")
                assert until(lambda: re.search(r"\b42\b", thread(id)), 90, 2), f"the reply did not wake it: {thread(id)[-600:]}"
            return round(first)
        finally:
            launch = until(lambda: mine().get("id"), 10)
            plannotator("inbox", "agents", "stop", launch)
            until(lambda: mine().get("state") == "ended", 10)
            plannotator("inbox", "agents", "delete", launch, "--yes")
            for session in json.loads(run("claude", "agents", "--json", "--all")[1]):
                if f"Trial {n} of {os.getpid()}" in str(session.get("name")):
                    run("claude", "rm", session["id"])

    with ThreadPoolExecutor(count) as pool:
        return f"{count} of {count}, after {sorted(pool.map(one, range(count)))} s"


def tailnet():
    """Over the tailnet the window opens, and after a stop Tailscale is set as it was before"""
    before = run("tailscale", "serve", "status", "--json")[1]
    log = open(TRY / "tailnet.log", "w")
    inbox = subprocess.Popen([START, "inbox", "--no-open", "--no-connect", "--tailscale"], cwd=PROJECT, stdout=log, stderr=log,
                             stdin=subprocess.DEVNULL, env=ENV | {"PLANNOTATOR_DATA_DIR": str(TRY / "data-tailnet")})
    try:
        found = until(lambda: re.search(r"https://[^\s/]+\.ts\.net[^\s]*", (TRY / "tailnet.log").read_text()), 25)
        assert found, (TRY / "tailnet.log").read_text()
        assert until(lambda: run("curl", "-s", "-o", "/dev/null", "-w", "%{http_code}", "--max-time", "10", found[0])[1] == "200", 20)
    finally:
        inbox.terminate()
        inbox.wait(15)
    assert until(lambda: run("tailscale", "serve", "status", "--json")[1] == before, 15), "Tailscale is set differently afterwards"


def review():
    """`review`, `annotate` and the review of a plan open the browser and give the answer back"""
    process, url = opened("review", [START, "review"])
    ask(url, "/api/feedback", {"approved": False, "feedback": "This line is odd.", "annotations": []})
    assert "This line is odd." in process.communicate(timeout=10)[0]
    process, url = opened("annotate", [START, "annotate", "note.md", "--gate", "--json"])
    press(url, "annotate", "wait=3000")
    ask(url, "/api/approve", {})
    assert '"approved"' in process.communicate(timeout=10)[0]
    with open(PROJECT / "hook.json") as hook:
        process, url = opened("plan", [START], stdin=hook)
    ask(url, "/api/approve", {})
    assert '"allow"' in process.communicate(timeout=10)[0]
    with tempfile.TemporaryDirectory(dir="/var/tmp") as elsewhere:
        subprocess.run(["git", "init", "-q", elsewhere], check=True)
        code, out, err = plannotator("review", cwd=elsewhere)
        assert code == 1 and "cannot review" in err, out + err


def pictures():
    """After some days of use the window fetches a picture from its makers, and with the mark that the installer sets it does not"""
    month, asked = f"{datetime.now(timezone.utc) - timedelta(days=30):%FT%TZ}", {}

    def one(marked):
        data = TRY / f"data-pictures-{marked}"
        data.mkdir()
        seen = ["snooze", "theme_chooser", "sound", "list_intro", "voice", "review_welcome", "star"] + ["personal_agents"] * marked
        (data / "config.json").write_text(json.dumps({"inboxSnoozeIntro": {"firstUseAt": month, "shownAt": month}, "inboxReveals": {n: {"shownAt": month} for n in seen}}))
        with open(TRY / f"pictures-{marked}.log", "w") as log:
            inbox = subprocess.Popen([START, "inbox", "--no-open", "--no-connect"], cwd=PROJECT, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                     env=ENV | {"PLANNOTATOR_DATA_DIR": str(data)})
        try:
            url = until(lambda: re.search(r"http://localhost:\d+/", (TRY / f"pictures-{marked}.log").read_text()), 15)[0]
            for n in (1, 2):
                code, out, err = plannotator("inbox", "call", "send_message", "-", env={"PLANNOTATOR_DATA_DIR": str(data), "PLANNOTATOR_SESSION_TAG": SESSION},
                                             stdin=json.dumps({"subject": f"Look {n}", "body": "Hello.", "project_path": str(PROJECT)}))
                assert code == 0, out + err
            asked[marked] = run("node", REPO / "tests/press.mjs", url, PICTURES / f"pictures-{marked}.png", "wait=14000")[1].strip()
        finally:
            inbox.terminate()
            inbox.wait(15)

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(one, (False, True)))
    assert asked == {False: "the page asked for plannotator.ai", True: ""}, asked


def stopped():
    """When the caller of a review is stopped, by Ctrl-C, a signal or the end of its session, the review stops too"""
    def ended(name, url):
        assert until(lambda: not answers(url), 6), f"{name}: it still runs at {url}"

    for how in (signal.SIGTERM, signal.SIGKILL):
        process, url = opened(f"signal-{how}", [START, "annotate", "note.md"])
        process.send_signal(how)
        ended(how, url)
    ours, theirs = pty.openpty()
    process, url = opened("terminal", [START, "annotate", "note.md"], stdin=theirs, stdout=theirs, stderr=theirs, start_new_session=True)
    os.write(ours, b"\x03")
    ended("Ctrl-C", url)
    process, url = opened("parent", ["sh", "-c", f"{START} < hook.json > plan.out & wait"])
    process.kill()
    ended("the end of the session", url)


def attached():
    """Files in the home folder and in /tmp can be attached"""
    with tempfile.NamedTemporaryFile("w", suffix=".md", prefix="towpath-test-", dir="/tmp") as other:
        other.write("# From tmp\n")
        other.flush()
        _, _, out = send("Files", "Two files.", attachments=[str(PROJECT / "note.md"), other.name])
        assert len(json.loads(out[out.index("{"):])["attachments"]) == 2, out[:600]


def archived():
    """The keeper of finished threads copies a conversation with each file as it was sent, and archives it only when nothing is left in it for anybody"""
    home, name, mine = TRY / "home", "swap-a-booking", SESSION[12:]
    thread_folder, sessions = home / f".towpath/threads/{PROJECT.name}/{name}", home / ".claude/projects/-somewhere"
    for folder in (thread_folder, sessions):
        folder.mkdir(parents=True)
    (sessions / f"{mine}.jsonl").write_text('{"type": "mode"}\n')
    keeper = lambda *more: run(REPO / "guides/towpath-guards/archive.py", *more, env={"HOME": str(home), "PATH": f"{START.parent}:{os.environ['PATH']}", "PLANNOTATOR_SESSION_TAG": SESSION})
    end = lambda *more: keeper("--thread", name, "--messages", id, "--archive", *more)
    state = lambda: json.loads(plannotator("inbox", "threads", "show", id, "--json")[1])["thread"]["state"]
    reply = lambda text, picture: press(f"{url}#thread={id}", picture, "wait=2500", "press=Reply", f"write={text}", "send=", "wait=1500")
    last = lambda: json.loads(plannotator("inbox", "threads", "show", id, "--json")[1])["messages"][-1]["id"]
    say = lambda body, **more: call("send_message", SESSION, reply_to=id, body=body, project_path=str(PROJECT), **more)
    plan, saved = PROJECT / "sent.md", thread_folder / "saved"
    plan.write_text("first")
    id, url, _ = send(name, "The plan.", attachments=[str(plan)])
    plan.write_text("second")
    say("The plan, once more.", attachments=[str(plan)])
    plan.unlink()
    ask_them = "The thread is closed.\n\n:::question\nShall this conversation leave your list?\n\n- [ ] Yes\n- [ ] No\n:::"
    say(ask_them)
    code, out, err = end("ask")
    assert code == 0 and state() != "archived" and sorted(p.read_text() for p in (saved / "files").iterdir()) == ["first", "second"] and (saved / f"{mine}.jsonl").exists(), out + err
    reply("Yes, archive it.", "archived")   # in words, so the card with the question stays open
    code, out, err = keeper("--waiting")
    assert code == 0 and "Yes, archive it." in out and state() != "archived", out + err
    unread = json.loads(call("read_thread", SESSION, project_path=str(PROJECT)))["threads"]
    assert next(t for t in unread if t["thread_id"] == id)["unread"], "the copy counts as read by the agent"
    code, out, err = end("yes", "--answer", last())
    assert code == 0 and state() == "archived" and "Yes, archive it." in (saved / "messages.json").read_text(), out + err
    id, url, _ = send(name, "Once more from the start, and nothing is asked.")
    reply("Wait, the page is white!", "crossed")
    wait = last()
    say("The thread is closed.")   # written before anybody read that
    code, out, err = end("yes")
    assert code == 0 and "the page is white!" in out and state() != "archived", out + err
    code, out, err = end("yes", "--answer", wait, "--row")   # the row of a part stays while it is unread
    assert code == 0 and "unread" in out and state() != "archived", out + err
    plannotator("inbox", "threads", "read", id)   # as "Mark read" in the window. Only opening it does not count
    code, out, err = keeper("--waiting")
    assert code == 0 and "is archived" in out and state() == "archived", f"{out}{err}{state()}"


def gone():
    """When the container is gone, or its program is another one, five calls at once start one container and one Inbox"""
    seconds = 2 * 10**6 + os.getpid()
    for how in ("removed", "another program"):
        if how == "removed":
            run("docker", "rm", "-f", container())
        else:
            shutil.copy(HERE / "program", HERE / "new")
            (HERE / "new").replace(HERE / "program")
            subprocess.Popen(["docker", "exec", container(), "bash", "-c", f"sleep {seconds}"])
            assert until(lambda: on_the_computer(seconds), 5)
        with ThreadPoolExecutor(5) as pool:
            ids = [r[0] for r in pool.map(lambda n: send(f"{how} {n}", "Hello."), range(5))]
        assert len(set(ids)) == 5
        inboxes = run("docker", "exec", container(), "pgrep", "-fc", f"^{HERE}/plannotator inbox")[1].strip()
        assert inboxes == "1", f"{how}: {inboxes} Inboxes"
    assert not on_the_computer(seconds), "a command outside outlived its container"


def untouched():
    """The person's own Inbox was not stopped or started again by all this"""
    assert own_inbox() == BEFORE, f"{BEFORE} became {own_inbox()}"


def own_inbox():
    record = Path.home() / ".plannotator/inbox/inbox.json"
    pid = json.loads(record.read_text())["pid"] if record.exists() else None
    return pid if pid and Path(f"/proc/{pid}").exists() else None


BEFORE = own_inbox()
CHECKS = [version, way_out, agy_stand_in, run_button, run_stopped, agents, tailnet, review, pictures, stopped, attached, archived]


def build(image, stage):
    """Builds the image as the installer does, and gives back the program that it was built with."""
    program = Path(os.environ.get("PROGRAM", CACHE / f"plannotator-{VERSIONS['plannotator']}"))
    if not program.exists():
        address = f"https://github.com/backnotprop/plannotator/releases/download/v{VERSIONS['plannotator']}/plannotator-linux-x64"
        subprocess.run(["curl", "-fsSL", "-o", program, address], check=True)
    assert hashlib.sha256(program.read_bytes()).hexdigest() == VERSIONS["plannotator_sha256"], f"{program} is not the program that Towpath names"
    with tempfile.TemporaryDirectory(dir=CACHE) as temp, open(BUILDS / "lock", "w") as turn:
        folder = Path(temp) / "recipe"
        shutil.copytree(REPO / "installer/image", folder)
        shutil.copy(program, folder / "plannotator")
        fcntl.flock(turn, fcntl.LOCK_EX)
        subprocess.run(["docker", "build", "-q", "--build-arg", f"BASE={VERSIONS['base_image']}", "--target", stage, "-t", image, folder],
                       check=True, stdout=subprocess.DEVNULL, env=os.environ | {"BUILDX_CONFIG": str(BUILDS)})
    return program


def setup():
    TRY.mkdir()
    for folder in (HERE, PROJECT, START.parent):
        folder.mkdir()
    program = build(IMAGE, "on-a-computer")
    shutil.copy(program, HERE / "program")
    (HERE / "program").chmod(0o755)
    (HERE / "image").write_text(IMAGE + "\n")
    shutil.copy(REPO / "installer/plannotator", START)
    (PROJECT / "note.md").write_text("# A note\n\nOne line.\n")
    (PROJECT / "hook.json").write_text(json.dumps({"session_id": SESSION[12:], "hook_event_name": "PermissionRequest", "tool_name": "ExitPlanMode",
                                                   "permission_mode": "plan", "cwd": str(PROJECT), "tool_input": {"plan": "# A plan\n\nOne step."}}))
    for command in (["init", "-q"], ["add", "note.md"], ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "one"]):
        subprocess.run(["git", "-C", PROJECT, *command], check=True)
    (PROJECT / "note.md").write_text("# A note\n\nAnother line.\n")
    assert plannotator("--version")[0] == 0
    # Without secret-tool the trial keeps its secret in its own folder, and not in the person's keyring.
    run("docker", "exec", container(), "rm", "/opt/outside/bin/secret-tool")
    log = open(TRY / "inbox.log", "w")
    subprocess.Popen([START, "inbox", "--no-open", "--no-connect"], cwd=PROJECT, env=ENV, stdin=subprocess.DEVNULL, stdout=log, stderr=log)
    assert until(lambda: "http" in (TRY / "inbox.log").read_text(), 15), (TRY / "inbox.log").read_text()


def judge(check):
    began = time.time()
    try:
        said, good = check(), True
    except Exception as e:  # noqa: BLE001  a failed check must not stop the others
        where = [f.lineno for f in traceback.extract_tb(e.__traceback__) if "/tests/" in f.filename][1:]
        said, good = f"{type(e).__name__} in line {' < '.join(map(str, reversed(where)))}: {str(e)[:1200]}", False
    print(f"{'ok  ' if good else 'FAIL'} {check.__name__:10} {time.time() - began:5.0f} s  {check.__doc__}{f'  ({said})' if said else ''}", flush=True)
    return good


if __name__ == "__main__":
    wanted = sys.argv[1:]
    try:
        setup()
        with ThreadPoolExecutor(len(CHECKS)) as pool:
            good = list(pool.map(judge, [c for c in CHECKS if not wanted or c.__name__ in wanted]))
        if not wanted or "gone" in wanted:
            good.append(judge(gone))
    finally:
        # Never `docker exec … inbox stop`: without the throwaway data folder it stops the person's own Inbox.
        plannotator("--end-container", cwd=CACHE)
        shutil.rmtree(TRY)
    good.append(judge(untouched))
    sys.exit(not all(good))
