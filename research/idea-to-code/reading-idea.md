# The skills that shape an idea and talk to the owner

Read on 2026-12-21: every `.md` file of `skills/idea`, `skills/grilling`, `skills/writing-for-owner` and `skills/inbox` at release 0.17.0, whole. Checked against the 15 run logs that `runs.py` reads, six session transcripts of product runs (release 0.16.0), the git history and the archived changes. Paths below are relative to `skills/`.

**In short.** 45% of this text (158 KB) feeds the plugin's own records. The rules on how to write to the owner, the decisions that stay with the owner, and the plan gate earn their place. What is in the way is mostly one thing: the design is run as a set of records and stages, so a one-page docs fix goes through the same ceremony as a new platform.

## 1. The files

The shares come from giving each line range one class by hand and counting bytes. They are rough: many paragraphs mix classes, and a paragraph took the class of most of its text.

| File | Bytes | Share of each class | Verdict | Why |
|---|---|---|---|---|
| `idea/SKILL.md` | 17,635 | book 50, fact 25, gate 11, method 8, repair 6 | shrink to a guideline | The route table, the three checks of the start, the claim check of an issue and the design-question stop are worth keeping. Lines 39 to 49 are run administration. |
| `idea/LEVELS.md` | 20,505 | book 48, form 19, method 17, gate 12, fact 4 | shrink to a guideline | The four levels are a good order of thought in a few lines. As stages with records, parents and second looks they cost turns. The cards and the criteria of a critical behaviour stay. |
| `idea/WRITE.md` | 18,388 | book 43, gate 24, form 23, method 4, fact 4, repair 3 | shrink to a guideline | Steps 4, 6, 10 and 11 hold gates. Steps 5, 7, 8 and 9 are long because scripts parse the result. |
| `idea/REFINE.md` | 4,941 | book 42, fact 33, gate 25 | shrink to a guideline | Closed slices stay, and the plan gate applies again: keep those two. |
| `idea/SECTIONS.md` | 4,338 | form 100 | keep | A plain template of what the plan holds. |
| `grilling/SKILL.md` | 10,063 | form 37, gate 19, book 19, method 14, fact 7, repair 4 | keep, less the log parts | The home of the chat form, which the owner wants kept, and of "decisions are the owner's". |
| `grilling/LEDGER.md` | 15,043 | book 96, fact 4 | remove | It describes the fields of records that a script builds cards from. It falls with the owner's pick that the agent writes the cards. |
| `grilling/RUN.md` | 13,201 | book 87, method 12, fact 1 | shrink to a guideline | One command that prints the run folder, and the rule on where evidence goes, do the work. |
| `grilling/AUTONOMY.md` | 7,795 | gate 37, fact 24, book 21, method 18 | shrink to a guideline | Its last section (lines 72 to 80) must stay. Much of the rest says "with no word of the owner" once per phase. |
| `grilling/MODELS.md` | 2,348 | fact 100 | keep | A preference of the owner on cost. |
| `grilling/KEEP.md` | 1,489 | form 51, book 49 | shrink to a guideline | A useful offer (made twice in the logs, taken twice). It fits in two sentences. |
| `grilling/UNKNOWNS.md` | 3,044 | method 51, book 49 | shrink to a guideline | Keep the aim and the stop rule, drop the guess that is recorded before the read. |
| `grilling/WORKSPACE.md` | 4,027 | fact 100 | keep | Conventions that no agent can guess. |
| `grilling/SEAM.md` | 4,122 | method 61, form 21, book 19 | shrink to a guideline | The idea is good. The question it leads to never changed an outcome (5 of 5 taken). |
| `grilling/CUT.md` | 3,190 | method 61, book 39 | shrink to a guideline | "Slice 1 crosses every layer, each later slice adds one scenario" is the part that matters. |
| `writing-for-owner/SKILL.md` | 3,731 | form 100 | keep | What the owner asked to keep, and short. |
| `writing-for-owner/MESSAGES.md` | 2,689 | form 100 | keep | Short templates. The stage opener goes if the openers go. |
| `writing-for-owner/QUESTIONS.md` | 3,929 | repair 36, book 33, form 31 | keep, less the script keys | The four tests help as questions to ask yourself. The yes/no keys and `shows_file` exist for the command. |
| `inbox/SKILL.md` | 17,877 | book 42, fact 25, form 19, gate 14 | shrink to a guideline | Where a run talks, the action item of a gate and the Board rules stay. The command manual goes. |
| All | 158,374 | book 45, form 18, fact 14, gate 11, method 10, repair 2 | | |

## What the Idea phase costs today

From the transcripts, from the start of the command to the plan gate. "Skill text" is what entered the context, not the size of the files.

