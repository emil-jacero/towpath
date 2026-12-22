# What happened in two finished runs

The two runs are `diff-owner-runtime` (cli repo, a Go code change, "CLI" below) and `assistant-arena` (an infrastructure repo, a web app and cluster change, "Arena" below). Both ran on plugin 0.16.0 with autonomy `run`. All times are UTC, on 2026-12-20 and 2026-12-21. Rule places are lines of the repo at `f4d834b2` (0.17.0); each rule named here still stands there.

**How I worked.** I read both main transcripts in order. I took the numbers of the sub-agents from their files, but read only their reports, not their full transcripts. Output tokens are counted once for each message id. A statement marked "guess" was not checked.

**A gap in `effort.json`.** It holds no entry for the CLI session `ce0fae1c`, because the folder name of that session does not match its filter. That session also ran an opm-controller change. I left that work out of every number here.

## 1. Totals

| | CLI | Arena |
|---|---|---|
| From first to last act | 19 h 25 min | 5 h 20 min |
| Agent at work | 2 h 02 min | 1 h 37 min |
| Waiting for the owner | 17 h 24 min | 3 h 43 min |
| of that, on gates | 15 min | 1 h 53 min |
| of that, on questions | 17 h 09 min | 1 h 50 min |
| Output tokens, session + sub-agents | 174,000 + 173,600 = 347,600 | 218,000 + 298,000 = 516,000 |
| Tool calls, session + sub-agents | 342 + 389 | 299 + 488 |
| Sub-agents | 35 | 42 |
| Mean context of a main session turn | 192,000 tokens | 241,000 tokens |

A wait is the time from question to answer. It does not show that the owner could have answered sooner: 12 h 55 min of the CLI wait is one night, and the controller run used about 2 h of the 4 h 14 min wait.

## 2. Timeline

"Tokens" is output of the session plus its sub-agents. "Calls" is the same sum.

### CLI

| Stage | Start | Time | Sub-agents | Calls | Tokens |
|---|---|---|---|---|---|
| Idea, all stages (a forked agent; holds a 3 min wait at the plan gate) | 14:45 | 15:44 | 0 | 87 | 38,400 |
| Build, first start, refused | 15:01 | 0:47 | 0 | 7 | 2,600 |
| Build, Set-up | 15:02 | 10:04 | 0 | 28 | 11,200 |
| *Wait: 2 set-up questions* | 15:12 | *4:14:17* | | | |
| Set-up answers | 19:26 | 4:31 | 0 | 15 | 5,200 |
| Slice S1 | 19:31 | 10:41 | 2 | 61 | 29,000 |
| Slice S2 | 19:41 | 12:14 | 3 | 60 | 40,200 |
| Whole suite, docs, report | 19:54 | 10:52 | 1 | 21 | 9,500 |
| Verify pass 1, full | 20:04 | 6:37 | 8 | 112 | 53,400 |
| Fix round 1, part 1 | 20:11 | 6:13 | 1 | 31 | 24,200 |
| *Wait: 3 fix questions* | 20:17 | *12:54:35* | | | |
| Fix round 1, part 2 | 09:12 | 10:15 | 2 | 63 | 29,700 |
| Verify pass 2, full | 09:22 | 9:05 | 8 | 120 | 50,200 |
| Fix round 2, comment lines only | 09:31 | 5:32 | 1 | 16 | 7,000 |
| Verify pass 3, scoped | 09:37 | 8:48 | 8 | 76 | 29,200 |
| Ship, final review | 09:46 | 1:52 | 1 | 21 | 11,600 |
| *Wait: final review* | 09:47 | *11:43* | | | |
| Ship, push, archive, ready | 09:59 | 11:37 | 0 | 13 | 6,100 |

Stage starts inside Idea: Facts 14:48:23, Product design 14:48:38, Architecture design 14:52:17, Program design 14:52:18, Slices and tests 14:52:29, Write 14:52:30, Checks and gate 14:53:36.

### Arena

