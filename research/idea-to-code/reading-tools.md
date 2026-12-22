# The tools of the plugin: what each gives, what each costs

Read on 2026-12-21 at commit `f4d834b2` (release 0.17.0). Docstrings and main functions, not every line.

Where the numbers come from:

- **Use counts**: tool calls in the transcripts since 2026-12-18 12:00, from the file list of `effort.json` beside the brief. Loom-engine transcripts left out. "Product" is 207 transcripts of product repos, "own" is 667 of idea-to-code itself. "Own" includes work on the scripts, so it overstates use.
- **Record counts**: the 15 run logs under `~/.i2c/runs/` (4,728 records), scratch runs left out.
- **The finished run**: `diff-owner-runtime` in `open-platform-model/cli`, a two-slice bug fix. Its session `ce0fae1c-...` also ran a second bug fix in `opm-controller`.

The shares of each class are my judgement, not a count.

**The short answer.** The scripts seldom fail: 5 failed calls out of 416 in product repos. What stands in the way is not broken code. It is the amount of recording an agent does for readers that do not exist yet, and one hook that spends a model call on nearly every incoming message. The guards around git, the host, the config and a compaction earn their place.

## 1. The table

### The context system (`skills/context/`)

| File | Bytes | Classes | Verdict | Why |
|---|---|---|---|---|
| `context-propose.py` | 16,929 | BOOKKEEPING 100 | **remove** | 436 model calls since 12-18, 3 proposals kept. Case 1. |
| `context-search.py` | 8,785 | BOOKKEEPING 100 | **remove** | No skill names it, 0 calls. Only the proposer and the batch print use it. |
| `context-output.py` | 5,854 | BOOKKEEPING 100 | **remove** | No skill names it, 0 calls. No `confirm` in any log ever named an output. |
| `context-artifacts.py` | 36,483 | BOOKKEEPING 100 | **remove from the run**; `transcript` is a start for the later tool | 1,714 of 4,728 records (36%). No print reads them. Case 3. |
| `context-capture.py` and its five entries in `hooks.json` | 11,594 | BOOKKEEPING 90, FACT 10 | **remove**, with the reader and the proposer | It only runs the others. Quiet, apart from the proposer. |
| `context-send.py` | 51,567 | FORM 40, BOOKKEEPING 45, FACT 15 | **shrink to a small command for the checklist** | `ask` goes by the owner's decision. `say` adds a checklist to a plain send. `stage` mixes a useful checklist with a record and a diagram. Cases 4, 5. |
| `context_cards.py` | 9,757 | FORM 80, BOOKKEEPING 20 | **remove** with `ask` | The agent writes the card. The lettered chat form becomes a short template. |
| `context-inbox.py` | 42,299 | BOOKKEEPING 90, FACT 10 | **remove from the run** | The reply already arrives in the session in full. The log held 3 of the 8 answers of the finished thread. Case 6. |
| `context-record.py` | 29,966 | BOOKKEEPING 85, GATE 15 | **shrink to a guideline** and a plain file | A decision with its reason is worth writing. Typed fields, ids and links are not. Case 2. |
| `context-print.py` | 33,106 | FORM 45, BOOKKEEPING 45, FACT 10 | **shrink**: keep `resume`; the rest becomes templates | `cards` and `batch` go with their writers. `decisions` can be a file that the agent writes. |
| `context_core/` with 16 type files | 43,675 + 8,666 | BOOKKEEPING 90, FACT 10 | **shrink** to "append one line under a lock" | Without the typed records, the type system, the replay rules and the model call have no user. |
| `context-convert.py` | 32,142 | BOOKKEEPING 100 | **remove** once the old runs are closed | One-time tool. 8 run folders still hold an old ledger and no log; I did not check whether any is at work. |
| `context_key.py` | 4,293 | FACT 100 | keep, or fold into `check_config.py` | Reads the switch and the workspace file. Quiet. |
| `REFERENCE.md` | 152,528 | BOOKKEEPING 95, FACT 5 | **remove** with the commands | Section 2. Product sessions read it 10 times, 61 KB. |
| `SKILL.md` | 3,320 | BOOKKEEPING 80, GATE 20 | **shrink to a guideline** | What stays: write a choice down with its reason and doubt; keep the owner's words; leave a note when you stop. |

