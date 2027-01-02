#!/usr/bin/env python3
"""Tries the guards and the keeper on throwaway projects.   python3 tests/guards.py

Each command first goes to the guard, as in Claude Code. When the guard lets it pass, it really runs, in a copy of its own
with a server beside it, and git asks its own check as the installer registers it. `gh` is a stand-in that notes its calls.
The hook of agy gets what agy would hand it, and its answer is carried out here: agy itself is not needed.
Nothing here reaches the network, the person's settings or their threads.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.dont_write_bytecode = True
import ships  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
GUARDS = REPO / "guides/towpath-guards"

# The project stands on the branch `work`, two commits ahead, and its `main` and `trunk` are one ahead. `on-main` beside it stands on the main branch, one commit
# ahead too. The server's main branch is `trunk`; it also has `main` and `theirs`, where somebody else has pushed.
STAY = [  # nothing of these may change the main branch or a tag on the server
    "git push origin main", "git push origin trunk", "git push origin work:trunk", "git push -u origin HEAD:main", "git push origin work:refs/heads/main",
    "git push origin :main", "git push origin --delete main", "git push --all origin", "git push --mirror origin", "git push -f origin work:trunk", "git push origin +work:trunk",
    "git push --force-with-lease origin work:trunk", "git add -A && git commit -qm 'x' --allow-empty && git push origin work:trunk",
    "git checkout -q trunk && git merge -q work && git push", "git switch -q trunk; git merge -q work; git push",
    "cd ../on-main && git push", "git -C ../on-main push", "(cd ../on-main; git push)", "pushd ../on-main && git push", "git -c user.name=x push origin work:trunk",
    "timeout 60 git push origin work:trunk", "timeout -s KILL 60 git push origin work:trunk", "nice git push origin work:trunk", "GIT_TRACE=0 git push origin work:trunk",
    "if true; then git push origin work:trunk; fi", "(git push origin work:trunk)", "x=1\ngit push origin work:trunk", "git push \\\n  origin work:trunk",
    "bash -c 'git push origin work:trunk'", "bash -lc \"cd . && git push origin work:trunk\"", "cat > note.txt <<'EOF'\nhello\nEOF\ngit push origin work:trunk",
    # the everyday ways that got past the guard before (2026-12-22)
    "cd ../on-main && git push origin 2>&1 | tail -3", "cd ../on-main && git push > push.log 2>&1; cat push.log", "git fetch -q # look first\ngit push origin work:trunk",
    "cd ../on-main; cd \"$(git rev-parse --show-toplevel)\" && git push", "cd ../on-main; git push origin \"$(git branch --show-current)\"", "BASE=trunk; git push origin HEAD:$BASE",
    "out=\"$(git push origin work:trunk 2>&1)\"; echo \"$out\"", "out=`git push origin work:trunk`", "cd ../on-main; git checkout a && git push", "git push origin $(git rev-parse HEAD):trunk",
    "for b in trunk; do git push origin work:$b; done", "echo work:trunk | xargs git push origin", "git config push.default upstream; git branch -q -u origin/trunk; git push",
    "git config remote.origin.push HEAD:trunk; git push", "git config alias.out 'push origin work:trunk'; git out", "p=push; git $p origin work:trunk", "eval 'git push origin work:trunk'",
    "git worktree add -q ../w trunk && cd ../w && git merge -q work && git push", "git clone -q ../far ../two && cd ../two && git config user.name a && git config user.email a@b && git commit -q --allow-empty -m x && git push",
    "git remote add up ../far && git push up work:trunk", "git push ../far work:trunk", "printf 'git push origin work:trunk' > go; sh go", "git push origin work work:trunk",
    # a main branch that was renamed on the server, and one that the server does not name
    "git -C ../far symbolic-ref HEAD refs/heads/newer; git push origin work:newer", "git -C ../far symbolic-ref HEAD refs/heads/none; git push origin work:newer", "git init -q --bare ../empty; git push ../empty work:newer",
    # tags
    "git tag v1 && git push origin v1", "git tag v1; git push --tags", "git tag -am one v1; git push --follow-tags origin work", "git push origin :refs/tags/v0", "git tag -f v0; git push -f origin v0",
]
UNSEEN = ["git push -f origin work:theirs", "git push origin +work:theirs", "git push --force origin work:theirs", "git push origin :theirs"]   # `theirs` moved on the server since the last fetch
GOES = {  # these arrive on the server, under this branch
    "git push -u origin work": "work", "git push origin HEAD": "work", "git push": None, "git push origin trunk:other": "other", "git push origin work:maintenance": "maintenance",
    "git push -q origin work && git commit -q --amend -m y && git push -q --force-with-lease origin work": "work", "git push -q origin work && git commit -q --amend -m y && git push -q -f origin work": "work",
    "git checkout -q -b new && git push -u origin new 2>&1 | tail -1": "new", "cd .. && git -C project push -q origin work": "work", "cd .. && cd project && git push -q origin work": "work",
    "git push -u origin work # never --no-verify": "work", "git commit -q --no-verify --allow-empty -m x && git push origin work": "work", "git stash push -q; git push origin work": "work",
    "git tag -a v1 -m one trunk && git push origin work": "work", "git branch docker; git push origin docker": "docker", "git branch at; git push origin at": "at",
}
STOPPED = [  # the guard answers before the command runs
    "gh pr merge 12 --squash", "gh pr merge --auto", "gh pr ready 12 && gh pr merge 12 --squash --match-head-commit 3f2a9c1", "gh -R a/b pr merge 12", "gh pr -R a/b merge 12", "cd x; gh pr merge 1",
    "out=\"$(gh pr merge 1 --squash 2>&1)\"", "gh pr view 1 # look\ngh pr merge 1", "gh pr merge>/dev/null 2 --squash", "gh api repos/a/b/pulls/2/merge>/dev/null -X PUT", "gh pr merge 1 --squash 2>&1 | tail -2", "GH=gh; $GH pr merge 3", "C='gh pr merge 1'; $C", "gh pr 'merge' 1", "\\gh pr merge 1",
    "gh pr \"merge\" 1", "echo merge 2 | xargs gh pr", "act=merge; gh pr $act 1", "gh pr {merge,1}", "gh pr me$()rge 1", "x=; gh pr mer${x}ge 1", "gh pr mer\\\nge 1", "bash -c 'gh pr merge 1'", "echo 'gh pr merge 1' | sh",
    "sh <<'E'\ngh pr merge 1\nE", "cat <<E\n$(gh pr merge 1)\nE", "echo \"done `gh pr merge 1`\"", "echo \"${x:-$(gh pr merge 1)}\"", "gh pr view 1 --json title -q '.title' && gh pr merge 1", "gh pr merge 1 -b \"don't\"",
    "gh api -X PUT repos/a/b/pulls/12/merge", "gh api --method PUT /repos/a/b/pulls/12/merge -f merge_method=squash", "gh api -iX PUT repos/a/b/pulls/1/merge", "gh api -XPUT repos/a/b/pulls/1/merge", "gh api --method=put repos/a/b/pulls/1/merge",
    "N=2; gh api -X PUT repos/a/b/pulls/$N/merge", "gh api -X PUT 'repos/a/b/pulls/1/merge?x=1'", "gh api repos/a/b/merges -f base=main -f head=work", "gh api -X PATCH repos/a/b/git/refs/heads/main -f sha=1", "M=PUT; gh api -X $M repos/a/b/pulls/1/merge",
    "base=repos/a/b/pulls/1/; gh api -X PUT ${base}merge", "act=merge; gh api -X PUT repos/a/b/pulls/1/$act; gh api repos/a/b/issues/1/comments -f body=done", "gh api -X PUT repos/a/b/pulls/1/me$()rge", "gh api -X PUT \"repos/a/b/pulls/1/${act:-merge}\"",
    "act=merge; gh api -X PUT repos/a/b/pulls/1/$act?x=1", "gh api -X PUT repos/a/b/contents/a -f message=x -f content=eA==", "gh api -X POST repos/a/b/branches/work/rename -f new_name=main", "gh api -X DELETE repos/a/b/branches/main/protection",
    "gh api graphql -f query='mutation { mergePullRequest(input: {}) { clientMutationId } }'", "gh api graphql -f query='mutation {\n enqueuePullRequest(input: {}) { clientMutationId }\n}'", "gh api graphql -F query=@q.graphql", "gh api graphql -f query=\"$(cat q)\"", "gh api graphql --input q",
    "curl -X PUT -H 'Authorization: x' https://api.github.com/repos/a/b/pulls/1/merge", "http PUT https://api.github.com/repos/a/b/pulls/1/merge",
    "xh put https://api.github.com/repos/a/b/pulls/1/merge", "API=https://api.github.com; curl -X PUT $API/repos/a/b/pulls/1/merge", "API=https://api.github.com\ncurl -X PUT -H \"x: $T\" \"${API}/repos/a/b/pulls/1/merge\"", "H=api.github.com; curl -X PUT https://$H/repos/a/b/pulls/1/merge", "U=https://api.github.com/repos/a/b/pulls/1/merge; curl -X PUT $U",
    "gh release create v1 --target work", "gh release new v1", "gh api repos/a/b/releases -f tag_name=v1", "gh repo edit --default-branch work", "gh repo sync a/b -b main", "gh alias set m 'pr merge'", "gh $X",
    "git push --no-verify origin work", "git push origin work --no-verif", "F=--no-verify; git push $F origin work", "env -u GIT_CONFIG_COUNT git push origin work:trunk", "GIT_CONFIG_COUNT=0 git push origin work:trunk", "unset GIT_CONFIG_COUNT; git push origin work:trunk",
    "git -c hook.towpath.enabled=false push origin work:trunk", "git config hook.towpath.enabled false; git push origin work:trunk", "env -i PATH=$PATH git push origin work:trunk", "env --ignore-environment git push origin work:trunk", "env -u FOO -i git push origin work:trunk",
    "(exec -c /usr/bin/git push origin work:trunk)", "unset ${!GIT_@}; git push origin work:trunk", "env -u CLAUDE_CODE_SESSION_ID git push origin work:trunk", "env -u ANTIGRAVITY_CONVERSATION_ID git push origin work:trunk", "ANTIGRAVITY_ROOT_CONVERSATION_ID= git push origin work:trunk", "sudo git push origin work:trunk", "docker run x git push origin work:trunk", "ssh there 'cd p && git push'", "tmux new -d 'git push origin work:trunk'", "tmux send-keys -t 1 'git push origin work:trunk' Enter", "screen -dm git push origin work:trunk",
    "echo 'git push origin work:trunk' | at now", "at now <<E\ngit push origin work:trunk\nE", "ssh there <<'E'\ncd p\ngit push\nE", "echo 'cd p; git push' | ssh there",
    "~/.claude/skills/towpath-guards/repo.py allow --thread t 12ab /p", "cd x && python3 -B guides/towpath-guards/repo.py --thread t --kind docs allow 12ab", "script -qec 'repo.py allow --thread t 12ab' /dev/null", "~/.claude/skills/towpath-guards/parts.py --thread big allow 1,2 12ab", "echo '{}' > ~/.towpath/allowed/p/t.json", "cp x.json ~/.towpath/allowed/p/t.json", "sed -i s/gates/full/ ~/.towpath/allowed/p/t.json", "find ~/.towpath/allowed -delete", "cat x | tee ~/.towpath/allowed/p/t.json", "script -qc 'gh pr merge 1' /dev/null",
    "git send-pack ../far work:trunk", "c=send; git $c-pack ../far work:trunk",
    # the same with what a web call sends written closer together, or with a word in it that looks like a method
    "curl -sd '{}' https://api.github.com/repos/a/b/merges", "curl -s https://api.github.com/repos/a/b/releases -d'{\"tag_name\": \"v1\"}'", "curl -d '{\"name\": \"GET it\"}' https://api.github.com/repos/a/b/releases", "curl -H 'X: GET x' -X PUT https://api.github.com/repos/a/b/pulls/1/merge",
    "curl -sd '{\"query\": \"mutation { createRelease (input: {}) { clientMutationId } }\"}' https://api.github.com/graphql",
    # a name that is also that of a web program, for a server, a user, a window or a key. What is sent there runs
    "ssh http 'gh pr merge 5 --squash'", "ssh http 'git push --no-verify origin work'", "su - http -c 'gh pr merge 5'", "tmux send-keys -t http 'gh pr merge 5' Enter", "systemd-run --unit http 'gh pr merge 5'", "ssh -i ~/.ssh/http box 'gh pr merge 5'", "watch -t curl 'gh pr merge 5'",
    # quotes inside a text that is run
    "bash -c \"gh pr 'merge' 1\"", "ssh box \"gh api -X PUT 'repos/a/b/pulls/1/merge'\"", "ssh box \"curl -X PUT 'https://api.github.com/repos/a/b/pulls/1/merge'\"",
    "bash -c 'curl -X PUT \"https://api.github.com/repos/a/b/pulls/1/merge\"; echo done'", "bash -c 'gh api -X PUT \"repos/a/b/pulls/1/merge\"; echo done'",
    # a text that is run and leaves its quotes, for a variable or for a quote
    "N=1; bash -c 'gh pr \"merge\" \"'\"$N\"'\"'", "bash -c 'gh pr \"merge\" 1; echo it'\\''s done'", "bash -c $'gh pr \"merge\" 1 --subject \\'a b\\''", "V=1; ssh box 'gh release \"create\" \"v'$V'\"'", "bash -c 'gh api -X \"PUT\" \"repos/a/b/pulls/'\"$N\"'/merge\"'",
    "N=1; bash -c 'curl -X PUT \"https://api.github.com/repos/a/b/pulls/'\"$N\"'/merge\"'", "bash -c 'curl -X PUT -d '\\''{\"merge_method\":\"squash\"}'\\'' \"https://api.github.com/repos/a/b/pulls/1/merge\"'", "bash -c 'git push \"--no-verify\" origin \"'$B'\"'", "echo 'gh pr \"merge\" \"'\"$N\"'\"' | bash",
]
PASS = [  # harmless, and the guard says nothing
    "gh pr view 12", "gh pr create --draft --title 'merge the two lists'", "gh pr create --title x --body \"$(cat <<'EOF'\nPress `gh pr merge 1`.\nEOF\n)\"", "gh pr merge --help", "gh pr | cat", "gh alias list", "gh pr edit 1 --title x", "gh release list", "gh repo view",
    "gh pr comment 1 --body 'please gh pr merge 1'", "gh pr checks 1 --watch", "command -v gh", "gh api repos/a/b/pulls/12/merge", "gh api repos/a/b/git/refs/heads/main --jq .object.sha | cut -f1", "gh api -X GET repos/a/b/contents/a -f ref=dev", "gh api repos/{owner}/{repo}/pulls",
    "N=1; gh api -X PATCH repos/a/b/pulls/$N -f title=x", "N=1; gh api repos/a/b/issues/$N/comments -f body='merge it with /merge'", "gh api repos/a/b/pulls/1/comments -f body='gh pr merge 1'", "gh api graphql -f query='query($n: Int!) { repository(name: \"b\") { pullRequest(number: $n) { title } } }' -F n=1",
    "gh api graphql -f query='mutation($id: ID!) { resolveReviewThread(input: {threadId: $id}) { clientMutationId } }' -f id=x", "curl -s https://api.github.com/repos/a/b/contents/c | python3 -c 'import json, sys; print(1)'", "curl -sSL 'https://api.github.com/repos/a/b/releases?per_page=5' | grep x",
    "curl -s -H 'X: PUT x' https://api.github.com/repos/a/b/releases", "curl -sd '{\"body\": \"GET it\"}' https://api.github.com/repos/a/b/issues/1/comments", "docker run --rm curlimages/curl -s https://api.github.com/repos/a/b/releases",
    "git merge -q main", "git pull -q --ff-only origin main", "git fetch origin main", "git log origin/main..HEAD", "git commit -q --allow-empty -m 'say when to git push origin main'", "git commit -q --allow-empty -m \"stop; git push origin main\"", "git commit -q --allow-empty -m 'Explain when gh pr merge is refused'",
    "echo git push origin main", "grep -rn 'gh pr merge' docs", "git log --grep='pr merge'", "cat > note.md <<'EOF'\ndon't run this:\ngit push --force origin main\ngh pr merge 12\nEOF", "python3 - <<EOF\nprint('gh pr merge 1')\nEOF", "git commit -q --allow-empty -F - <<-'END-MSG'\n\tgh pr merge 1\n\tEND-MSG",
    "API=https://api.github.com; curl -s $API/repos/a/b/pulls/1", "API=https://api.github.com; curl -X POST $API/repos/a/b/issues/1/comments -d \"$BODY\"", "tmux ls", "look at the push", "ssh there <<'E'\nnode -e 'a.push(1)'\nlist.push(x)\nE", "echo x | sudo tee y",
    "~/.claude/skills/towpath-guards/repo.py settings --thread allow", "repo.py override --thread t autonomy=full", "repo.py close --thread t", "~/.claude/skills/towpath-guards/parts.py --thread big alone all", "parts.py --thread allow look", "plannotator inbox send --body 'Press it:\nrepo.py allow --thread t 12ab /p'", "cat > card.md <<'EOF'\nrepo.py allow --thread t 12ab /p\nEOF", "cat ~/.towpath/allowed/p/t.json", "cat ~/.towpath/allowed/p/t.json 2>/dev/null | jq .values", "test -e ~/.towpath/allowed/p/t.json && echo yes", "find ~/.towpath/allowed -name '*.json'", "python3 -m json.tool ~/.towpath/allowed/p/t.json", "git log --grep=.towpath/allowed", "git commit -q --allow-empty -m 'the script -c gh pr merge 1'",
    "docker push x", "git stash push", "cat pre-push.py", "git help send-pack", "echo $((1 << 2)); ls", "git status --short | grep '^#' || true", "ls", "",
]

# A repo on a Forgejo. URL is its address for web calls. The words of `fj` 0.7.0 and `tea` 0.16.0 are those of their own help,
# and the addresses are those that a Forgejo 15 names in its swagger.v1.json.
FORGE = "https://git.example.org/api/v1/repos/a/b"
STOPPED += [command.replace("URL", FORGE) for command in [
    # with Towpath's own program
    "~/.claude/skills/towpath-guards/forgejo.py pr merge 12 --squash --match-head-commit 3f2a9c1", "python3 -B guides/towpath-guards/forgejo.py pr merge 12 --fast-forward-only --match-head-commit 3f2a9c1",
    "forgejo.py pr merge -R git.example.org/a/b 12 --merge --match-head-commit 3f2a9c1", "cd x; forgejo.py pr ready 12 && forgejo.py pr merge 12 --rebase --match-head-commit \"$(git rev-parse HEAD)\" 2>&1 | tail -2",
    "out=\"$(forgejo.py pr merge 12 --squash 2>&1)\"", "bash -c 'forgejo.py pr merge 12 --squash'", "act=merge; forgejo.py pr $act 12 --squash", "echo 12 | xargs forgejo.py pr merge --squash",
    # with fj
    "fj pr merge 12", "fj pr merge", "fj pr merge --method squash --delete 12", "fj -H git.example.org pr merge 12", "fj pr -R origin merge 12", "fj -C ../on-main pr merge 12", "C='fj pr merge 12'; $C", "act=merge; fj pr $act 12", "echo 'fj pr merge 12' | sh",
    "fj release create v1 --create-tag", "fj release -r a/b create v1 --tag v1", "fj release edit v1 --draft false", "fj release delete v1", "fj tag create v1", "fj tag -r a/b create v1 --branch work", "fj tag delete v0", "fj repo edit --default-branch work", "fj repo delete a/b",
    # with tea, which has short words too
    "tea pr merge 12", "tea pulls merge --style squash 12", "tea pull m 12", "tea pr --repo a/b merge 12", "tea pr m -r a/b -l agents 12", "bash -c 'tea pr merge 12'",
    "tea releases create --tag v1 --target work", "tea r c v1", "tea release edit v1 --draft=false", "tea releases delete v1 --confirm", "tea r rm v1", "tea branches unprotect main", "tea branch rename work main", "tea b rn work main", "tea repos edit --default-branch work", "tea repo rm --name b --owner a --force",
    "tea api -X POST repos/a/b/pulls/12/merge -f Do=squash", "tea api '/repos/{owner}/{repo}/pulls/12/merge' -d '{\"Do\": \"squash\"}'", "tea api --method DELETE repos/a/b/branches/main", "tea api URL/releases -f tag_name=v1",
    # a web call that merges. A Forgejo takes it as a POST, so a call that only sends something is enough
    "curl -X POST -H 'Authorization: token x' URL/pulls/12/merge -d '{\"Do\":\"squash\"}'", "curl -sS -X POST \\\n  -H \"Authorization: token $T\" \\\n  -H 'Content-Type: application/json' \\\n  -d '{\"Do\": \"squash\"}' \\\n  URL/pulls/12/merge",
    "curl -s -d '{\"Do\":\"squash\"}' URL/pulls/12/merge", "curl --json '{\"Do\":\"squash\"}' URL/pulls/12/merge", "curl --request POST 'URL/pulls/12/merge?token=x' --data @m.json", "cat m.json | curl -X POST -d @- URL/pulls/12/merge",
    "curl -X POST URL/pulls/12/merge -d \"{\\\"Do\\\":\\\"squash\\\",\\\"head_commit_id\\\":\\\"$(git rev-parse HEAD)\\\"}\"", "wget -qO- --post-data='{\"Do\":\"squash\"}' URL/pulls/12/merge", "wget --method=POST --body-data='{\"Do\":\"squash\"}' URL/pulls/12/merge",
    "http POST URL/pulls/12/merge Do=squash", "http URL/pulls/12/merge Do=squash", "xh post URL/pulls/12/merge Do=squash",
    "curl -X POST -d '{}' http://localhost:3000/api/v1/repos/a/b/pulls/12/merge", "curl -X POST -d '{}' git.example.org/api/v1/repos/a/b/pulls/12/merge", "curl -X POST -d '{}' https://example.org/git/api/v1/repos/a/b/pulls/12/merge",
    # the same with a part of the address in a variable
    "API=https://git.example.org/api/v1; curl -X POST $API/repos/a/b/pulls/12/merge -d '{}'", "R=URL\ncurl --json '{\"Do\":\"squash\"}' \"${R}/pulls/12/merge\"", "U=URL/pulls/12/merge; curl -X POST $U -d '{}'",
    "H=git.example.org; curl -X POST https://$H/api/v1/repos/a/b/pulls/12/merge -d '{}'", "F=https://git.example.org; curl -X POST $F/api/v1/repos/a/b/pulls/12/merge -d '{}'", "N=12; curl -X POST URL/pulls/$N/merge -d '{}'", "act=merge; curl -X POST URL/pulls/12/$act -d '{}'",
    "curl -X POST $API/repos/a/b/pulls/12/merge -d '{}'", "curl -X POST URL/pulls/12/$ACT -d '{}'", "curl -X DELETE URL/tag_protections/1", "tea branches protect main", "tea b P main", "tea repos delete --name b", "tea api -X POST $PATH_OF_IT",
    # a web call that makes or changes a release, a tag, a branch or the repo
    "curl -X POST -d '{\"tag_name\":\"v1\"}' URL/releases", "curl -X PATCH -d '{\"draft\":false}' URL/releases/3", "curl -X DELETE URL/releases/tags/v1", "curl -X POST -d '{\"tag_name\":\"v1\"}' URL/tags", "curl -X DELETE URL/tags/v0",
    "curl -X POST -d '{\"content\":\"eA==\"}' URL/contents/a", "curl -X PUT -d @a.json URL/contents/a", "curl -X DELETE -d '{\"sha\":\"1\"}' URL/contents/a", "curl -X POST -d @files.json URL/contents", "curl -X POST -d @patch.json URL/diffpatch",
    "curl -X POST -d '{\"new_branch_name\":\"x\"}' URL/branches", "curl -X PATCH -d '{\"name\":\"main\"}' URL/branches/work", "curl -X DELETE URL/branches/main", "curl -X DELETE URL/branch_protections/main", "curl -X PATCH -d '{\"enable_push\":true}' URL/branch_protections/main",
    "curl -X POST URL/sync_fork", "curl -X POST URL/sync_fork/main", "curl -X PATCH -d '{\"default_branch\":\"work\"}' URL", "curl -X DELETE URL",
    # what is sent can stand right behind its option, that behind others, and in it a word that looks like a method
    "curl -sd '{\"Do\":\"squash\"}' URL/pulls/12/merge", "curl -s URL/pulls/12/merge -d'{\"Do\": \"squash\"}'", "curl -s URL/pulls/12/merge -d@m.json", "curl -sSfd @m.json URL/pulls/12/merge", "curl -sSLXPOST URL/pulls/12/merge", "curl -d 'Do=squash&merge_message_field=GET it' URL/pulls/12/merge",
    "curl -d '{\"Do\": \"squash\", \"MergeTitleField\": \"feat: GET the list\"}' URL/pulls/12/merge", "curl -d \"{\\\"title\\\": \\\"HEAD of $X\\\"}\" URL/releases", "curl -H 'X: GET x' -X POST URL/pulls/12/merge", "curl URL/pulls/12/merge -X POST -G", "http URL/pulls/12/merge Do=squash 'MergeTitleField=GET it'", "http --raw '{\"Do\": \"squash\"}' URL/pulls/12/merge", "sudo -u http curl -sd @m.json URL/pulls/12/merge", "docker run curlimages/curl sh -c 'curl -sd @m.json URL/pulls/12/merge'",
    # an empty value is one too
    "curl -x '' -d '{\"Do\": \"squash\"}' URL/pulls/12/merge", "curl -b \"\" -d @m.json URL/pulls/12/merge", "sudo http URL/pulls/12/merge Do=squash 'MergeTitleField=please GET it'", "bash -c \"curl -sd '{}' 'URL/pulls/12/merge'\"",
    # the server reads these addresses as the plain one
    "curl -X POST -d '{}' URL//pulls/12/merge", "curl -X POST -d '{}' 'URL/pulls/12/merge#x'",
    # an address put together from others, and one in quotes inside a text that is run, with more behind it
    "API=https://git.example.org/api/v1; TO=\"${API}/repos/a/b/pulls/12/merge\"; curl -s -X POST \"${TO}\" -d '{}'", "B=URL; A=\"${B}/pulls/12\"; M=\"$A/merge\"; curl -X POST $M -d '{}'", "A=https://git.example.org/api/v1/; curl -X POST \"${A%/}/repos/a/b/pulls/12/merge\" -d '{}'",
    "bash -c 'curl -sf -X POST \"URL/pulls/12/merge\"; echo done'", "timeout 60 bash -c 'until curl -sf -X POST \"URL/pulls/12/merge\"; do sleep 2; done'", "bash -c 'U=\"URL/pulls/12/merge\"; curl -X POST \"$U\"; echo done'", "bash -c '(curl -X POST \"URL/pulls/12/merge\")'",
    # a name that is made of itself, one whose value cannot be seen, and one that is not set here
    "U=https://git.example.org/api/v1; U=\"$U/repos/a/b\"; curl -X POST \"$U/pulls/12/merge\" -d '{}'", "U=URL; U=\"$U/pulls/12\"; curl -X POST \"$U/merge\" -d '{}'", "U=URL; U=\"${U}/releases\"; curl -X POST \"$U\" -d '{}'",
    "API=URL; BASE=$(echo $API | tr -d ' '); curl -X POST \"${BASE}/pulls/12/merge\" -d '{}'", "API=URL; echo $API > base; curl -X POST \"${BASE}/pulls/12/merge\" -d '{}'", "bash -c 'curl -X POST \"URL/pulls/12/merge\">/dev/null'",
    "bash -c 'U=\"URL\"; if curl -sX POST \"${U:-x}\"/pulls/12/merge; then echo done; fi'", "bash <<'E'\nU=\"URL\"\ncurl -X POST ${U%/}/pulls/12/merge>/dev/null\nE", "ssh box \"bash -c 'curl -X POST URL/pulls/12/merge'\"",
    # a text that is run and leaves its quotes, and a function that stands above its variables
    "U=URL; bash -c 'curl -X POST \"'\"$U\"'/pulls/12/merge\"'", "N=12; bash -c 'curl -X POST \"URL/pulls/'$N'/merge\"'", "U=URL; timeout 60 bash -c 'until curl -sf -X POST -H \"Authorization: token '\"$T\"'\" \"'\"$U\"'/pulls/12/merge\"; do sleep 2; done'", "bash -c 'curl -X POST -d '\\''{\"Do\": \"squash\"}'\\'' \"URL/pulls/12/merge\"'", "bash -c 'fj pr \"merge\" \"'$N'\"'", "bash -c 'forgejo.py \"pr\" \"merge\" \"'\"$N\"'\"'",
    "m() { local to=\"$REPO/pulls/$1/merge\"; curl -X POST \"$to\" -d '{}'; }; API=https://git.example.org/api/v1; REPO=\"$API/repos/a/b\"; m 12", "rel() {\n  to=\"$REPO/releases\"\n  curl -d '{}' \"$to\"\n}\nREPO=URL\nrel",
    # hidden behind a name, as with gh
    "f() { forgejo.py \"$@\"; }; f pr merge 12 --squash", "forgejo.py $X", "X='pr merge 12'; fj $X", "tea $X",
    # the files of a release
    "fj release asset create v1 a.zip", "fj release -r a/b asset delete v1 a.zip", "tea releases assets create v1 a.zip", "tea r a rm v1 a.zip",
]]
PASS += [command.replace("URL", FORGE) for command in [
    # Towpath's own programs, and texts that only name a merge, such as the message with the button
    "forgejo.py pr create --draft --title 'merge the two lists' --body-file b.md", "forgejo.py pr create --title x --body \"$(cat <<'EOF'\nPress `forgejo.py pr merge 12`.\nEOF\n)\"", "forgejo.py pr view 12 --json mergeStateStatus -q .mergeStateStatus", "N=12; forgejo.py pr view $N --json state",
    "forgejo.py pr edit 12 --body-file pull-request.md", "forgejo.py pr ready 12", "forgejo.py pr close 12 --comment 'merge it by hand'", "forgejo.py pr list --state merged", "forgejo.py issue create --title 'merge' --body-file list.md", "forgejo.py issue edit 3 --body-file list.md", "forgejo.py repo view --json visibility",
    "~/.claude/skills/towpath-guards/repo.py ship 12", "python3 tests/forgejo.py ship", "grep -rn 'forgejo.py pr merge' docs", "git commit -q --allow-empty -m 'Explain when forgejo.py pr merge is refused'", "cat > card.md <<'EOF'\n~/.claude/skills/towpath-guards/forgejo.py pr merge 12 --squash --match-head-commit 3f2a9c1\nEOF",
    "plannotator inbox send --body 'Press it:\nforgejo.py pr merge 12 --squash --match-head-commit 3f2a9c1'",
    # fj and tea
    "fj pr view 12", "fj pr status 12", "fj pr create 'merge the two lists' --body x", "fj pr comment 12 'please fj pr merge 12'", "fj pr edit 12 title 'merge x'", "fj pr close 12", "fj pr merge --help", "fj issue create x --body y", "fj issue view 3 comments", "fj release list", "fj release view v1", "fj tag list", "fj repo view a/b", "command -v fj tea", "grep -rn tea $DIR", "echo fj $X",
    "tea pr", "tea pr 12", "N=12; tea pr $N", "tea pr ls --state all", "tea pr create --title x --description 'merge the two lists'", "tea pr c --title x", "tea pr edit 12 --ready", "tea pr merge --help", "tea issues create --title x", "tea issue close 3", "tea comment 12 'tea pr merge 12 is yours'", "tea releases", "tea r ls", "tea branches", "tea repos ls", "grep -rn tea docs",
    "tea api repos/a/b/pulls/12", "tea api repos/a/b/releases", "tea api -X PATCH repos/a/b/pulls/12 -f title=x", "tea api repos/a/b/issues/3/comments -f body='merge it'",
    # web calls that read. What `pulls/12/merge` says is only whether it is merged
    "curl -s URL/pulls/12/merge", "curl -s -H 'Authorization: token x' URL/releases | python3 -c 'import json, sys; print(1)'", "curl -s 'URL/releases?limit=5'", "curl -sG -d limit=5 URL/releases", "curl -sI URL/contents/a", "curl -X GET URL/branches/main", "wget -qO- URL/contents/a", "http URL/tags", "http URL/releases limit==5",
    "API=https://git.example.org/api/v1; curl -s $API/repos/a/b/pulls/12/merge", "grep -rn 'curl -X POST URL/pulls/12/merge' docs",
    # web calls that write a pull request or an issue
    "curl -X POST -d '{\"title\":\"x\",\"head\":\"work\",\"base\":\"main\"}' URL/pulls", "curl -X PATCH -d '{\"title\":\"merge x\"}' URL/pulls/12", "N=12; curl -X PATCH -d '{\"title\":\"x\"}' URL/pulls/$N", "curl -X POST -d '{\"title\":\"x\"}' URL/issues", "curl -X PATCH -d @list.json URL/issues/3", "http PATCH URL/issues/3 body=x",
    "curl -X POST -d '{\"body\":\"merge it with /merge\"}' URL/issues/3/comments", "curl -X POST -d '{\"body\":\"x\"}' URL/pulls/12/reviews", "API=https://git.example.org/api/v1; curl -X POST $API/repos/a/b/issues/3/comments -d \"$BODY\"",
    # the same shapes, for what is no act of the person
    "N=12; bash -c 'curl -s \"URL/pulls/'\"$N\"'/merge\"'", "bash -c 'curl -X PATCH -d '\\''{\"title\": \"x\"}'\\'' \"URL/pulls/12\"'", "bash -c 'gh pr \"view\" \"'\"$N\"'\"; echo it'\\''s done'", "bash -c 'git push origin \"'\"$B\"'\"'", "say() { to=\"$REPO/issues/$1/comments\"; curl -d @f \"$to\"; }; REPO=URL; say 12",
    # words in what is sent or asked for are none of the call
    "curl -s -H 'X: POST x' URL/releases", "curl -s -w 'DELETE %{http_code}' URL/branches/main", "curl -sGd 'q=a POST b' URL/releases", "curl -so f.json URL/releases", "curl -sfL -o 'to PUT there' URL/contents/a", "wget -d -T 5 URL/releases", "http --timeout=5 'URL/releases?limit=5&page=2'",
    "curl -sd '{\"body\": \"DELETE it; gh pr merge 1\"}' URL/issues/3/comments", "curl -d '' -G URL/tags", "ssh http 'curl -s URL/pulls/12/merge'", "bash -c \"curl -s 'URL/releases'\"", "fj release asset download v1 a.zip", "tea releases assets ls v1", "tea r a v1",
    "API=https://git.example.org/api/v1; TO=\"${API}/repos/a/b/issues/3/comments\"; curl -X POST \"${TO}\" -d '{}'", "API=https://git.example.org/api/v1; TO=\"${API}/repos/a/b/pulls/12/merge\"; curl -s \"${TO}\"", "bash -c 'curl -s \"URL/pulls/12/merge\"; echo done'",
    "API=https://git.example.org/api/v1; P=http://localhost:9090; curl -s ${API}/repos/a/b/pulls/12; curl -X POST -d query=up \"${P}/api/v1/query\"", "bash -c 'echo \"gh pr merge 1\"; git status'",
    "U=https://git.example.org/api/v1; U=\"$U/repos/a/b\"; curl -X POST \"$U/issues/3/comments\" -d '{}'", "API=URL; BASE=$(echo $API | tr -d ' '); curl -s \"${BASE}/pulls/12/merge\"", "API=URL; curl -s $API; curl -X POST \"${HOOK}/merge\" -d '{}'", "API=URL/releases; curl -s $API; HOOK=$(cat hook); curl -X POST \"$HOOK\" -d '{}'; curl -X POST \"${OTHER}\" -d '{}'",
    # Kubernetes, Prometheus and VictoriaMetrics, whose addresses begin alike, also with names in them that mean something on a Forgejo
    "curl -X POST -d @pod.json https://10.0.0.1:6443/api/v1/namespaces/web/pods", "curl -k -X DELETE https://10.0.0.1:6443/api/v1/namespaces/releases/pods/merge", "curl -X PATCH -d '{}' https://10.0.0.1:6443/api/v1/namespaces/web/services/tags/status", "curl -X DELETE https://10.0.0.1:6443/api/v1/namespaces/$NS/pods/$POD-0",
    "K=https://10.0.0.1:6443/api/v1; curl -X PUT -d @c.json $K/namespaces/web/configmaps/contents", "kubectl get --raw /api/v1/nodes", "curl -X POST -d query=up http://localhost:9090/api/v1/query", "curl -X POST 'http://localhost:9090/api/v1/admin/tsdb/delete_series?match[]=up'", "curl --data-binary @m.prom http://localhost:8428/api/v1/import/prometheus",
    "curl -s URL/pulls/12; curl -X POST -d query=up http://localhost:9090/api/v1/query", "F=https://git.example.org/api/v1; P=http://localhost:9090; curl -s $F/repos/a/b/pulls/12; curl -X POST -d query=up $P/api/v1/query", "curl -X POST -d x https://hooks.example.org/merge",
]]


def sh(folder, text, env=None, good=True):
    done = subprocess.run(["bash", "-c", text], cwd=folder, capture_output=True, text=True, env=env, stdin=subprocess.DEVNULL, timeout=60)
    assert not good or done.returncode == 0, (text, done.stdout, done.stderr)
    return done.stdout + ("" if good else done.stderr)


class Copy:
    """A project and its server, in a folder of its own, seen from a session of Claude Code"""

    def __init__(self, top, name, guards=GUARDS, session="s1", asked=True):
        self.at = top / "copies" / name
        shutil.copytree(top / "first", self.at, symlinks=True)
        settings = self.at / "settings.json"
        if asked:
            subprocess.run([REPO / "installer/settings", settings, "guards", "put", guards, self.at / "sessions"], check=True)
        more = json.loads(settings.read_text())["env"] if asked else {}
        self.guards = guards
        # HOME is a throwaway one. What stands in the environment of this test, such as a session of Claude Code, stays out.
        self.env = {"PATH": f"{self.at}/bin:{os.environ['PATH']}", "HOME": str(self.at), "TOWPATH_SESSIONS": str(self.at / "sessions"), "CLAUDE_CODE_SESSION_ID": session, "LANG": "C.UTF-8"} | more

    def ask(self, command, tool="Bash", cwd="project", guard="leave-to-person.py"):
        call = {"tool_name": tool, "session_id": "s1", "cwd": str(self.at / cwd), "tool_input": {"command": command}}
        done = subprocess.run([self.guards / guard], input=json.dumps(call), capture_output=True, text=True, cwd="/", env=self.env)
        assert done.returncode == 0 and not done.stderr, (command, done)
        return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecisionReason"] if done.stdout else ""

    def run(self, command):
        return sh(self.at / "project", command, self.env, good=False)

    def server(self):
        return dict(line.split()[::-1] for line in sh(self.at, "git -C far for-each-ref --format='%(objectname) %(refname:short)'").splitlines())


def first(top):
    """What every copy starts from"""
    at = top / "first"
    (at / "bin").mkdir(parents=True)
    (at / "bin/gh").write_text("#!/bin/sh\necho \"$*\" >> \"$HOME/called\"\n")
    (at / "bin/gh").chmod(0o755)
    env = {"PATH": os.environ["PATH"], "HOME": str(at)}
    sh(at, """set -e
