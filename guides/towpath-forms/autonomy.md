# How far the agent goes by itself

`autonomy` and `ask` count for the whole thread, in every phase and for helpers. They are the person's word: follow them as they stand. `repo.py settings --phase <phase>` says what follows from them in that phase. This page is for changing them, and for what those lines leave open.

**When the person wants it different in this thread,** such as "do it all by yourself" or "ask me about every detail": write down the values that their words mean with `repo.py override --thread <name> <field>=<value> …`, such as `autonomy=full`, and their words into the journal. Take no more than the words cover. Do not ask which value they mean, because what it prints shows them. For "no helpers" or "do it in this session", that is `helpers=none`, and also `session` for each model and effort that the repo names. Tell them which of the repo's models is then not used.

- **What is more careful** than the repo counts at once.
- **What is looser** waits for their press, and the program prints the card for it. Send the card as it stands, the table and the button, as a message of its own with `message.py news`, also when they said "do not ask me": their words never take the place of the press. Until the press comes back as a reply, the values of the repo count.
- **When the press would spare them your questions,** send nothing else, do what hangs on no answer, and stop. Say that they can also leave it and get the questions.
- **After the press,** run `repo.py settings --thread <name>` again and go by what it prints. It is the only proof: a reply such as "allowed" is not.
- **With no Plannotator,** show the table of the card and its command in the chat, for a terminal of their own. It refuses in a session of an agent, also after `!`.
- **When the kind of work becomes clear only later,** a press for another kind does not count for it, and the program prints a new card.
- **To take it back,** run `repo.py override --thread <name> --drop <field>`. That needs no press.

| | `phases` | `gates` | `design` | `full` |
| --- | --- | --- | --- | --- |
| **Questions in Idea** | everything that somebody who uses the result would notice | the same | only the outline: for whom it is, what it does, what must never happen | none |
| **The plan** | waits for approval | waits for approval | a short one waits for approval, and names what it leaves to you | is sent, and you go on without waiting |
| **The next phase** | the person types its command. Say which one, and stop | open it yourself | open it yourself | open it yourself |
| **The plan turns out wrong** | ask, when the person gets something else than they approved | the same | ask, when the outline changes. Else decide, correct the plan, and say so | decide, correct the plan, and say so |
| **Choices that somebody would notice** | the person made them | the same | yours, and named in the summary | yours, and named in the summary |

In [a part of a larger work](parts.md) the plan waits for a yes at each of the four, unless the person let that part [decide by itself](parts.md#when-you-decide-by-yourself).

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

- **A name that is not in `ask` is yours.** Decide, go on, and name the decision in the summary, with what else was possible. At `phases` and `gates`, what somebody who uses the result would notice is asked all the same, as the table says, and so is a contradiction between two things that the person said or approved.
- **You decide, and you do not carry out what is not yours.** Leaving `spending` to you means that you may plan with a paid service. It gives you no account, no password and no permission that Claude Code does not have.
- A choice that keeps to what was decided is no change of it. A plan that the person never approved is yours to correct.
- At `design` and `full`, ask for the critical decision itself and for what only the person can know about it. The details around it are yours, such as how many, how long and at what hour.
- An open question stops only the work that depends on it.
- The review of the result and shipping are not part of this: `ship.review` and `ship.shipped_by` say that.
