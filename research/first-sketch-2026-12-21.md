# A new, thin idea-to-code: first sketch

This is an opening position to argue with, not a plan. Nothing here is decided. The order follows what depends on what: first what the plugin is for, then what you see of it, then how it is built.

## 1. What should the plugin own?

Three sizes are possible. Each is shown on the same two jobs, so that you can compare them at work.

**Size A: forms and guards.** No phases. You say what you want, and the agent finds its own way. The plugin holds the forms (question, plan, report), the blocked commands and the journal.

**Size B: four short guides.** Size A, plus one page for each phase: Idea, Build, Verify, Ship. A page says what the phase must achieve, what must hold, and why. It does not list steps.

**Size C: a full process.** Like today, written again and shorter: its own readers, its own records, its own scripts.

| The job | A | B | C |
|---|---|---|---|
| **Small:** one new row in a table | The agent asks if something is unclear, writes test and code, shows you the result. Whether you see a plan first is up to the agent | A short plan for your yes. Test, code, one fresh read, your yes on the result | The same, through fixed steps and separate roles |
| **Large:** five parts, paused for a week | The agent must invent its own order. The journal helps it to resume. The big product questions may come late | Idea brings the product questions first. The journal and the plan carry the week. Build goes part by part | Works as today, with more ceremony |
| What you maintain | Least | A little more | Most |
| Main risk | Building before the right questions are asked | The guides slowly grow | We rebuild what we wanted to leave |

I lean to **B**. In Anthropic's own experiment two parts stayed useful when the rest was cut: the planning step before the work, and, for harder work, one check after it. Those are your Idea and Verify. In your runs, the product questions before the build were also where you disagreed with me most.

## 2. What you and the agent see (the public interfaces)

**Commands.** `idea`, `build`, `verify`, `ship` and `debt`. You can also just say it in words. The other twenty skills of today become parts of these or disappear. Antigravity support and the chief of staff go, as you chose.

**One folder for each run**, with files that a person can read:

```text
<run>/
  journal.md     choices, stops, surprises, links to thread, branch and pull request
  evidence/      reports and pictures
  saved/         the Inbox thread and the session files, copied by ship
```

**The forms**, one short file each: question, message, plan, report. Plannotator's own format, with no layer in between.

**No settings file, if possible.** Today there are 76 settings, and 22 of them are used nowhere. What an agent needs to know about a project (how to test it, how to start it, what is risky) can stand as a few sentences in the project's `AGENTS.md`. Without a settings file there are no versions and no migrations.

**The plan.** Open question: keep OpenSpec, or a shorter plan of our own? In two measured runs the plan folder had 954 and 2,275 lines, for 515 and 1,551 lines of product.

## 3. Architecture

```mermaid
flowchart TD
  You <--> P[Plannotator: questions, reviews, checklist]
  P <--> A[The agent]
  G[Four short guides and the forms] --> A
  A --> T[General tools: files, git, gh, tests]
  A --> J[Journal in the run folder]
  H[Guards: blocked commands] -. stop .-> T
```

The agent talks to Plannotator, git and GitHub directly. Code of our own exists for two reasons only:

- **Guards**, for what cannot be undone: throwing away uncommitted work, force push, merging, pushing before your approval.
- **Pure mechanics**, where nothing needs judgement: saving the thread and the sessions at the end. You keep the 30 days for session files, so a run that is open for longer than that has to save them earlier.

## 4. Language

Mostly plain text. If only two or three small scripts are left, the language matters little, and I would take **Python without extra packages**: it is there already, and the parts worth keeping are written in it.

It becomes a real question if the plugin should show something inside Claude Code itself, such as a panel. I have not looked into that yet. So I would settle the language after sections 1 to 3.

## 5. Program design

Too early. It follows once we know which code is left.

## 6. How we know that it is better

Replay three to five finished changes with the old and the new plugin, from the same starting point. Compare the hours spent waiting for you, the questions asked, the tokens used, and whether the known faults are caught.