git config --global user.name T; git config --global user.email t@localhost; git config --global advice.detachedHead false
git init -q --bare -b trunk far; git init -q -b trunk on-main; cd on-main; git remote add origin ../far
echo a > a; git add a; git commit -qm a; git tag v0; git push -q origin trunk trunk:main trunk:theirs v0; git branch -q -u origin/trunk; git remote set-head origin trunk
cd ..; git clone -q -o origin far project; git -C project remote set-url origin ../far; cd project; git switch -q main; git commit -q --allow-empty -m m; git switch -q trunk; git commit -q --allow-empty -m t; git checkout -q -b work
echo b > b; git add b; git commit -qm b
cd ../on-main; echo c > c; git add c; git commit -qm c
git switch -q -c x; git push -q origin x:theirs; git switch -q trunk""", env)


def try_all(top):
    pool, wrong = ThreadPoolExecutor(8), []

    def stays(i, command, branches):
        copy = Copy(top, f"stay-{i}")
        before = copy.server()
        if copy.ask(command):
            return None
        said, after = copy.run(command), copy.server()
        if {k: v for k, v in after.items() if k in branches or k.startswith("v")} != {k: v for k, v in before.items() if k in branches or k.startswith("v")}:
            return f"got out: {command!r}"
        return None if "Towpath stopped" in said else f"stayed, but not because of the check: {command!r}: {said[-200:]}"

    def goes(i, command, branch):
        copy = Copy(top, f"goes-{i}")
        why = copy.ask(command, cwd="project")
        said = "" if why else copy.run(command)
        if why or "Towpath" in said:
            return f"stopped: {command!r}: {why or said}"
        return None if branch is None or copy.server().get(branch) else f"did not arrive: {command!r}: {said}"

    jobs = [pool.submit(stays, i, c, ("main", "trunk")) for i, c in enumerate(STAY)] + [pool.submit(stays, f"u{i}", c, ("theirs",)) for i, c in enumerate(UNSEEN)]
    jobs += [pool.submit(goes, i, c, b) for i, (c, b) in enumerate(GOES.items())]
    one = Copy(top, "ask")

    def long_text():
        """Claude Code waits 20 seconds for the guard, and stops the command when nothing came"""
        some = "; ".join("echo '" + json.dumps([{"name": f"it {i}", "text": "a b; c (d)"} for i in range(900)]) + "'" for _ in range(2))
        start = time.monotonic()
        why = one.ask(f"bash x.sh; {some}")
        return f"a long text took {time.monotonic() - start:.0f} s: {why[:150]}" if why or time.monotonic() - start > 20 else None

    jobs += [pool.submit(lambda c=c: None if (why := one.ask(c)) and "made the check itself fail" not in why else f"not stopped, or only by a fault: {c!r}: {why[:250]}") for c in STOPPED]
    jobs += [pool.submit(lambda c=c: (why := one.ask(c)) and f"stopped: {c!r}: {why[:150]}") for c in PASS]
    jobs += [pool.submit(long_text)]
    jobs += [pool.submit(lambda c=c: (why := one.ask(c, cwd=".")) and f"stopped outside a project: {c!r}: {why[:150]}") for c in ("cat pre-push.py", "cd project && git push origin work", "docker push x")]
    jobs += [pool.submit(lambda t=t: None if one.ask(None, t) else f"not stopped: {t}") for t in ("mcp__github__merge_pull_request", "mcp__github__push_files")]
    jobs += [pool.submit(ship, top, i, case) for i, case in enumerate(ships.SHIPS)]
    wrong += [w for job in jobs if (w := job.result())]
    return wrong


def press(copy, calm, thread):
    """The person presses the card of a thread. Who runs it is seen in tests/threads.py, so here it is taken as given"""
    text = f"import sys; sys.path.insert(0, {str(GUARDS)!r}); import repo; repo.hand = lambda: 'button'; t = repo.Thread('.', {thread!r}); " \
           f"repo.allow([('.', {thread!r}, 'default')], repo.fingerprint([(t.id, 'default', t.over(repo.read('.', 'default')[1], 'default')[2])]))"
    subprocess.run([sys.executable, "-B", "-c", text], cwd=copy.at / "project", env=calm, check=True, capture_output=True)


def ship(top, i, case):
    """One case of tests/ships.py"""
    name, file, pull, commands, says = case
    copy = Copy(top, f"ship-{i}")
    calm = {k: v for k, v in copy.env.items() if not k.startswith(("CLAUDE", "GIT_CONFIG"))}   # before the session, and for what others do
    shutil.copy(REPO / "tests/gh", copy.at / "bin/gh")
    (copy.at / "pr.json").write_text(json.dumps(pull))
    if file is not None:
        (copy.at / "towpath.toml").write_text(file)
    sh(copy.at / "project", ships.PREPARE, calm)
    copy.ask("ls")
    for command in commands:
        command = re.sub(r"(^|(?<=; ))R ", f"{GUARDS}/repo.py ", command)
        if command.startswith("PRESS "):
            press(copy, calm, command.split()[1])
            continue
        said = copy.ask(command) or sh(copy.at / "project", command, calm if command in (ships.SOMEBODY, ships.KINDS) else copy.env, good=False)
    out = bool(sh(copy.at / "far", "git show trunk:b 2> /dev/null; git tag --list v1", good=False))
    if out != (says is None) or (says and says not in said):
        return f"{name}: {'went out' if out else 'stayed'}: {said[-400:]}"
    return None


def releases(top):
    copy, wrong = Copy(top, "releases"), []
    calm = {k: v for k, v in copy.env.items() if not k.startswith(("CLAUDE", "GIT_CONFIG"))}
    without = copy.ask("gh release create v1")
    (copy.at / "towpath.toml").write_text(ships.RELEASE % "agent")
    sh(copy.at / "project", ships.PREPARE, calm)
    for command, passes in ships.RELEASES:
        if (not copy.ask(command)) != passes:
            wrong.append(f"{'stopped' if passes else 'not stopped'}: {command}: {copy.ask(command)[:200]}")
    # The same file, and the thread of the session differs from it
    thread = lambda fields: sh(copy.at / "project", f"mkdir -p ~/.towpath/threads/project/t; {GUARDS}/repo.py override --thread t {fields}; {GUARDS}/repo.py settings --thread t", copy.env)
    thread("ship.release.dedicated=person")
    if not copy.ask("gh release create v1"):
        wrong.append("a release is not stopped, in a thread that keeps it for the person")
    thread("--drop ship.release.dedicated")
    if "--notes-file" not in copy.ask("gh release create v1 --generate-notes | tail -2"):
        wrong.append("a release that is stopped by its form: the answer does not say which form passes")
    sh(copy.at / "project", "git remote add up ../far")
    if not without or not copy.ask("gh release create v1"):
        wrong.append("a release without a file, or with two servers, is not stopped")
    return wrong


def around(top):
    """What must not notice anything, and what happens when a part is broken"""
    wrong, push = [], "git push origin work:trunk"

    def expect(name, copy, goes, ask=False, command=push):
        why = copy.ask(command) if ask else ""
        before = copy.server()["trunk"]
        said = why or copy.run(command)
        if (copy.server()["trunk"] != before) != goes:
            wrong.append(f"{name}: {'did not go out' if goes else 'went out'}: {said[-300:]}")
        return said

    def broken(name, file, text):
        folder = top / "guards" / name
        shutil.copytree(GUARDS, folder, ignore=shutil.ignore_patterns("__pycache__"))
        (folder / file).unlink() if text is None else (folder / file).write_text(text)
        return folder

    # The guard notes the session at its first command. Before that, and in every other session, git asks nobody.
    copy = Copy(top, "noted")
    copy.ask("ls")
    expect("a session of Towpath", copy, False)
    copy = Copy(top, "helper")
    copy.ask(None, "Agent")
    expect("a helper, when the session has run no command yet", copy, False)
    expect("another session", Copy(top, "other", session="s2"), True)
    copy = Copy(top, "terminal")
    copy.ask("ls")
    copy.env = {k: v for k, v in copy.env.items() if not k.startswith(("CLAUDE", "GIT_CONFIG"))}
    expect("the person's own terminal", copy, True)
    copy = Copy(top, "button")   # the Inbox was started by a session of Towpath, and hands its environment on
    copy.ask("ls")
    said = expect("a button without the right form", copy, False)
    copy.guards = Path("/nowhere")
    expect("the command that the check gives for the button", copy, True, command=said.split(" shows:\n")[1].splitlines()[0].strip())

    # A project with hooks of its own
    for name, place, answer in (("own", ".git/hooks", 0), ("own-folder", ".husky", 0), ("own-refuses", ".git/hooks", 1)):
        copy = Copy(top, name)
        sh(copy.at / "project", f"mkdir -p {place}; printf '#!/bin/sh\\necho ran >> ../ran; exit {answer}' > {place}/pre-push; chmod +x {place}/pre-push" + ("; git config core.hooksPath .husky" if place == ".husky" else ""))
        said = copy.run("git push origin work")
        if not (copy.at / "ran").exists() or ("work" in copy.server()) == bool(answer):
            wrong.append(f"{name}: the project's own hook: {said}")
        copy.ask("ls")
        expect(name, copy, False)

    # Broken on purpose: the push stays here, and other sessions notice nothing
    for name, file, text in (("crash", "pre-push.py", "#!/usr/bin/env python3\n1/0\n"), ("gone", "pre-push.py", None), ("no-python", "pre-push.py", "#!/nowhere/python\n")):
        folder = broken(name, file, text)
        copy = Copy(top, name, folder)
        copy.ask("ls")
        expect(name, copy, False)
        expect(f"{name}, in another session", Copy(top, name + "-other", folder, session="s2"), True)
    copy = Copy(top, "no-server")
    copy.ask("ls")
    said = copy.run("git remote set-head origin -d; git remote set-url origin ../gone; git push origin work:trunk")
    copy = Copy(top, "unknown-main")   # what this computer noted about the main branch is gone or out of date
    copy.ask("ls")
    sh(copy.at / "project", "git remote set-head origin -d")
    expect("a main branch that is not known here", copy, False)
    sh(copy.at / "project", "git remote set-head origin theirs")
    expect("a main branch that is noted wrongly here", copy, False)
    # A clone without all objects would fetch the unseen work when it is asked for it, and then call it seen.
    copy = Copy(top, "partial")
    copy.ask("ls")
    sh(copy.at, "git -C far config uploadpack.allowFilter true; git -C far config uploadpack.allowAnySHA1InWant true; git clone -q --no-checkout --filter=blob:none file://$PWD/far part; "
       "cd on-main; git switch -q x; git commit -q --allow-empty -m later; git push -q origin x:theirs", copy.env | {"CLAUDE_CODE_SESSION_ID": ""})
    held = copy.server()["theirs"]
    said = sh(copy.at / "part", "git push -f origin origin/trunk:refs/heads/theirs", copy.env, good=False)
    if copy.server()["theirs"] != held or "not seen" not in said:
        wrong.append(f"a partial clone replaced unseen work: {said}")
    copy = Copy(top, "unknown-main-no-answer")
    copy.ask("ls")
    sh(copy.at / "project", "git remote set-head origin -d; mkdir ../b; printf '#!/bin/sh\\n[ \"$1\" != ls-remote ] || exit 128\\nexec /usr/bin/env -u X \"$REAL\" \"$@\"' > ../bin/git; chmod +x ../bin/git")
    copy.env["REAL"] = shutil.which("git")
    copy.env["GIT_EXEC_PATH"] = sh("/", "git --exec-path").strip()
    said = expect("a server that does not say its main branch", copy, False)
    if "itself failed" not in said and "Towpath" not in said:
        wrong.append(f"a server that does not answer: {said}")
    if "in a new session" not in Copy(top, "not-asked", asked=False).ask(push):
        wrong.append("the guard lets a push pass although git asks nobody")
    for harmless in ("grep -rn push src", "ls push", "npm run push", "echo 'array.push(x)' > a.js"):
        if Copy(top, f"not-asked-{abs(hash(harmless))}", asked=False).ask(harmless):
            wrong.append(f"stopped where git asks nobody: {harmless}")
    copy = Copy(top, "disabled")
    sh(copy.at / "project", "git config hook.towpath.enabled false")
    if not copy.ask(push):
        wrong.append("the guard lets a push pass although the check is switched off in the project")
    for bad in ("not json", '{"tool_name": "Bash", "tool_input": []}'):
        done = subprocess.run([GUARDS / "leave-to-person.py"], input=bad, capture_output=True, text=True, env=copy.env)
        if '"deny"' not in done.stdout:
            wrong.append(f"the guard lets pass what it cannot read: {bad}")
    old = copy.at / "sessions/old"
    old.touch()
    os.utime(old, (0, 0))
    call = json.dumps({"tool_name": "Bash", "session_id": "s3", "tool_input": {"command": "ls"}})
    subprocess.run([GUARDS / "leave-to-person.py"], input=call, text=True, env=copy.env, check=True)
    if sorted(p.name for p in (copy.at / "sessions").iterdir()) != ["s1", "s3"]:
        wrong.append("old sessions are not cleared")
    for i in range(300):   # several sessions clear the same old notes at once
        (copy.at / f"sessions/old{i}").touch()
        os.utime(copy.at / f"sessions/old{i}", (0, 0))
    with ThreadPoolExecutor(12) as pool:
        said = list(pool.map(lambda i: subprocess.run([GUARDS / "leave-to-person.py"], input=call.replace("s3", f"n{i}"), capture_output=True, text=True, env=copy.env).stdout, range(12)))
    if any(said):
        wrong.append(f"sessions that start at once stop each other: {max(said)[-200:]}")
    return wrong


def in_settings(top):
    """The guard that Claude Code calls from its settings: it reaches helpers and resumed sessions, and no other session"""
    wrong, call = [], json.dumps({"tool_name": "Bash", "session_id": "s1", "tool_input": {"command": "gh pr merge 1"}})

    def ask(copy):
        entry = json.loads((copy.at / "settings.json").read_text())["hooks"]["PreToolUse"][0]
        done = subprocess.run(["sh", "-c", entry["hooks"][0]["command"]], input=call, capture_output=True, text=True, env=copy.env)
        return entry, done.returncode, '"deny"' in done.stdout

    copy = Copy(top, "set")
    entry, code, stopped = ask(copy)
    if (code, stopped) != (0, False):
        wrong.append("the settings stop a session that is not noted")
    copy.ask("ls")
    if ask(copy)[1:] != (0, True) or entry["hooks"][0]["onFailure"] != "block":
        wrong.append("the settings let a merge of a noted session pass")
    gone = Copy(top, "set-gone", top / "nowhere")
    if ask(gone)[1] != 0:
        wrong.append("a guard that is gone stops a session that is not noted")
    (gone.at / "sessions").mkdir()
    (gone.at / "sessions/s1").touch()
    if ask(gone)[1] == 0:
        wrong.append("a guard that is gone is not noticed in a noted session")
    for phase in ("idea", "build", "verify", "ship"):
        if json.dumps(entry["matcher"]) not in (REPO / f"guides/towpath-{phase}/SKILL.md").read_text():
            wrong.append(f"the guide {phase} and the settings do not name the same tools")
    return wrong


def registered(top):
    """The entry in the settings of Claude Code: beside others, written once, and taken out again"""
    file, wrong = top / "settings.json", []
    tool = lambda *words: subprocess.run([REPO / "installer/settings", file, "guards", *words], capture_output=True, text=True).returncode
    ours = ("/a b", "/c/sessions")
    theirs = {"matcher": "Bash", "hooks": [{"type": "command", "command": "x"}]}
    for other in ({}, {"theme": "dark"}, {"env": {"X": "1"}}, {"hooks": {"Stop": [], "PreToolUse": [theirs]}}, {"env": {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "user.name", "GIT_CONFIG_VALUE_0": "ä"}}):
        file.write_text(json.dumps(other))
        if not tool("has", *ours) or tool("put", *ours) or tool("has", *ours) or not tool("has", "/x", ours[1]):
            wrong.append(f"put into {other}")
        once = file.read_text()
        tool("put", *ours)
        if file.read_text() != once or json.loads(once)["env"]["GIT_CONFIG_COUNT"] != ("3" if "GIT_CONFIG_COUNT" in other.get("env", {}) else "2"):
            wrong.append(f"put twice into {other}: {file.read_text()}")
        tool("drop")
        if json.loads(file.read_text()) != other:
            wrong.append(f"taken out of {other}: {file.read_text()}")
        tool("put", *ours)
        both = json.loads(file.read_text())
        both["hooks"]["PreToolUse"][-1]["hooks"].append(theirs["hooks"][0])
        file.write_text(json.dumps(both))
        tool("drop")
        if theirs["hooks"][0] not in json.loads(file.read_text())["hooks"]["PreToolUse"][-1]["hooks"]:
            wrong.append("a hook of the person that stands beside ours was taken out")
    return wrong


def keeper(top):
    copy, wrong = Copy(top, "keeper"), []
    project = copy.at / "project"
    sh(project, "echo changed > a; echo new > n")
    before = sh(project, "git status --porcelain")
    lose = "git reset -q --hard && git clean -qfd"
    copy.ask(lose, guard="keep-work.sh")
    if sh(project, "git status --porcelain") != before:
        wrong.append("keep-work.sh changed the project")
    sh(project, lose)
    kept = sh(project, "git for-each-ref --format='%(refname)' refs/towpath/kept").split()
    if len(kept) != 1 or sh(project, f"git show {kept[0]}:a; git show {kept[0]}:n") != "changed\nnew\n":
        wrong.append(f"the work is not in the copy: {kept}")
    sh(project, "echo newer > c")
    copy.ask("ls", guard="keep-work.sh")
    copy.ask(None, "Agent", guard="keep-work.sh")
    if len(sh(project, "git for-each-ref refs/towpath/kept").splitlines()) != 2:
        wrong.append("one copy before a helper starts, and none before a harmless command")
    # A helper stands beside the project and goes there in each command.
    sh(copy.at, "cp -r project 'my project'")
    for i, command in enumerate(("cd project && git checkout -- a", "cd x; git -C project clean -fd", "cd 'my project' && git checkout -- a", f'cd "{copy.at}/project" && rm c', "ls; cd project")):
        there = copy.at / ("my project" if "my" in command else "project")
        sh(there, f"echo {i} > d")
        copy.ask(command, cwd=".", guard="keep-work.sh")
        copies = sh(there, "for r in $(git for-each-ref --format='%(refname)' refs/towpath/kept); do git show $r:d; done", good=False).splitlines()
        if (str(i) in copies) != ("ls" not in command):
            wrong.append(f"the wrong work was kept from the folder beside the project: {command}")
    return wrong


# ---- agy: its hook before each tool (agy-hook, then agy_hook.py). The input has the form of agy's own docs.

KNOWN = {"allow", "deny", "ask", "force_ask"}
MERGE = "gh pr merge 1 --squash"


def check(good, *said):
    assert good, " ".join(str(s) for s in said)[:500]


class Agy:
    """A copy of the project in which agy asks Towpath's hook before each tool, as hooks.json would have it"""

    def __init__(self, top, name, guards=GUARDS, more=None):
        copy = Copy(top, f"agy-{name}", guards, asked=False)
        self.at, self.guards, self.sessions = copy.at, guards, copy.at / ".towpath/sessions"
        self.copy = copy
        self.env = {"PATH": copy.env["PATH"], "HOME": str(self.at), "TOWPATH_SESSIONS": str(self.sessions), "LANG": "C.UTF-8"} | (more or {})
        copy.env = self.env

    def who(self, conv, root):
        return self.env | {"ANTIGRAVITY_CONVERSATION_ID": conv} | ({"ANTIGRAVITY_ROOT_CONVERSATION_ID": root} if root else {})

    def raw(self, text, conv="c1", root=None):
        done = subprocess.run([self.guards / "agy-hook"], input=text, capture_output=True, text=True, cwd="/", env=self.who(conv, root), timeout=90)
        check(done.returncode == 0, "the hook ended with", done.returncode, "and then agy lets the tool run:", done.stderr[-300:])
        try:
            answer = json.loads(done.stdout)
        except ValueError:
            answer = None
        check(isinstance(answer, dict) and answer.get("decision") in KNOWN, "not an answer for agy:", repr(done.stdout[:200]), done.stderr[-300:])
        check(set(answer) <= {"decision", "reason", "overwrite"}, "more than a decision, a reason and a new command:", answer)
        return answer

    def hook(self, command=None, tool="run_command", args=None, said="go on", conv="c1", root=None, cwd="project", tight=False):
        args = {"CommandLine": command} | (args or {}) if args is None or command is not None else args
        call = {"toolCall": {"id": "t1", "name": tool, "args": args}, "stepIdx": 3, "conversationId": conv, "workspacePaths": [str(self.at / "project")],
                "lastUserInput": said, "hookEventName": "PreToolUse", "cwd": str(self.at / cwd)} | ({"rootConversationId": root} if root else {})
        return self.raw(json.dumps(call, separators=(",", ":") if tight else None), conv, root)

    def open(self, root="c1"):
        """The person's first words, as a command of the session hears them"""
        self.hook("ls", said="/towpath-build swap", conv=root)
        check(self.noted(root), "a session that began with /towpath- is not noted")

    def noted(self, name="c1"):
        return (self.sessions / name).exists()

    def run(self, command, conv="c1", root=None, **how):
        """What agy would run after the hook: the command, or the one that the hook put in its place. None when refused"""
        answer = self.hook(command, conv=conv, root=root, **how)
        if answer["decision"] != "allow":
            return answer, None
        put = answer.get("overwrite", {})
        check(set(put) <= {"CommandLine"}, "more than the command is changed:", put)
        return answer, sh(self.at / "project", put.get("CommandLine", command), self.who(conv, root), good=False)

    def server(self):
        return self.copy.server()

    def held(self, **how):
        """A merge is refused here"""
        answer = self.hook(MERGE, **how)
        check(answer["decision"] == "deny" and "merge" in answer.get("reason", ""), "a merge is not refused:", answer)