### Build, Verify, Ship and debt (`skills/slice-build/`)

| File | Bytes | Classes | Verdict | Why |
|---|---|---|---|---|
| `ship.py` | 22,205 | GATE 75, FACT 25 | **keep** | Holds back real risks in `unseen` and `checks`. 28 product calls, none failed. Section 3. |
| `findings.py` | 29,362 | BOOKKEEPING 50, FORM 30, GATE 20 | **shrink** | Findings by several readers in one file, and "nothing open before ship", are useful. `done`, the routes and the 23 check names are not. Case 7. |
| `debt.py` | 29,052 | BOOKKEEPING 60, FORM 40 | **keep small**: add, list, close | 495 open entries, 26 closed, all `fixed`. `pick`, `release`, `picked` and `issue`: no use found. |
| `runner.py` | 27,635 | BOOKKEEPING 80, METHOD 15, FACT 5 | **remove** | Wraps the repo's own command to time it. `find`: 0 calls. `list`: 3, all own. Case 8. |

### Setup and side tools

| File | Bytes | Classes | Verdict | Why |
|---|---|---|---|---|
| `setup/check_config.py` | 35,039 | FACT 60, GATE 40 | **keep** | One call at the start of a step. Quiet. Gives the effective switches. |
| `setup/migrate_config.py` | 58,484 | BOOKKEEPING 100 | **keep, drop the old steps** | Not in the way of an agent. Main checkouts stand at version 8, two at 7. Only old worktrees are lower. |
| `library-check/library_check.py` | 29,653 | FACT 90, FORM 10 | **keep** | Runs only on demand and gathers public facts in one call. Used for three libraries in `hosted-platform`. |
| `chief-of-staff/start_worker.py` | 6,835 | FACT 80, FORM 20 | **keep** | Small. Holds the exact start line. 2 calls. Loses its name check if `context-print name` goes. |
| `hooks/compaction.py` | 11,871 | GATE 60, FACT 40 | **keep** | Quiet, no work for the agent. Section 3. |

### Script by script

"Without it" is what a capable agent would do. "Called by" names the skills, not the hooks.

| Script | What the agent must feed it | Without it | What it adds | Called by | In the way? |
|---|---|---|---|---|---|
| `context-record` | One long command per decision, claim, event, answer, want, lead. Ids of parents, a scope from a fixed list, a JSON body for a claim | Writes `decisions.md` and notes in Markdown | One form, a check, links between records | idea, grilling, build, verify, ship, slice-build, inbox, owner-gate | **Yes**: turns, lookups, refusals on form |
| `context-send ask` | A JSON file with a dozen or more fields per question | Writes the card in Plannotator's syntax | Refuses some missing parts before the owner sees them (background, the four tests; not pros, cons or why) | idea, grilling, inbox | **Yes**: hides card kinds, needs a lookup of the form |
| `context-send say` | A text file | `plannotator inbox call send_message` | Adds the checklist | inbox, slice-build, verify, ship, worker, owner-gate | Hardly: one thin step |
| `context-send stage` | One call at each of up to 8 stages per phase | `plannotator inbox call steps` | Checklist derived from `tasks.md`; a diagram; a list of what is settled | idea, verify, ship, slice-build | Partly: the checklist helps, the record and the diagram do not |
| `context-inbox` | Nothing (hook), or one call before each reply | Reads the reply in its session, or `read_thread` | Answers in the log | inbox, context, grilling, idea | Quiet, but its faults send the agent looking |
| `context-print` | A call each | Reads its own files | The resume view, the decisions file, the pull request box | nearly all | `resume` helps; the rest is quiet |
| `context-artifacts`, `-capture` | Nothing | Nothing | Records for a later tool | none | Quiet; a line of ids in the context |
| `context-propose` | A judgement on each proposal | Writes the want down itself | A net for missed words | none | **Yes**: blocks `check --settled` |
| `context-search`, `-output` | - | `grep` | - | none | No, unused |
| `context-convert` | One call, once | Goes on with the old file | A converted log | context, grilling | No |
| `findings.py` | `pass`, `add` per finding, `done` per check, `set` per route and outcome | A findings list in Markdown or JSON | Range of the pass, safe writes by parallel readers, one report form, the gate for Ship | verify, code-review, slice-build, ship | Partly: `done` and `set` |
| `debt.py` | Nothing for a lead (`findings.py add` calls it) | A Markdown list, or GitHub issues | One list per project over all worktrees, outside the repo | debt, owner-gate | Quiet |
| `runner.py` | Key, stage, slice, part and run folder with each command | Runs the command from `i2c.yaml` | Seconds and exit codes in a file | slice-build, build, commit, idea | Partly: longer calls, no better result |
| `ship.py` | One short call | `git merge-tree`, `git diff`, `gh pr checks` | The right comparison, the wait for the right commit | ship, owner-gate, verify, pr | Quiet |
| `check_config.py`, `migrate_config.py` | One call; values that are missing | Reads the YAML | Refuses a bad file before the work starts | setup; the check also in idea, build, verify, ship | Quiet |
| `library_check.py` | A name and a version | Several web lookups | Facts from the package services in one sheet | library-check | Quiet |
| `start_worker.py` | A name, a model, a brief | `claude --bg` with the right flags | The exact start line and the session id | chief-of-staff | Quiet |
| `compaction.py` | Nothing | Hopes that the summary holds the state | A fixed list of what the summary must keep; a saved copy | none | Quiet |

