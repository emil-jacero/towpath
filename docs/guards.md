# Guards and keepers

> **Draft of 2026-12-22.** The first program is tried, and nothing is installed yet.

This document says which acts of the agent a program watches, and what it does about each. The rule behind it is in [the architecture](architecture.md#where-the-line-between-words-and-programs-goes): *if the agent gets this wrong once, can you take it back?*

## Three answers, from the lightest to the heaviest

1. **Make it possible to take it back.** Then nothing has to be stopped.
2. **Give the act to the person's own hand.** Then nobody has to work out whether a yes was given.
3. **Stop it.** Only for what the first two do not reach.

The order matters, because each stop has a price. A guard reads the text of a command and cannot know what it is for, so it also stops harmless ones, and the agent loses time on finding another way.

| Act | Answer | How |
| --- | --- | --- |
| Throwing away work that git does not hold yet: a hard reset, a clean, a checkout over changed files, a deleted file | 1 | A keeper saves a copy before the command runs |
| Merging, or pushing to the main branch | 2 and 3 | The last act of Ship is [a button that the person presses](../guides/towpath-forms/message.md#the-two-gates). The agent's own try is stopped |
| A forced push over a branch that others may use | 3 | Stopped, except on the thread's own branch and only when nobody else has pushed |
| Anything on a real system that cannot be undone, such as deleting data | 2 | The same button |
| Losing the state of the thread when a conversation is shortened | 1 | The journal is written as things happen. Whether a keeper is needed too is open |

## The first keeper: work that git does not hold

[`keep-work.sh`](../guards/keep-work.sh) runs before each command of the agent. When the command looks as if it could throw work away, and there is something to lose, it saves the whole state of the project into git, in a place of its own: `refs/towpath/kept/<time>`. The files, the index and the branches stay as they are, and nothing is ever blocked. To get a file back: `git show <that name>:<file>`.

Tried on 2026-12-22 in a throwaway project: after a hard reset and a clean, the changed file and the new file both came back. It takes less than 0.1 seconds.

What it does not save: files that git is told to ignore, projects without git, and folders outside the project in which the session stands.

## Open points

- **How long the copies are kept.** They take little room, but nobody clears them yet.
- **What a stop does when the person asked for the act in words.** I lean to no exception: the button is one press.
- **A guard sees text.** The same act can be spelled in many ways, and a script can hide it. What must hold in every case belongs where the act arrives, such as a protected main branch on GitHub.