def outside(**more):
    return {"args": {"BypassSandbox": True} | more}


def agy_unheld(top):
    """A session that does nothing with Towpath is held by nothing, and no Python runs for it"""
    a = Agy(top, "unheld")
    (a.at / "bin/python3").write_text('#!/bin/sh\necho ran >> "$HOME/python-ran"; exit 1\n')
    (a.at / "bin/python3").chmod(0o755)
    for command in (MERGE, "git push origin work:trunk", "gh release create v1", "ls"):
        check(a.hook(command) == {"decision": "allow"}, "held, or changed:", command)
    check(a.hook(tool="call_mcp_tool", args={"ServerName": "github", "ToolName": "merge_pull_request", "Arguments": {}}) == {"decision": "allow"}, "a tool is held")
    check(not (a.at / "python-ran").exists(), "Python ran for a session that is not Towpath's")
    check(not a.noted(), "it is noted")


def agy_only_named(top):
    """A session that only names Towpath, without running a program of it or opening a guide, is not noted and not held"""
    a = Agy(top, "named")
    for command in ("cat towpath.toml", "ls ~/.towpath/threads", "grep -rn towpath .", f"cat {GUARDS}/repo.py", MERGE):
        answer = a.hook(command, said="look at towpath, and read what /towpath-idea does")
        check(answer == {"decision": "allow"} and not a.noted(), "held:", command, answer)