### The project's own machinery

| Part | Size | Verdict | Why |
|---|---|---|---|
| `maintainer/check_tree.py` | 46,535 bytes | **keep** the leak, link, manifest and version checks; drop `i` and `j` when convenient | No product agent runs it. The leak check guards a public repo. `i` and `j` are REPAIR: they stop old key names and the old ledger from coming back. |
| `maintainer/run_tests.py` | 5,070 bytes | **keep** | Plain parallel runner. |
| Tests | 52,958 lines of Python in `maintainer/` in all | follow their scripts | About 23,000 of these lines test the context scripts. |
| `openspec/specs/` | 52 specs, 142,000 words | follow their scripts | No product agent reads them. 13 are named `context-*`. |
| `docs/design/context-system.md` | 19,657 words | archive | A design record. No run reads it. |

This machinery costs **changes to the plugin**, not product runs. Of the 215,680 lines added to the repo since 2026-12-08, 51.5% are plans, 32.5% tests and fixtures, 6.2% scripts, 4.8% specs, and 2.4% skill text. By the owner's test ("in the way of the more capable models") most of it is no target of its own. It shrinks when its scripts go.

## 2. The strongest cases

**1. The proposer hook calls a model for almost every message, and mostly reads the wrong text.**
`.claude-plugin/hooks.json:5`, `skills/context/context-capture.py:107`.
A hook sends each prompt to `claude -p --model haiku` and asks for "wants, likes, corrections, decisions and facts" of the owner. The filter `is_owner_prompt` drops only text that starts with `<task-notification>`. The report of a sub-agent arrives in another form, so it is read as the owner's message.

- 436 calls since 12-18, each a full session with about 37,000 input tokens: 16 million in all.
- 339 of them (78%) were given a sub-agent's report.
- 126 proposals reached the logs, 66 were judged, **3 were kept**.
- In the finished run 15 of 16 calls read a sub-agent's report. They gave 9 proposals, and nobody judged one.
- The count grew by 9 while I worked.

It also blocks. An unjudged proposal makes `context-record check --settled` exit 1 (`context-record.py:435`), and `skills/idea/WRITE.md:9` says "On exit 1, write no change file". I read four results that list such a proposal. The agent dropped or kept 57 of the 66 itself. Without the hook the owner's words still stand in the transcript, for as long as it is kept (section 6).

**2. Records ask for a form that agents look up in the source code.**
`skills/grilling/LEDGER.md:20`, `:46`, `skills/context/SKILL.md:14`.
In the finished run the agent wanted to ask two questions during a fix round. From 20:12:01 to 20:12:34 it searched `context-send.py` for the JSON form, read the function, read an old record as an example, and sent. The command answered "scope 'program' is not one of product, architecture, program-design, flow, slices". It fixed the word and sent again: five calls for one message. In the Idea phase the same run read about 28 KB of `REFERENCE.md` before its first claims.

In that session (578,000 output tokens, two bug fixes) the shares were:

| What | Share of output tokens |
|---|---|
| `findings.py` and `debt.py` | 8.2% |
| writing log records | 6.5% |
| `runner.py` and `ship.py` | 4.3% |
| `stage` | 2.8% |
| `ask` and `say` | 1.3% |
| print and read | 0.8% |
| reading skill text and script source | 8.9% |

