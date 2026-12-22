# The skills that check and ship, and what verify bought

Read whole: `verify`, `code-review`, `owner-gate`, `ship`, `pr`, `commit`, `openspec/verify.md`, plus `slice-build/READERS.md` and `slice-build/FIX-ROUND.md`, because verify runs on them. Read all 181 findings of the ten product changes one by one, all leads and answered entries, and the fix rounds in the build reports of eight of the ten. Paths below are under `skills/` unless they say otherwise.

**In one line:** one independent read of the finished change earns its place; the machine around it (rounds until zero, commit form, marker lines, a record for every known item) produced most of the work and almost none of the value.

## Part A. What verify bought in ten product changes

Size: 39 passes. About 322 sub-agents (one mechanical per pass, plus each reading check that marked itself done). 181 findings, 115 leads, 267 answered, 12 outside.

### The 181 findings, sorted

The sorting is mine, by reading each entry. Borderline cases could move a few between neighbouring rows.

| Group | Count | Share |
| --- | --- | --- |
| **A. Wrong behaviour or a risk in the product** | 5 | 3 % |
| **B. Missing or weak test** | 3 | 2 % |
| **C1. Wrong statement in docs that users or operators read** (site pages, README, runbooks) | 12 | 7 % |
| C2. Wrong statement for developers (godoc, comments, ADR, repo guide, glossary) | 47 | 26 % |
| C3. Wrong statement in the living specs (`openspec/specs`) | 13 | 7 % |
| D. Mismatch only inside the plan files of the change | 26 | 14 % |
| E. Form: commit messages 28, marker lines in tests 11, form of a record or ADR 6 | 45 | 25 % |
| Other: unasked behaviour, kept in 12 of 13 cases (13), false alarm or failure that main has too (10), code or prose style (7) | 30 | 17 % |

- A + B + C1, what a user could have met: **20 of 181 (11 %)**.
- None was a crash, a data loss or a security hole. No entry of any kind in the ten changes has the type `security`, although the smell reader ran the CWE Top 25 list in all 39 passes.
- At least 22 records are the same sentence reported again by another reader of the same pass. In pass 2 of `core-major-check`, 15 records name 3 godoc sentences, from six different checks (its build report says so itself).
- 34 of the 47 C2 findings come from one change, `core-major-check`: copies of one rule in several godocs.

### By check

| Check | A | B | C1 | C2 | C3 | D | E | Other | Sum |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `docs` | . | . | 8 | 23 | 9 | 2 | . | . | 42 |
| `openspec` | 1 | 2 | 3 | 4 | 3 | 5 | . | . | 18 |
| `code_review` | 2 | 1 | . | 11 | 1 | 16 | 31 | 6 | 68 |
| `unasked` | 1 | . | . | 3 | . | . | . | 13 | 17 |
| `decisions` | 1 | . | 1 | 3 | . | 3 | 1 | . | 9 |
| `adr` | . | . | . | 1 | . | . | 2 | . | 3 |
| `verify_rules` | . | . | . | 2 | . | . | . | 1 | 3 |
| `scenario_line`, `fails_when_line` | . | . | . | . | . | . | 11 | . | 11 |
| `retired_name`, `removed_link` | . | . | . | . | . | . | . | 9 | 9 |
| `test` | . | . | . | . | . | . | . | 1 | 1 |

- `docs` is the best check by count, `openspec` by share. 47 of the 68 `code_review` findings are commit form, record form or plan form.
- The mechanical checks gave 21 findings: 11 marker lines, 9 false alarms, 1 test that fails on main too. They never caught a failure that the change caused, because the build had already run the same commands. They are also cheap (seconds to about two minutes a run).
- `leads` ran twice. Both times its coverage command failed on its own setup.

### By pass