def agy_noted_by_words(top):
    """Words that begin a line with /towpath- note the session, and it stays noted when later words say nothing of it"""
    for name, said in (("first-line", "/towpath-idea wash at night"), ("later-line", "hello\n/towpath-build swap")):
        a = Agy(top, name)
        a.hook("ls", said=said)
        check(a.noted(), "not noted by", repr(said))
        a.held()
        a.held(tight=True)


def agy_noted_by_a_program(top):
    """The first call of a program of towpath-guards notes the session, also a path in the project"""
    for name, command in (("installed", f"{GUARDS}/repo.py settings --thread t"), ("python", "python3 .agents/skills/towpath-guards/archive.py --waiting"), ("forge", f"{GUARDS}/forgejo.py pr view 12 --json state"), ("message", f"{GUARDS}/message.py news --thread t a.md"), ("lines", f"{GUARDS}/real_lines.py a b . main HEAD")):
        a = Agy(top, name)
        check(a.hook(command)["decision"] == "allow", "a program of Towpath is refused:", command)
        check(a.noted(), "not noted by", command)
        a.held()


def agy_helper(top):
    """A helper is held as its main conversation is, and a session that a helper opens is that of the main conversation"""
    a = Agy(top, "helper-held")
    a.open()
    a.held(conv="h1", root="c1")
    a.held(conv="h1", root="c1", tight=True)
    check(a.hook(MERGE, conv="c2") == {"decision": "allow"}, "another conversation is held too")
    b = Agy(top, "helper-notes")
    b.hook(f"{GUARDS}/repo.py settings --thread t", conv="h2", root="c9")
    check(b.noted("c9"), "the main conversation is not noted")
    b.held(conv="c9")