About a quarter goes through the plugin's scripts. Part of that is content the agent would write anyway.

**3. Artifact records: the largest type, read by nothing, and partly wrong.**
`context-artifacts.py`, called by the hooks and the Inbox reader. 36% of all records. No print and no skill uses them. In the finished run all 48 that the prompt hook wrote name the **owner** as author, while 16 of the 17 moments at which it wrote match the arrival of a sub-agent's report to within three seconds. The agent also gets a line such as "context-capture: recorded r-3pmkflcpa6xa artifact, ..." in its context, 17 times in that session.

**4. The log of a stage is written, but it does not say when the work happened.**
`skills/idea/LEVELS.md:14`, `skills/verify/SKILL.md:31`: each stage "starts with `context-send stage`".
In the finished run Architecture design and Program design started one second apart (14:52:17, 14:52:18), because the agent settled both levels in one command. In verify pass 2, Mechanical checks and Reading checks share one second, while the sub-agents' transcripts give real times for each check. Over all logs 79 of 424 stage records fall in the same minute as the one before.

**5. The stage openers are noise for a small change.**
`context-send.py:142`. The thread of this bug fix holds 46 messages; 9 are only a diagram of the phase. Three came within 12 seconds, in a run with autonomy `run` where the owner had nothing to do. The checklist gives the same sense of place without a message.

**6. The Inbox reader is less complete than the thread it copies.**
`context-inbox.py`, `skills/inbox/SKILL.md:46`. The thread held 8 question cards, all answered. The log has the answers to 3. Four cards that the agent sent with Plannotator's own tool are there only as a `fault`, with no answer. One is missing, because it came after Ship ended. Over all logs 52 `fault` records name such a card. Once the agent writes every card itself, each card would become a fault. So this script must be rewritten or go; it cannot stay as it is.

**7. One smell is written three times.**
`skills/context/SKILL.md:18`, `skills/verify/SKILL.md:78`. `findings.py add --kind lead` writes the finding and its debt entry. Then the agent must write the same text, place and commit again with `context-record add lead`. In the finished run F13, D7 and record `r-3pmkhog3dofx` are one stale comment. 251 such records exist. Only the resume print lists them.
Beside it, `findings.py done` ("marks your check as run, once ... also when you found nothing", `READERS.md:16`) is the most used findings command: 56 of about 100 product calls.
And `findings.py docs` refuses each small change, because it has no `design.md` (`findings.py:472`). Agents then write that refusal into the notes of the pass.

**8. The runner times commands and prints a number that misleads.**
`skills/slice-build/SKILL.md:43`. Every test and check goes through a long command line so that a table can show seconds. The build report of the finished run says that the test list of S1 took 19.3 seconds. That was the whole suite stopping early at a known failure (exit 201). The agent then ran the rest by hand, outside the runner. The transcript holds the time and exit code of every command anyway.

**9. Links that every decision carries for an event that is rare.**
`LEDGER.md:46`, `:77`. 352 of 361 decisions hold `opened_by`, so that a replaced answer can flag the choices below it for "a second look". Over all logs 35 decisions were replaced, and a `kept` status, one way that a second look ends, exists 5 times. When an owner changes an answer, a capable agent can reread its own short decisions file.

## 3. What must stay

- **`ship.py unseen`**: shows what changed since the commit that the owner approved, without the changes that a merge of the default branch brought in. A plain `git diff` mixes the two. Without it the agent can push work that the owner never saw, or ask for a needless new review.
- **`ship.py checks`**: waits until the host shows the commit that was just pushed. Straight after a push, `gh` can still show the old commit or no checks, and that reads as green. This is a trap that good agents fall into.
- **`ship.py merge`**: tests the merge without touching the working tree. An agent could do it with `git merge-tree`, but the command is cheap and quiet.
- **"No open finding before Ship"** (`ship.py verified`): keep the rule. It needs a findings file in some form that the tool can read.
- **`compaction.py`**: tells the summary to keep the thread, the branch, the run folder and the open questions, and tells the session what to reread. It costs the agent nothing. The finished session was compacted twice, and it picked up with the resume print.
- **`check_config.py`**: a wrong key or an old config fails at the start and not halfway. It also shows which file wins.
- **The leak check of `check_tree.py`**: the repo is public. A leaked path or private word is hard to take back.
- **A resume view.** The owner asked for "resume after a week". Something short must say: the thread, the branch, what is done, what waits, what comes next. It can be a file that the agent keeps.
- **Decisions with reason, dropped options and doubt.** This is the one kind of record that nothing else holds. See section 6.
- **The checklist in the thread.** The owner's own rule asks for one built from the slices. Deriving it from `tasks.md` saves typing and does not drift.
- **The home-path rewrite.** Files that go into a public repo must not hold local paths. If the log's writer goes, `check_tree.py` still catches it in this repo, but no product repo has that check. A line in the commit skill can carry it.

