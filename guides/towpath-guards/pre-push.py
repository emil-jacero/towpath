#!/usr/bin/env python3
"""Stops a push that belongs to the person: to the main branch, of a tag, or over work that nobody here has seen.

Git runs it just before each push and hands it the real branches and commits, so the spelling of the command does not
matter. The installer registers it (installer/settings), and there it is asked only in a session in which a guide of
Towpath was opened. An error stops the push, and so does an answer that is missing.
"""
import functools
import os
import re
import subprocess
import sys


def git(*words, good=(0,)):
    """What git says, with its exit code. Any other exit code than the good ones is an error, never an empty answer."""
    # A partial clone would fetch a missing commit when it is asked for it, and then it would count as seen.
    env = os.environ | {"GIT_NO_LAZY_FETCH": "1"}
    done = subprocess.run(["git", *words], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL, env=env)
    if done.returncode not in good:
        raise RuntimeError(f"git {words[0]} failed: {done.stderr.strip()}")
    return done.returncode, done.stdout.strip()


def main_branch(address):
    """The server says it. What this computer noted about it when it cloned can be out of date"""
    told = re.search(r"^ref: refs/heads/(.+)\tHEAD$", git("ls-remote", "--symref", address, "HEAD")[1], re.M)
    return told[1] if told else None


def wrong_with(line, address):
    """Why one branch or tag of a push has to be left to the person, or None"""
    _, commit, there, now = line.rstrip("\n").rsplit(" ", 3)
    if there.startswith("refs/tags/"):
        return "it changes a tag on the server, and a tag can be a release"
    branch = there.removeprefix("refs/heads/")
    main = branch if branch in ("main", "master") else main_branch(address)
    if branch == main:
        return "it goes to the main branch"
    if not main:
        return "the server does not say which branch is its main one, as when it is still empty"
    replaces = now.strip("0") and (not commit.strip("0") or git("merge-base", "--is-ancestor", now, commit, good=(0, 1, 128))[0])
    if replaces and git("cat-file", "-e", now + "^{commit}", good=(0, 1, 128))[0]:
        return "it replaces work on the server that this computer has not seen. Fetch and look at it first"
    return None


def stop(why, more=""):
    sys.exit(f"Towpath stopped this push: {why}.{more}")


try:
    remote, address = sys.argv[1:3]
    lines = [line for line in sys.stdin if line.strip()]
    main_branch = functools.cache(main_branch)
    for line in lines:
        why = wrong_with(line, address)
        if why and "seen" in why:
            stop(why)
        if why:
            _, commit, there, _ = line.rstrip("\n").rsplit(" ", 3)
            form = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "towpath-forms", "message.md")
            stop(why, " Nothing of the push went out. This is the person's own act. When the work is ready for it, give them this command "
                 f"on a button, as {form} shows under the two gates:\n  env -u GIT_CONFIG_COUNT git push {remote} {commit if commit.strip('0') else ''}:{there}")
except Exception as e:  # noqa: BLE001  whatever went wrong, the push does not go out unchecked
    stop(f"the check itself failed ({e})")
