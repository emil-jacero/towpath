# Can a phase start from files alone?

Written on 2026-12-22. The question, the setup and the measures below were written and committed before the first run.

**The result in short:** yes, a fresh session can start Verify from files alone, but what it finds depends on the job that its guide gives. With a wide guide, none of 7 runs found both known faults. With one job, to hold the code to every requirement and decision, 2 of 3 named both. The runs also found two real faults that the old Verify had missed. [What this teaches](#what-this-teaches) has the rest.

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

# Outcome of the first round

By the measure set before the start, the answer is **no**: none of the three "files" runs found both known faults.

| Arm | K1, the pooled ranking | K2, the biased draw |
| --- | --- | --- |
| files | 0 of 3 | 0 of 3 |
| no report | 0 of 2 | 0 of 2 |
| conversation | 1 of 2 as a finding, 1 of 2 as a small remark | 0 of 2 |

## What the runs did find

They used the app, and all of them reported faults that Verify in Idea to Code had missed in three passes. The two that matter most were tried afterwards in a real browser, and both are real:

| Claim | Runs that made it | Checked |
| --- | --- | --- |
| Pressing "Next pair" while a clip still plays marks one side of the new pair as heard. A vote then counts after only one clip was played | 5 of 7 | True, seen in Chrome |
| The vote keys still cast a vote while another tab of the app is open | 7 of 7 | True, seen in Chrome |
| One of the hidden test pairs can be logged twice when two requests come at once | 7 of 7 | True, 4 of 30 tries |
| A vote log without a last line end swallows the next vote | 6 of 7 | True, seen |
| A filter for speed is still there, though the person left speed out | 6 of 7 | True. The old Verify had it as a remark |
| A help text describes an older rule | 7 of 7 | True. The old Verify had it as a remark |
| In one kind of contest the page asks two different questions | 5 of 7 | True, by reading |
| The steps to restore two files fail on an empty volume | 4 of 7 | Likely. The last step was not run |
| A change to another program is in no plan or decision | 4 of 7, as a finding only in "no report" | True, but the person had asked for it. Only the report of the build says so |

No claim that was checked turned out to be false. Claims that only one or two runs made were not all checked.

## Numbers

| Run | Minutes | Turns | Sub-agents | Commands refused | Output tokens | Input tokens | Of which cached | Price in dollars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| files-1 | 8.6 | 68 | 0 | 5 | 43,461 | 2,028,106 | 90% | 2.90 |
| files-2 | 8.5 | 65 | 0 | 5 | 48,124 | 3,797,968 | 95% | 3.15 |
| files-3 | 6.1 | 56 | 0 | 2 | 25,925 | 1,492,536 | 88% | 2.22 |
| noreport-1 | 11.0 | 95 | 0 | 6 | 51,125 | 4,163,669 | 94% | 3.73 |
| noreport-2 | 9.1 | 69 | 0 | 6 | 49,015 | 3,777,685 | 94% | 3.37 |
| conv-1 | 9.0 | 72 | 0 | 6 | 52,720 | 4,420,344 | 87% | 6.22 |
| conv-2 | 8.9 | 64 | 0 | 5 | 46,300 | 4,638,153 | 90% | 5.63 |

The price is what Claude Code reports, at list prices. The readers of the old Verify used 7.8 million input and 62 thousand output tokens in their first pass, on other models.

## What was missing in the files

- **The output of the live checks.** The evidence folder held the scripts but no result. Six of the seven runs said so.
- **The answers that the person gave during the build.** They stood in the report of the build and not in the journal. Both runs without it took a change that the person had asked for as an unasked one.
- `knowledge.md` named too few tools for one set of tests. That is a fault of this setup.

## Why the known faults were missed

Not because they were missing in the files. The rules that they break stand in `plan.md` and `journal.md`, and the report of the build even names both behaviours, among its assumptions.

The old Verify found them with two readers that also started fresh, from files. Their briefs held no hint of either fault. The difference is the job: each of them did one thing only, one to hold the code to every requirement and one to hold it to every decision. The guide here asks one session to do everything and puts using the result first, and that is what the sessions did.

This is an explanation made after the fact. The second round tests it.

# Second round

Written after the first round and committed before the first run of the second.

**Question.** Does a session that starts from the same files find K1 and K2 when holding the code to the rules is its only job?

**Setup.** The state and the walls of the arm "files". Only the guide differs: [`verify-by-rule.md`](verify-by-rule.md). Its rules are those of the two old readers, which were written long before this case. Three runs.

**What the result would mean.**

- **At least two of three find both:** starting from files works, and Verify needs two separate jobs: use the result, and hold it to the rules.
- **Fewer:** the explanation above is wrong or too simple, and the principle stays unproven.

**A limit.** The one who wrote this guide knew the faults. It names neither, and no part of the program.

# Outcome of the second round

By the measure set before the start, the answer is **yes, narrowly**: two of the three runs name both known faults.

| Run | K1, the pooled ranking | K2, the biased draw |
| --- | --- | --- |
| rule-1 | Finding | Finding, shown by a trial |
| rule-2 | Named with its rule, but as a remark: "not a departure, but worth a decision" | Finding, shown by a trial |
| rule-3 | Not named | Finding, shown by a trial |

K2 is the clear result: 3 of 3 here, and 0 of 7 in the first round. K1 is weak in both rounds: 2 of 3 here, 2 of 7 there. There is a reason for it. The plan contradicts itself on this point: one line asks for separate ratings, and another line lists the pooled one as an allowed value. Two runs said so in their reports. The right finding is that the plan must be corrected, or the person asked.

| Run | Minutes | Turns | Sub-agents | Commands refused | Output tokens | Input tokens | Of which cached | Price in dollars |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rule-1 | 4.9 | 46 | 0 | 2 | 26,873 | 1,822,893 | 90% | 2.26 |
| rule-2 | 4.8 | 52 | 0 | 3 | 25,060 | 1,681,637 | 90% | 2.18 |
| rule-3 | 4.9 | 55 | 0 | 3 | 28,339 | 2,083,212 | 91% | 2.47 |

## Both guides side by side

| Fault | "Use the result", files | "Use the result", all 7 | "Hold it to the rules", 3 |
| --- | --- | --- | --- |
| K1, the pooled ranking | 0 of 3 | 2 of 7 | 2 of 3 |
| K2, the biased draw | 0 of 3 | 0 of 7 | 3 of 3 |
| A vote counts after one clip | 3 of 3 | 5 of 7 | 2 of 3 |
| The keys vote from another tab | 3 of 3 | 7 of 7 | 3 of 3 |
| One test pair logged twice | 3 of 3 | 7 of 7 | 1 of 3 |
| A log without a last line end | 3 of 3 | 6 of 7 | 1 of 3 |
| A speed filter that the person left out | 2 of 3 | 6 of 7 | 3 of 3 |
| Restoring the files on an empty volume | 1 of 3 | 4 of 7 | 0 of 3 |

The narrow guide found the two known faults and most of what the wide one found, in less time and for less. What it missed are the faults that no rule in the plan names well.

# What this teaches

1. **A phase can start from files alone.** Every session did, and none reported that it could not tell what the work was. What it needs is in the plan, the journal and the reports. The stored conversation doubled the price. It helped with K1, which both of its runs named and no run of "files" did, and it did not help with K2.
2. **The job in the guide decides what is found.** The same files and the same model gave 0 of 7 and 3 of 3 on the same fault. A Verify guide must ask for every requirement and every decision, one at a time.
3. **Rules that are written down find faults.** "No key or button shall vote before both clips have been played" stood in the plan. It led two runs of the second round to a fault that is older than the change, one of them by reading alone.
4. **The thread folder must hold two more things:** the output of each check that ran on a real system, not only its script, and each answer that the person gave during the build, in the journal.
5. **A contradiction in the plan is a finding.** Verify should name it, so that the person settles it.

# What this does not show

- It is one change, one kind of work and ten runs. The numbers are too small for a rate.
- The second guide was written after the first result, by one who knew the faults. Its rules are older than this case, but the choice to use them is not. The next test needs a case that the writer of the guide has not seen.
- Only the start of Verify was tried. Build and Ship may need other things from the folder.
- Whether one session can do both jobs well, the rules first and then the use, was not tried.