| Run | What it was | Tool calls | Of them i2c scripts or i2c text | Skill text read | Questions |
|---|---|---|---|---|---|
| core-major-docs | fix of one docs page (7 KB) | 71 | 38 | 190 KB | 2, and one on the name |
| portal-major-reason | one table row and its test | 50 | 24 | 65 KB | 0 |
| assistant-arena | four test arenas | 62 | 28 | 102 KB | 8 |

In core-major-docs the first look at the facts beyond the page came after about 110 seconds and 23 calls. Most of those calls read the plugin's own files, tried commands that were not on the path, asked for a run name and wrote the first records.

These sessions are quick. The phase took 7 to 20 minutes in seven of the eight product runs I timed, waits included. So the cost is noise, tokens and stops more than hours. In the large runs the hours are waits for the owner.

## 2. The strongest cases

**1. A stage message for each design level, sent whether or not the level holds anything.** `idea/LEVELS.md:14`: "Each level starts with `context-send stage "<level>"` ... as its first act", also on a refine and on a resume.

- Of 40 level records in the product and platform runs, 21 lasted under 60 seconds and 25 held no question. In diff-owner-runtime, Architecture design lasted 1 second.
- In portal-major-reason four openers with a diagram arrived within half a minute. The owner asked "Did you just speedrun the idea phase?" and then "Did you have to generate all the diagrams or was that part of the tooling?". The agent answered with a list of the skill files it had skipped.
- Kind of cost: calls with no gain, and noise for the owner. Without it, the agent writes when it has something to ask or to show.
- The owner picked the openers in the plan of the change `message-tool`, before seeing them on a small change. Removing them reverses that answer, so it needs the owner's word.

**2. Work stops on a card that nothing in the design depends on.** `idea/LEVELS.md:153`: "Start no later level and no write stage while a card is open."

- A ticked box becomes a glossary entry or a decision record that is written only at step 8 of the write stage (`idea/WRITE.md:25`), so the levels in between do not need the answer.
- In hosted-platform, two cards and three questions on test seams went out together and waited 78 minutes. The log holds no claim or decision of the agent in that time, and all three seam answers were the recommendation. In journal-replay the decision-record card alone held the run for 18 minutes.
- Kind of cost: the agent waits where it could go on. Without it, the agent sends the card, goes on, and writes what was ticked.

**3. The strict order of the levels.** `idea/LEVELS.md:15`: "Ask the open decisions of a level only when no decision of a level above it is open."

- It forbids asking an independent architecture question in the same message as a product question. The rule of the frontier in `grilling/SKILL.md:12` already covers the real case: ask what does not depend on an open answer.
- Each extra round costs one owner wait. Those were 0 to 86 minutes in journal-replay, and one was 20 hours in artifact-model. I did not check which of those rounds could have been merged.
- Kind of cost: waiting, and it forbids a better judgement.

**4. Questions whose answer is known.** Three rules create them:

- `idea/SKILL.md:66`: "For each key that is present, ask one track question." Four were asked (three runs), and all four answers were "no, this is an ordinary fix", as recommended. The agent can see whether an idea names an item.
- `grilling/SKILL.md:39`: "a pick among review findings are grill questions too". In the logs, 22 questions of the form "keep it as it is?", many of them on the title or body of a commit, got the recommendation 22 times. All 54 questions asked in the verify phase did.
- `grilling/SEAM.md:21`: a seam with a real alternative is a question. 5 of 5 taken.
- Plannotator's own guide says the opposite: "When your recommendation is clear and can be undone, do it and say so", on a `Decided:` line that the owner can look up later. No i2c skill names that line. It is the native form for most of these.

**5. The guess that must be recorded before the read.** `grilling/UNKNOWNS.md:16`: "Write the guess the moment the unknown is found, before the file, doc or tool that settles it is read."

- It asks for two records per fact, and line 18 then needs an exception for facts learned by reading.
- Sessions mostly skip it: 7 of the 15 runs hold no claim that started as a guess.
- What works is the lookup itself: of about 57 recorded guesses, 12 turned out false. The order of writing did not produce that, as far as I can see.
- Kind of cost: calls with no gain. Without it, the agent lists what it does not know, looks it up, and names its sources.

**6. Parents, second looks and the doubt that a script demands.** `idea/LEVELS.md:22`: each question and decision "names the record whose answer opened it". `LEVELS.md:33` to `44` and `grilling/LEDGER.md:75` to `81` state the second look twice.

- In 15 runs the second look led to 5 `kept` records, all in one run and in the same minute.
- An owner answer that sits under a changed one must be asked again even when it plainly still holds (`LEVELS.md:40`, `41`).
- Two rules disagree on doubts: `LEVELS.md:124` says "at least one and at most five", `grilling/SKILL.md:97` says each choice is recorded "with its reason and its doubt". One run holds 17.
- One sentence does the work: when an earlier decision changes, read again what followed from it, and ask the owner only where their answer no longer fits.

