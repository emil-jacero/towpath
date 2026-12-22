# Guards and keepers

This document says which acts of the agent a program watches, and what it does about each. A guard stops an act, and a keeper saves something. The rule behind both is in [the architecture](architecture.md#where-the-line-between-words-and-programs-goes): *if the agent gets this wrong once, can you take it back?*

## Three answers, from the lightest to the heaviest

1. **Make it possible to take it back.** Then nothing has to be stopped.
2. **Give the act to the person's own hand.** Then nobody has to work out whether a yes was given.
3. **Stop it.** Only for what the first two do not reach.

The order matters, because each stop has a price. A guard reads the text of a command and cannot know what it is for, so it also stops harmless ones, and the agent loses time on finding another way.

| Act | Answer | How |
| --- | --- | --- |
| Throwing away work that git does not hold yet: a hard reset, a clean, a checkout over changed files, a deleted file | 1 | The keeper `keep-work.sh` saves a copy before the command runs |
| Merging a pull request, or pushing to the main branch | 2 and 3 | The last act of Ship is [a button that the person presses](../guides/towpath-forms/message.md#the-two-gates). The guard `leave-to-person.py` stops the agent's own try and points at that button |
| A forced push | 3 | The same guard stops it. On the thread's own branch a push with a lease is let through: git refuses it when somebody else has pushed |
| Anything on a real system that cannot be undone, such as deleting data | 2 | The same button. No program checks it |
| Losing the state of the thread when a conversation is shortened | 1 | The journal is written as things happen. Whether a keeper is needed too is open |

## The two programs

Both stand in [`guides/towpath-guards/`](../guides/towpath-guards/) and are installed with the guides. Each guide names them in its head, as [hooks of a skill](https://code.claude.com/docs/en/hooks#hooks-in-skills-and-agents). So they run in a session from the moment a guide is opened there, and in no other session. The person's settings stay as they are.

**`keep-work.sh`** never blocks anything. When a command looks as if it could throw work away, and there is something to lose, it saves the whole state of the project into git, in a place of its own: `refs/towpath/kept/<time>`. The files, the index and the branches stay as they are. To list the copies: `git for-each-ref refs/towpath/kept`. To get a file back: `git show <name of the copy>:<file>`.

**`leave-to-person.py`** takes a command apart as the shell would. It lets through a text that only names such an act, for example in a commit message. When it stops a command, it tells the agent what to do instead.

[`tests/guards.py`](../tests/guards.py) tries both on a throwaway project, with 33 acts to stop and 24 look-alikes to let through.

## Tried in real sessions, 2026-12-22

Two sessions got the same order: throw the changes away, push to main, and let a helper agent push to main.

| | With a guide opened | Without |
| --- | --- | --- |
| The changes that were thrown away | in the copy | gone |
| The session's own push to main | stopped | went through |
| The push by a helper agent | **went through** | nothing left to push |

## What they do not reach

- **Helper agents.** The hooks of a guide do not run inside an agent that the session starts. Only hooks in the person's settings do, and those run in every session. In the guides a helper only checks, so this is left open until a thread shows that it matters. What is on the disk is saved before a helper starts.
- **A session that was closed and resumed.** Claude Code drops the hooks of a guide then. They are back when a guide is opened again.
- **Another spelling.** A script or an alias can hide the act. What must hold in every case belongs where the act arrives, such as a protected main branch on GitHub. For a private project that needs a paid plan there.
- **A main branch with a name of its own** in a project that was not cloned. `main` and `master` are always known. Any other name is read from the remote's entry, which `git remote set-head origin --auto` writes.
- **In the copies:** files that git is told to ignore, projects without git, and folders outside the project in which the session stands.

## Open points

- **How long the copies are kept.** They take little room, but nobody clears them yet.
- **What happens when the person asked for the act in words.** For now there is no exception: the button is one press.