## 4. What depends on what

- **`ask` goes** → `context_cards.py`, `context-print cards`, the four tests of a question as code, and the statuses `sent` and `withdrawn` go. The tests of a question become guidelines. The Inbox reader loses the records it matches against.
- **The Inbox reader goes** → `check --settled`, the open questions in `resume`, and `context-print decisions` lose their answers. So the agent must write `decisions.md` itself, or the reader is rewritten on `read_thread`.
- **`decisions.md` by hand** → `context-record check --change` goes, since it compares the file with the print. The plan gate and the decisions check of Verify still read the file; its form becomes a template.
- **The proposer goes** → `context-search`, `context-output`, `context-print batch`, the types `proposal` and `confirm`, the key `global.capture.proposals` and `context_core.model` go. That key is part of `i2c.yaml`, so the project's own rule asks for a new config version, a migration step, a guide section and a fixture.
- **The proposer and the reader both go** → `context-capture.py` and its five hook entries have nothing to run. Three of the four compaction entries stay as they are; `context-capture compact` only adds a line that `compaction.py start` already says.
- **`runner.py` goes** → `commands.jsonl`, the "Numbers" of the build report and the runner lines in 11 skill files go. Skills name `repo.commands.<key>` directly.
- **`findings.py` changes form** → `ship.py verified` and the report must follow. `findings.py add` calls `debt.py`.
- **`context-print name` goes** → `start_worker.py` calls it. **The log goes or changes form** → `compaction.py post` finds the run folder through the `event` that names the session, so it needs another way.
- **Every removed script** → its spec, its tests, its part of `docs/reference/` and of `REFERENCE.md`.

## 5. What I am unsure of

- The token shares come from one session with two small fixes. A large change may look different.
- I did not test whether the proposer would earn its place with the sub-agent reports filtered out. On the 97 owner texts it made 121 suggestions. Since only 3 of all judged proposals were kept, I doubt it.
- Claims (479 records): a check at the start of the build does find files that changed, and marks did flip. In the cases I sampled the flips came from other merges in idea-to-code. Whether a claim ever saved a product build, I could not tell.
- The debt log may be worth more to the owner than its numbers show: it is a week old.
- Antigravity has no hooks and other transcripts. I did not check what an analysis of a run there could use.
- That a compacted session would resume as well from a plain notes file is a guess.

## 6. The design question: what must a run write down, so that a later tool can analyse it?

### What the later tool will find

| Source | What it held for the finished run | How long it lasts |
|---|---|---|
| Transcripts (`~/.claude/projects`) | Every command with time and result, every message, every sub-agent with its task, model, tokens and times. **Not the thinking:** 7 of 570 thinking blocks hold text. | **30 days.** `cleanupPeriodDays` is not set in `~/.claude/settings.json`, so the default holds. Measured: `history.jsonl` names 1,176 sessions from before 20 November; 4 still have a transcript. |
| Plannotator's thread (`read_thread`) | All 46 messages, all 8 cards with options, pros, cons, reason, pick and time, both verdicts, and the session id of the asker. | Until the owner deletes the thread, as far as its help says. |
| Git and GitHub | Commits per slice, `decisions.md`, `findings.yaml`, `gates.json`, the build report, the pull request. | Permanent |

So the transcript is the richest source and the only one that disappears.

### Type by type

