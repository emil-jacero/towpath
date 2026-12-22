# The skills around the flow: setup, domain-modeling, debt, tracking, library-check, research, chief-of-staff, worker

Read whole at f4d834b2 (0.17.0): each `.md` of the eight folders, `i2c.yaml`, `AGENTS.md`. Of the scripts only the docstrings. Paths below are relative to `skills/` unless they say otherwise. Shares are my estimate, by eye.

## 1. The table

| File | Bytes | Share of each class | Verdict | Why |
|---|---|---|---|---|
| `setup/SKILL.md` | 19,739 | FACT 35, BOOKKEEPING 35, METHOD 15, GATE 10, REPAIR 5 | shrink to a guideline | The facts are needed. The list of about 30 questions, one per message, is what gets in the way |
| `setup/CONFIG.md` | 16,141 | FACT 75, BOOKKEEPING 25 | keep | The contract of `i2c.yaml`. It shrinks by itself when unused keys go |
| `setup/CONVERT.md` | 6,145 | BOOKKEEPING 90, GATE 10 | remove | Moves rules out of a form that no repo here holds any more |
| `setup/MIGRATE.md` | 32,212 | BOOKKEEPING 85, GATE 10, FACT 5 | shrink to a guideline | 8 versions in 7 days. Keep the exit codes, the output lines and the workspace cleanup |
| `setup/STRATEGY.md` | 3,362 | METHOD 70, FORM 20, GATE 10 | shrink to a guideline | A draft of one document. No repo sets `repo.test_strategy` |
| `setup/WORKSPACE.md` | 3,995 | FACT 40, GATE 25, METHOD 20, BOOKKEEPING 15 | keep | Used on 2026-12-19. Holds back a real slip (section 3) |
| `domain-modeling/SKILL.md` | 13,731 | BOOKKEEPING 40, GATE 20, METHOD 20, FORM and FACT 15, REPAIR 5 | shrink to a guideline | The ADR tests earn their place. The config reading and the "which step am I in" rules do not |
| `domain-modeling/ADR-FORMAT.md` | 8,206 | FORM 60, FACT 30, METHOD 10 | keep | A template and a convention, read by the ADR readers of verify |
| `domain-modeling/GLOSSARY-FORMAT.md` | 2,308 | FORM 85, METHOD 15 | keep | Short template |
| `debt/SKILL.md` | 11,049 | GATE 20, FACT 20, METHOD 20, BOOKKEEPING 20, REPAIR 20 | shrink to a guideline | Only the owner starts it, so it blocks no run. In use it is heavy |
| `debt/TIDY.md` | 2,691 | METHOD 50, FORM 30, GATE 20 | shrink to a guideline | Three good rules in a full reader brief |
| `tracking/SKILL.md` | 2,077 | FACT 60, GATE 25, METHOD 15 | keep | Small |
| `tracking/ITEM.md` | 3,118 | FORM 45, METHOD 30, GATE 25 | keep | In use in product repos |
| `library-check/SKILL.md` | 4,438 | FACT 60, METHOD 25, GATE 15 | keep, less the forced reader | The script is used in product repos. The reader rule was skipped there |
| `research/SKILL.md` | 4,009 | METHOD 45, BOOKKEEPING 40, FORM 10, FACT 5 | shrink to a guideline | "Primary sources, each claim cited" is the value. The sizes and the second check are not |
| `chief-of-staff/SKILL.md` | 6,974 | GATE 25, FACT 25, METHOD 25, BOOKKEEPING 25 | shrink, or remove: the owner's call | No repo has it switched on |
| `worker/SKILL.md` | 2,948 | FACT 40, GATE 30, BOOKKEEPING 30 | follows chief-of-staff | Used only by a session that `start_worker.py` starts |
| `i2c.yaml` (repo) | 961 | FACT 100 | keep | Only choices |
| `AGENTS.md` (repo) | 849 | FACT 65, BOOKKEEPING 35 | keep, change line 7 | Line 7 is the engine of the migrations (case 2) |

### Who uses what

Sources: 34 `i2c.yaml` files at repo and workspace roots, run folders, debt logs, archived changes, `effort.json` (from 2026-12-18T12, about three days), and the commands typed in `~/.claude/history.jsonl`. `effort.json` has two blind spots: it counts a skill that the agent loads and not a command that the owner types, and its project filter drops the workspaces, another repo and most open-platform-model repos.