| Stage | Start | Time | Sub-agents | Calls | Tokens |
|---|---|---|---|---|---|
| Idea: Intake, Facts, Product design | 10:34 | 4:30 | 0 | 28 | 21,300 |
| *Wait: 2 product questions* | 10:39 | *7:07* | | | |
| Idea: check on the GPU, design, plan files | 10:46 | 9:02 | 0 | 34 | 37,900 |
| *Wait: plan gate* | 10:55 | *3:54* | | | |
| Idea: gate record, draft PR | 10:59 | 0:25 | 0 | 4 | 1,500 |
| Build, Set-up | 10:59 | 1:31 | 0 | 10 | 5,100 |
| *Wait: 2 set-up questions* | 11:01 | *1:00:37* | | | |
| Slice S6, added by an answer | 12:01 | 5:51 | 2 | 59 | 35,100 |
| Slice S1 | 12:07 | 7:48 | 2 | 50 | 53,000 |
| Slice S2 | 12:15 | 15:35 | 2 | 43 | 56,800 |
| Slice S3 | 12:31 | 6:37 | 2 | 45 | 24,100 |
| Slice S4 | 12:37 | 4:41 | 2 | 28 | 17,600 |
| Slice S5, deploy and live check | 12:42 | 7:40 | 2 | 30 | 20,000 |
| Whole suite, docs, report | 12:50 | 3:11 | 1 | 14 | 9,500 |
| Verify pass 1, full | 12:53 | 4:01 | 8 | 136 | 73,000 |
| Fix round 1, routes and questions | 12:57 | 1:05 | 0 | 4 | 6,100 |
| *Wait: 5 verify questions* | 12:58 | *24:45* | | | |
| Fix round 1 | 13:23 | 7:39 | 3 | 46 | 32,800 |
| Verify pass 2, full | 13:30 | 2:45 | 8 | 120 | 54,600 |
| Fix round 2, before the question | 13:33 | 0:34 | 1 | 6 | 3,000 |
| *Wait: 1 verify question* | 13:34 | *17:29* | | | |
| Fix round 2, after it | 13:51 | 0:59 | 0 | 2 | 1,700 |
| Verify pass 3, scoped | 13:52 | 3:21 | 8 | 73 | 33,500 |
| Ship, final review | 13:55 | 2:07 | 1 | 24 | 15,000 |
| *Wait: final review* | 13:58 | *1:32:39* | | | |
| Ship, gate and second review | 15:30 | 1:36 | 0 | 16 | 7,200 |
| *Wait: review of a record commit* | 15:32 | *16:11* | | | |
| Ship, push, archive, merge | 15:48 | 6:00 | 0 | 15 | 7,200 |

**Verify and its fix rounds together** are the largest block: 193,700 tokens and 46 min in the CLI run (56 % of its tokens), 204,600 tokens and 20 min in the Arena run (40 %).

## 3. How the effort splits

| Share of output tokens | CLI | Arena |
|---|---|---|
| **Work on the product and checks of it** | **55 %** | **61 %** |
| writers of tests, code and docs | 18 % | 30 % |
| the seven readers of verify | 19 % | 16 % |
| the mechanical agent of verify | 12 % | 9 % |
| the session itself: runs, commits, deploys | 7 % | 5 % |
| **Planning, and words to the owner** | **20 %** | **20 %** |
| **Briefs and hand-overs to sub-agents** | **12 %** | **10 %** |
| **The plugin's own records, stages, scripts and rule text** | **13 %** | **8 %** |

**Where I drew the line.** Each message's tokens are divided over its texts and tool calls by their length, and each shell command is sorted by what it touches.

- Reading code during Idea counts as planning.
- Every reader of verify counts as a check of the product, also when its finding is about a plan file or a commit. Section 4 shows that many were.
- Briefs stand apart, because they are the price of the rule that the session writes no code (`slice-build/SKILL.md:12`). They hold real design, but the session writes them a second time for each writer.
- The sorting is by pattern. I would trust it to about 5 points.

**In the main session alone** the picture is less kind. Records, stages, scripts and rule text take 26 % (CLI) and 20 % (Arena) of its output, and briefs another 24 % in both. Direct work on the product takes 21 % and 24 %, with the reading for the plan included.