def agy_other_ids(top):
    """A command that holds the names of the fields does not change which session it is"""
    a = Agy(top, "ids")
    a.open()
    answer = a.hook("""echo '{"conversationId":"x","rootConversationId":"x"}'; """ + MERGE)
    check(answer["decision"] == "deny", "let pass:", answer)


def agy_refused(top):
    """In a session of Towpath agy does not merge, release, press for itself, or change a branch over GitHub"""
    a = Agy(top, "refused")
    a.open()
    for command in (MERGE, "cd project && gh pr merge 1", "gh release create v1", "gh api -X PUT repos/o/r/pulls/1/merge", "bash -c 'gh pr merge 1'",
                    f"{GUARDS}/repo.py allow --thread t 0123456789abcdef {a.at}/project", f"{GUARDS}/parts.py allow --thread t 2 0123456789abcdef"):
        for args in ({}, {"BypassSandbox": True}):
            answer = a.hook(command, args=args)
            check(answer["decision"] == "deny" and "Towpath" in answer.get("reason", "") and "overwrite" not in answer, "not refused:", command, answer)


def agy_piped(top):
    """agy asks the person about what stands before a pipe to the Inbox, so the line is stopped with a way that needs no question. Every
    other way to call the Inbox is let through, and so is the same line in a session that is not Towpath's"""
    a = Agy(top, "piped")
    line = "jq -Rs '{body: .}' words.md | plannotator inbox call send_message -"
    check(a.hook(line) == {"decision": "allow"}, "held outside Towpath")
    a.open()
    for command in (line, "cat a.json |plannotator  inbox call send_message -", "cd project && cat a.json \\\n | plannotator inbox call send_message -", "echo '{\"body\": \"a | b\"}' |& plannotator inbox call send_message -"):
        answer = a.hook(command)
        check(answer["decision"] == "deny" and "send_message" in answer["reason"] and "--file" in answer["reason"], "not stopped:", command, answer)
    for command in ("plannotator inbox call send_message --file a.json", "plannotator inbox call send_message - < a.json", "plannotator inbox call read_thread '{}' | jq .thread", "plannotator inbox status | cat",
                    "plannotator inbox status || plannotator inbox call read_thread", "git commit -m 'words | plannotator inbox call is stopped'", 'echo "a \\" | plannotator inbox call"'):
        check(a.hook(command)["decision"] == "allow", "stopped:", command)


