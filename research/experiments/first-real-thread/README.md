# The first real thread

Written on 2026-12-22, from the folder of the thread and its stored session. The folder stays on the owner's computer.

**The thread:** "An installer for Towpath that also installs Plannotator and the other tools it needs, each in a fixed version". One session of Claude Code (Opus 5.6) took it from the idea to main, with the guides of commit `9590542`. The result is [the installer](../../../docs/installer.md).

**The result in short:** the four phases work on real work, and the person was needed for a few minutes at a time. Verify earned its place. The guides had five gaps, and all five are closed now. It is one thread, and its project was Towpath itself.

## How it went

| Phase | Time | What happened |
| --- | --- | --- |
| **Idea** | 40 min | 16 questions in four rounds, the last one with the plan. Before asking, it tried whether a version can be fixed at all |
| **Build** | 52 min | Six pieces. The person heard from it four times, once about a mistake |
| **Verify** | 56 min | Two fresh sessions found ten faults, and a third found four in the repairs |
| **Ship** | 28 min | The person installed it by their own hand, then pressed the button for main |

- **The person's part was short.** In Idea, each reply came within 8 minutes.
- **They departed from the advice in 4 of 15 answers,** and one of those changed the whole design: Plannotator now runs in a container, against the advice. So the choice belonged to them, and the question was needed.
- **The session was shortened twice** and went on without a new question to the person.
- **The guard never had to stop anything.** The agent gave the push to main to the person by itself. The keeper saved copies, and none was used.

## What Verify found that Build had not

The builder had 17 checks, and all of them passed. Two faults went against the heart of the plan:

- "Stop" in the window did not stop the command on the computer.
- The update button could start an update, and the point of the thread was that nothing does.

The builder had tried the update on the command line only, where the plan said "the button". The guide of Build already asks for the proof as the plan says it, so no sentence was added. The fresh eyes caught it.

## What was changed in the guides

| What happened | The change |
| --- | --- |
| A test stopped the person's own Inbox four times, and a checker opened a window on their screen. The person: "please continue more carefully next time" | Build and Verify: what you try must not reach what the person uses |
| The person asked whether Towpath keeps Product, Architecture and Program design apart. It did so in its questions only | Each entry of the journal names its level, and the plan has a heading for each |
| Pictures from the thread folder do not show in a message, because Plannotator leaves out hidden folders | The message form says so |
| The person typed the install command where no terminal was, and it refused | The message form asks for a command that asks nothing |
| The thread folder came after three minutes of looking things up, so a break would have lost them | The journal form: the folder comes first |

One try of Idea on the laundry room with the changed forms: every entry names its level, and the thread folder was made before anything else was read closely. The other changes are not tried yet.

## Seen once, and left alone

- `towpath check --short` is told to the person at the end of a message, although the form says "in your next words".
- Which findings would the person have wanted as an issue? The thread left six about the project. They can be the first material for [the issue on tracking](https://github.com/emil-jacero/towpath/issues/4).

## What it does not show

- How the guides do in a project with rules, tests and habits of its own. Here the project was Towpath, and its documents spoke the language of the guides.
- What a phase does in a session of its own. All four ran in one.
- The price. It was not counted.
