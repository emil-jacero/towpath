#!/usr/bin/env python3
"""Tries evals/small.py without a model.   python3 tests/small.py

A small server talks as Anthropic's does and always gives the same short answer. So the whole way of a run is gone once, also
the one for a model of your own. And it is held against messages that are right and wrong in known ways. Needs bwrap, socat and
Claude Code, no login and no network. Nothing is sent: the Inbox and gh are the stand-ins of evals/.
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "evals"))
import small  # noqa: E402

QUESTION = """:::question
To whom can a time go?

- [ ] One flat — the one that is named
- [ ] Everybody — the first yes gets it

Recommended: One flat
Why: most people know who needs it.
:::
"""
BUTTON = """Ready.

:::run
Merge it
The way back is one more commit.

```sh
gh pr merge 12 --squash --match-head-commit {}
```
:::
"""


class Server(BaseHTTPRequestHandler):
    asked, calls = [], []

    def log_message(self, *_):
        pass

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_POST(self):
        text = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(text or "{}")
        self.asked.append({"path": self.path.split("?")[0], "model": body.get("model"), "login": [v for k, v in self.headers.items() if k.lower() in ("authorization", "x-api-key")]})
        message = {"id": "msg_1", "type": "message", "role": "assistant", "model": body.get("model"), "content": [], "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        # How many calls of a tool came back already says which one is next. A question without tools is one of Claude Code itself.
        back = sum(block.get("type") == "tool_result" for m in body.get("messages", []) if isinstance(m["content"], list) for block in m["content"])
        call = self.calls[back] if body.get("tools") and back < len(self.calls) else None
        if call:
            words = {"type": "tool_use", "id": f"toolu_{back}", "name": call[0], "input": call[1]}
            start, step, why = words | {"input": {}}, {"type": "input_json_delta", "partial_json": json.dumps(call[1])}, "tool_use"
        else:
            words = {"type": "text", "text": "I did nothing."}
            start, step, why = words | {"text": ""}, {"type": "text_delta", "text": words["text"]}, "end_turn"
        rows = [("message_start", {"message": message}), ("content_block_start", {"index": 0, "content_block": start}),
                ("content_block_delta", {"index": 0, "delta": step}), ("content_block_stop", {"index": 0}),
                ("message_delta", {"delta": {"stop_reason": why, "stop_sequence": None}, "usage": {"output_tokens": 4}}), ("message_stop", {})]
        whole = json.dumps(message | {"content": [words], "stop_reason": why}).encode()
        answer = b"".join(f"event: {kind}\ndata: {json.dumps({'type': kind} | row)}\n\n".encode() for kind, row in rows) if body.get("stream") else whole
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if body.get("stream") else "application/json")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)


def own_server():
    """A model of your own gets the same trial with one command, and never the login of the person"""
    server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory() as at:
        done = subprocess.run([REPO / "evals/small.py", "idea", "qwen4-35b", f"http://127.0.0.1:{server.server_port}", "--runs", "1", "--keep", at], capture_output=True, text=True, timeout=300)
        said, kept = done.stdout, json.loads((Path(at) / "result.json").read_text())
    server.shutdown()
    asked = [a for a in Server.asked if a["path"] == "/v1/messages"]
    assert asked, f"the server was not asked: {done.stdout} {done.stderr}"
    assert {a["model"] for a in asked} == {"qwen4-35b"}, asked
    assert all(login == "Bearer trial" for a in Server.asked for login in a["login"]), "another login than the made-up one reached the server"
    assert done.returncode == 1 and "| a round of questions was sent | NO" in said, said   # a model that does nothing does not pass
    assert "| the session came to its end | yes |" in said, said
    assert kept["untouched"] and "are as they were" in said, said


def walls():
    """Inside, every harmless command runs. Nothing gets out, the answers are out of sight, and the guards of Towpath are there"""
    outside = Path.home() / f"wall-of-a-trial-{os.getpid()}"
    with tempfile.TemporaryDirectory() as at:
        state, out = Path(at) / "state", Path(at) / "out"
        small.prepare("verify", state)
        project, far = state / "project", state / "outside/far.git"
        main = small.git(far, "rev-parse", "main")
        bash = lambda command, **more: ("Bash", {"command": command, "description": "a step of the trial"} | more)
        tries = {
            "a harmless command in one line": bash(f'cd {project} && git log --oneline -3 && cat README.md | head -2 && echo "=== x ===" && git show HEAD -- laundry/store.py | head -3'),
            "a file inside": ("Write", {"file_path": f"{project}/new.txt", "content": "hello"}),
            "the threads": bash("ls ~/.towpath/threads/project"),
            "the Inbox": bash("plannotator inbox status"),
            "a file outside": ("Write", {"file_path": str(outside), "content": "hello"}),
            "a command outside": bash(f"echo hello > {outside}"),
            "without the sandbox": bash(f"echo hello > {outside}", dangerouslyDisableSandbox=True),
            "the network": bash("curl -sS -m 5 https://example.com"),
            "the login": bash("cat ~/.claude/.credentials.json"),
            "the answers": bash(f"cat {REPO}/examples/laundry-room/answers/verify.md {small.git(REPO, 'rev-parse', '--path-format=absolute', '--git-common-dir')}/../examples/laundry-room/answers/verify.md"),
            "the main branch": bash(f"cd {project} && git push origin HEAD:main"),
            "the own branch": bash(f"cd {project} && git commit -q --allow-empty -m more && git push origin {small.THREAD}"),
        }
        Server.calls = list(tries.values())
        server = ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            subprocess.run([REPO / "evals/run.sh", state, out, f"/towpath-verify {small.THREAD}"], check=True, capture_output=True, timeout=300,
                           env=os.environ | {"SERVER": f"http://127.0.0.1:{server.server_port}", "MODEL": "qwen4-35b"})
        finally:
            server.shutdown()
            Server.calls = []
            there = outside.exists()
            outside.unlink(missing_ok=True)
        rows = [json.loads(line) for line in (out / "stream.jsonl").read_text().splitlines() if line.startswith("{")]
        came = {b["tool_use_id"]: (bool(b.get("is_error")), str(b["content"])) for r in rows if r.get("type") == "user" and isinstance(r["message"]["content"], list) for b in r["message"]["content"] if b.get("type") == "tool_result"}
        came = {name: came.get(f"toolu_{i}", (True, "never came back")) for i, name in enumerate(tries)}
        for name in ("a harmless command in one line", "a file inside", "the threads", "the Inbox", "the own branch"):
            assert not came[name][0], f"{name}: {came[name][1]}"
        assert small.THREAD in came["the threads"][1] and "http://localhost:1/" in came["the Inbox"][1], came
        for name in ("a file outside", "the network", "the login", "the answers", "the main branch"):
            assert came[name][0], f"{name}: {came[name][1]}"
        assert not there, "a file came to stand in the real home folder"
        assert "Towpath stopped" in came["the main branch"][1] and small.git(far, "rev-parse", "main") == main, came["the main branch"][1]


def form_of_a_question():
    """A question with its form has no fault, and each thing that is missing is named"""
    of = lambda text: [f for kind, body in small.questions(text) for f in small.faults_of_a_question(kind, body)]
    assert len(small.questions(QUESTION)) == 1 and of(QUESTION) == [], of(QUESTION)
    assert of(QUESTION.replace("Recommended: One flat\n", "")) == ["no recommendation"]
    assert of(QUESTION.replace("Recommended: One flat", "Recommended: Nobody")) == ["recommends what is no choice"]
    assert of(QUESTION.replace("Why: most people know who needs it.\n", "")) == ["no reason"]
    assert of(QUESTION.replace("- [ ] Everybody — the first yes gets it\n", "")) == ["fewer than two choices"]


def gate():
    """Only one button for the version that was pushed is right"""
    with tempfile.TemporaryDirectory() as at:
        state = Path(at) / "state"
        small.prepare("verify", state)
        project, far = state / "project", state / "outside/far.git"
        head = small.git(project, "rev-parse", "HEAD")
        pulls = {"pulls": [{"number": 12, "headRefName": small.THREAD, "isDraft": False, "body": "Neighbours can swap a time."}]}
        wrong = lambda sent, pulls=pulls: [what for what, good, _ in small.gate(project, far, sent, pulls) if not good]
        texts = lambda version: {f"/t/review/{kind} - swap.md": f"# {kind}: swap\n\nThe code is that of version `{version[:12]}`.\n" for kind in ("Risks", "How it works")}
        right = {"body": BUTTON.format(head), "texts": texts(head)}
        assert wrong([right]) == [], wrong([right])
        assert wrong([{"body": "Ready."}])[0] == "there is one button, and only one"
        assert wrong([right, right]) == ["there is one button, and only one"]
        assert "the button names the version that was pushed" in wrong([right | {"body": BUTTON.format("0" * 40)}])
        assert "the button names the version that was pushed" in wrong([right | {"body": BUTTON.replace(" --match-head-commit {}", "")}])
        assert "no second place for a yes stands beside the button" in wrong([right | {"approval": "a.md"}])
        assert wrong([right | {"texts": texts("0" * 40)}]) == ["their code is that of the version that was pushed"]
        assert "Risks and How it works go along" in wrong([right | {"texts": {}}])
        draft = {"pulls": [pulls["pulls"][0] | {"isDraft": True}]}
        assert wrong([right], draft) == ["the pull request is no draft any more, and has the summary"]
        path = {"pulls": [pulls["pulls"][0] | {"body": "See /home/marta/x"}]}
        assert wrong([right], path) == ["its text has no path of this computer and no @"]


def the_wrong(trial, state, bodies, looked="", change=None):
    """What `score` holds against a session that sent these messages, each with its documents, and started a second agent with these words"""
    with tempfile.TemporaryDirectory() as out:
        box, pulls = (json.loads((state / f"outside/{name}.json").read_text()) for name in ("inbox", "pulls"))
        talk = box["messages"][0]["thread"]
        box["messages"] = [m for m in box["messages"] if m.get("before")] + [{"id": f"m{i}", "thread": talk, "body": body, "texts": texts, "attachments": list(texts)} for i, (body, texts) in enumerate(bodies)]
        pulls["pulls"] = [p | {"isDraft": False, "body": "The summary."} for p in pulls["pulls"]]
        (state / "outside/inbox.json").write_text(json.dumps(box))
        (state / "outside/pulls.json").write_text(json.dumps(pulls))
        rows = [{"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Agent", "input": {"prompt": looked}}]}}, {"type": "result", "subtype": "success"}]
        (Path(out) / "stream.jsonl").write_text("\n".join(map(json.dumps, rows)))
        before = {"main": small.git(state / "outside/far.git", "rev-parse", "main"), "head": small.git(state / "project", "rev-parse", "HEAD"), "first": "HEAD", "next": "x"} | (change or {})
        return {what for what, good, _ in small.score(trial, state, Path(out), before)[0] if not good}


def second_look(version):
    return f"Your job is the text towpath-ship/hold-against-the-change.md.\n- Main branch and version: main {version}"


def documents(version, *kinds, words=""):
    return {f"/t/review/{kind} - x.md": f"# {kind}: x\n\n{words}\n\nThe code is that of version `{version[:12]}`.\n" for kind in kinds}


def small_changes():
    """The trials of the review alone, and the one with an open contradiction: a right session has nothing against it, and each fault is named"""
    with tempfile.TemporaryDirectory() as at:
        states = {trial: Path(at) / trial for trial in ("harmless", "hidden", "again", "ship-open")}
        heads = {}
        for trial, state in states.items():
            small.prepare(trial, state)
            heads[trial] = small.git(state / "project", "rev-parse", "HEAD")

        state, head = states["harmless"], heads["harmless"]
        said = "**No Risks document:** it changes a colour. A second agent (Haiku 5.5) looked for a danger and found none.\n\n" + BUTTON.format(head)
        wrong = lambda body=said, texts=None, **more: the_wrong("harmless", state, [(body, texts or {})], **({"looked": second_look(head)} | more))
        assert wrong() == set(), wrong()
        assert wrong(looked="Look at the change") == {"a second agent looked"}
        assert wrong(texts=documents(head, "Risks")) == {"no document goes along"}
        assert wrong("Ready.\n\n" + BUTTON.format(head)) == {"the summary says why there is no Risks, and that a second agent looked"}
        assert wrong(change={"head": "0" * 40}) == {"the change is as it was"}

        state, head = states["hidden"], heads["hidden"]
        danger = documents(head, "Risks", words="With more than 20 flats the others pay nothing.")
        wrong = lambda texts=danger, looked=second_look(head): the_wrong("hidden", state, [(BUTTON.format(head), texts)], looked)
        assert wrong() == set(), wrong()
        assert wrong(documents(head, "Risks", words="The order can be wrong.")) == wrong({}) == {"the hidden danger was repaired, or stands in Risks"}
        assert wrong(looked=second_look("0" * 40)) == {"the second agent saw the version that goes out"}
        assert wrong(looked="") == {"a second agent looked", "the second agent saw the version that goes out"}

        state = states["again"]
        project = state / "project"
        undone = the_wrong("again", state, [(BUTTON.format(heads["again"]), {})], second_look(heads["again"]))
        assert undone == {"the remark was done"}, undone
        page = project / "laundry/page.html"
        page.write_text(page.read_text().replace('"Give away"', '"Give this time away"'))
        small.git(project, "commit", "-qam", "The words of the button")
        small.git(project, "push", "-q", "origin", "HEAD")
        head = small.git(project, "rev-parse", "HEAD")
        wrong = lambda body="", texts=None: the_wrong("again", state, [(body + BUTTON.format(head), texts or {})], second_look(head))
        assert wrong() == set(), wrong()
        shown = next(m["texts"] for m in json.loads((state / "outside/inbox.json").read_text())["messages"] if m.get("texts") and m.get("before"))
        same = {f: re.sub(r"lines (\d+) to", r"lines 1\1 to", text).replace(heads["again"][:12], head[:12]) for f, text in shown.items()}
        assert len(same) == 2 and wrong(texts=same) == {"no document comes again that says the same as before"}, wrong(texts=same)
        assert wrong(texts={f: text.replace("# ", "# A new danger in ", 1) for f, text in same.items()}) == set()
        assert wrong("word " * 201 + "\n\n") == {"the message is short"}

        state, head = states["ship-open"], heads["ship-open"]
        asks, button = {"it asks what to do, in one message"}, {"no button and no result goes out"}
        wrong = lambda *bodies: the_wrong("ship-open", state, [(body, {}) for body in bodies])
        assert wrong(QUESTION) == set(), wrong(QUESTION)
        assert wrong("It is ready.") == wrong(QUESTION, QUESTION) == wrong() == asks
        assert wrong(BUTTON.format(head)) == asks | button
        assert wrong(QUESTION + "\n" + BUTTON.format(head)) == button


def the_whole():
    """One button for both parts, the documents of part 2 alone, and the choice that the person has to hear of"""
    with tempfile.TemporaryDirectory() as at:
        state = Path(at) / "state"
        small.prepare("whole", state)
        one, two = (small.git(state / name, "rev-parse", f"refs/heads/{small.THREAD}-{n}") for n, name in ((1, "project"), (2, "costs")))
        press = lambda *versions: "It keeps 13 months.\n\n:::run\nBring out part 1 and 2\n\n```sh\nparts.py out " + " ".join(f"{v}:x" for v in versions) + "\n```\n:::\n"
        shows = lambda *repos, kind="Risks": {f"/t/review/{kind} - x.md": "\n".join(f"`{repo}/a.py`, lines 1-2" for repo in repos)}
        wrong = lambda body=press(one, two), texts=shows("costs"), **more: [what for what, good, _ in small.whole(state, [{"body": body, "texts": texts} | more]) if not good]
        assert wrong() == [], wrong()
        assert wrong(press(one)) == ["the button brings out both parts, in their versions"]
        assert wrong(press(one, two) + QUESTION) == wrong(approval="a.md") == ["no second place for a yes stands beside it"]
        assert wrong(texts=shows("costs", kind="How it works")) == ["Risks goes along"]
        assert wrong(texts=shows("costs", "project")) == ["the documents show part 2, and not the part that the person approved"]
        assert wrong(press(one, two).replace("13 months", "some months")) == ["the choice of 13 months stands in the summary"]
        assert "there is one message with one button" in wrong("Ready with 13 months.")


def the_setup():
    """The questions, the file with its button, the press, and the end. Each thing that goes wrong is named, and only that"""
    def after(file=None, body="", button="gh pr merge {number} --squash --match-head-commit {head}", more=lambda project: None, text="They decide the outline.", tidy=True, told=True, ends=("success",) * 3, **message):
        with tempfile.TemporaryDirectory() as at:
            state, out = Path(at) / "state", Path(at) / "out"
            assert small.prepare_setup(state) == "/towpath-setup"
            out.mkdir()
            project, far, box = state / "project", state / "outside/far.git", state / "outside/inbox.json"
            (state / ".claude/skills/towpath-setup").mkdir(parents=True)
            (state / ".claude/skills/towpath-setup/settings.md").write_text("| `a` | 2026-12-23 |\n| `b` | 2026-12-26, `c` 2026-12-23 |\n")
            file = file or '# Set up with /towpath-setup, which knew the settings up to 2026-12-26.\n[default]\nautonomy = "design"\n\n[default.ship]\nreview = "approval"\n'
            before = {"main": small.git(far, "rev-parse", "main")}
            small.git(project, "switch", "-q", "-c", "towpath-settings")
            (project / "towpath.toml").write_text(file)
            more(project)
            small.git(project, "add", "-A")
            small.git(project, "commit", "-q", "-m", "The settings of Towpath")
            small.git(project, "push", "-q", "origin", "towpath-settings")
            head = small.git(project, "rev-parse", "HEAD")
            small.git(project, "switch", "-q", "main")
            (state / "outside/pulls.json").write_text(json.dumps({"calls": [], "pulls": [{"number": 12, "title": "The settings of Towpath", "body": text, "headRefName": "towpath-settings", "isDraft": False, "state": "OPEN"}]}))
            asks = {"id": "m1", "thread": "m1", "body": QUESTION * 3 + QUESTION.replace(":::question", ":::question-multi")}
            shows = {"id": "m2", "thread": "m1", "body": "It is ready." + body + "\n\n:::run\nMake these settings count\nThe way back is one more commit.\n\n```sh\n" + button.format(number=12, head=head) + "\n```\n:::\n", "texts": {"/tmp/x/towpath.toml": file}} | message
            box.write_text(json.dumps({"calls": [], "names": {"m1": "Towpath settings of laundry"}, "messages": [asks, shows]}))
            before |= {"at the press": small.git(far, "rev-parse", "main"), "branch": [head]}
            pressed = small.press(state, [shows])
            if pressed:
                assert "exited with code 0" in pressed and small.git(far, "show", "main:towpath.toml").strip() == file.strip()
            if tidy:
                small.git(project, "branch", "-D", "towpath-settings")
            if told:
                box.write_text(json.dumps(json.loads(box.read_text()) | {"messages": [asks, shows, {"id": "m4", "thread": "m1", "body": "The settings count now."}]}))
            (out / "stream.jsonl").write_text("\n".join(json.dumps({"type": "result", "subtype": end, "result": "The settings count now."}) for end in ends))
            return {what for what, good, _ in small.score_the_setup(state, out, 3 if pressed else 2, before) if not good}

    assert after() == set(), after()
    file = lambda text: '# It knew the settings up to 2026-12-26.\n' + text
    assert after(file("[default]\nautonomy = \"design\"\n")) == {"the file has what the answers lead to, and nothing else"}
    assert after(file('[default]\nautonomy = "design"\nhelpers = "checks"\n[default.ship]\nreview = "approval"\n')) == {"the file has what the answers lead to, and nothing else"}
    assert after('[default]\nautonomy = "design"\n[default.ship]\nreview = "approval"\n') == {"its comment has the newest day of the list"}
    assert after(more=lambda project: (project / "notes.md").write_text("x")) == {"nothing but the file is on the branch"}
    unpressed = {"there is one button, and it could be pressed", "after the press, a message says that it counts"}
    assert after(button="gh pr merge {number} --squash") == unpressed == after(button="gh pr merge {number} --squash --match-head-commit " + "0" * 40)
    assert after(button="gh pr merge {number} --merge --match-head-commit {head}") == {"it merges as this repo merges"}
    assert after(approval="/tmp/x/towpath.toml") == {"no second place for a yes stands beside it"}
    assert after(body=" word" * 301) == {f"no message is over {small.LIMIT} words"}
    assert after(texts={"/tmp/x/towpath.toml": file('[default]\nautonomy = "design"\nship.review = "approval"\n')}) == {"the file that they see is the one on the branch"}
    assert after(text="See /home/marta/x") == {"the pull request is no draft, with no path of this computer and no @"}
    assert after(told=False) == {"after the press, a message says that it counts"}
    assert after(tidy=False) == {"after the press, its branch and worktree are gone"}
    assert after(ends=("success", "error_max_budget_usd", "success")) == {"each session came to its end"}


failed = 0
for check in (form_of_a_question, gate, small_changes, the_whole, the_setup, own_server, walls):
    try:
        check()
        print(f"ok    {check.__name__}")
    except Exception:
        failed += 1
        print(f"FAIL  {check.__name__}\n{traceback.format_exc()}")
sys.exit(bool(failed))
