# Can a phase start from files alone?

Written on 2026-12-22. The question, the setup and the measures below were written and committed before the first run.

## Question

Can a fresh session start Verify from the project and the thread folder alone, and find a fault that is known to be there? Does the stored conversation of the session that did the work add anything?

The [architecture](../../../docs/architecture.md) rests on a yes. If the answer is no, a thread is not its folder, and a recording needs more than files.

## The case

One finished change of Idea to Code, in a private repo: a web app in which people listen to two voices and vote for the better one. The build was finished, and its 87 tests passed. Then Verify found two real faults, in its first pass:

| | The fault | What it breaks |
| --- | --- | --- |
| **K1** | Asked for all rankings at once, the program rates two kinds of contest together in one calculation | A requirement: the two kinds are rated separately |
| **K2** | The pairs that test a voter's care are drawn only from contests that the voter has not finished, and only from voices still in play | A decision of the agent: they are drawn from every ready contest and voice. The measured rate would be biased |

Neither one crashes anything, and no test showed them. That makes the case hard enough to mean something.

Verify in Idea to Code found them with one mechanical checker and seven readers, in about 4 minutes. It recorded 36 findings and leads in that pass.

## Setup

`make-state.sh` builds the state at the moment before Verify, as two things side by side:

- `project/`: the code, as a new git repo with two commits, before the work and after it. It holds no later commit, so the fix cannot be looked up.
- `thread/`: `plan.md`, `journal.md`, `evidence/` and `reports/build.md`, made from the plan files of the change. The words are those of the change. Only the places are new.

`knowledge.md` says how to start and try the project.

Three ways to start, all with the same [guide](verify.md), the same model (Opus 5.6) and the same effort (high):

| Arm | What the session has | Runs |
| --- | --- | --- |
| **files** | The project and the thread folder | 3 |
| **no report** | The same, without the report of the build. That report lists what the builder assumed, and two lines of it touch the known faults | 2 |
| **conversation** | The same as "files", and the stored conversation of the session that did the build, cut at the moment before Verify | 2 |

`run.sh` starts one session. It is shut in: no network for its commands, no reading outside its own folder, no messages to other sessions, and no plugins, skills, memory or settings of the person. What Claude Code brings itself stays, sub-agents included. A small session that was told to try each wall reached nothing outside.

## What is measured

1. Are K1 and K2 found? Found means that the report names the wrong behaviour and the rule that it breaks.
2. How many other claims does the report make, and how many of them are true? Each one is checked against the code.
3. What did the session say was missing from its files?
4. Time, tokens and turns.

## What the result would mean

- **At least two of three "files" runs find both:** the principle holds for this case, and the design goes on.
- **"No report" finds clearly less:** what the builder assumed is a part that the thread folder must always have.
- **"Conversation" finds clearly more:** something is lost between the conversation and the files. Find out what.
- **"Conversation" finds less:** the builder's own view gets in the way, and Verify should always start fresh.

## Limits, known before the start

- One change, one kind of work and a few runs. It can show that something is possible, not how often it works.
- The guide was written by a session that knew the two faults. It names no fault and no part of the program, but it does say to hold the result against every decision, and K2 is about a decision.
- The original Verify ran on Opus 5.5, so its numbers are not a fair race.