| Pass | A | B | C1 | C2 | C3 | D | E | Other | Sum |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 (ten changes) | 4 | 1 | 5 | 9 | 5 | 9 | 23 | 22 | 78 |
| 2 | . | 1 | 4 | 19 | 3 | 11 | 14 | 6 | 58 |
| 3 | 1 | . | 2 | 2 | 3 | 3 | 3 | 2 | 16 |
| 4 | . | 1 | 1 | 8 | 1 | . | 3 | . | 14 |
| 5 to 7 | . | . | . | 9 | 1 | 3 | 2 | . | 15 |

- Of the 103 findings after pass 1, git places 63 in a commit of a fix round, 32 in a commit from before pass 1 (so pass 1 missed them), and 8 name no commit.
- Of the 10 useful ones (A, B, C1) after pass 1, 7 were made by a fix round. Only 3 were old misses.
- 29 passes ran after a first pass. 6 found something of A, B or C1. 10 were the closing clean pass. 13 found only developer docs, plan text or form.
- `library-1-0-0`, a change of text only: 7 passes, 64 sub-agents, 3 h 57 min from first to last pass. Pass 4 to pass 7 took 3 h 15 min of that (53 min, 2 h 6 min, 16 min between starts). Each gap held questions to the owner. Passes 2 to 4 with their fix rounds started 7 to 10 min apart, so I infer that most of it was the wait.

### The five that mattered most

1. `core-major-check` F75, pass 3, `unasked`: "enabledEntries returns no entry when the #registry value cannot be iterated [...] and the core major check of Render passes every catalog of that platform unchecked, a fail-open path". Fixed to fail closed. Fix round 1 had introduced it. F105 says that only a hand-built platform can reach it.
2. `assistant-arena` F7, pass 1, `openspec`: "GET /api/arena/rankings defaults to kind=all and then fits assistant and clone votes in one Bradley-Terry model". Wrong numbers from the API (the page always asked for one kind).
3. `assistant-arena` F1, pass 1, `decisions`: "quick_pair draws a calibration pair's arena only among arenas that still have an unvoted, non-dropped pair for this voter". The measured tie rate would have come from a biased subset.
4. `platform-major-refusal` F12, then F30/F31 and F51/F52: the install page told operators that each instance reports `PlatformNotReady` after a restart. False, and it took three rounds to state the true bound. It began as a lead (F8) that became a finding only by the owner's word.
5. `core-major-check` F7, pass 1, `code_review`: Render read the platform's `Package`, against ADR-007. It led to a better design: the platform records its core imports. That a user would have been hurt is a guess.

Next in line: `library-1-0-0` F15 and F58, where the texts for 1.0.0 promised more than the check does.

### The three that mattered least

1. `slot-to-memory` F33, F54, F61: an at sign with no word after it. F22 found one in a spec. Then the finding's own text in `findings.yaml` was found (F33), then the commit that fixed it (F54), then the notes of pass 3 (F61). F54 was the only finding of pass 3 and F61 the only one of pass 4. So passes 4 and 5, 16 sub-agents and two questions to the owner, were about this sign in the plugin's own records.
2. `platform-major-refusal` F9, F10, then F23: a test lacks its `Scenario:` line and its `Fails when:` line. The commit that adds them is then a finding, because its title "names the edit, not what the tests cover". Owner: keep. `slot-to-memory` did the same (F23 to F27, then F31).
3. `library-1-0-0` F52, F53, F71, F95: the scope of the commits of fix rounds 2, 3, 4 and 5. Each round's commit gave the next pass a finding. Owner: keep, four times.

### What `answered` (267) and `lead` (115) led to

**Answered: nothing.** No entry has an outcome or caused a change.

- The 133 of `past_commits` repeat 36 commits that the owner had already kept, once per pass. Another 43 entries from other checks are about the same commits. So 176 of 267 are commit form, asked and settled before.
- The other 91 are items already settled or already in the debt log, found again by a fresh reader (one `library-1-0-0` smell was recorded in six passes).

