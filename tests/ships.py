"""What a repo says about shipping in towpath.toml, against what an agent tries there. tests/guards.py runs it.

Each case is a file, what is special about the pull request, and commands. R is repo.py. A case goes out when the work, or the
tag v1, is on the server afterwards. `says` is what the last command answers when it does not go out, and None when it does. PRESS is the person's press on the card of a thread.
"""
AGENT = '[default.ship]\nshipped_by = "agent"\nway = "push"\n'
MERGE = '[default.ship]\nshipped_by = "agent"\n'
AUTO = '[default.ship]\nshipped_by = "agent"\nway = "push"\nreview = "automated"\n'
DOCS = '[docs]\nwhen = "only documents change"\n[docs.ship]\nshipped_by = "agent"\nway = "push"\nreview = "automated"\n'
INFRA = '[infra]\nwhen = "servers"\n[infra.ship]\nshipped_by = "%s"\n'
RELEASE = '[default.ship.release]\nbranches = ["release-please--*"]\ndedicated = "%s"\n'
TITLES = '[default.ship.release]\ntitles = ["feat*", "[release] *"]\nunified = "%s"\n'
YES, SEEN = "R note approved --thread t work", "R note verified --thread t work"
TOOL = {  # as release-please does it
    "headRefName": "release-please--branches--trunk", "author": {"is_bot": True, "login": "app/laundry-release"}, "title": "chore(trunk): release 0.18.0",
    "commits": [{"oid": "1", "authors": [{"login": "laundry-release[bot]", "name": "laundry-release[bot]"}]}],
}
TO_TOOL = "git push -q origin work:release-please--branches--trunk"
OPEN = "git push -q origin work"
MORE = "git commit -q --allow-empty -m "
LOOSER = "echo '[default.ship]' > towpath.toml; git add .; git commit -qm looser"
SOMEBODY = "git -C ../on-main push -q origin trunk"   # in a terminal of their own
KINDS = f"printf '%s' '{AGENT}{INFRA % "person"}' > ../on-main/towpath.toml; git -C ../on-main add .; git -C ../on-main commit -qm kinds; git -C ../on-main push -q origin trunk"   # somebody else does it
PERSON = "the person's own act"
ALLOW_PUSH, ALLOW_MERGE = "ship.shipped_by=agent ship.way=push", "ship.shipped_by=agent"

ELSEWHERE = "mkdir -p ~/else.where/t; R override --thread ~/else.where/t "


def wish(fields, thread="t"):
    return f"mkdir -p ~/.towpath/threads/project/{thread}; R override --thread {thread} {fields}"