**7. The manual of the question command.** `grilling/LEDGER.md:11` to `40` and `inbox/SKILL.md:42` to `57` describe JSON items, exit codes, resend keys and what the command writes.

- The owner has decided that the agent writes its cards in Plannotator's format, so most of this has no subject left.
- One line turns harmful at that moment. `inbox/SKILL.md:53` reads "A `Stakes:` line follows, with one `Stopped:` line and one `Holds up:` line." Today the command leaves out an empty line. An agent that follows the sentence by hand would put every question under "Stopped on you". Plannotator says to write `Stopped:` only when the agent truly cannot go on.

**8. The write stage as one long form.** `idea/WRITE.md:16` is a single paragraph of about 3,500 characters on the fields of a slice.

- `slice-build/SKILL.md` (The input) describes the same fields, and the paragraph itself says that the `rules:` of the repo's config give the exact form. That makes three homes.
- Several rules exist so that `context-record check --change` can match strings: the row names "word for word, with a semicolon between two names", the order of four sections, and a `decisions.md` that no one may edit (`WRITE.md:26`).
- Kind of cost: rereading long text for a small thing, and rounds of correction for a parser.

**9. A limit on slices that comes from a checklist.** `grilling/CUT.md:30`: nine slices or more means a question about cutting the change into parts, before any writing.

- The recorded reason of the number is "8 leaves room for a fix slice and two folded steps in the twelve of a checklist". A display limit of Plannotator shapes the plan and adds a stop.
- The concern behind it, a review that is too large, is real. A guideline says it: propose a split when the owner could not review the change in one sitting.

**10. Finding the run folder by pasting shell.** `grilling/RUN.md:13` to `18` is four dense lines that each session copies, and `idea/SKILL.md:39` to `41` sets the order of name, thread, folder and event around it.

- The third line moves run folders of an earlier version. Three repos on this machine still hold such folders, so it can still fire.
- Kind of cost: calls and text. One command that prints the folder replaces it.

## Which questions are worth asking

The log grew since the count in the task: now 207 one-pick answers, 182 as recommended. Counting each question once, with its last answer (204):

| Phase and scope | Recommendation taken | Other pick |
|---|---|---|
| Idea, product | 56 | 14 |
| Idea, architecture | 33 | 4 |
| Idea, flow | 18 | 2 |
| Idea, program design | 9 | 0 |
| Idea, slices | 4 | 0 |
| Build | 4 | 2 |
| Verify | 54 | 0 |
| Ship | 4 | 0 |

**What it shows**

- The phase says more than the scope. In verify no question changed the outcome (54 of 54). That sample is large enough to act on: a true rate of disagreement above about 5% is unlikely.
- The scope labels mislead. 13 of the 16 "slices" questions are not about the cut: seven ask whether to keep a flaw in a commit. 9 of the 18 "program-design" questions were asked in verify.
- In Idea, product questions earn their place: one in five got another answer. Those answers were about words the owner lives with (Memory, not Mount), old data (refuse it), languages, looks, and how much to build. In at least six, the owner picked the simpler way: no controller yet, an apply script, English only, no time estimate, no reader for old records, speed left out of the test.

**What it does not show**

- That a taken recommendation was a wasted question. The owner used a veto right, and for a choice that is hard to undo that right is the point.
- That the agent would have been right alone. The recommendation was often formed after earlier answers. 37 of the 207 records were written within 30 seconds of their answer, so some were probably recorded after the owner had spoken.
- Anything firm about program design or slices in Idea. 0 of 9 still allows a true rate near 28%, and 0 of 4 near 53%.
- Whether the owner agreed or deferred. The recommendation is always visible.
- What the agent should have asked and did not. The agent made about 350 decisions of its own in these runs. I found no measure of how many the owner would have changed.

**A guideline that fits the evidence:** ask what turns on the owner's taste, scope, money, risk, public names, old data or how much to build. Decide the rest, say it in one line, and show the least certain choices at the plan gate.

The cards of several picks do better than their share of the text suggests. The owner changed the recommended ticks on 2 of 5 decision-record cards (once from ten to four) and on 3 of 10 glossary cards.

## 3. What must stay

