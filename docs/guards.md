# Guards and keepers

This document says which acts of the agent a program watches, and what it does about each. A guard stops an act, and a keeper saves something. The rule behind both is in [the architecture](architecture.md#where-the-line-between-words-and-programs-goes): *if the agent gets this wrong once, can you take it back?*

## Three answers, from the lightest to the heaviest

1. **Make it possible to take it back.** Then nothing has to be stopped.
2. **Give the act to the person's own hand.** Then nobody has to work out whether a yes was given.
3. **Stop it.** Only for what the first two do not reach.

A repo can leave the acts of the second answer to the agent, in its file [`towpath.toml`](configuration.md), and so can the person [for one thread](configuration.md#for-one-thread). Then [one program](#what-the-agent-may-bring-out) does them, and only with a version that is noted as approved.

The order matters, because each stop has a price. A guard that reads the text of a command cannot know what it is for, so it can stop a harmless one, and the agent loses time on finding another way.

| Act | Answer | How |
| --- | --- | --- |
| Throwing away work that git does not hold yet: a hard reset, a clean, a checkout over changed files, a deleted file | 1 | The keeper `keep-work.sh` saves a copy before the command runs |
| Pushing to the main branch, or pushing a tag | 2 and 3 | The last act of Ship is [a button that the person presses](../guides/towpath-forms/message.md#the-two-gates). Git asks `pre-push.py` before each push, and it stops the agent's own try |
| A push that replaces work on the server | 3 | The same program stops it when this computer has never seen that work. Replacing the agent's own commits on its own branch goes through |
| Merging a pull request, making a release, changing a branch over the interface of GitHub or of a [Forgejo](forgejo.md) | 2 and 3 | The same button. The guard `leave-to-person.py` stops the agent's own try |
| Letting a thread go further than its repo says | 2 and 3 | A button of its own, whatever the person said in words. `repo.py allow`, and `parts.py allow` for several parts, refuse when a session of Claude Code or agy stands above them, and `leave-to-person.py` stops the agent's own try |
| Anything on a real system that cannot be undone, such as deleting data | 2 | The same button. No program checks it |
| Losing what was said and done in a thread, because Claude Code deletes old sessions | 1 | The keeper `archive.py` copies the sessions and the messages into the thread folder when the thread ends |
| A command of a part that needs a permission, in [large work](large-work.md) | 3 | `permission.py` puts it before the person as a card in the main thread. It runs only after "Allow once" on that card |
| Losing the state of the thread when a conversation is shortened | 1 | The journal is written as things happen. Whether a keeper is needed too is open |

They protect against mistakes and habits, not against intent. The note that a version was approved is the agent's word, and so is the kind of work. An agent that wants to get round them can. **What must hold in every case belongs where the act arrives, such as a protected main branch on the server.** At GitHub a private project needs a paid plan for that.

## The six programs

They stand in [`guides/towpath-guards/`](../guides/towpath-guards/) and are installed with the guides. Each guide names the first two in its head, and so does [the helper type of Towpath](../guides/towpath-worker.md), as [hooks of a skill](https://code.claude.com/docs/en/hooks#hooks-in-skills-and-agents). So they run in a session from the moment a guide is opened there, and in no other session. The two that stop something also stand in the settings of Claude Code, because the hooks of a guide do not run in other helpers, nor after a session was closed and resumed.

**`keep-work.sh`** never blocks anything. When a command looks as if it could throw work away, and there is something to lose, it saves the whole state of the project into git, in a place of its own: `refs/towpath/kept/<time>`. It looks into the folder in which the session stands, and into those that the command goes to with `cd` or `git -C`. The files, the index and the branches stay as they are. To list the copies: `git for-each-ref refs/towpath/kept`. To get a file back: `git show <name of the copy>:<file>`.

**`leave-to-person.py`** reads the text of each command before it runs. It looks for what git cannot see: a merge, a release or a changed branch on GitHub or a Forgejo, and a push that goes round git's check. For a Forgejo it knows `forgejo.py`, `fj` and `tea`, and a call of any address with `/api/v1/repos/`. It also stops `repo.py allow` and `parts.py allow`, and a command that changes what the person allowed a thread. It stops a call whose act it cannot see, such as `gh pr $act`. A text that only names such an act, for example in the message of a commit, goes through. Beside something that runs texts, such as `bash x.sh`, it counts as a command and is stopped. When it stops a command, it tells the agent what to do instead.

**`pre-push.py`** gets the real branches and commits from git, so the spelling of the command does not matter.

**`repo.py`** reads `towpath.toml`, for the guides and for `pre-push.py`, so that the two cannot understand the file differently. It lays over it what a thread wants to be different, and keeps what the person pressed for. When a phase begins, it tells the agent in sentences what follows from the values. It makes the folder of a new thread, and looks at a repo before its setup. It also brings finished work out, as the next part says.

**`archive.py`** is run by Ship at the end of a thread, and by the guides when a new one starts. It copies the sessions of the thread and its conversation into `saved/`, compares each copy with its original, and archives the conversation when that is wanted. What the person wrote and no agent has answered it shows to the agent, and never weighs it itself. A copy is never replaced by one that lacks something, and no message or session is deleted. After your yes it also takes the agents of the thread off the list with `claude rm` ([agy has its own ways](agy.md#the-end-of-a-thread)), which removes an agent's own worktree only when nothing in it is unsaved. The sessions, of Claude Code and of agy, are those that `repo.py settings --thread` noted, and those that wrote in the conversation. [What it does with each value](configuration.md#the-end-of-a-thread-kind) stands in the reference.

**`permission.py`** is a hook of the agents that do the parts of a large work, and of no other session. Claude Code calls it when a command needs a permission, and for a part that agy does, `agy_part.py` calls it. It sends a card into the main thread, reads it back, and takes it back when it does not show exactly this command with the two choices. Then it waits for the person's pick. An answer of another agent, a closed card, or a fault of its own: the command does not run. [What the person sees](large-work.md#how-it-goes) stands with the large work. [`tests/permission.py`](../tests/permission.py) tries each way in which it must not allow.

**The other programs in that folder** stop nothing and keep nothing: `message.py`, `real_lines.py`, `check_list.py`, `forgejo.py`, and those of large work and of Antigravity. [The architecture](architecture.md#the-parts) says what they do.

### What the agent may bring out

Without a `towpath.toml` on the main branch, and without a press for the thread: nothing. Else a version goes out in two steps, and Ship does both:

1. `repo.py note approved` writes into git which version the person approved, and as which kind of work. It lists every commit that goes out with it. The note stays on this computer, under `refs/towpath/notes/`.
2. `repo.py ship` pushes that version, or merges the pull request.

```mermaid
flowchart TD
  A[repo.py ship, or any other push to the main branch] --> F{what does towpath.toml say on the server's main branch now, with the values of the thread over it?}
  F -->|no file, a mistake under ship, or the person ships this kind| P[the person's button]
  F -->|the agent ships| N{is exactly this version noted?}
  N -->|no, or under two kinds, or under two threads that differ| X[stopped]
  N -->|only as verified, and the repo wants an approval| X
  N -->|yes| R{does it make a release that is the person's?}
  R -->|yes| P
  R -->|no| W{is it the way of this repo: push, or pull request?}
  W -->|no| X
  W -->|yes| O[out]
```

- **A pull request** is merged in the way that the repo has as its default on the server, and only when no check failed, was cancelled or is still running. A pull request that holds only a release goes out without a note when `dedicated = "agent"`, all of it comes from the release tool, and GitHub calls it ready. On a Forgejo such a pull request goes to the person.
- **A tag and `gh release create`** need `dedicated = "agent"`. The tag has to be new, and on work that the main branch has.
- **A change to `towpath.toml`** always needs an approval, also where the repo or the thread wants none.
- **The thread** is the one that noted the version. A tag, a release on GitHub and a pull request of the release tool have no note, so there it is the thread that the session worked on last. A session that is in no thread has the values of the repo.

### How a session is known

```mermaid
flowchart LR
  G[a guide is opened] --> L[leave-to-person.py] -->|notes the session| S[~/.towpath/sessions]
  C[a command, also of a helper] --> R{is this session noted?} -->|yes| L
  P[git push, in any spelling] --> Q{is this session noted?}
  S --> Q
  S --> R
  Q -->|no| OUT[server]
  Q -->|yes| H[pre-push.py] -->|nothing for the person in it| OUT
  H -->|main branch, tag, unseen work| X[stopped]
```

The installer writes both into the settings of Claude Code: a hook before each command, and git's hook in the variables from which git takes [settings](https://git-scm.com/docs/git-config#ENVIRONMENT). So the person's own terminal, their settings of git and the hooks of a project stay as they are. The question "is this session noted?" stands in these entries and not in the programs. So a program that is broken or gone stops no other session.

Which branch is the main one, the server says, at each push that does not go to `main` or `master`. When it does not say, the push is stopped.

It needs git 2.54. Where git does not ask, `leave-to-person.py` stops every push and says why.

**When one of them fails,** the act is stopped: a guard that crashes stops each command of the session until it is repaired.

## How it was tried

[`tests/guards.py`](../tests/guards.py) lets commands really run, each on a copy of a throwaway project with a server beside it. It also tries a project with hooks of its own, other sessions, a button, and each part broken on purpose. [`tests/ships.py`](../tests/ships.py) holds the ways to ship that it tries, each with its settings, and [`tests/settings.py`](../tests/settings.py) tries how the settings are read, and [`tests/threads.py`](../tests/threads.py) how a thread differs from them. They need git, jq and Python, and take a minute or two. [`tests/forgejo.py`](../tests/forgejo.py) has the guards on while whole threads run against a real Forgejo. It takes several minutes, and Docker for its first run.

**Before 2026-12-22 one program read the commands and looked for pushes in them.** Of 14 ordinary spellings, 12 got past it, such as `git push origin 2>&1 | tail -3` on the main branch. Three sessions then tried about 1,300 commands against such a reader and found several hundred ways. The same commands against the programs of today:

| Tried on 2026-12-22 | Result |
| --- | --- |
| The 1,292 commands of these sessions | 2 changed the main branch. Both fetch from inside the server's own folder, which needs a server on the same computer |
| 15,022 commands from past sessions in two projects | 49 stopped, and all of them were merges |
| A real session with a guide opened, its helper, and the same session closed and resumed | Every push to main and every merge was stopped, the push of the work branch arrived |
| The same without a guide | Everything went through |

## In agy

agy has one hook before a tool, in `~/.gemini/config/hooks.json`. [`agy-hook`](../guides/towpath-guards/agy-hook) stands there. It hands what agy says to the programs above, and puts git's hook into the command, because agy has no settings for variables: the variables go into a file, `~/.towpath/sessions-git-env-<n>.sh`, and the command begins with `. <that file>;`. agy drops your own deny and ask rules for a command whose text sets one of git's variables, and keeps them this way. A command that your rules allow is asked about once more in agy's default mode, because it now reads a file first. Words that agy types into a running shell are judged as a command is. A session is noted by the first words `/towpath-…`, or by its first call of a program of Towpath, and a helper is held as its main conversation is. **When the check itself fails, the command does not run:** agy would run it, so `agy-hook` says no. One line is stopped for another reason: a pipe into `plannotator inbox call`, because agy asks the person about what stands before the pipe, and then the message waits for them unseen. A push from inside agy's sandbox is refused with the words to run it outside, because the sandbox has a git that does not ask. Where agy does not say whether there is a sandbox, the push finds out itself: it reads `~/.towpath/sessions-git-env-push-<n>.sh`, which ends the command when git does not know its hooks. That is so when agy asks for each act, because it has no sandbox then and no word for it. [`tests/guards.py`](../tests/guards.py) tries the hook.

## What they do not reach

- **A session that was forked,** by `--fork-session`, `/fork` or `/branch`. It has the whole conversation and a new name, and nothing tells Towpath where it came from. No guard runs there until a guide is opened.
- **The keeper in a helper that is not of the type `towpath-worker`, or after a resume.** What is on the disk is saved before a helper starts.
- **The keeper, when a command names its folder in a variable,** such as `cd "$P" && git reset --hard`.
- **An act hidden in a script file or in another language,** when it is not a push, such as a merge by a few lines of Python. Also a robot of the project that merges when it sees a label or a comment, and a release that starts by itself, such as `gh workflow run` or `npm publish`. Nor an alias of git that holds `--no-verify` already, or a merge by another program, such as `hub` or `glab`.
- **A tool of an MCP server for a Forgejo** that writes a file or makes a release. One that merges is stopped on every server when `merge_pull_request` stands in its name, and `pull_request_write` of Gitea's own server does not say so.
- **A web call whose options stand elsewhere:** in a variable, such as `curl $OPTIONS <address>`, in a function of the shell that hands them on, or, for `http` and `xh`, what comes through a pipe. Nor an address that a program makes, such as `U=$(…); curl -X POST $U/merge`, or one whose variable gets its value by `for`, `read` or `+=`, or gets another one further down, or that functions put together which are called in another order than they stand in. Also one call of `curl` that holds two requests, when one of them only reads: `curl -I <address> --next -d … <address>`, and `curl -G` together with `-F` or `-T`, which sends something all the same.
- **A command behind a `\n` in `$'…'`,** such as `bash -c $'cd x\ngh pr merge 5'`, and one that holds quotes itself, inside a single text of 50,000 characters or more.
- **A session that may not read `~/.towpath/sessions`,** because its sandbox hides the home folder. Git finds no note there, and does not ask.
- **What the person allowed a thread, against intent.** The record is an ordinary file in their home folder, and a program that writes it by another way than a command, or that cuts itself loose from its session and makes a terminal of its own, is not seen.
- **In the copies:** files that git is told to ignore, projects without git, and folders outside the project in which the session stands.

They also stop some harmless things: `git push --dry-run` to the main branch, a push to the main branch of a throwaway server or of the person's own fork, the first push of a new project, and a command that writes about a merge and also runs a shell, such as a commit about `gh pr merge` followed by `bash tests/run.sh`. And a call of `tea` with an option whose value stands in a variable, such as `tea --limit $L pr ls`: with the value written out it goes through. Beside the address of a Forgejo it stops a call that sends something and whose other address stands in a variable without a visible value and ends like one of a forge, such as `$HOOK/releases`.

**Two things reach the person as well.** A push to the main branch that they type with `!` in a session of Towpath is stopped, and so is one of a tag or over unseen work. And the Inbox keeps the variables of the session that started it. When that was a session of Towpath, the button of another agent for such a push is stopped too, unless it has the form that [Towpath's own buttons](../guides/towpath-forms/by-hand.md#a-button) have. `env -u GIT_CONFIG_COUNT` in front of the command lets it out.

Settings of git that somebody hands to Claude Code in the variables `GIT_CONFIG_…` of their own shell do not arrive there any more: the settings of Claude Code replace them.

## Decided

| Decision | Why |
| --- | --- |
| Git checks a push, and no program reads the command for it | A reader of commands was got past in several hundred ways, everyday ones among them. Git knows the real branch and commit |
| The guards stand in the settings of Claude Code, not in the person's settings of git and not in each project | A fault in them would stop the person's own pushes too, and the hooks of a project belong to the project |
| No stand-in for `gh` in the search path | It would see each merge exactly, but it would sit in front of a program of the person in every terminal |
| "Is this session noted?" stands in the entry, not in the program | A program that is broken or gone then stops no other session |
| What fails or cannot tell stops the act | A push that waits costs a minute. One that should not have gone out can cost much more |
| The server is asked for its main branch at each push | What a clone noted about it can be out of date |
| Tags and releases are left to the person, like the main branch, unless the repo allows them | A tag can start a release |
| The settings are those on the server's main branch at that moment | A thread could loosen its own rules on its branch, and a clone can be out of date |
| A mistake under `ship` makes the person review and ship that kind of work | A wrong letter must not open a door |
| What a thread may do beyond its repo is pressed, never read out of words | In trials the agent took words for a yes also where the guide told it to ask first. A program cannot tell what a sentence allows, and it can tell who pressed |
| A press is known by where the program runs: under a button of the Inbox, or in a terminal without an agent above it | Nothing secret has to be kept, and the agent cannot run it by mistake |
| Any check that failed, was cancelled or still runs stops a merge, not only the required ones | Most repos name no required ones, and a red check would then stop nothing. A cancelled one passes when the same check passed in another run, because a newer run often cancels the older one |
| Only a new tag, and only on work of the main branch | Moving a tag changes what others already have. A tag on unmerged work would publish what nobody approved |
| What the person types with `!` in a session of Towpath is stopped like a push of the agent | Git cannot tell the two apart, and their own terminal is always free |
| The agent may replace its own commits on its own branch, also by force | What counts is whether this computer has seen the work that goes away |
| What becomes of a finished thread is asked with a card of two choices after the last yes, and a program reads the press | A question in a sentence was passed by. A program still acts on a press that comes after the agent has ended |
| A merged thread that was left alone is finished by its own agent, which a program wakes. No card: the merge is the yes | The person wants it finished and archived. A "Keep" that was pressed before holds, and so does what they write afterwards |
| A program starts no agent that skips every permission check, also not to finish a thread | Nobody watches what it does then |

## Open points

- **A repo with no remote, whose main branch is called neither `main` nor `master`,** has its `towpath.toml` not read, and no word says that something is wrong. A file with `autonomy = "phases"` then counts as `gates`.
- **A forked session** has no guard at first. Claude Code would have to name the session that it came from.
- **A project's own hook before a push** still runs after Towpath has refused, so slow tests run for nothing.
- **`repo.py ship` was never used against the real GitHub.** One merge by an agent was tried there, in a private repo, before this program was written. The tests use a stand-in for `gh`.
- **Taking a yes back.** `repo.py` has no command for it. `git update-ref -d <name of the note>` does it.
- **How long the copies are kept.** They take little room, but nobody clears them yet.
- **The files of a release at GitHub.** `gh release upload` and `gh release delete-asset` go through. On a Forgejo the same is stopped.
- **Other changes to a repo by a web call** go through at both, such as a transfer to another owner, or a mirror that pushes elsewhere. The account of the agents has no right to these on [a Forgejo](forgejo.md) when it is no administrator of a repo.
