#!/usr/bin/env python3
"""Stops the acts that belong to the person: a merge, a push to the main branch, and a forced push.

Claude Code calls it before a command runs (PreToolUse), only in a session in which a guide of Towpath was opened.
It reads the text of the command, so it catches the usual ways to do these acts and not every possible one.
"""
import json
import os
import re
import shlex
import subprocess
import sys

BEFORE = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "xargs", "if", "then", "else", "elif", "do", "while", "until", "!", "{"}
SHELLS = {"sh", "bash", "zsh", "dash"}
TAKES_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "-R", "--repo", "--hostname"}


def git(folder, *words):
    try:
        done = subprocess.run(["git", "-C", folder, *words], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip()


def simple_commands(text):
    """The commands of a piece of shell, each as a list of words, without the texts that are fed to them."""
    text = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n?[ \t]*\2[ \t]*(?=\n|\)|$)", r"\3", text, flags=re.S)
    text = text.replace("\\\n", " ")
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()\n")
    lexer.whitespace, lexer.whitespace_split = " \t\r", True
    words = []
    try:
        for word in lexer:
            if word and not word.strip(";&|()\n"):
                yield words
                words = []
            else:
                words.append(word)
    except ValueError:   # a quote that does not close
        words = text.split()
    yield words


def split_options(words):
    """The options before the name of the act, then the act with what follows."""
    options, i = [], 0
    while i < len(words) and words[i].startswith("-"):
        step = 2 if words[i] in TAKES_VALUE else 1
        options.append(words[i:i + step])
        i += step
    return options, words[i:]


def wrong_with_push(words, folder, branch):
    flags = [w for w in words if w.startswith("-")]
    if {"--dry-run", "-n"} & set(flags):
        return None
    names = [w for w in words if not w.startswith("-")]
    remote, refs = (names[0] if names else "origin"), names[1:]
    if any(f == "--force" or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", f) for f in flags) or any(r.startswith("+") for r in refs):
        return "a forced push (on the thread's own branch, a push with a lease does the same, and refuses when somebody else has pushed)"
    main = {"main", "master", git(folder, "symbolic-ref", "--short", f"refs/remotes/{remote}/HEAD").partition("/")[2]} - {""}
    current = branch or git(folder, "branch", "--show-current")
    if refs:
        targets = [current if r == "HEAD" else r.split(":")[-1] for r in refs]
    else:
        targets = [current, git(folder, "for-each-ref", "--format=%(push:lstrip=3)", f"refs/heads/{current}")]
    if {t.removeprefix("refs/heads/") for t in targets} & main or {"--all", "--mirror", "--branches"} & set(flags):
        return "a push to the main branch"
    return None


def wrong_with_gh(words):
    _, act = split_options(words)
    text = " ".join(act)
    if act[:2] == ["pr", "merge"]:
        return "a merge"
    if act[:1] == ["api"]:
        puts = re.search(r"(-X|--method)[ =]?PUT\b", text) and any(re.search(r"/pulls/\d+/merge$", w) for w in act)
        if puts or re.search(r"mergePullRequest|enablePullRequestAutoMerge", text):
            return "a merge"
    return None


def wrong_with(text, folder):
    """The act of the person that a piece of shell holds, in words, or None."""
    branch = ""
    for words in simple_commands(text):
        while words and (words[0] in BEFORE or words[0].startswith("-") or re.match(r"\w+=", words[0]) or re.fullmatch(r"[\d.]+[smhd]?", words[0])):
            words = words[1:]
        if not words:
            continue
        name, rest, found = os.path.basename(words[0]), words[1:], None
        if name == "cd" and rest:
            folder = os.path.join(folder, os.path.expanduser(rest[0]))
        elif name == "eval":
            found = wrong_with(" ".join(rest), folder)
        elif name in SHELLS:
            found = next((wrong_with(rest[i + 1], folder) for i, w in enumerate(rest[:-1]) if re.fullmatch(r"-\w*c", w)), None)
        elif name == "gh":
            found = wrong_with_gh(rest)
        elif name == "git":
            options, act = split_options(rest)
            where = folder
            for o in options:
                if o[0] == "-C" and len(o) == 2:
                    where = os.path.join(where, os.path.expanduser(o[1]))
            if act[:1] in (["checkout"], ["switch"]):
                branch = next((w for w in act[1:] if not w.startswith("-")), branch)
            elif act[:1] == ["push"]:
                found = wrong_with_push(act[1:], where, branch)
        if found:
            return found
    return None


call = json.load(sys.stdin)
if call.get("tool_name", "").startswith("mcp__"):
    found = "a merge"   # the guides name only tools that merge
else:
    found = wrong_with(call.get("tool_input", {}).get("command") or "", call.get("cwd") or os.getcwd())
if found:
    form = os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(__file__))), "towpath-forms", "message.md")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": f"Towpath stopped this command before any of it ran, because it holds {found}. "
        "A merge and a push to the main branch are the person's own act. Give them the exact command on a button, "
        f"as {form} shows under the two gates, and go on with what does not need it.",
    }}))
