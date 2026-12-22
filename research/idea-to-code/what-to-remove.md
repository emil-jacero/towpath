# What to remove from idea-to-code

Written on 2026-12-21. It rests on six read-only reports (attached), 15 run logs, 97 build reports and the verify findings of 21 finished changes. "Skill" means the text that tells an agent how to work. "Script" means a program of the plugin that the agent runs.

## The short answer

You were mostly right. The rules about **how to do the work** and **how to record it** are in the way. The rules about **what you decide** and **what must never happen** are not, and they are short.

About 70% of the skill text can go, and about two thirds of the script lines. These are targets, not measurements. The four phases stay, and so do both of your approvals.

I would not do it in one blow. I suggest four steps, each tried on a real product run before the next. The first step is small and should give most of the gain.

## What is in the way

Strongest first. Each line was measured in your own runs.

| What | What it cost | What it gave |
|---|---|---|
| Asking you about commits that cannot be changed any more | 216 recorded answers | All 216 say "keep" |
| Verify stops on any open finding, however small | A stray at sign in the plugin's own notes: 2 extra rounds, 16 sub-agents, 2 questions to you | Nothing |
| A full team of 7 or 8 readers in every full round of verify | 17 sub-agents for two passages of one docs page | One finding: a missing line in the plan |
| A background program that reads each message and suggests notes | 436 model calls since 18 December | 66 suggestions judged, 3 kept |
| A lock that stops the code writer from touching tests | 4 product builds took a detour for formatting; one lock blocked the fix itself | No case found where it caught anything |
| "The main session writes no code" | A one-row table change: 22 sub-agents, 11 commits | A rule that nobody can show helps for small work |
| One open question stops all work | 4 and 13 hours in one run | Safety only where the work depends on the answer |
| Typed records with ids, links and fixed words | About a quarter of one session's output went through the plugin's scripts, part of it content worth writing anyway | More than a third of all records are read by nothing |

## What must stay

These hold a real risk back, and most fit in a sentence each.

- **Your decisions:** scope, public names and contracts, breaking changes, security trade-offs, new libraries.
- **Your two approvals:** the plan before the build, the result before it goes out. An approval covers only what you were shown.
- **Product questions before the build.** In the Idea phase you went against my recommendation 20 times out of 140. In one run you did so on three of the first four questions.
- **Tests first, seen failing for the right reason**, with expected values from the plan and not from the code.
- **No silent gaps:** no dropped task, no test weakened without saying so, no special case that only makes a test pass.
- **One independent read of the finished change.** In ten changes it found four of the five real behaviour faults in its first round. The fifth was made by a fix, so a code fix gets a second look too.
- **Protection of your work:** your uncommitted files, your branches, no private paths in a public repo, the breaking-change note in the merge text.
- **The forms you read:** questions, messages, reports, plans, glossary entries and decision records.

And one rule is **missing** today: the main session reads the code before it commits. The sessions that did it unasked found the worst faults.

## How a run would look

The same small change, one row in a table with its test. "Today" was measured on 19 December. "After" is a sketch.

| | Today | After step 3 |
|---|---|---|
| Rules read before the plan | 65 KB | one short guide for the phase |
| Messages with only a stage diagram | 4 in half a minute | none; the checklist shows the place |
| Who writes the code | two sub-agents, with 15 KB of instructions | the main session, tests first |
| Verify | full teams of readers | one independent reader |
| Questions about form | possible in each round | none; the agent fixes it or lists it |
| Your approvals | plan and result | plan and result |

For large work the agent may still start separate writers and several readers. It chooses by size and risk, and says which it chose.

```mermaid
flowchart LR
  I[Idea: facts, the questions that matter, a plan] --> P{You approve the plan}
  P --> B[Build: tests first, read the code before each commit]
  B --> V[Verify: one independent read, fix what matters, reread the fix]
  V --> R{You approve the result}
  R --> S[Ship: merge text, checks, save the record]
```

## The record, and your improvement system

Most of today's log can be rebuilt afterwards from the session files, the Inbox thread and git. I checked what cannot. Four things are lost unless the agent writes them down during the run:

1. **The links:** which sessions, thread, branch and pull request belong to the run.
2. **Each choice that could have gone another way:** why, what was dropped, and what would make it wrong.
3. **Each stop:** why, and what comes next.
4. **Surprises:** where the plan was wrong or a rule got in the way. Nothing records this today, and it is what your improvement system needs most.

So one plain file for each run, a **journal**, takes the place of the typed log. It also lets a new session pick the run up after a week. An entry could look like this:

```markdown
## 2026-12-21 22:10 Choice
Keep one independent reader in verify, not zero.
Why: it found four of five real faults in its first round.
Dropped: no reader (cheapest); the full team (no gain seen for small changes).
Wrong if: a run without a reader shows the same faults caught.
```

Your questions and answers stay in the thread. At the end, Ship saves the thread and the session files into the run folder. With Plannotator off, the agent writes questions and answers into the journal.

**One thing cannot wait.** Claude Code deletes session files after 30 days by default, and no other value is set here. Almost everything from before 22 November is already gone.

## The four steps

**Step 1. Stop what hurts.** Small edits, one release.
- Turn the background program off.
- Verify stops only for what matters: wrong behaviour, a missing test, docs that mislead a reader, or a broken decision of yours. The agent fixes the rest or lists it in one line.
- No findings about old commits, marker comments in tests, or the form of a plan you approved.
- Readers by size and risk. Later rounds read only the fix.
- The lock goes. A wrong test may be corrected, and the agent says which one and why.
- The main session may write small changes itself, and reads the code before each commit.
- An open question stops only the work that depends on it. A clear choice that can be undone is made and told in one line, which Plannotator collects for you.
- No message that holds only a stage diagram.

**Step 2. The journal takes the place of the log.** The agent writes its own question cards. Nine scripts go (about 4,000 lines), and the 152 KB manual of the log goes with them. A small command stays for the checklist.

**Step 3. Write each phase again, short.** Not trimmed, but written fresh from the list "What must stay": the aim, what must hold, and the forms. This covers 39 files, 404 KB today, with about a third of that as the target.

**Step 4. Setup.** It asks about 30 questions for each repo today. It should find out what it can, use defaults, and ask only the rest. A new optional setting no longer needs a new version, a migration and a test record.

**The cut has a cost of its own.** The plugin has 769 written requirements, and many of them describe what the skill text says. I would delete those together with the text, and keep requirements only for scripts. Otherwise each cut has to be made twice.

## Five rules that came from you

The plan loosens or drops five things that you once asked for or approved. I would not touch them without your word.

| Your rule | When | What the runs show | What I propose |
|---|---|---|---|
| A message with a diagram at each stage | 17 December | Small runs get several within seconds; you asked one run "Did you just speedrun the idea phase?" | Drop the messages. The checklist shows the place |
| A separate, stronger writer for the tests of every slice | 6 December, because its tests fail for the right reason more often | Checking that a test fails first does find bad tests. Whether a second writer is needed was never compared | Keep the check always. Keep the second writer for critical behaviour; elsewhere the agent chooses |
| Every question, answer and choice is recorded in the log | 12 December, so that a new session can go on after a week | The thread holds the questions and answers already, more completely than the log | Thread plus saved copy for questions and answers; the journal for choices |
| A program that finds choices the agent forgot to record | 12 December, on my recommendation | 3 of 66 suggestions kept | Drop it |
| Every small observation of verify goes into the debt log | 14 December | 495 open entries, 26 closed | Only what is worth your time later |

## The other two ways

| | What it means | For it | Against it |
|---|---|---|---|
| Only step 1 | Keep the log and the scripts, loosen the rules | Smallest risk, one release | The scripts and long texts stay, and you keep maintaining them |
| **All four steps** (my pick) | Loosen first, then replace part by part | Each step is tried on real work, and you can stop after any of them | Two styles stand side by side for a while |
| Start over | A new, thin plugin of a few files beside the old one | The fastest way to something small and clean | All at once: a guard that was forgotten shows only when it is missed |

## What I am not sure of

- **No run was ever made without these rules.** The numbers show what the rules cost and what they caught. They do not prove that a run without them is as good. That is why each step gets tried on a real run, compared on four things: hours spent waiting for you, questions asked, sub-agents started, and faults found late.
- **Agent-written cards forget parts.** Of the cards that agents typed earlier, 67% lacked a part that our rules ask for, against 29% from the script. I follow your choice, with a short form guide, and will watch it.
- **One writer or two.** Every build so far had a separate test writer, so nobody can say whether one is as good.
- **The sorting of findings** was one reader's judgement.

## Work already under way

- **"build-verify-reports"** (pull request 93) is in verify now, and it changes the same skills. I would let it finish and start after it. Its aim, a quiet build and findings in plain words, fits this plan.
- **"guided-review"** (pull request 77) is parked. It would split your final review into three. Look at it again after step 1.
- **"hosted-platform"** (pull request 94) is mostly separate.

## The evidence

- [Idea phase](reading-idea.md), [Build](reading-build.md), [Verify and Ship](reading-verify-ship.md), [setup and the skills around the flow](reading-around.md), [scripts and hooks](reading-tools.md), [two real runs step by step](reading-runs.md)