- **The five kinds of decision that stop for the owner:** scope, a public contract, a breaking change, a security trade-off, a new dependency (`grilling/SKILL.md:21`, `AUTONOMY.md:74`). Without it, a fast agent settles exactly the things that cost most to undo.
- **"Never invent an owner answer"** and never give a gate its outcome (`grilling/SKILL.md:113`, `AUTONOMY.md:76`). At autonomy `run` nothing else stands between a plan and a build.
- **No push of code before the result gate, no merge** (`AUTONOMY.md:77` to `80`), and no commit on the default branch (`WRITE.md:15`).
- **The plan gate, with the least certain choices first.** The more questions become decisions, the more this list carries. Today a script forces the list. The rule should live on as a sentence.
- **A design question stops before the grill** (`idea/SKILL.md:59`). "How could we make X possible" is no order to plan it.
- **Check the claims of an issue, and what its fix would do** (`idea/SKILL.md:54`). Added on 2026-11-25 as a fix. The commit names no incident, so the slip is a guess from its title. It can still happen.
- **Search every spec for the behaviour that changes** (`idea/SKILL.md:53`, `WRITE.md:18`). Added the same day. Without it, a change leaves another spec false, and that shows only in verify or later.
- **Look up the facts inside a question** (`grilling/SKILL.md:23`). The owner decides from those sentences and cannot check them.
- **Look facts up again after a pause.** 28 claims went from true to false in later records, all in the two long runs on i2c itself. A sentence is enough: on a resume, look at what changed since, and check what the plan rests on.
- **How to write to the owner:** all of `writing-for-owner`. The owner has answered "I don't understand the question" to a card that named things the thread had not shown. In an earlier count, 67% of 497 cards typed by agents lacked a part that the skill asks for, against 29% of 49 built by the command. With the agent writing cards again this text carries more weight, so make it shorter and sharper, with one good example card.
- **The chat form** (`grilling/SKILL.md:41` to `63`), because a run must work with Plannotator off. The rule against the dialog of the harness (line 35) goes with it: that dialog shows no background.
- **The action item on a review that waits** (`inbox/SKILL.md:59` to `82`). Without it, a blocked run does not stand under "Stopped on you". This was measured in an earlier run. The item takes 5 lines, the section 24.
- **Answer where the owner wrote** (`inbox/SKILL.md:30` to `32`). The owner corrected this by hand.
- **The short run name shared by thread, folder, change and branch.** The owner asked for it, because threads could not be matched to pull requests. The three proposed names and the wait for a pick could go: the agent names the run, and the owner renames it. The question itself was also the owner's wish, so ask.
- **Closed slices stay as they are in a refine** (`REFINE.md:17`). Without it, a refine can rewrite tested work.

## 4. What depends on what

- **The agent writes its cards** → `LEDGER.md:11` to `40`, `inbox/SKILL.md:42` to `57` and the yes/no keys in `QUESTIONS.md` go. The reader must then write the question into the log from Plannotator's copy. That copy holds no scope and no parent.
- **No scope and no parent** → the second look and `check --settled` lose their input, and `context-print decisions` loses the levels it sorts by. So `decisions.md` is either written by the agent or sorted in another way.
- **`decisions.md` changes** → the plan gate opens with its `## Least confident` section (`owner-gate/PLAN-GATE.md:22`), and the briefs and readers of the build name the file. Those texts move in the same change.
- **The levels stop being stages** → `context-send stage`, its list of names, the reference docs and the checklist follow. The later analysis of a run loses the time per level. For small runs those times say little today.
- **The seam map as free text** → the check of `Seam:` lines in `context-record check --change` goes. The test writer's brief still needs to be told where the tests go.
- **The critical marks** → the plan gate, the test writer's brief and the break check use them. Keep the four criteria, and let the plan name the behaviours.
- **The specs** → `openspec/specs/idea-phase/spec.md` is 58 KB with 69 requirements. Eight specs that cover these four skills hold 154 KB together. Cutting a skill without its spec makes verify report the cut as a fault, so the specs are part of the work.
- **The tree check** → `maintainer/check_tree.py:115` fixes the five files of `skills/idea/`.
- **Pointers** → `RUN.md` is named in about 25 files, `MODELS.md` in 13 and `LEDGER.md` in 10.

## 5. What I am unsure of

- **Whether less ceremony gives equal plans.** The nearest case is portal-major-reason. That session skipped five skill files, and the owner approved its plan with no comment. Verify then found a second list of reasons in the web UI that the plan had missed. No skipped file would have pointed there, as far as I can tell, but it is one run.
- **How much the text itself slows an agent.** I measured calls and bytes. I did not run the same idea with and without the skills.
- **Whether the four levels help on large changes.** journal-replay and hosted-platform spent real time on Product and Architecture design. Most of the level rules were the owner's picks in the phase review of 2026-12-08 and 2026-12-09, nearly all as the agent recommended. They deserve one direct question before they go.
- **The check for a second session on the same run** (`grilling/RUN.md:98`). No log shows a run that was started twice with no stop between. A question answered with "stop" leaves no trace, so I cannot say how often it fired.
- **A gap, not a constraint:** in portal-major-reason the agent nearly invented a spec scenario only to pass `openspec validate`. No skill mentions `skip_specs`, OpenSpec's own way out. A shorter write stage should name it.
- The class shares are my own reading. Another reader could move a file by ten points.
