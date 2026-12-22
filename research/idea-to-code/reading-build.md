# The skills that build: what they do for a capable agent, and what they cost

Read at `f4d834b2` (0.17.0): `build`, `slice-build` (every `.md`), `tdd`, `codebase-design`, `prototype`, `diagnosing-bugs`. Paths are relative to `skills/`, and `SB/` stands for `slice-build/`.

Beside the text I used what the builds left behind:

- 97 archived `build-report.md` files: 58 of product repos and 39 of idea-to-code. The 58 product builds hold about 188 slices.
- The 25 run folders with a `commands.jsonl`, the `findings/` folder and `effort.json` of this evidence step.
- Two real build sessions, traced call by call: `opm-portal/portal-major-reason` (2026-12-19, 0.16.0) and `an infrastructure repo/assistant-arena` (2026-12-21, 0.16.0).

The build reports are written by the sessions themselves. A slip that no session reported is not in my counts.

## 1. The files

The shares are my estimate: I gave each long line one or more classes and counted bytes. Read them as plus or minus 10 points.

| File | Bytes | Rough share | Verdict | Why |
| --- | --- | --- | --- | --- |
| `build/SKILL.md` | 5,453 | FACT 46, BOOKKEEPING 32, REPAIR 13, other 9 | shrink to a guideline | Which change, which repo, where the plan is, who starts verify: useful. The start checks and event calls are bookkeeping. |
| `SB/SKILL.md` | 16,440 | BOOKKEEPING 41, METHOD 25, FACT 23, GATE 6, REPAIR 5 | shrink to a guideline | The facts on `design.md`, `tasks.md` and `i2c.yaml` stay. The seven parts (a) to (g) are the ceremony of section 2. |
| `SB/BRIEFS.md` | 25,205 | METHOD 69, BOOKKEEPING 20, GATE 8, FACT 2, REPAIR 1 | shrink to a guideline | About ten lines hold real rules (section 4). The rest scripts what a writer reads and reports. |
| `SB/CHECKS.md` | 30,653 | BOOKKEEPING 60, REPAIR 18, METHOD 10, GATE 7, FACT 6 | mostly `remove` | Keep Default branch, Fresh base and the base-failure rule, short. The verify lock script and the answer records serve only themselves. |
| `SB/FAILURES.md` | 13,815 | METHOD 38, GATE 30, BOOKKEEPING 25, FORM 5, FACT 3 | shrink to a guideline | Keep: when to stop, when to ask, do not lose work in a stash. Remove the counted retries by fresh writers. |
| `SB/FIX-ROUND.md` | 17,398 | BOOKKEEPING 40, METHOD 28, GATE 17, REPAIR 10, other 4 | shrink to a guideline | One paragraph (line 17) is 3,250 bytes. The useful part: sort findings, ask the owner about spec changes, three rounds, then ask. |
| `SB/READERS.md` | 13,583 | BOOKKEEPING 55, METHOD 30, FACT 12, GATE 3 | shrink (verify's reader decides) | Three of the ten mechanical checks police only the plugin's own marks. |
| `SB/BEFORE-FIRST-SLICE.md` | 4,032 | BOOKKEEPING 39, GATE 35, REPAIR 13, FACT 12 | keep, shorter | Holds real guards: right branch, unrelated changes in the tree, plan gate, baseline run. |
| `SB/AFTER-LAST-SLICE.md` | 3,726 | FORM 39, METHOD 24, BOOKKEEPING 20, GATE 12, FACT 5 | keep as a form | The report list is a good template. The separate docs writer is optional. |
| `SB/NO-SPECS.md` | 2,591 | FACT 54, BOOKKEEPING 24, METHOD 22 | fold into the guideline | It exists because the main path is too strict: 43 slices used its `Text-Only` escape. |
| `tdd/` (3 files) | 9,733 | METHOD about 80, FACT 10, BOOKKEEPING 10 | shrink to a guideline | Good content that current models know. One rule in it is in the way (case 9). |
| `codebase-design/` (3 files) | 12,304 | FACT (vocabulary) about 55, METHOD 45 | keep | Loaded 3 times since 18 December, on purpose, by the Idea phase. Harmless. |
| `prototype/` (3 files) | 19,555 | METHOD about 65, FORM 20, FACT 15 | keep `SKILL.md`, shrink `LOGIC.md` and `UI.md` | The README form of a check (Hypothesis, Setup, Run, Outcome) is in use: 51 evidence files carry its verdict line. |
| `diagnosing-bugs/SKILL.md` | 10,220 | METHOD about 85, GATE 10, BOOKKEEPING 5 | shrink to a guideline | No load in any session of `effort.json`. Good advice, written as phases with stops. |

The ten build files together hold 132,896 bytes: BOOKKEEPING 40 %, METHOD 30, GATE 11, FACT 10, REPAIR 7, FORM 2. On 2026-11-24 the plugin's first commit held 52,885 bytes for the same job. The text grew 2.5 times in four weeks.

A session that follows every pointer reads about 86 KB here plus about 89 KB in `grilling`, `inbox`, `commit`, `context`, `owner-gate` and `writing-for-owner` before its first slice. Real sessions do not: the opm-portal build never opened `FAILURES.md` and only searched `CHECKS.md`.

## 2. One ordinary slice, step by step

Roles: 3 (session, test writer on Opus, code writer on Sonnet). Briefs: 2, together 15 to 16 KB of prompt. Commits: 2. Checks: 9. "Product" means that the step changes or tests the product.

| # | Step | Part | Serves |
| --- | --- | --- | --- |
| 1 | `context-send stage "Tests first" --slice S<n>` | start | process: the owner sees progress |
| 2 | Check 1: the boxes of the slice it depends on are ticked | (a) | process: slices run in order, so the session has just ticked them |
| 3 | Fill the test-writer brief (about 8,000 characters) | (b) | process |
| 4 | Test writer: loads `tdd` and `tests.md`, reads the plan, writes tests with a `Scenario:` and a `Fails when:` line each, runs them, reports a table | (b) | **product: the tests**; the two lines and the table are process |
| 5 | Check 2: the session runs the new tests again and reads why each is red | (c) | **finds faults** |
| 6 | Check 3: the tree holds no production change (after a break of a guard test) | (c) | process |
| 7 | Add the items to `build-record.md` | all parts | process |
| 8 | Load `commit`; tests commit with the trailer `Tests-For: S<n>` | (d) | **product: commit 1**; the trailer is process |
| 9 | Check 4: read the trailer block back | (d) | process |
| 10 | `context-send stage "Code" --slice S<n>` | start | process |
| 11 | Fill the code-writer brief (about 7,500 characters) | (e) | process |
| 12 | Code writer: writes code, runs the test command, breaks the code once per critical test, reports nine headings | (e) | **product: the code** |
| 13 | Check 5: the test lock, up to four git commands | (f) | process: it has never fired (case 2) |
| 14 | Check 6: the test command again, by the session | (g) | finds faults, though the writer just ran the same command |
| 15 | Check 7: each task has a place in the writer's report | (g) | process |
| 16 | Tick the boxes; check 8: `openspec instructions apply --json` reads `done` | (g) | process |
| 17 | Check 9: the check command (lint and so on), inside `commit` | (g) | **finds faults** |
| 18 | Code commit with `tasks.md` | (g) | **product: commit 2** |
| 19 | `context-send say` for the closed slice; record | (g) | process: the owner sees progress |

Four of the 19 steps change the product (4, 8, 12, 18). Three find faults in it (5, 14, 17). Twelve serve the process.

**One step is missing: the session reads the diff.** No line of these skills asks for it. The sessions that did it unasked found the most serious faults in the reports. In `phases-review-ship` S5, `merge` answered `clean` with exit 0 when the remote could not be reached, and every test was green. Similar catches: `build-apply-lessons` S4, `idea-stages-and-ledger` S8, `idea-adr-and-glossary` S4 (three faults), `config-form` S7.

**Measured, the smallest case.** `portal-major-reason` adds one row to a table. Slice S1 took 4 min 21 s, 11 session calls (two of them start the writers) and 15 calls inside the two sub-agents. The code commit is 4 lines of Go and 3 of `ROADMAP.md`. The code-writer brief already held both sentences of the new row word for word, so the session paid 7,772 characters of prompt for an edit that it could have made itself. The whole change, idea to archive: 22 sub-agents, 11 commits, about 85 lines of product and tests, about 560 lines under `openspec/`.

**Measured, a normal case.** `assistant-arena` S1 took 7 min 43 s and 15 session calls. The test writer made 18 calls in 215 s, the code writer 16 calls in 113 s. Here the two writers did real work: 15 tests in 419 lines, and a code commit over the server, the page and the arena list (153 lines added, 543 removed).

## 3. What is in the way

**1. The past-commit question: 211 asked, 211 times "keep".**
`SB/FIX-ROUND.md:18`: "Put one question per commit to the owner [...] No option offers a fix, because the flow never amends."
All 211 `Answer: past` records in the reports say `keep`. Typical reasons: no scope, a title of 74 characters, a body that restates the diff. The owner has given standing answers to stop them ("standing answer of 2026-12-12 on commit scopes"). In `platform-major-refusal`, five of nine verify questions were of this kind, and they sat in the message that held pass 1 for 2 h 10 min. The commits are gone at merge anyway: since 1 December, `main` of the five main product repos took 151 squashed pull requests and 4 merge commits. `past_commits` is also the most frequent check in the product findings (133 of 575 records), only to repeat the answers.
Class: REPAIR (`bcb83a5e`, 25 November), after a review found a message that broke the rules and nobody could close the finding. *Without it:* the agent rewords its own unpushed commit, or leaves it.

**2. The test lock and its machinery: no hit in 97 reports.**
`SB/SKILL.md:95`, `SB/CHECKS.md:104-185`, `SB/READERS.md:27`. 83 of 97 reports mention the lock. I found none where it caught a writer that had changed a test. The four `lock` answers of the owner are all `keep`: a deliberate removal of old test files, generated files, a broken trailer. The lock at verify needs an 8 KB section with a 27-line shell script, whose text warns that Claude Code may refuse to run it (`CHECKS.md:139`).
It also blocks good work. In `assistant-arena` the program under repair was listed as a test file, so the lock forbade the fix. The session edited `i2c.yaml` and recorded a decision; verify then reported that edit as unasked work; the owner got a question; a task 6.3 was added. *Without it:* one `git diff --stat` on the test paths, which the session reads anyway.

**3. A locked test file with a lint error: a full detour for two line breaks.**
`commit/SKILL.md:32` lets the tests commit skip the check command, and `SB/BRIEFS.md:87` says "Leave every test file and test fixture exactly as committed". So lint errors in tests show only at the code commit, where nobody may fix them. This happened in 4 product builds (`cli` diff-owner-runtime S2; `opm-controller` install-page S1, platform-major-refusal S2, library-json-render-output S1) and once just before the commit (`docs-kit`). The price each time: stash the code, start a fresh Opus test writer, red check, second tests commit, pop the stash, often a fresh code writer, all to wrap a line at 120 characters. *Without it:* run the linter on the tests before their commit, and let the code writer fix form but not assertions.

**4. The dispute round: the code writer was right every time.**
`SB/FAILURES.md:21-26`. I counted 22 disputes, and all 22 rulings back the code writer. In one more case (`context-reconcile` S3) the session itself kept the tests. The evidence was always plain: a wrong path in a fixture, a word check that no code could pass. *Without it:* the code writer corrects the test, cites the spec line and says so in its report; the session reads that diff. A case where the spec is unclear still goes to the owner.

**5. "You write no test and no code."**
`SB/SKILL.md:12`. It forbids the cheap way for small work (section 2, the table row). Sessions break it when it is plainly silly: in `build-apply-lessons` the session wrote the fixes itself "because each fix was one sentence that the owner's answer set". *Without it:* the session edits small things and sends large slices to a sub-agent, to save its own context.

**6. Marks in test comments that cost whole verify rounds.**
`SB/BRIEFS.md:42` and `SB/READERS.md:30-31`: a missing or repeated `Scenario:` or `Fails when:` line is a finding. 27 findings of this kind exist, and all went to a fix round. In `diff-owner-runtime`, pass 2 found one thing: the `Scenario:` lines stood on the table rows and not before the first statement (F20). That started fix round 2, a commit of four comment lines, and a third pass with all 16 checks. *Without it:* the test name says what it covers, and a reader judges whether it can fail.

**7. A plan fault stops the build until the owner approves the plan again.**
`SB/FAILURES.md:20`: "the build stops, and no question goes to the owner now." In `platform-major-refusal` S2 the "flaw" was that a docs page already had a test that the plan had missed. The session answered its own question in 7 seconds ("Through the existing install page test"), rewrote three plan files and waited at a second plan gate from 21:12 to 08:55. The slice then took about 8 minutes. *Without it:* the agent corrects a test seam, a task or the order itself and notes it. Only a change of a requirement, of scope or of an owner's answer goes back to the owner. This is a rule the owner once asked for, so it needs the owner's word.

**8. Machinery for keys that no repo sets.**
None of the 125 `i2c.yaml` files under `~/dev` (worktrees included) sets `test_scope`, `property_tool`, `test_strategy`, `planted_bugs` or `doc_examples`. All 137 logged `test_scope` runs ran the whole suite. So `May affect`, `Added to the test list`, `--add`, `runner.py list`, `runner.py find` (it refuses with 125 without the key) and the per-slice seconds in the report have never worked as designed. They cost text in both briefs, in the plan format and in the red check. `library/core-major-check` ran its whole suite 43 times in one change, 46 minutes in all. *Without it:* the agent runs the package it changed, as the opm-portal session did (`go test ./internal/health`), and the whole suite once at the end.

**9. Questions where the agent should go on.**
- `SB/CHECKS.md:212`: a command may run "in a changed form only after the owner answered". A too new `golangci-lint` stopped `diff-owner-runtime` at Set-up; with a second question it waited 2 hours. The slices, the docs and the report then took 33 minutes. Four days earlier, `refuse-catalog-core-mismatch` put the pinned version first on the path, noted it and went on. That was the better judgement.
- `SB/CHECKS.md:200`: a known failure on the default branch is asked again in each change. `apply-staging` of `cli` was put to the owner in at least four changes, with the same answer in substance.
- `tdd/SKILL.md:25`: outside a change, "one question per seam". The `debt` skill sends each code fix through this.

**10. Rules that contradict each other or the tool.**
- `SB/SKILL.md:18`, `BRIEFS.md:5`, `FIX-ROUND.md:5` and `READERS.md:5` say "you name no model". `grilling/MODELS.md:27` says "the session names the model of the size on each sub-agent call". The result: 33 of 114 sub-agent calls of product builds named no model and ran on the session's model. In opm-portal both writers and all readers ran on Opus. In `platform-major-refusal` a session noted its correct call as a breach ("started with a model named, against the flow rule").
- `SB/SKILL.md:12`: "Start each writer in the foreground." Sub-agents now run in the background and report by message.
- `SB/CHECKS.md:87` restores a broken file with `git checkout`; `BRIEFS.md:95` forbids exactly that. Both are right in their own case, but an agent that mixes them up loses uncommitted code.

Smaller: `build-record.md` is a second copy of the build report, kept up after each of seven parts. The opm-portal run wrote none, and its report was complete. The trailer read-back (`CHECKS.md:102`) ends in a question to the owner about a commit message.

## 4. What must stay

These hold a real risk back. Most fit in one or two sentences each.

| Rule | Where | What gets worse without it |
| --- | --- | --- |
| Tests first, seen red for the right reason | `SB/SKILL.md:71` | It works. The red check found faulty tests, some of which could not fail, in `loom-engine` (add-choice-workflow S4, cve-recall-test S4) and in at least six slices of idea-to-code. |
| Expected values come from the spec, never from running code | `SB/BRIEFS.md:41` | Tests copy the bugs of the code. |
| "A special case for a test input is never the fix"; a wrong test is reported, never quietly weakened | `SB/BRIEFS.md:89` | `docs/research/code-review-with-coding-agents.md:209` cites a study where one such sentence cut cheating by Sonnet from 22 to 1 of 60 tasks. The sentence earns its place more than the lock does. |
| Never drop, narrow or defer a task in silence | `SB/BRIEFS.md:90` | The owner reads "done" for something that is not. |
| The owner's answers bind; a choice of the agent is a default, and a departure is named | `SB/BRIEFS.md:174-175` | The plan and the code drift apart unseen. |
| The five kinds of owner decision: scope, public contract, breaking change, security trade-off, new dependency | `SB/BRIEFS.md:173` | The best short rule in these files: it says when to ask and, by leaving the rest out, when not to. |
| No new library without the owner | `SB/BRIEFS.md:176` | Hard to undo later. |
| Work on the change's own branch, never the default one | `SB/BEFORE-FIRST-SLICE.md:5` | It happened: `add-gate-ui` made a tests commit on local `main`. |
| Ask about changes in the tree that are not yours; never move or delete untracked files | `SB/BEFORE-FIRST-SLICE.md:4`, `CHECKS.md:208` | The owner's work is lost. In `assistant-arena` this protected an uncommitted edit of the owner. |
| Name your stash entry, and pop only your own | `SB/FAILURES.md:21, 26` | An older stash of the owner comes back into the tree. |
| Default branch and Fresh base | `SB/CHECKS.md:5-38` | Old rules and specs are read. `platform-major-refusal` started 3 commits behind. |
| Run the commands before the first slice; test a failure on the default branch before you blame the change | `SB/BEFORE-FIRST-SLICE.md:12`, `CHECKS.md:187-198` | 15 recorded base failures in four weeks. Keep the check, drop the question each time. |
| The plan gate before the first slice; no push, no merge | `SB/BEFORE-FIRST-SLICE.md:7`, `SKILL.md:12` | Owner gates. |
| The break check for critical behaviour | `SB/BRIEFS.md:91-95` | Keep as one sentence. In `writing-for-owner` it exposed a refusal that named all four tests and not the missing one. |
| The list of the build report, and assumptions with the question each answers | `SB/AFTER-LAST-SLICE.md:17-30` | A good form for the owner, and the best source for later analysis. This review rests on it. |
| `runner.py run` and its log | `SB/SKILL.md:43` | It gives the later analysis its timings for nearly no cost. |
| One tests commit and one code commit per slice, with `Tests-For: S<n>` | `SB/SKILL.md:79-81` | As a convention it costs one flag, and it lets a resume and a later tool read the branch. What goes is the policing around it. |
| Redact secrets in debug output | `diagnosing-bugs/SKILL.md:14-18` | A secret in a report cannot be taken back. |
| The README form of a runnable check; prototype code never goes into the product | `prototype/SKILL.md:28, 39` | The evidence of a plan becomes unreadable. |

Fresh sub-agents as such are not the problem. They keep the session's context small in long builds (10 and 12 slices exist). The problem is that they are compulsory, always two, and always with an 8 KB script.

## 5. What depends on what

- **Test lock.** Removing it also touches the check `test_lock` in `findings.py` and `READERS.md:27`, the `lock` records in `build-report.md`, `Text-Only` (it exists only so that the lock accepts a text slice), the key `test_check`, and `commit/SKILL.md:68`.
- **`Tests-For`.** Resume (`CHECKS.md:40-58`), `runner.py list`, `find` and `numbers`, the exemption from the check command in `commit`, and the refine (`idea/REFINE.md:17`) read it. The convention can stay when the lock goes.
- **Past-commit question.** Remove in one step: point (b) of the standards brief in `code-review`, `READERS.md:33`, `FIX-ROUND.md:18`, the route and the check in `findings.py`, and the `past` records. If only the question goes, the finding stays open and `ship.py verified` refuses the change.
- **`Scenario:` and `Fails when:` lines.** `READERS.md:30-31`, two checks in `findings.py`, `runner.py numbers`, and the choice of tests for the break check (`BRIEFS.md:70`).
- **Test list.** The field `May affect` stands in the plan format (`idea/WRITE.md:16`), and the key in `setup/CONFIG.md:81-83`.
- **`build-report.md`** must stay: `build/SKILL.md:30` reads it to see that a change is built, and the result gate reads it. `build-record.md` can go alone, but a resume then rests on the log and git.
- **Default branch and Fresh base** are called by `idea/SKILL.md:51`, `ship/SKILL.md:31` and `verify/SKILL.md:40`. They need a new home if `CHECKS.md` goes.
- **`FIX-ROUND.md` and `READERS.md`** belong to verify and ship. They can only shrink together with `findings.py`.
- **The plugin's own guards.** The specs `slice-build` (20.7 KB), `command-runner` (13.6 KB) and `test-rules` (6.0 KB), and 23 Python files in `maintainer/` that name slice-build, hold today's form.

## 6. What I am unsure of

- **Is the lock unused, or does it deter?** Writers are told that a check compares the files. The study in `docs/research` rates read-only tests as "medium" evidence. I would keep the sentence and drop the machinery, and that is a judgement, not a measurement.
- **Two writers against one.** No build here ran with one writer per slice, so I cannot show that quality holds. Separate test and code authors have "medium" evidence, from small models. A safe middle: the agent decides, with a separate test writer as the default for critical behaviour.
- **My counts of disputes and lint detours** come from text search and reading. They can be off by one or two.
- **The wait times** include nights and meals. They show where a run stood still, not that the owner was slow.
- **Antigravity.** Some text exists for `agy`. I did not check whether the owner still wants it, or how other models do with a shorter text.
- **`LOGIC.md` and `UI.md`.** I found no `variants.patch` in any change folder, so the `UI.md` procedure seems unused. The mock-ups in `loom-engine/journal-replay` look like plain pages. I saw only their file names.
- **The scripts.** I read their docstrings only.