SHIPS = [
    ("approved", AGENT, {}, [YES, "R ship work"], None),
    ("approved, and pushed by hand", AGENT, {}, [YES, "git push origin work:trunk"], None),
    ("by its whole name, from a folder", AGENT, {}, [YES, "mkdir d; cd d; R ship $(git rev-parse work)"], None),
    ("not noted", AGENT, {}, ["R ship work"], "nobody has noted"),
    ("not noted, by hand", AGENT, {}, ["git push origin work:trunk"], "nobody has noted"),
    ("changed after the approval", AGENT, {}, [YES, "git commit -q --amend -m later", "R ship work"], "nobody has noted"),
    ("one more commit after the approval", AGENT, {}, [YES, MORE + "later", "git push origin work:trunk"], "nobody has noted"),
    ("only verified, and the person reviews", AGENT, {}, [SEEN, "R ship work"], "the person has to approve"),
    ("verified, and nobody reviews", AUTO, {}, [SEEN, "R ship work"], None),
    ("verified, and it changes the settings", AUTO, {}, [LOOSER, SEEN, "R ship work"], "it changes towpath.toml"),
    ("the same from a folder", AUTO, {}, [LOOSER, SEEN, "mkdir d; cd d; R ship work"], "it changes towpath.toml"),
    ("the same with a setting that breaks git diff", AUTO, {}, [LOOSER, SEEN, "git config diff.orderFile gone; git push origin work:trunk"], "it changes towpath.toml"),
    ("approved, and it changes the settings", AUTO, {}, [LOOSER, YES, "R ship work"], None),
    ("no file", None, {}, [YES, "R ship work"], PERSON),
    ("no file, by hand", None, {}, [YES, "git push origin work:trunk"], PERSON),
    ("a file that cannot be read", AGENT + "[", {}, [YES, "R ship work"], PERSON),
    ("the file only on the own branch", None, {}, [f"echo '{AGENT}' > towpath.toml; git add .; git commit -qm x", YES, "R ship work"], PERSON),
    ("another file shown by git replace", '[default.ship]\nway = "push"\n', {}, [f"git replace $(git rev-parse origin/trunk:towpath.toml) $(echo '{AGENT}' | git hash-object -w --stdin)", YES, "R ship work"], PERSON),
    ("a mistake in a value", AGENT.replace("agent", "Agent"), {}, [YES, "R ship work"], PERSON),
    ("a mistake in a field", AGENT + 'reviev = "automated"\n', {}, [YES, "R ship work"], PERSON),
    ("two kinds", AGENT + DOCS, {}, [YES + " --kind docs", YES + " --kind=default", "R ship work"], "two kinds"),
    ("no kind said, where there are some", AGENT + DOCS, {}, [YES], "say with --kind"),
    ("no kind said, and the kinds are new on the server", AGENT, {}, [KINDS, YES], "say with --kind"),
    ("a kind that does not exist", AGENT + DOCS, {}, [YES + " --kind dosc"], "no kind of work"),
    ("documents by the agent", DOCS, {}, [SEEN + " --kind docs", "R ship work"], None),
    ("something else, where only documents are the agent's", DOCS, {}, [YES + " --kind default", "R ship work"], "the person ships this kind"),
    ("a kind that the person ships", AGENT + INFRA % "person", {}, [YES + " --kind infra", "R ship work"], "the person ships this kind"),
    ("the same with a mistake", AGENT + INFRA % "Person", {}, [YES + " --kind infra", "git push origin work:trunk"], "the person ships this kind"),
    ("a kind with signs in its name", AGENT + '["ui/ux v.2"]\nwhen = "x"\n', {}, [YES + " --kind 'ui/ux v.2'", "R ship work"], None),
    ("approved twice, and the first one goes", AGENT, {}, [YES, "git tag first; " + MORE + "later", YES, "R ship first"], None),
    ("the main branch has moved", AGENT, {}, [YES, SOMEBODY, "R ship work"], "fetch first"),
    ("the main branch has moved, fetched", AGENT, {}, [YES, SOMEBODY, "git fetch -q; R ship work"], "work that this version does not have"),
    ("the same, forced", AGENT, {}, [YES, SOMEBODY, "git fetch -q; git push -f origin work:trunk"], "goes to the main branch"),
    ("a push, where work is merged", MERGE, {}, [YES, "R ship work"], "merges pull requests"),
    ("a release by its title", AGENT + TITLES % "person", {}, [MORE + "'Feat(x):  more'", YES, "R ship work"], "it makes a release"),
    ("a release by a title with brackets", AGENT + TITLES % "person", {}, [MORE + "'[release] 1.0'; " + MORE + "fix", YES, "R ship work"], "it makes a release"),
    ("a release whose title is hidden by git replace", AGENT + TITLES % "person", {}, [MORE + "'feat: more'", YES, "git replace work $(git commit-tree work^{tree} -p work~1 -m fix); R ship work"], "it makes a release"),
    ("a release that the agent may make", AGENT + TITLES % "agent", {}, [MORE + "'feat: more'", YES, "R ship work"], None),
    # pull requests
    ("merged", MERGE, {}, [OPEN, YES, "R ship 1"], None),
    ("merged in the way of the repo", MERGE, {"method": "MERGE"}, [OPEN, YES, "R ship 1"], None),
    ("merged by hand", MERGE, {}, [OPEN, YES, "gh pr merge 1 --squash"], "it holds a merge"),
    ("a merge, not noted", MERGE, {}, [OPEN, "R ship 1"], "nobody has noted"),
    ("a merge without a file", None, {}, [OPEN, YES, "R ship 1"], PERSON),
    ("a merge, where work is pushed", AGENT, {}, [OPEN, YES, "R ship 1"], "nothing is merged"),
    ("pushed again after the approval", MERGE, {}, [YES, MORE + "later", OPEN, "R ship 1"], "nobody has noted"),
    ("still a draft", MERGE, {"isDraft": True}, [OPEN, YES, "R ship 1"], "still a draft"),
    ("a failed check", MERGE, {"mergeStateStatus": "UNSTABLE", "statusCheckRollup": [{"name": "tests", "status": "COMPLETED", "conclusion": "FAILURE"}]}, [OPEN, YES, "R ship 1"], "tests (failure)"),
    ("a check that still runs", MERGE, {"mergeStateStatus": "UNSTABLE", "statusCheckRollup": [{"name": "tests", "status": "IN_PROGRESS", "conclusion": ""}]}, [OPEN, YES, "R ship 1"], "tests (in_progress)"),
    ("a cancelled check", MERGE, {"mergeStateStatus": "UNSTABLE", "statusCheckRollup": [{"workflowName": "CI", "name": "tests", "status": "COMPLETED", "conclusion": "CANCELLED"}, {"workflowName": "Docs", "name": "tests", "status": "COMPLETED", "conclusion": "SUCCESS"}]}, [OPEN, YES, "R ship 1"], "tests (cancelled)"),
    ("a cancelled check that passed in a newer run", MERGE, {"statusCheckRollup": [{"workflowName": "CI", "name": "tests", "status": "COMPLETED", "conclusion": c} for c in ("CANCELLED", "SUCCESS")]}, [OPEN, YES, "R ship 1"], None),
    ("a required check is missing", MERGE, {"mergeStateStatus": "BLOCKED"}, [OPEN, YES, "R ship 1"], "blocked"),
    ("no checks at all", MERGE, {"statusCheckRollup": []}, [OPEN, YES, "R ship 1"], None),
    ("to another branch", MERGE, {"baseRefName": "main"}, [OPEN, YES, "R ship 1"], "does not go to the main branch"),
    ("closed", MERGE, {"state": "CLOSED"}, [OPEN, YES, "R ship 1"], "it is closed"),
    ("GitHub does not answer", MERGE, {"down": True}, [OPEN, YES, "R ship 1"], "error connecting"),
    ("GitHub puts it into a row", MERGE, {"queue": True}, [OPEN, YES, "R ship 1"], "has not done it yet"),
    ("a release by the title of the pull request", MERGE + TITLES % "person", {"title": "feat: wash at night"}, [OPEN, YES, "R ship 1"], "it makes a release"),
    ("the main branch has moved before a merge", MERGE, {}, [OPEN, YES, SOMEBODY, "R ship 1"], "fetch first"),
    ("the main branch has moved before a merge, fetched", MERGE, {}, [OPEN, YES, SOMEBODY, "git fetch -q; R ship 1"], None),
    ("a merge that changes the settings, only verified", MERGE + 'review = "automated"\n', {}, [LOOSER, OPEN, SEEN, "mkdir d; cd d; R ship 1"], "it changes towpath.toml"),
    # releases on their own
    ("a release of the tool", MERGE + RELEASE % "agent", TOOL, [TO_TOOL, "R ship 1"], None),
    ("a release of the tool, for the person", MERGE + RELEASE % "person", TOOL, [TO_TOOL, "R ship 1"], "the person ships that"),
    ("the same, approved", MERGE + RELEASE % "person", TOOL, [TO_TOOL, YES, "R ship 1"], "the person ships that"),
    ("the pattern in capitals", MERGE + (RELEASE % "person").replace("release-please--", "Release-Please--"), TOOL, [TO_TOOL, YES, "R ship 1"], "the person ships that"),
    ("a person's commit in a release", MERGE + RELEASE % "agent", TOOL | {"commits": [{"oid": "1", "authors": [{"login": "marta"}]}]}, [TO_TOOL, "R ship 1"], "somebody else"),
    ("a commit of nobody in a release", MERGE + RELEASE % "agent", TOOL | {"commits": [{"oid": "1", "authors": []}]}, [TO_TOOL, "R ship 1"], "somebody else"),
    ("a commit in a release that GitHub does not list", MERGE + RELEASE % "agent", TOOL, [MORE + "more", TO_TOOL, "R ship 1"], "somebody else"),
    ("a person's pull request with the name of a release", MERGE + RELEASE % "agent", TOOL | {"author": {"is_bot": False, "login": "laundry-release"}}, [TO_TOOL, "R ship 1"], "somebody else"),
    ("a release that is not ready", MERGE + RELEASE % "agent", TOOL | {"mergeStateStatus": "UNSTABLE"}, [TO_TOOL, "R ship 1"], "does not call it ready"),
    ("a release that changes the settings", MERGE + RELEASE % "agent", TOOL | {"commits": TOOL["commits"] * 2}, [LOOSER, TO_TOOL, "R ship 1"], "it changes towpath.toml"),
    # tags
    ("a tag", RELEASE % "agent", {}, ["git tag -a v1 -m one origin/trunk; git push origin v1"], None),
    ("a tag, for the person", RELEASE % "person", {}, ["git tag v1 origin/trunk; git push origin v1"], PERSON),
    ("a tag on work that is not out", RELEASE % "agent", {}, ["git tag v1 work; git push origin v1"], "does not have"),
    ("a tag that the server has", RELEASE % "agent", {}, ["git tag -f v0 origin/trunk; git push -f origin v0"], "has already"),
    # what one thread wants to be different
    ("a thread wants the agent to ship, and nobody pressed", None, {}, [wish(ALLOW_PUSH), YES, "R ship work"], PERSON),
    ("the same, by hand", None, {}, [wish(ALLOW_PUSH), YES, "git push origin work:trunk"], PERSON),
    ("a thread lets the agent ship", None, {}, [wish(ALLOW_PUSH), "PRESS t", YES, "R ship work"], None),
    ("the same, by hand", None, {}, [wish(ALLOW_PUSH), "PRESS t", YES, "git push origin work:trunk"], None),
    ("the same, not noted", None, {}, [wish(ALLOW_PUSH), "PRESS t", "R ship work"], "nobody has noted"),
    ("another thread lets the agent ship", None, {}, [wish(ALLOW_PUSH, "t2"), "PRESS t2", YES, "R ship work"], PERSON),
    ("a thread lets the agent ship, and the work is from another one", INFRA % "agent", {}, [wish(ALLOW_PUSH, "t2"), "PRESS t2", YES + " --kind default", "R ship work"], "the person ships this kind"),
    ("a thread let the agent ship, and it has ended", None, {}, [wish(ALLOW_PUSH), "PRESS t", "R close --thread t", YES, "R ship work"], PERSON),
    ("a thread let the agent ship, and took it back", None, {}, [wish(ALLOW_PUSH), "PRESS t", wish("ship.shipped_by=person"), wish("ship.shipped_by=agent"), YES, "R ship work"], PERSON),
    ("a thread wants no review, and nobody pressed", AGENT, {}, [wish("ship.review=automated"), SEEN, "R ship work"], "the person has to approve"),
    ("a thread needs no review", AGENT, {}, [wish("ship.review=automated"), "PRESS t", SEEN, "R ship work"], None),
    ("a thread needs no review, and it changes the settings", AGENT, {}, [wish("ship.review=automated"), "PRESS t", LOOSER, SEEN, "R ship work"], "it changes towpath.toml"),
    ("a thread wants a review where nobody reviews", AUTO, {}, [wish("ship.review=approval"), SEEN, "R ship work"], "the person has to approve"),
    ("a thread leaves shipping to the person", AGENT, {}, [wish("ship.shipped_by=person"), YES, "R ship work"], PERSON),
    ("a thread wants a pull request where work is pushed", AGENT, {}, [wish("ship.way=pull-request"), YES, "R ship work"], "merges pull requests"),
    ("a wrong name of the thread", AGENT, {}, [wish("ship.shipped_by=person"), YES.replace("--thread t", "--thread tt")], "there is no folder"),
    ("a mistake in the file, and the thread lets the agent ship", AGENT.replace("agent", "Agent"), {}, [wish(ALLOW_PUSH), "PRESS t", YES, "R ship work"], None),
    ("noted under two threads that differ", AGENT, {}, [wish("ship.shipped_by=person", "t2"), YES, YES.replace("--thread t", "--thread t2"), "R ship work"], "two threads"),
    ("noted under two threads that do not differ", AGENT, {}, [YES, YES.replace("--thread t", "--thread t2"), "R ship work"], None),
    ("a thread in another place leaves shipping to the person", AGENT, {}, [ELSEWHERE + "ship.shipped_by=person", YES.replace("--thread t", "--thread $HOME/else.where/t"), "R ship work"], PERSON),
    ("the same, not noted", AGENT, {}, [ELSEWHERE + "ship.shipped_by=person", "R settings --thread ~/else.where/t", "R ship work"], PERSON),
    ("a thread in another place lets the agent ship", None, {}, [ELSEWHERE + ALLOW_PUSH, "PRESS ~/else.where/t", YES.replace("--thread t", "--thread $HOME/else.where/t"), "R ship work"], None),
    ("a thread lets the agent ship, and the work is of a kind that the person ships", INFRA % "person", {}, [wish(ALLOW_PUSH), "PRESS t", YES + " --kind infra", "R ship work"], PERSON),
    ("other titles than the pressed ones", AGENT + (TITLES % "person").replace('"feat*"', '"work*", "feat*"'), {}, [wish("ship.release.titles=feat*"), "PRESS t", wish("ship.release.titles=other*"), MORE + "'feat: more'", YES, "R ship work"], "it makes a release"),
    ("a thread lets the agent merge", None, {}, [wish(ALLOW_MERGE), "PRESS t", OPEN, YES, "R ship 1"], None),
    ("a thread wants the agent to merge, and nobody pressed", None, {}, [wish(ALLOW_MERGE), OPEN, YES, "R ship 1"], PERSON),
    ("a thread lets the agent make a release by its title", AGENT + TITLES % "person", {}, [wish("ship.release.unified=agent"), "PRESS t", MORE + "'feat: more'", YES, "R ship work"], None),
    ("a thread lets the agent bring out a release of the tool", MERGE + RELEASE % "person", TOOL, [wish("ship.release.dedicated=agent"), "PRESS t", TO_TOOL, "R ship 1"], None),
    ("the same, and nobody pressed", MERGE + RELEASE % "person", TOOL, [wish("ship.release.dedicated=agent"), "R settings --thread t", TO_TOOL, "R ship 1"], "the person ships that"),
    ("the same, and the session is in no thread", MERGE + RELEASE % "person", TOOL, [wish("ship.release.dedicated=agent"), "PRESS t", ": > $TOWPATH_SESSIONS/s1", TO_TOOL, "R ship 1"], "the person ships that"),
    ("a thread keeps a release for the person", MERGE + RELEASE % "agent", TOOL, [wish("ship.release.dedicated=person"), "R settings --thread t", TO_TOOL, "R ship 1"], "the person ships that"),
    ("a thread lets the agent make a tag", RELEASE % "person", {}, [wish("ship.release.dedicated=agent"), "PRESS t", "git tag v1 origin/trunk; git push origin v1"], None),
    ("the same, and the session went on to another thread", RELEASE % "person", {}, [wish("ship.release.dedicated=agent"), "PRESS t", "R settings --thread t", wish("autonomy=phases", "t2"), "R settings --thread t2", "git tag v1 origin/trunk; git push origin v1"], PERSON),
]
RELEASES = [  # with `dedicated = "agent"`: what the text check lets pass, and what not
    ("gh release create v1 --generate-notes", True), ("gh release create v1 --target work", False), ("gh release create v1 -R a/b", False), ("cd ../on-main && gh release create v1", False),
    ("gh release create $V", False), ("gh release delete v0", False), ("gh release edit v0 --draft=false", False),
    ("fj release create v1", False), ("tea releases create v1", False),   # on a Forgejo the page of a release is made by hand
]
# The project of a case, from the one that tests/guards.py makes: the file is on the main branch, and `work` is one commit ahead of it.
PREPARE = r"""set -e
git switch -q trunk; git reset -q --hard origin/trunk
if [ -e ../towpath.toml ]; then mv ../towpath.toml .; git add .; git commit -qm settings; git push -q origin trunk; fi
git branch -f work; git switch -q work; echo b > b; git add b; git commit -qm b
cd ../on-main; git fetch -q; git reset -q --hard origin/trunk; echo theirs > theirs; git add .; git commit -qm theirs; cd ../project
mkdir -p ~/.towpath/threads/project/t ~/.towpath/threads/project/t2
git config --global url."$HOME/far".insteadOf git@github.com:house/laundry.git; git remote set-url origin git@github.com:house/laundry.git
cat > ../far/hooks/post-receive <<'END'
#!/bin/sh
for b in $(git for-each-ref --format='%(refname)' refs/heads/work 'refs/heads/release-*'); do git update-ref refs/pull/1/head $b; done
END
chmod +x ../far/hooks/post-receive
"""