**The 28 commit findings behind them:** the owner kept all 28. The only other option is Stop, because the flow never amends (`slice-build/FIX-ROUND.md:18`). 18 of the 28 judge commits that exist only because of the flow (plan, gate record, build report, fix round). 21 of the 28 are in repos that squash, so the title never reaches main.

**Leads: one more list.**

- 92 of 115 are smells (46 in tests, 40 in code, 6 in docs).
- 5 were closed as fixed, all in `library`, because a fix round touched the same lines. 1 became a finding by the owner's word. The debt logs of the six product repos hold 138 open entries and none picked.
- Real problems sit in that pile, because a lead is "a finding that cites no written rule", not "a small thing". Two are still in the shipped code. First, `assistant-arena` F3: a help sentence on the page is imprecise about when a model leaves the quick rounds. Pass 2 found it again (F46), it was parked twice (D13, D38), and a later change translated it to Swedish. Second, `cli` F16: the new warning tells the user to fix permissions for every read error, a timeout included. The fix of F9 made it. A third, `platform-major-refusal` F5, says that the tests still pass if the reconciler stops using the new code path.

## Part B. The skills

### 1. Files

Shares by bytes, from a class per line. F fact, O form, G gate, M method, B bookkeeping, R repair.

| File | Bytes | Shares | Verdict | Why |
| --- | --- | --- | --- | --- |
| `verify/SKILL.md` | 15,011 | M 48, B 34, O 9, F 5, G 4 | shrink to a guideline | "One fresh, independent read against plan, decisions, docs and code; fix; reread the fix" is the part that pays |
| `code-review/SKILL.md` | 13,867 | M 57, B 28, F 13, O 3 | shrink to a guideline | 4.1 KB of smell and CWE lists that the model knows; 2.3 KB on how to read `i2c.yaml` |
| `owner-gate/SKILL.md` | 8,915 | G 46, B 38, O 15 | shrink, keep the two gates | The gate is a few lines; the rest is a JSON record |
| `owner-gate/PLAN-GATE.md` | 7,491 | G 55, O 31, B 9, M 5 | shrink | Keep what the overview opens with and the push after the gate |
| `owner-gate/RESULT-GATE.md` | 8,596 | B 46, G 35, O 19 | shrink | The criteria no longer decide whether the owner looks |
| `ship/SKILL.md` | 19,315 | G 49, B 25, O 13, M 6, F 5, R 2 | shrink to a guideline | Right order and guards, wrapped in exit codes and event notes |
| `ship/FAILURES.md` | 6,037 | G about 35, B about 40, M about 25 (guess) | shrink into Ship | No finding of the checks `merge` or `host_check` in ten product changes (`merge` twice in the plugin's own eleven) |
| `pr/SKILL.md` | 14,669 | B 33, O 24, G 21, F 19, M 2 | shrink | Keep the body template, the squash footer, the bans and the merge rule |
| `pr/CREDITS.md` | 2,599 | F 100 | keep | Licence text; it goes only if `VISUALS.md` goes |
| `pr/VISUALS.md` | 2,674 | M 100 | keep | Read only on need, harmless |
| `commit/SKILL.md` | 14,177 | F 50, B 23, M 13, R 8, G 6 | shrink | Owner preferences are facts; 3.3 KB comes before the first of them |
| `openspec/verify.md` | 836 | O 100 | keep, or delete while empty | A template with no rule. Verify still starts a `large` reader for it |

### 2. In the way

1. **A question about a commit that nobody can change.** `code-review/SKILL.md:46`: "each commit message of the listed commits that breaks the commit rules of the repo [...] as a Past commit finding". Cost: 28 findings, 36 commits put to the owner, 176 answered records, extra passes. The rule on title length was already dropped after the skills audit (be35bfb0, 2026-12-18); scope, body, type and mentions remain and can repeat today. Without it, the agent writes good messages when it commits, and sees to the one text that reaches main, the squash title and body.
2. **Zero findings, whatever their weight.** `verify/SKILL.md:76`: "Verify has passed when no record of the kind `finding` of the change is open". A finding is what cites a written rule; a lead is what does not. So a stray at sign in a log starts a pass, and a misleading user message is parked. Without it, the agent fixes what matters, says what it leaves and why, and asks only about real choices.
3. **A full team for every pass.** `verify/SKILL.md:47`, `:57` and `:82`. Seven or eight `large` readers plus one mechanical agent, for a change of any size. `core-major-docs`, two passages of one docs page: 17 sub-agents, one finding (a missing gate line in `tasks.md`), five leads about its own plan files. Without it: one or a few readers, by the size and risk of the diff.
4. **Fix rounds feed on their own text.** `verify/SKILL.md:82`: "After each round, start the next pass", over a diff that includes `findings.yaml`, `build-report.md`, `tasks.md` and the new commits. 63 of 103 later findings came from fix commits. Without it: reread the fix itself, once, and search for the same mistake elsewhere at once. `core-major-check` did that sweep only in round 5.
5. **The approved plan is judged for form after the code is built.** `code-review/SKILL.md:38` puts `openspec/config.yaml` on the list of standards. Result: 16 `code_review` findings on plan files, such as no "Research & Decisions" section (three changes) and no RFC 2119 keyword in `design.md` (two). The owner had approved those plans. The slip is that the plan writer and the repo's template disagree; the cure belongs in the plan step.
6. **Marker lines as findings.** `verify/SKILL.md:51`: tests "with no `Scenario:` line [...] with no `Fails when:` line". 11 findings, fixed in 5 tests commits of comment lines. Twice such a commit was a finding of the next pass.
7. **Smells on every pass, then into two logs.** `code-review/SKILL.md:48-88` and `verify/SKILL.md:78`: a debt entry and a `lead` record each. 92 leads, 5 closed, none picked. Without it: smells are mentioned only when worth the owner's time.
8. **Ship archives after the push.** `ship/SKILL.md:73-84`. It gives a second push, a second wait for the host's checks, an edit of the pull request link, and a zone with no way back (`ship/FAILURES.md:53-55`). The order follows from the tool: after the archive, `ship.py verified` and `ship.py unseen --change` "find no folder" (`ship/SKILL.md:77`). Without it: archive in the last commit before the push, one wait.
9. **3 KB to avoid a second review message.** `ship/SKILL.md:25` and `:41-44`, the `<waiting commit>` logic over event notes. It entered with the command itself (9099c470). I found no slip in use behind it. An agent can look whether a review is open in the thread and which commit it showed.
10. **How to read a config file, three times.** `commit/SKILL.md:10-24`, `pr/SKILL.md:12-24`, `code-review/SKILL.md:8-20`: 8.7 KB on headings, labels, snake case, pointer lines, the old-place check and a `Project rules:` line. One sentence does it: "read `repo.rules` in `i2c.yaml` and the text rules of the repo guide; they win over the defaults here".

Smaller:

- `RESULT-GATE.md:8` weighs four criteria, and may even ask the owner what the build report said, although "the owner still sees the review, at every value". The outcome was `reviewed` in 10 of 10.
- `retired_name` gave 7 findings and no retired use: 5 matched part of a live id and went to the owner (10 answered records after), 2 matched the sentence that explains the retirement.
- Conflict: `pr/SKILL.md:76` says "Never push to the default branch", and `loom-engine` says "Work commits directly on `main`". The agent followed the repo, with no road for it in the skill.
- The files reach the product: the squash commit of `core-major-check` puts 3,105 lines of `findings.yaml` on the main branch of `library`.

### 3. What must stay

- **One independent read of the whole change before the owner sees it.** Pass 1 gave 4 of the 5 behaviour findings, although tests and a docs pass had run. A fresh reader beats the writer here. The questions that paid: does a doc anywhere now lie (also a doc that the diff did not touch), does the code keep the owner's decisions, does the behaviour match the requirements, what does it do that nobody asked for. Without this, the wrong rankings, the biased tie rate and the false operator pages ship.
- **A second look at a code fix.** F75 and the misleading CLI warning were both made by a fix. Scope it to the fix.
- **Unasked behaviour goes to the owner in words.** The owner kept 12 of 13, but several were new refusals of a public library, which the owner should know about.
- **Both owner gates, and "an approval covers the commit that was shown"** (`RESULT-GATE.md:30`). The result gate stands before a merge that can start a release. All ten records say `approve` with no comment. That does not make the gate idle: the record holds only the last answer. The rule needs a `git diff <approved>..HEAD`, not a record of 40 lines.
- **The breaking footer in the squash text** (`pr/SKILL.md:94-109`). A real slip: on 2026-12-10 the footer of the plugin's own pull request #48 was lost at the merge button, and the release notes lost the migration text (the session's memory note tells it). It can happen again.
- **What a commit type releases** (`commit/SKILL.md:55-61`), scope, attribution line, no session link, no model name. Owner preferences, some against the defaults of the harness. Keep as a short list.
- **No bare at sign in text that goes to GitHub.** It notifies a real person. It has no purpose in local records.
- **The owner's own uncommitted or staged work is not swept into a commit** (`commit/SKILL.md:43-45`). Two of the ten runs met such edits. Two sentences do.
- **Check green before the commit, in a call of its own** (`commit/SKILL.md:39`). The timings show it is cheap. One sentence.
- **Lease push only, never work around a hook, the owner merges unless the repo says otherwise, green checks before ready.** One line each. Keep also the fact behind `checks: none`: the host lists checks late, so "none" needs a wait of about two minutes.
- **Forms:** the body template of a pull request, "Least confident" first in the plan overview, the replaced decisions in the result overview, the owner's comments first in a second review.

