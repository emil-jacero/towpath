#!/usr/bin/env python3
"""Stops a push that must not go out: to the main branch or of a tag, unless the repo lets the agent do it with this
version, and over work that nobody here has seen.

Git runs it just before each push and hands it the real branches and commits, so the spelling of the command does not
matter. The installer registers it (installer/settings), and there it is asked only in a session in which a guide of
Towpath was opened. The rules stand in repo.py. An error stops the push, and so does an answer that is missing.
"""
import functools
import os
import sys

here = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, here)
sys.dont_write_bytecode = True
import repo  # noqa: E402


def check(line, server):
    """Raises repo.Stop when one branch or tag of a push may not go out"""
    _, commit, there, was = line.rstrip("\n").rsplit(" ", 3)
    gone, new = not commit.strip("0"), not was.strip("0")
    if there.startswith("refs/tags/"):
        repo.may_tag(".", commit, was, server()[1])
        return
    branch = there.removeprefix("refs/heads/")
    main = branch if branch in ("main", "master") else server()[0]
    replaces = not new and (gone or not repo.contains(".", commit, was))
    if branch == main:
        if gone or new or replaces or server()[0] != branch:
            raise repo.Stop("it goes to the main branch", person=True)
        repo.may_go_out(".", commit, was, "push")
    elif replaces and not repo.is_here(".", was):
        raise repo.Stop("it replaces work on the server that this computer has not seen. Fetch and look at it first")


try:
    remote, address = sys.argv[1:3]
    server = functools.cache(lambda: repo.server(".", address))
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            check(line, server)
        except repo.Stop as e:
            _, commit, there, _ = line.rstrip("\n").rsplit(" ", 3)
            form = os.path.join(os.path.dirname(here), "towpath-forms", "by-hand.md")
            sys.exit(f"Towpath stopped this push: {e}. Nothing of the push went out." + (
                f" This is the person's own act. When the work is ready for it, `{os.path.join(here, 'message.py')} result` gives them the button. "
                f"For a tag, and without a thread, write the button yourself, as {form} shows:\n  env -u GIT_CONFIG_COUNT git push {remote} {commit if commit.strip('0') else ''}:{there}" if e.person else ""))
except Exception as e:  # noqa: BLE001  whatever went wrong, the push does not go out unchecked
    sys.exit(f"Towpath stopped this push: the check itself failed ({type(e).__name__}: {e}).")