**Rule text that was read in** is not in the shares above, because it is input. The CLI run loaded about 144,000 tokens of skill text (56,000 in the fork, 16,000 at set-up, 72,000 after), the Arena run about 91,000. Several files were loaded two or three times, after a hand-over or a compaction.

## 4. Moments where a rule or a script got in the way

Ordered by cost.

### 4.1 Verify asks the owner about things with one sensible answer (GATE)

Arena, 12:58:06. Five questions went out together and all five came back "Keep …", which was the recommendation each time. The wait was 24 min 45 s.

- **F12, a commit that touches two READMEs.** The card itself says "The flow never amends, so no fix is offered". The two choices were keep it, or stay blocked. `slice-build/FIX-ROUND.md:18` orders this: "The question is still asked: the session never records Keep by its own choice."
- **F10, 22 tasks where the repo suggests a split above 10.** The owner had approved the plan, and the work was built and live.
- **F29, F30, F32, F34, F35, false matches of a script.** The check found the retired id `en-female` inside the new id `assistant2-en-female`. The mechanical agent itself wrote "a substring match, probably no retired use". The cause is the pattern in `slice-build/findings.py`, in the `docs` command: a hyphen counts as the end of a name.
- **F5** exists only because of the test lock (4.5).
- **F4**, how a quick round counts, was a real product question.

A sixth question at 13:33 (F49) also got "Keep it" and cost 17 min 29 s.

Of the 14 findings of that pass, two were defects in behaviour (F1, F7). Five were false matches, and three were about the task list or a commit.

### 4.2 One open question stops all work (GATE)

- **CLI, 20:17:43:** "The fix round now waits for your answers before the code writer starts." The wait was 12 h 55 min. F8 (import order) and F9 (a warning text) needed no answer. Two questions asked leave for the recommended repair. The third was about a real state that the new test had found, and its answer left the diff as it was. `FIX-ROUND.md:17` orders the wait: "before the code writer starts".
- **CLI, 15:12:** the first slice waited 4 h 14 min for two set-up answers. One was whether the lint command may run with the pinned tool version first on the path. The agent wrote at 15:03:40 "Only you can approve a changed form of the command". It had already used that form for two commits, at 14:55 and 15:00. The rule is `slice-build/CHECKS.md:212`. The other was about failures that main has too; two of the three were gone when it ran them again at 19:31. `BEFORE-FIRST-SLICE.md:12` orders "the owner answers it first".

The owner took the recommendation on all six questions of the CLI run.

### 4.3 A form check starts a whole round (FORM)

CLI, 09:31 to 09:46. Pass 2 found F20: a test had its `Scenario:` lines on the table rows and not before the first statement (`slice-build/READERS.md:30`).

1. A fresh Opus test writer moved comment lines. The agent said: "The change is comments only, so the test passes before and after it".
2. The whole suite ran again (4 min).
3. Pass 3 ran with eight agents.
4. Pass 3 then noted (F21) that each scenario now stands twice and that "the two copies can drift". That went into the debt log.

Cost: 14 min and 36,200 tokens, a tenth of the run. The product did not get better. The table form itself came from an earlier finding (F11), so one form rule caused the breach of the next.

### 4.4 A second full pass that finds little (METHOD)

Pass 2 was full in both runs, because pass 1 had three findings or more (`verify/SKILL.md:47`).

| | Tokens | Time | What it found |
|---|---|---|---|
| CLI | 50,200 | 9 min | F20 only, from the mechanical check, which covers the whole change on a scoped pass too |
| Arena | 54,600 | 3 min | F49, from the fix commits; and F47, one stale comment that pass 1 had missed |

A scoped pass 2 would have missed one code comment in the two runs together.

### 4.5 The test lock against small, clear edits (METHOD)