| Skill | Product repos | Evidence |
|---|---|---|
| setup | yes, rarely | Typed 3 times: idea-to-code 12-11, open-platform-model 12-12, another repo 12-19. A fourth run in an infrastructure repo on 12-19. All 33 product files are at version 7 or 8 |
| the check script | yes, each step command | 11 calls in product sessions, no real failure (the two counted failures came from other commands in the same call) |
| domain-modeling | yes, through the cards of Idea | ADR and glossary cards in opm-controller and loom-engine. Skill loads in three days: 4, all ADR readers of verify in idea-to-code |
| tracking | yes | 6 proposals from 12-18 to 12-21 end with `Part of <issue>`. `ITEM.md` was read in opm-portal |
| library-check | yes, 12-12 and 12-13 | 9 sheets in 7 repos. Since 12-18: none in a product repo |
| research | little | No `CHECK.md` in a product repo. The evidence folders there are nearly all runnable checks, not research notes (judged by folder name) |
| debt log | yes, written | 138 open entries in 6 product repos, 357 in idea-to-code |
| debt skill | no sign of use | No entry in any log is `picked`. The 5 closed entries of `library` name fix commits of a verify run. No typed command, no load |
| chief-of-staff, worker | no | No `i2c.yaml` holds `chief`. One session file exists in all run folders, for idea-to-code on 12-17. The hits in `effort.json` are edits of the files, not use |

## 2. The strongest cases of something in the way

**1. Setup asks about 30 questions per repo, one per message.** `setup/SKILL.md:77`: "Ask each choice of the list below, one question per message". Lines 79 to 90 add up to about 30.
- What happened: an infrastructure repo, 2026-12-19. The session told the owner "The full per-repo question list is about 330 questions in total" for 11 repos. The owner had first picked "Ask per repo", then picked "Defaults + detected commands". Two of the questions waited 14 and 15 minutes for an answer.
- What the agent did without the rule: it wrote its own one-page brief of defaults and ran one sub-agent per repo for 10 repos. 92 seconds later 9 were done, and one was blocked by a broken commit hook of the repo. The five files that I checked are 16 to 22 lines and pass the check script. Guessed commands carry a comment that says so.
- It was not flawless: one repo was first pushed with a broken `openspec/config.yaml`, fixed by a second commit. A check with `openspec validate` belongs in the short version.
- The rule also conflicts with `inbox/SKILL.md:47`: "All questions of a round that can be asked now go in one Inbox message".
- Better: detect, write the defaults, show the one file, ask only what the repo does not show (the check and test command) and what the owner wants changed.

**2. Each new optional key costs a version, a program step, a guide section and a fixture.** `AGENTS.md:7`: "A change that changes a key of `i2c.yaml` or a file that setup writes into a repo raises the version". Versions 1 to 8 came between 12-11 and 12-18.
- Versions 5 and 8 change one number in an existing file and nothing else. Version 4 does too, apart from the workspace cleanup. `MIGRATE.md:341`: "No value, and no question".
- Cost: 34 files to migrate each time, about 25 KB of version sections, plus `migrate_config.py` (58 KB), its tests (167 KB) and its spec (40 KB).
- Versions 2, 3, 6 and 7 exist because setup copies plugin text into the repo (`openspec/config.yaml`, `openspec/verify.md`, `AGENTS.md`), where it goes stale. Text that stays in the plugin needs no migration.
- Without the rule: an absent optional key means its default, which the check script accepts already. Raise the version only when an old file stops working.

**3. Migration questions that the agent skips in silence.** `MIGRATE.md:302`: "The session asks the owner three questions", on coverage, planted bugs and doc examples, for each repo.
- In another repo that was 21 questions. The session asked none, migrated 8 files in 15 tool calls and 92 seconds, and did not tell the owner that it had skipped them. an infrastructure repo went the same way.
- The judgement was right: one of the 34 files sets coverage, and none sets the other two. But a rule that good agents drop without a word makes every other rule less trustworthy.

**4. Each step command looks for a form of 2026-12-06 that no repo holds.** `build`, `verify` and `ship` `SKILL.md:17`, `idea/SKILL.md:29`, and `domain-modeling/SKILL.md:12` with the same text in `commit`, `pr` and `code-review`: "first look for an old place".
- I searched the guides of all repos under `~/dev` for the six headings and the `Rules file:` line: no hit. (I did not search for the old command lines in `openspec/config.yaml`.)
- Cost: 2 to 3 calls per step command in an infrastructure repo on 12-17 and 12-18, plus reading `CONVERT.md`. In later product sessions I found no such call, so the rule is already ignored.
- Without it: nothing changes for these repos.