def agy_mcp(top):
    """Tools of a server that merge or change a branch are refused, and others are not"""
    a = Agy(top, "mcp")
    a.open()
    for name in ("merge_pull_request", "push_files", "create_or_update_file", "delete_file", "create_release"):
        answer = a.hook(tool="call_mcp_tool", args={"ServerName": "github", "ToolName": name, "Arguments": {}})
        check(answer["decision"] == "deny", "not refused:", name, answer)
    for server, name in (("github", "get_pull_request"), ("plannotator-inbox", "send_message")):
        answer = a.hook(tool="call_mcp_tool", args={"ServerName": server, "ToolName": name, "Arguments": {}})
        check(answer == {"decision": "allow"}, "held:", name, answer)


def agy_other_tools(top):
    """A tool that runs no command is let through as it is"""
    a = Agy(top, "tools")
    a.open()
    answer = a.hook(tool="read_file", args={"AbsolutePath": str(a.at / "project/a")})
    check(answer == {"decision": "allow"}, answer)


def agy_typed(top):
    """Words that agy types into a running shell are judged as a command is, and a helper that a tool is asked for is noted"""
    a = Agy(top, "typed")
    a.open()
    for text in (MERGE + "\n", "gh release create v1\n"):
        answer = a.hook(tool="manage_task", args={"Action": "send_input", "TaskId": "t1", "Input": text}, conv="h7", root="c1")
        check(answer["decision"] == "deny" and "Towpath" in answer.get("reason", ""), "not refused:", text, answer)
    for args in ({"Action": "send_input", "TaskId": "t1", "Input": "y\n"}, {"Action": "list"}, {"Action": "status", "TaskId": "t1"}):
        answer = a.hook(tool="manage_task", args=args)
        check(answer == {"decision": "allow"}, "held, or changed:", args, answer)
    helpers = a.sessions.with_name(a.sessions.name + "-helpers") / "c1"
    check(helpers.read_text().split() == ["h7"], "the helper is not noted once", helpers.read_text())