- **CLI, 19:46:** the linter wanted names on two return values in a test helper. "The code writer may not edit test files, so it stopped there." The flow then set the code aside in a stash, started a fresh Opus writer (6,000 tokens), ran the red check again, made a commit of its own and brought the code back: 2 min 24 s. The rule is `slice-build/FAILURES.md:21`, written for a dispute about what a test should say. Nobody disputed anything here.
- **Arena, 12:04:02:** "The repo lists `check-gpu.py` itself as a test file, so the test lock would block the S6 fix." This cost a config edit, a commit, a decision record, later finding F5, a question to the owner and a task. The fault was in the repo's config, and the lock made it visible, but the follow-up was all paper.

### 4.6 A record commit needs the owner's review (BOOKKEEPING, GATE)

Arena, 15:31:04: "Only `gates.json` is exempt, so committing the pass-3 record will need one small extra review." The commit held 210 lines of `findings.yaml` and no code. The owner had to open and approve a second review; the wait was 16 min 11 s. The exemption is one line, `slice-build/ship.py:261`. Part of the fault was the agent's: it had not committed the record before the first review.

### 4.7 The suite runs once more after a docs commit (METHOD)

CLI, 19:54:51: "the suite runs once more after the docs commit, as the flow asks". That was 5 min 37 s for one changed README row (`AFTER-LAST-SLICE.md:13`). The CLI run went through the suite about ten times, at 4 to 8 min each. In the Arena run the suite takes 45 s and the same rule cost little.

### 4.8 A session that cannot start sub-agents cannot build (METHOD)

CLI, 15:02:07: "the build step has each test and each code change written by a fresh sub-agent, and I write none of it myself. As a fork I may not start sub-agents." The fork had just written the plan and had everything in context. It stopped, and another session read the same rule files again. The limit on forks belongs to Claude Code and not to the plugin. The plugin gives no other way (`slice-build/SKILL.md:12`).

### 4.9 Smaller friction with the scripts (BOOKKEEPING)

- **Stage records with nothing between them.** CLI: Architecture design 14:52:17 and Program design 14:52:18; Slices and tests 14:52:29 and Write 14:52:30. The log says that these stages took a second, which misleads a later tool. The Arena session made 38 separate stage calls.
- **Typing in what was already answered.** Arena, 10:37:48 to 10:38:20: six answers from the inbox copied by hand into the log, with one refusal for a missing `--why`.
- **Copying records.** Arena, 13:55:44: 28 leads written to the log that already stood in `findings.yaml` and in the debt log.
- **Guessing at the interface.** `--help` fails, so the agent searched the script source or the 1,322 lines of `context/REFERENCE.md` (CLI 20:04 and 20:12, Arena 10:35 and 12:03). One slice message took four tries (Arena 12:07:34).
- **A reader for an empty file.** The Arena repo has an `openspec/verify.md` with a heading and no rule. An Opus reader started on it in each of the three passes (`verify/SKILL.md:64` asks only if the file exists). Cheap, 1,600 tokens in all, but pointless.
- **A log with a hole.** The two set-up questions of the CLI run and their answers are in the build record and the inbox, but not in `log.jsonl`. A tool that reads only the log would miss the 4 h wait's cause.
- **An issue left open.** The PR body said "Part of", as `pr/SKILL.md:115` orders, so the merge did not close the issue. The agent closed it by hand at 10:20.

## 5. Moments where a rule or a script helped

- **A design rested on a guess, and a check settled it.** Arena, 10:46:33: "The OmniVoice 30 s fix rests on an untested guess about GPU memory". A 90 s check on the cluster showed a peak of 2.7 GiB. Slice S4 then used the same evidence.
- **Independent readers found real defects.** Arena F1: calibration pairs came only from unfinished arenas, against a recorded decision. Arena F7: rankings with no kind mixed two kinds that the spec keeps apart. Both had passed the tests and both were live. The decisions reader and the OpenSpec reader found them, not the code review.
- **A finding about a missing test led to a real problem.** CLI F10 asked for a test against a cluster. That test showed that the controller skips an apply after a hand-over, so the live objects keep the old label. It became opm-controller#396.
- **A spec that would have been false.** CLI F12 and F14: the main spec would have contradicted the code after the archive.
- **Questions before the build changed the work.** In the Arena run the owner answered three of the first four questions against the recommendation: full-length recordings, fix the GPU check in this change, commit the loose edits. None of the later six changed anything.
- **The check of main in a clean worktree** separated main's failures from the change's in both runs. The check earned its place; the wait after it did not.
- **Tests first on a live system.** Arena S4: the live check failed first (27.95 s of audio cut to 13.8 s), then passed.
- **Resume after a compaction worked all three times** (CLI 21:12, Arena 11:55 and 14:52). `context-print resume` and the build record were enough. At 15:30 the Arena agent also found its own uncommitted record this way.
- **Idea was quick.** 13 and 14 minutes of work gave plans that were approved with no comment and that held during the build.