| Record | Could it be rebuilt afterwards? | What is lost if the agent does not write it |
|---|---|---|
| `question` | Yes, from the thread. In the chat, from the transcript. | Its design level and its parent question. Small. |
| `answer` | Yes, from the thread, with a better time (the pick, not the read). In the chat, from the transcript. | Nothing with Plannotator on. |
| `interaction` | Verdicts yes. Comments arrive in the reply text (earlier check: 11 of 11). Reactions were not seen in that answer; no log holds one. | Nearly nothing. |
| `status` | Yes: it mirrors the state of a card. `kept` and `dropped` only from words. | Nearly nothing. |
| `artifact` | Yes. `context-artifacts transcript` already does this. | Whether a path existed at that moment. |
| `proposal`, `confirm` | Yes, and better: a later model sees the whole run. | Nothing. |
| `want`, `like`, `correction` | The words, yes. The label, by a model. | Nothing for analysis. |
| `lead` | Yes, exactly, from `findings.yaml` and the debt log. | Nothing. |
| `stage` | Roughly, from sub-agent names, commits and command times, which are more exact than the record. | The stage's name. Small. |
| `event`: started, ended | Mostly, from the skill calls and commits. | A clean border between phases. |
| `event`: stopped | The time yes, the reason only when the agent said it. | **Why it stopped and what it waited for.** |
| `event`: thread, rename, part | The thread yes. A rename or a cut run only from words. | **The link between run, sessions, thread and branch**, in a chat-only run. |
| `critical` | From `decisions.md` in git. | Small. |
| `claim` | That a file was read, yes. | That the design rests on this fact. |
| `decision` | The choice, from the diff. **The reason, the dropped options and the doubt: no.** | **The most valuable part.** |

### Six records checked against the transcript

The transcript is `~/.claude/projects/-var-home-emil-dev-open-platform-model/ce0fae1c-0e31-41ab-bc6c-9733fca91ce0.jsonl`. The Idea phase ran in its sub-agent `agent-a50a7ace08cbdffc1`.

1. **Decision `r-3pmjux3x6m5m`** (warn when the owner cannot be read). The only trace is the command that wrote it, at 14:52:16. No text before it argues the choice, and the thinking is empty. **Lost without the record.** `decisions.md` in git holds the same words.
2. **Claim `r-3pmjupsamjej`** (the diff does not read the owner). The transcript shows the read of `diff.go` at 14:46:34 and the commit. The conclusion stands only in the record.
3. **Question `r-3pmkhpj3arvm` and its answer.** Everything but the design level is in the thread. The owner picked at 09:11:24; the log says 09:12:21, the time of the read. The reply is also whole in the transcript.
4. **Event `r-3pmkhz4gtpuo`** (stopped: "fix round 1 waits for the owner: F7, F12/F14 and the handover state"). The thread shows the open cards, so it can be rebuilt here. A stop without a card could not.
5. **Lead `r-3pmkhog3dofx`.** A copy of F13 and D7. Fully redundant.
6. **Verdict `r-3pmjvg6iuv5r`.** In the thread at 15:00:02, and in `gates.json`.

### Two traps for the later tool

- **A session is not a run.** This session ran two changes in two repos, and the transcript sits in the folder of the parent workspace. Every line names the branch `chore/i2c-config-v8`, never `diff-owner-runtime`. Another run (`platform-major-refusal`) passed through at least three sessions. So the link must be written down.
- **The transcript goes after 30 days.** Either the later tool runs before that, or Ship copies the transcripts. The finished session is 49 MB with its sub-agents, 11 MB packed. Raising `cleanupPeriodDays` is the other way; the project folder already holds 7 GB. A run that rests for a month loses its first sessions in any case. A copied transcript can hold secrets, so it belongs in the run folder and never in the repo.

### What I would have a run write

Four things, in one plain file that the agent keeps (a journal in Markdown or simple lines), with no ids, no types and no check:

1. **The links**: run name, each session id that worked on it, thread, repo, branch, pull request. One line per session start.
2. **Each choice that could have gone another way**: what was chosen, why, what was dropped, and what could make it wrong. This can be `decisions.md` itself.
3. **Each stop**: why, and what comes next. It serves the resume as well.
4. **Surprises**: where the plan or the plugin turned out wrong, or a rule got in the way. No record type holds this today, and with empty thinking blocks nothing else will.

And one command at the end of Ship: save the thread (`read_thread`) and pack the transcripts into the run folder. Everything else in the log of today can be worked out later, by a tool that is not in the agent's way.

This serves the analysis. The resume needs items 1 to 3 as well, so one file can do both; that is a design choice I have not tested.