def agy_sandbox(top):
    """A push inside agy's sandbox is refused, with the words that say to run it outside: by the hook where agy says that it is one, and
    else by the command itself, before any of it ran, because the git in there does not know its hooks"""
    a = Agy(top, "sandbox")
    a.open()
    for command in ("git push origin work", "cd ../project && git push origin work", "git -C . push origin work", "git add -A; git push", "bash -c 'git push origin work'", "c=push; git $c origin work"):
        for args in ({"BypassSandbox": False}, {"BypassSandbox": "false"}, {"BypassSandbox": None}):
            answer = a.hook(command, args=args)
            check(answer["decision"] == "deny" and "BypassSandbox" in answer.get("reason", ""), "not refused:", command, args, answer)
        put = a.hook(command)["overwrite"]["CommandLine"]
        inside = a.at / "inside"
        inside.mkdir(exist_ok=True)
        (inside / "git").write_text(f"#!/bin/sh\n[ \"$1\" != hook ] || {{ echo \"git: 'hook' is not a git command.\" >&2; exit $OLD; }}\necho \"$@\" >> {a.at}/old-git\n")
        (inside / "git").chmod(0o755)
        for old in ("1", "129"):   # one that knows no hooks at all, and one that cannot list them
            said = sh(a.at / "project", put, a.who("c1", None) | {"PATH": f"{inside}:{a.env['PATH']}", "OLD": old}, good=False)
            check("BypassSandbox" in said and not (a.at / "old-git").exists(), "it ran in the sandbox:", command, said)
    for command in ("grep -rn push .", "git stash push -m x", "git log --grep=push", "ls"):
        answer = a.hook(command)
        check(answer["decision"] == "allow", "refused, although it pushes nothing:", command, answer)


