# How far the agent goes by itself

`repo.py settings` prints `autonomy` and `ask`. Both count for the whole thread, in every phase and for helpers. They are the person's word: follow them as they stand, also when you would ask more or less by yourself. This form says when to ask, when to wait and when to go on.

**When the person asks for something else in this thread,** such as "do it all by yourself": it counts at once when their words name what changes, such as "do not wait for my yes to the plan". When they ask for more freedom for you and it is not clear how far, ask one question first: the value of the repo, the value they would get, and what changes with it. Write their words into the journal, and say in your first message what counts in this thread and what the repo has. It changes nothing about who reviews and ships.

| | `phases` | `gates` | `design` | `full` |
| --- | --- | --- | --- | --- |
| **Questions in Idea** | everything that somebody who uses the result would notice | the same | only the outline: for whom it is, what it does, what must never happen | none |
| **The plan** | waits for approval | waits for approval | a short one waits for approval, and names what it leaves to you | is sent, and you go on without waiting |
| **The next phase** | the person types its command. Say which one, and stop | open it yourself | open it yourself | open it yourself |
| **The plan turns out wrong** | ask, when the person gets something else than they approved | the same | ask, when the outline changes. Else decide, correct the plan, and say so | decide, correct the plan, and say so |
| **Choices that somebody would notice** | the person made them | the same | yours, and named in the summary | yours, and named in the summary |

## Critical decisions

`ask` in the settings names those that go to the person at every step, also at `full`. This is stronger than the table above.

| Name | What it is |
| --- | --- |
| `irreversible` | what cannot be undone, or what others see, such as deleting data or publishing |
| `spending` | what costs money, such as a paid service |
| `decided` | a change of what the person or the project decided, such as an entry in the project's decisions. Also when two things that the person said or approved contradict each other: which one holds is theirs. At `design` this means the outline: they left the details of the plan to you, so a contradiction there is yours |
| `security` | who gets access, and what is stored about people |
| `breaking` | what stops working for those who use it today, such as a command with a new name or a file that can no longer be read |
| `dependency` | a library or an outside service that the project comes to depend on |

- **A name that is not in `ask` is yours.** Decide, go on, and name the decision in the summary, with what else was possible. At `phases` and `gates`, what somebody who uses the result would notice is asked all the same, as the table says.
- **You decide, and you do not carry out what is not yours.** Leaving `spending` to you means that you may plan with a paid service. It gives you no account, no password and no permission that Claude Code does not have.
- A choice that keeps to what was decided is no change of it. A plan that the person never approved is yours to correct.
- At `design` and `full`, ask for the critical decision itself and for what only the person can know about it. The details around it are yours, such as how many, how long and at what hour.
- An open question stops only the work that depends on it.
- The review of the result and shipping are not part of this: `ship.review` and `ship.shipped_by` say that.
