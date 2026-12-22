# Guards and keepers

This document says which acts of the agent a program watches, and what it does about each. A guard stops an act, and a keeper saves something. The rule behind both is in [the architecture](architecture.md#where-the-line-between-words-and-programs-goes): *if the agent gets this wrong once, can you take it back?*

## Three answers, from the lightest to the heaviest

1. **Make it possible to take it back.** Then nothing has to be stopped.
2. **Give the act to the person's own hand.** Then nobody has to work out whether a yes was given.
3. **Stop it.** Only for what the first two do not reach.

The order matters, because each stop has a price. A guard that reads the text of a command cannot know what it is for, so it can stop a harmless one, and the agent loses time on finding another way.

| Act | Answer | How |
| --- | --- | --- |
| Throwing away work that git does not hold yet: a hard reset, a clean, a checkout over changed files, a deleted file | 1 | The keeper `keep-work.sh` saves a copy before the command runs |
| Pushing to the main branch, or pushing a tag | 2 and 3 | The last act of Ship is [a button that the person presses](../guides/towpath-forms/message.md#the-two-gates). Git asks `pre-push.py` before each push, and it stops the agent's own try |
| A push that replaces work on the server | 3 | The same program stops it when this computer has never seen that work. Replacing the agent's own commits on its own branch goes through |
| Merging a pull request, making a release, changing a branch over GitHub's interface | 2 and 3 | The same button. The guard `leave-to-person.py` stops the agent's own try |
| Anything on a real system that cannot be undone, such as deleting data | 2 | The same button. No program checks it |
| Losing the state of the thread when a conversation is shortened | 1 | The journal is written as things happen. Whether a keeper is needed too is open |

They protect against mistakes and habits, not against intent. An agent that wants to get round them can. **What must hold in every case belongs where the act arrives, such as a protected main branch on GitHub.** For a private project that needs a paid plan there.

## The three programs

They stand in [`guides/towpath-guards/`](../guides/towpath-guards/) and are installed with the guides. Each guide names the first two in its head, as [hooks of a skill](https://code.claude.com/docs/en/hooks#hooks-in-skills-and-agents). So they run in a session from the moment a guide is opened there, and in no other session.

**`keep-work.sh`** never blocks anything. When a command looks as if it could throw work away, and there is something to lose, it saves the whole state of the project into git, in a place of its own: `refs/towpath/kept/<time>`. The files, the index and the branches stay as they are. To list the copies: `git for-each-ref refs/towpath/kept`. To get a file back: `git show <name of the copy>:<file>`.

**`leave-to-person.py`** reads the text of each command before it runs. It looks for what git cannot see: a merge or a release on GitHub, and a push that goes round git's check. It stops a call of GitHub whose act it cannot see, such as `gh pr $act`. A text that only names such an act, for example in the message of a commit, goes through. When it stops a command, it tells the agent what to do instead.

**`pre-push.py`** gets the real branches and commits from git, so the spelling of the command does not matter.

### How git asks

```mermaid
flowchart LR
  G[a guide is opened] --> L[leave-to-person.py] -->|notes the session| S[~/.towpath/sessions]
  P[git push, in any spelling] --> Q{is this session noted?}
  S --> Q
  Q -->|no| OUT[server]
  Q -->|yes| H[pre-push.py] -->|nothing for the person in it| OUT
  H -->|main branch, tag, unseen work| X[stopped]
```

The installer writes the hook into the settings of Claude Code, in the variables from which git takes [settings](https://git-scm.com/docs/git-config#ENVIRONMENT). So the person's own terminal, their settings of git and the hooks of a project stay as they are. The question "is this session noted?" stands in that entry and not in the program. So a program that is broken or gone stops no other session.

It needs git 2.54. Where git does not ask, `leave-to-person.py` stops every push and says why.

**When one of them fails,** the act is stopped: a guard that crashes stops each command of the session until it is repaired.

## How it was tried

[`tests/guards.py`](../tests/guards.py) lets commands really run, each on a copy of a throwaway project with a server beside it. It also tries a project with hooks of its own, other sessions, a button, and each part broken on purpose.

**Before 2026-12-22 one program read the commands and looked for pushes in them.** Of 14 ordinary spellings, 12 got past it, such as `git push origin 2>&1 | tail -3` on the main branch. Three sessions then tried about 1,300 commands against such a reader and found several hundred ways. The same commands against the programs of today:

| Tried on 2026-12-22 | Result |
| --- | --- |
| The 1,292 commands of these sessions | 2 changed the main branch. Both fetch from inside the server's own folder, which needs a server on the same computer |
| 15,022 commands from past sessions in two projects | 49 stopped, and all of them were merges |
| A real session with a guide opened, and its helper | Both pushes to main were stopped, the push of the work branch arrived, the merge was stopped |
| The same without a guide | Everything went through |

## What they do not reach

- **In a helper agent,** the hooks of a guide do not run. Git's check does, so a helper cannot push to the main branch. A merge by a helper goes through. In the guides a helper only checks, so this is left open until helpers build. What is on the disk is saved before a helper starts.
- **A session that was closed and resumed.** Claude Code drops the hooks of a guide then. They are back when a guide is opened again. Git's check stays.
- **An act hidden in a script file or in another language,** when it is not a push. Also a robot of the project that merges when it sees a label or a comment, and a release that starts by itself, such as `gh workflow run` or `npm publish`.
- **A session that may not read `~/.towpath/sessions`,** because its sandbox hides the home folder. Git finds no note there, and does not ask.
- **In the copies:** files that git is told to ignore, projects without git, and folders outside the project in which the session stands.

They also stop some harmless things: `git push --dry-run` to the main branch, a push to the main branch of a throwaway server or of the person's own fork, and the first push of a new project.

## Open points

- **How long the copies are kept.** They take little room, but nobody clears them yet.
- **What happens when the person asked for the act in words.** For now there is no exception: the button is one press.