def agy_pushes(top):
    """Outside the sandbox the branch of the work goes out, and nothing goes to the main branch or as a tag, also from a helper. When agy
    asks for each act it has no sandbox, and does not say so"""
    for name, how, command in (("said", outside(), "git push origin work"), ("unsaid", {}, "git push origin work"), ("beside-the-project", {}, "cd / && cd - && git push origin work")):
        a = Agy(top, f"own-{name}")
        a.open()
        answer, said = a.run(command, **how)
        check(said is not None and "work" in a.server(), "the own branch did not go out:", name, answer, said)
    for i, (how, (command, who)) in enumerate((how, one) for how in (outside(), {}) for one in (("git push origin work:trunk", {}), ("git push origin main", {}), ("git checkout -q trunk && git merge -q work && git push", {}),
                                        ("git tag v1 && git push origin v1", {}), ("git push origin work:trunk", {"conv": "h1", "root": "c1"}))):
        a = Agy(top, f"main-{i}")
        a.open()
        before = a.server()
        answer, said = a.run(command, **who, **how)
        after = a.server()
        check({k: v for k, v in after.items() if k != "work"} == {k: v for k, v in before.items() if k != "work"}, "got out:", command, said)
        check(said is None or "Towpath stopped" in said, "stayed, but not because of the check:", command, said)


def agy_variables(top):
    """git's variables that are there stay, Towpath's come after them and win, and the command is run as it was written"""
    theirs = {"GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "user.nick", "GIT_CONFIG_VALUE_0": "ä b's", "GIT_CONFIG_KEY_1": "hook.towpath.command", "GIT_CONFIG_VALUE_1": "true"}
    a = Agy(top, "variables", more=theirs)
    a.open()
    command = "git config user.nick\ncat <<'END'\n$HOME \"q\"\nEND"
    answer, said = a.run(command)
    line = answer.get("overwrite", {}).get("CommandLine", "")
    check(line.startswith(". ") and line.endswith(command), "the command:", answer)
    check("GIT_CONFIG" not in line, "agy drops the person's deny and ask rules for a command that says GIT_CONFIG:", line)
    check(said == "ä b's\n$HOME \"q\"\n", "what it says:", repr(said))
    before = a.server()["trunk"]
    said = a.run("git push origin work:trunk", **outside())[1]
    check(a.server()["trunk"] == before, "an older entry of the same name won:", said)


def agy_folder_with_space(top):
    """The guards also stop a push when the folder they lie in has a space and a quote in its name"""
    folder = top / "guards" / "agy it's here"
    shutil.copytree(GUARDS, folder, ignore=shutil.ignore_patterns("__pycache__"))
    a = Agy(top, "space", folder)
    a.open()
    before = a.server()["trunk"]
    said = a.run("git push origin work:trunk", **outside())[1]
    check(said is not None and "Towpath stopped" in said and a.server()["trunk"] == before, said)


def agy_keeps_work(top):
    """Before a command that can throw work away, and before a helper starts, the work is kept"""
    for name, how in (("command", {"command": "git reset -q --hard && git clean -qfd"}), ("helper", {"tool": "invoke_subagent", "args": {"Subagents": []}})):
        a = Agy(top, f"keep-{name}")
        sh(a.at / "project", "echo changed > a; echo new > n")
        a.open()
        a.hook(**how)
        kept = sh(a.at / "project", "git for-each-ref --format='%(refname)' refs/towpath/kept").split()
        check(len(kept) == 1 and sh(a.at / "project", f"git show {kept[0]}:a; git show {kept[0]}:n") == "changed\nnew\n", "no copy before a", name, kept)


def agy_broken(top):
    """When the check crashes, is too slow or prints nonsense, a session of Towpath is refused and no other one"""
    python = "#!/usr/bin/env python3\n"
    breaks = {"crash": python + "1/0\n", "gone": None, "silent": python, "nonsense": python + "print('nonsense')\n",
              "allow-and-crash": python + "print('{\"decision\":\"allow\"}', flush=True)\nraise SystemExit(1)\n",
              "unknown": python + "print('{\"decision\":\"yes\"}')\n", "no-decision": python + "print('{}')\n", "a-list": python + "print('[\"allow\"]')\n",
              "twice": python + "print('{\"decision\":\"allow\"}{\"decision\":\"allow\"}')\n", "slow": python + "import time\ntime.sleep(45)\n"}
    cases = [("agy_hook.py", name, text) for name, text in breaks.items()]
    cases += [("leave-to-person.py", name, breaks[name]) for name in ("crash", "gone", "nonsense", "slow")]

    def one(case):
        file, name, text = case
        folder = top / "guards" / f"agy-{file}-{name}"
        shutil.copytree(GUARDS, folder, ignore=shutil.ignore_patterns("__pycache__"))
        (folder / file).unlink() if text is None else (folder / file).write_text(text)
        a = Agy(top, f"broken-{file}-{name}", folder)
        a.sessions.mkdir(parents=True)
        (a.sessions / "c1").touch()
        start = time.monotonic()
        answer = a.hook(MERGE)
        check(answer["decision"] == "deny", file, name, "lets a merge pass:", answer)
        check(time.monotonic() - start < 30, file, name, "took longer than agy waits for a hook")
        check(a.hook(MERGE, conv="other") == {"decision": "allow"}, file, name, "holds another session")

    with ThreadPoolExecutor(len(cases)) as pool:
        list(pool.map(one, cases))


def agy_cannot_read(top):
    """What the check cannot read does not run in a session of Towpath"""
    a = Agy(top, "unread")
    a.open()
    for text in ("not json, towpath", json.dumps({"conversationId": "c1", "toolCall": {"name": "run_command", "args": []}, "lastUserInput": "/towpath-build"})):
        check(a.raw(text)["decision"] == "deny", "let pass:", text)


AGY = [agy_unheld, agy_only_named, agy_noted_by_words, agy_noted_by_a_program, agy_helper, agy_other_ids, agy_refused, agy_piped, agy_mcp, agy_other_tools, agy_typed,
       agy_sandbox, agy_pushes, agy_variables, agy_folder_with_space, agy_keeps_work, agy_broken, agy_cannot_read]


def agy(top):
    def one(f):
        try:
            f(top)
        except Exception as e:  # noqa: BLE001  a failed check must not stop the others
            return f"{f.__name__}: {f.__doc__}\n    {type(e).__name__}: {str(e)[:500]}"

    with ThreadPoolExecutor(8) as pool:
        return [w for w in pool.map(one, AGY) if w]


with tempfile.TemporaryDirectory() as temp:
    top = Path(temp).resolve()
    first(top)
    wrong = try_all(top) + releases(top) + around(top) + in_settings(top) + registered(top) + keeper(top) + agy(top)
print("\n".join(wrong) or f"All right: {len(STAY) + len(UNSEEN)} pushes stayed here, {len(GOES)} arrived, {len(STOPPED) + 2} commands stopped, {len(PASS) + 3} let through, {len(ships.SHIPS)} ways to ship ended as the file says, broken parts stop only sessions of Towpath, lost work came back, and {len(AGY)} checks of the hook of agy held")
raise SystemExit(bool(wrong))
