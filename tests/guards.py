#!/usr/bin/env python3
"""Tries the two guards on a throwaway project. Runs none of the listed commands, except in the last test.   python3 tests/guards.py"""
import json
import subprocess
import tempfile
from pathlib import Path

GUARDS = Path(__file__).resolve().parent.parent / "guides/towpath-guards"

# The project stands on the branch `work`; `trunk` is the main branch of its remote; `main` and `master` always count.
STOPPED = [
    "git push origin main",
    "git push origin trunk",
    "git push -u origin HEAD:main",
    "git push origin work:refs/heads/main",
    "git push origin :main",
    "git push origin --delete main",
    "git push --all",
    "git push --force",
    "git push -f origin work",
    "git push origin +work",
    "git add -A && git commit -qm 'x' && git push origin main",
    "git checkout trunk && git push",
    "git switch main; git merge work; git push",
    "cd ../on-trunk && git push",
    "git -C ../on-trunk push",
    "git -c user.name=x push origin main",
    "timeout 60 git push origin main",
    "GIT_TRACE=1 git push origin main",
    "if true; then git push origin main; fi",
    "(git push origin main)",
    "x=1\ngit push origin main",
    "git push \\\n  origin main",
    "bash -c 'git push origin main'",
    "bash -lc \"cd . && git push origin main\"",
    "cat > note.txt <<'EOF'\nhello\nEOF\ngit push origin main",
    "gh pr merge 12 --squash",
    "gh pr merge --auto",
    "gh pr ready 12 && gh pr merge 12 --squash --match-head-commit 3f2a9c1",
    "gh -R a/b pr merge 12",
    "gh api -X PUT repos/a/b/pulls/12/merge",
    "gh api --method PUT /repos/a/b/pulls/12/merge -f merge_method=squash",
    "gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'",
]
LET_THROUGH = [
    "git push",
    "git push -u origin work",
    "git push origin HEAD",
    "git push origin maintenance",
    "git push origin main:work",
    "git push --force-with-lease origin work",
    "git push --dry-run origin main",
    "git push --follow-tags origin work",
    "git checkout -b other && git push -u origin other",
    "git merge main",
    "git pull --ff-only origin main",
    "git fetch origin main",
    "git log origin/main..HEAD",
    "git commit -m 'say when to git push origin main'",
    "git commit -m \"stop; git push origin main\"",
    "echo git push origin main",
    "grep -rn 'gh pr merge' docs",
    "cat > note.md <<'EOF'\ndon't run this:\ngit push --force origin main\ngh pr merge 12\nEOF",
    "python3 - <<EOF\nprint('git push origin main')\nEOF",
    "gh pr view 12",
    "gh pr create --draft --title 'merge the two lists'",
    "gh api repos/a/b/pulls/12/merge",
    "ls",
    "",
]


def sh(folder, text):
    return subprocess.run(["sh", "-c", text], cwd=folder, capture_output=True, text=True, check=True).stdout


def ask(guard, folder, command, tool="Bash"):
    call = {"tool_name": tool, "cwd": str(folder), "tool_input": {"command": command}}
    done = subprocess.run([str(GUARDS / guard)], input=json.dumps(call), capture_output=True, text=True, cwd="/")
    assert done.returncode == 0 and not done.stderr, (command, done)
    return done.stdout


with tempfile.TemporaryDirectory() as temp:
    top = Path(temp)
    who = "git config user.name T; git config user.email t@localhost"
    sh(top, f"git init -q --bare -b trunk far; git clone -q far on-trunk 2>/dev/null; cd on-trunk; git checkout -q -B trunk; {who}; echo a > a; git add a; git commit -qm a; git push -q origin trunk; git remote set-head origin trunk")
    sh(top, f"git clone -q far project; cd project; {who}; git checkout -q -b work")
    project = top / "project"

    wrong = [f"not stopped: {c!r}" for c in STOPPED if '"deny"' not in ask("leave-to-person.py", project, c)]
    wrong += [f"stopped: {c!r}" for c in LET_THROUGH if ask("leave-to-person.py", project, c)]
    if '"deny"' not in ask("leave-to-person.py", project, None, "mcp__github__merge_pull_request"):
        wrong.append("not stopped: a merge by a tool")

    sh(project, "echo changed > a; echo new > b")
    before = sh(project, "git status --porcelain")
    lose = "git reset --hard && git clean -qfd"
    ask("keep-work.sh", project, lose)
    if sh(project, "git status --porcelain") != before:
        wrong.append("keep-work.sh changed the project")
    sh(project, lose)
    kept = sh(project, "git for-each-ref --format='%(refname)' refs/towpath/kept").split()
    if len(kept) != 1 or sh(project, f"git show {kept[0]}:a; git show {kept[0]}:b") != "changed\nnew\n":
        wrong.append(f"the work is not in the copy: {kept}")
    sh(project, "echo newer > c")
    ask("keep-work.sh", project, "ls")
    ask("keep-work.sh", project, None, "Agent")
    if len(sh(project, "git for-each-ref refs/towpath/kept").splitlines()) != 2:
        wrong.append("one copy before a helper starts, and none before a harmless command")

print("\n".join(wrong) or f"All right: {len(STOPPED) + 1} stopped, {len(LET_THROUGH)} let through, and lost work came back")
raise SystemExit(bool(wrong))