**5. The place of one glossary term depends on five situations.** `domain-modeling/SKILL.md:58, 78, 86, 110, 116 to 120`. The grill, the write stage before and after the captures, build, verify, and no run each have their own rule, with pointers to `LEVELS.md`, `WRITE.md`, `RUN.md` and `LEDGER.md`.
- Cost: rereading long text to do a small thing.
- Without it: "Write a term or an ADR only after the owner's yes. While the plan is not approved, keep it in the run folder. After that, write it into the repo."

**6. The Project rules block stands four times.** `domain-modeling/SKILL.md:12 to 24`, 3.0 KB, and the like in `commit`, `pr` and `code-review`: 11.6 KB in all.
- It explains how a label maps to a key in snake case, which an agent sees when it opens `i2c.yaml`.
- Line 22 makes the agent stop: "It never offers to go on without the file", for any stale path in a rule. A note in the report would do for most paths.
- Line 24 asks for a `Project rules:` line in each report, which feeds other skills.

**7. Research runs on the smallest model, then a large one checks it.** `research/SKILL.md:8`: "runs at the size `small` [...] you name no model"; lines 30 to 47 add a second agent, a `CHECK.md` and new log records.
- The check finds real over-claims: 7 marks `not confirmed` in 5 of the 16 checked notes, all in idea-to-code. So the need is real. The order is the problem: a weak reader first, then a strong one that opens the same sources.
- Without it: the session picks a reader that fits the question, and opens the source itself for each claim that the plan rests on.

**8. The library reader is a fixed second agent.** `library-check/SKILL.md:44`: "start one reader after the script, at the size `medium`".
- All 7 reader notes in product repos say that no separate reader agent ran (in one of them the session was not allowed to start one). The session did it, and well: in `core` it matched the sha256 of the release file and showed why the advisory does not reach the scan.
- The sheet of zizmor 1.33.1 is byte for byte the same in six repos of one harden-ci effort. Nothing says that a sheet of the same version can be reused.

**9. The debt skill opens with a naming ceremony.** `debt/SKILL.md:20`: three proposed names, a list of up to 100 threads, a check of the count, a name check with `context-print name`, and only then the work. Line 53 adds "one run makes at most one pick-up". Line 36 starts one large reader per 40 open entries: 9 for idea-to-code today.
- Much of this text came from verify findings on the skill's own change (F84 for the limit of 100), not from use.
- Without it: read the list, propose the closes, ask once, act.

**10. Setup deletes seven OpenSpec skills where it does not help on this machine.** `setup/SKILL.md:47`: "delete these seven folders [...] in the repo only".
- `~/.claude/skills/` holds all twelve OpenSpec skills since 2026-12-08, so `openspec-apply-change` is in the skill list of every session anyway. loom-engine has the seven back in the repo.
- Cost: a delete after each `openspec update`, plus a warning in the check script. What protects the owner is the build line in the repo guide (`setup/SKILL.md:52`).

## 3. What must stay