## 6. What was delivered against what was written about it

Lines added / removed in the squash commit on main.

| | CLI (#439) | Arena (#85) |
|---|---|---|
| Code | 78 / 4 | 349 / 122 |
| Config | 0 | 46 / 474 |
| Tests | 436 / 0 | 1,091 / 10 |
| Docs | 1 / 1 | 65 / 1 |
| **Product, added** | **515** | **1,551** |
| Main specs | 51 / 2 | 127 / 4 |
| Change folder, without evidence | 954 lines, 6,200 words | 2,275 lines, 15,900 words |
| Evidence in the change folder | 0 | 475 lines, 2 pictures |

Inside the change folder:

| Lines | CLI | Arena | When written |
|---|---|---|---|
| Proposal, design, delta specs, tasks | 139 | 402 | before the build, read at the plan gate |
| `decisions.md` | 162 | 510 | printed from the log |
| `build-report.md` | 129 | 152 | after the build |
| `findings.yaml` | 494 | 1,187 | during verify |
| `gates.json`, `.openspec.yaml` | 30 | 24 | gates |

`findings.yaml` is 52 % of the folder in both runs, and it is longer than the product code of either. The plan that shaped the work is 15 % and 18 %. Outside the repo each run also keeps a log (128 KB and 222 KB) and a copy of the inbox thread (146 KB and 393 KB).

## 7. The same agent without the flow

After the Arena run the owner asked for two more changes in the same session. The agent made them directly.

- **#86, 16:08:50.** The owner: "the text that tells the person how to decide should be shorter". The agent: "I'll make it directly on a fresh branch rather than open a new change." Live in 5 min 20 s, 10,600 tokens, 20 lines. Neither gate had brought up this remark: both reviews were approved with no comment, and the owner saw it when using the page.
- **#87, 16:29.** A Swedish version of the page: 1,002 lines, one sub-agent, 14 min, 84,900 tokens.

This is no fair comparison: both are text and page work, and nobody checked them independently. It does show that the agent can choose the light way well by itself.

## 8. What I conclude

**In the way, by evidence:** the questions of verify with one sensible answer (4.1), the full stop on any open question (4.2), form checks that count as findings and start rounds (4.3), the full pass 2 (4.4), the dispute round for a lint fix (4.5), and the review of a record commit (4.6).

**Earned its place:** product questions before the build, the check of an untested assumption, one independent read of the whole diff, tests first, the check of main in a clean worktree, and the log with the resume command.

**What depends on what:**

- The verdict of a pass depends on `findings.yaml` having no open finding. If form checks stop counting as findings, or the session may close one itself, the questions, round 2 and pass 3 of both runs shrink with no other change.
- `FIX-ROUND.md:17` and `:18` and `ship.py:261` are three places that together caused 58 min of waiting in the Arena run, and `:17` alone the night's wait in the CLI run.
- If the test lock becomes lighter, the `Tests-For` trailer, the lock check at verify and the dispute round go with it.

**What I am unsure of:**

- Two runs are few, with one owner and the same models.
- Whether the seven readers could be fewer. The two best findings came from the decisions reader and the OpenSpec reader. The smell check gave mostly leads, but I did not judge the worth of those leads.
- Whether one agent that writes both test and code would have done as well. These runs hold no such case.
- That the CLI owner would have answered faster with fewer questions is a guess.