### 4. What depends on what

- `findings.yaml` is read or written by `findings.py`, `ship.py verified`, the roads of `ship/FAILURES.md`, the roads of a comment at the result gate, `debt.py` (a kept finding), the `lead` record of the context log, and the test kit in `maintainer/`. Dropping it forces new, simpler words for "verify passed on this head" and for the way back from the final review.
- The commit check, the `past-commit` route, the `### Answers` records and the mechanical check `past_commits` go together.
- The marker checks go together with the rule in the test writer's brief that asks for the lines.
- `gates.json` feeds the build check, the push check, `ship.py unseen` and the `<waiting commit>` logic. Without the script, one line with the approved commit in the run's record is enough.
- Archive before the push needs `ship.py verified` and `unseen` gone, or able to read an archived folder. Then most of `ship/FAILURES.md` goes too.
- The shorter "Project rules" text also touches `domain-modeling`, which holds the same paragraph, and the parts of `slice-build` that ask for the `Project rules:` line.
- The start checks of `verify` and `ship` (3.9 KB and 5.2 KB with the run start) are the same text as in `idea` and `build`: change all four at once.

### 5. Unsure

- The groups are one reader's judgement. "Kept unasked behaviour" could count as value (the owner learned of it) and part of C2 as user docs, since godoc of a public library is read by embedders. Counting all of C2 for `library` as user docs would lift the useful share from 11 % to about 35 %, still mostly the same few sentences.
- I did not measure tokens per pass, and did not open the sessions. The sub-agent count comes from the `ran` lists.
- Whether fewer readers find as much is not tested. The 22 repeats say there is overlap; the 3 useful old misses of pass 1 say that one pass is not complete.
- Three repos (`library`, `opm-controller`, `cli`) ask in their own `openspec/verify.md` for a cleanliness check. That is the owner's rule and not the plugin's.
- No product change met a merge conflict, a red host check or a comment at the result gate in these records, so those roads are untested here, not proven useless.