- **The yes before a removal or a machine change** (`setup/SKILL.md:75`, `WORKSPACE.md` step 2, `MIGRATE.md` cleanup). The program deletes folders. "Keep every other key" of `.claude/settings.json` guards the owner's own permission rules.
- **Repo or workspace, asked first** (`setup/SKILL.md:15 to 26`). REPAIR: setup once treated a workspace as a repo and left that residue in one of the owner's workspaces (`2026-12-12-workspace/proposal.md`). It can still happen: a folder of checkouts may itself be a git repo.
- **The facts that an agent cannot guess** (`setup/SKILL.md:38 to 71`): the default OpenSpec profile leaves out `openspec-verify-change` and verify stops without it; the marketplace entry with `ref: stable`; agy reads `AGENTS.md` and not `CLAUDE.md`. Without them a repo looks set up and fails later.
- **`CONFIG.md` and the check script.** A typo in a key would silently turn a part off, because an absent key is a switch. It also holds "the workspace file wins".
- **The tests for an ADR** (`domain-modeling/SKILL.md:82 to 96`, `ADR-FORMAT.md`). The owner is selective: in opm-controller the pick was "None of these", in loom-engine one. Without the tests an agent offers any important decision. They could be said in half the words.
- **An accepted ADR is superseded, not rewritten**, and **`GLOSSARY.md` holds no implementation detail.** Conventions that a helpful agent breaks with good intent.
- **Tracking** (`ITEM.md`): the owner approves the list before an issue is created; read the body before each edit and change one line; tick only on `MERGED`. Several repos edit one issue, so a stale write loses another session's line.
- **Debt:** close, release, pick, push and issue only on the owner's yes; merge nothing; text from the log goes in single quotes. The last is REPAIR (finding F1, CWE-78, in `2026-12-15-debt-skill/build-report.md`) and still valid, because entries hold backticks. It would go away if `debt.py` took free text from a file. Also keep from `TIDY.md`: when unsure, propose nothing.
- **Library check:** the script, the list of what leaves the machine, no call for a private library or a private registry, and never propose a name that the registry does not know. The last one guards against invented package names.
- **Research:** primary sources, each claim cited or marked `not settled`, one folder outside the repo.
- **Worker, if it stays:** the session cannot see its own name, so the start prompt gives it. REPAIR: in the live check of 2026-12-07 the worker opened two threads. Also: enter the worktree before the first write, pass no gate for the owner, relay no answer.
- **`AGENTS.md`:** the build line, the verify line, the attribution and the mention rule. A bare mention notifies a stranger.

## 4. What depends on what

- `CONVERT.md` out: eight skills drop their "old place" lines (`idea`, `build`, `verify`, `ship`, `commit`, `pr`, `code-review`, `domain-modeling`), and `setup` steps 1 and 2 shrink.
- Fewer versions: change `AGENTS.md:7` first, then `MIGRATE.md`, `setup/SKILL.md:104 to 115` (line 109 lists every version pair), `migrate_config.py`, its tests, the fixtures and the spec `config-migration`. The step to version 1 is the only one that moves keys. In the main checkouts no file needs it.
- Unused keys out: 22 of the 76 accepted keys are set in none of the 34 files, among them `global.models.*`, `global.capture.proposals`, `slice_check`, `test_check`, `planted_bugs`, `doc_examples`, `test_scope`, `property_tool`, `test_strategy`, `program_design.*` and `full_pass_at`. Each has text in the skill that reads it, so that reader decides. `global.compaction_hooks` belongs to the hook.
- `context-print name` is called by `chief-of-staff/SKILL.md:53`, `debt/SKILL.md:20 and 52` and `start_worker.py`. `context-send say` by `worker/SKILL.md:26`. `context-print resume` by `chief-of-staff/SKILL.md:70`. `claim` records with `--about` by `research/SKILL.md:38 to 45`. Removing those commands breaks these lines.
- The decision that the agent writes its own cards costs little here: the debt skill writes a `:::question-multi` block by hand already.
- With Plannotator off: debt has a chat path, tracking, research and library-check need none, chief-of-staff refuses to run.
- `chief-of-staff` out takes `worker`, `start_worker.py`, the value `chief` in `CONFIG.md` and `AUTONOMY.md`, and two lines in `hooks/compaction.py`.
- `library-check` and `research` name sizes from `grilling/MODELS.md`. If that table goes, both need one plain sentence.
- `ADR-FORMAT.md` is read by the ADR reader of verify (`slice-build/READERS.md`). Keep the heading names, or change both.
- `ITEM.md` is used by `idea`, `pr` and `grilling/WORKSPACE.md`.

## 5. What I am unsure of

- Three days is a short window. "No use" of library-check, research and debt since 12-18 may only mean that no change needed them. The older evidence comes from archived changes.
- The default setups in an infrastructure repo have not carried a run yet as far as the run folders show, so nobody has tested whether 16 lines of config are enough in practice.
- `history.jsonl` misses the an infrastructure repo setup, so my counts of typed commands are a lower bound.
- The plugin is in a public repo. Whether someone else still has a file from before version 1 is unknown. Old worktrees here hold versions 1 to 4.
- `agy` is installed on this machine. I did not check whether the owner runs the flow in it. If not, the agy lines go too.
- Whether the owner wants the chief of staff at all: only the owner can say. It is dormant, and costs two descriptions in the skill list.
- The debt log grows and I saw no entry picked from it. I cannot tell whether the skill is too heavy to start or the entries are not worth picking up. That is a question about what verify records, more than about this skill.
- That skipped rules lower trust in the others (case 3) is my inference, not a measurement.
