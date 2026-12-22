# Rewrite tooling: how the plugin could hook into Plannotator

Written on 2026-12-21 for the run "Rewrite tooling". It rests on three files beside it: the feature catalogue ([the features](../plannotator/features.md)), the release history ([the history](../plannotator/history.md)) and the map of today's integration ([how it reaches Plannotator](how-it-reaches-plannotator.md)).

## The short answer

Wrapping the messaging was not a stupid idea, and the part you worry about is smaller than it looks. The send command rests on `plannotator inbox call`, which Plannotator documents as its script interface. Two other things cause the real risk and the real loss:

1. **The reader opens Plannotator's storage files.** `context-inbox` reads `messages.jsonl`, `questions.jsonl` and `annotations.jsonl` in Plannotator's data folder. Plannotator promises nothing about those files. This is the one link that can break without a word in a release note.
2. **The plugin translates in both directions.** It turns its log into Inbox blocks on the way out and Inbox records into its log on the way back. So every form that Plannotator adds (a Run button, a saved secret, a plan to start, picture choices) stays out of reach until the plugin's code learns it. That is why you found `:::run` and `:::secret` by accident: no skill and no command of the plugin knows them.

My recommendation is to keep one small piece of code between the plugin and Plannotator, make it the only code that knows Plannotator, and let everything Plannotator can draw pass through it untouched. Option C below.

## How fast Plannotator moves

- 42 releases in the four weeks to 2026-12-21, and 15 of them changed something that a script rests on: an action added, the shape of a result, a refusal or a limit. That is one such change every two days.
- No release note uses the word "breaking", and the help promises no stable interface, no deprecation policy and no version of the block syntax. So nothing tells the plugin ahead of time that a link broke.
- `:::run` and `:::secret` arrived on 2026-11-22 (v0.29.2). `:::plan` and the approval of a file arrived on 2026-12-10 (v0.29.28). The plugin's own survey of 2026-12-06 missed the first two.

## Today, in one picture

```text
  skills (words)         commands of the plugin                 Plannotator
  --------------         ----------------------                 -----------
  inbox skill   ------>  context-send ask / stage / say  ---->  inbox call send_message, steps   (documented)
  restates the           builds the blocks, the diagram,
  question form          the checklist, handles 3 refusals

                         context-inbox read  <----------------  storage files of the data folder (NOT documented)
                         context-capture (hooks)  <-----------  the words of the wake-up message

  the session   ------>  the Inbox tool: first message of a thread, gate reviews            (documented)
```

About 2,250 lines of code and 8,900 lines of tests stand in the three commands, with 83 requirements in their three specs.

## What the integration must still do

These are the needs I read from the code and from ADR-002. Say so if one of them is no longer a need, because each one keeps code alive.

- **N1. The log of the run keeps each question and its answer**, so that a later session can resume and the write stage can write `decisions.md`.
- **N2. A run works with Plannotator off**, in the chat, and in `agy`.
- **N3. A message costs few tokens and has one form** (the reasons of ADR-002).
- **N4. A new Plannotator feature is usable on the day it ships**, with no change of the plugin.
- **N5. Little code knows Plannotator**, and a Plannotator update that breaks it is found by a test, not in the middle of a run.

## The options

### A. Keep the design, replace only the reader

`context-inbox` asks `inbox call read_thread` (with `format: full` and the cursor of its last read) in place of the storage files. Nothing else changes.

- Removes the undocumented link. Small change.
- N4 stays unmet: new forms still need plugin code.

### B. Send natively, record by watching

The reverse of ADR-002. The session writes each message in Plannotator's own syntax, guided by Plannotator's own guide, and sends it with the Inbox tool. A hook of the plugin watches the tool call and the reply and writes the log records. `context-send` goes away.

- N4 and N5 are met in full: the plugin holds almost no code that knows Plannotator.
- N3 is lost again: the session types every block, and the form rests on rules that fade in a long session. ADR-002 measured this.
- N1 becomes weaker: a record written by a watching hook can be missed, and hooks exist only in Claude Code, so `agy` gets no record.
- One fact is unknown: whether a hook after a tool call sees the answer of Plannotator's tool. A small runnable check would settle it.

### C. One adapter, and everything passes through (recommended)

An **adapter** here means one small module that is the only code of the plugin that calls Plannotator or knows the shape of its answers. Today that knowledge is spread over the send command, the card builder, the reader and the hook.

1. **The adapter has two jobs.** Send a body to a thread and hand back what Plannotator says it made (the message id and each card with its key and first line). Read what is new in a thread since a cursor. Both go through `inbox call`. Nothing reads the storage files.
2. **The body passes through.** The command still builds the house question form from a JSON item, the stage opener and the checklist, because that is where the tokens are saved. But a body may also hold any block that the session writes by hand in Plannotator's syntax: `:::run`, `:::secret`, `:::plan`, picture choices. The command does not parse it. It records the cards from Plannotator's answer, so a question that the session wrote by hand still reaches the log.
3. **A refusal of an optional part is handled by kind, not by its words.** When Plannotator refuses a message for its checklist, its `supersedes` or its `done` list, the command sends the message again without that part and says so. Today it matches three codes and one prefix.
4. **The skill text stops restating Plannotator.** The inbox skill keeps the policy of a run (one thread per run, where a gate waits, what a round holds) and points at `plannotator inbox --help questions` for the syntax.
5. **One contract test runs against the installed Plannotator.** It sends, reads and checks the shapes the adapter relies on. Run it after a Plannotator update and it says in seconds whether the plugin still fits.

- N1, N2 and N3 stay as they are. N4 is met for everything a message can carry. N5: the code that knows Plannotator shrinks to the adapter.
- The cost: a second change to code that is three days old, and the log may lose two things the storage files give today (reactions, and comments on message text), unless the reply text carries them. That needs a look before the design is fixed.

### D. Let Plannotator be the record

Drop the questions and answers from the log and read them from Plannotator when needed (`plannotator inbox questions list`, `decided list`).

- Rejected: with Plannotator off there is no record at all, and a resume then needs a running Inbox (N1, N2).

### E. Pin and batch (goes with any option)

Name the Plannotator version that the plugin was tested with, let the check script say when the installed one is newer, and run the contract test of option C then. Updates are then taken in a batch when the test is green, in place of a compatibility run for a single release. The hosted platform already pins its Plannotator version (ADR-004).

## How the options meet the needs

| Need | Today | A | B | C | D |
|---|---|---|---|---|---|
| N1 the log keeps questions and answers | yes | yes | weaker | yes | no |
| N2 works with Plannotator off and in `agy` | yes | yes | partly | yes | no |
| N3 few tokens, one form | yes | yes | no | yes | no |
| N4 new features with no plugin change | no | no | yes | yes | yes |
| N5 little code knows Plannotator | no | partly | yes | yes | yes |

## What I would push back on

- **The evidence that maintenance has slowed you down is one run so far, but the pace says more will come.** The compatibility change for 0.29.47 was small. Its cost was six verify passes on the text of findings, which is a cost of the verify loop and not of Plannotator. With a contract change every two days and no notice of a break, the storage files are the link most likely to fail next, and the features you cannot reach are the loss you already pay.
- **A full move to native sends (B) brings back what ADR-002 fixed.** I would not do it without a new measurement.
- **Rewriting code that is three days old has a cost too.** Option C is an evolution of the send command, not a rewrite, and I would cut it so that the reader goes first.

## Features worth their own idea, apart from the plumbing

Each of these could remove plugin code or a manual step. None is part of option C. The catalogue has the details.

| Plannotator feature | What it could replace or improve in the flow |
|---|---|
| `:::plan` (a plan the person starts; its steps become the checklist; the person can switch a decision) | The plan gate and the checklist that `context-send` builds from the slices |
| `approval` of a file | A lighter plan gate for a small change |
| `:::run` | The merge command that the owner runs for a breaking pull request; a check that needs your machine |
| `:::secret` | A secret that a verify step or a test needs |
| `Decided:` lines and `plannotator inbox decided` | The agent's own choices at autonomy `run`, shown where you already look |
| `add_rule` and `plannotator inbox rules` | Standing preferences that today live in the agent's memory files |
| The ship log of `thread_pulls` | The messages of the Ship phase |

## Open questions

1. Is N2 still a need: must every part of a run work with Plannotator off, and in `agy`?
2. May the log lose reactions and comments on message text, if the script interface does not return them?
3. Do you want the plumbing first (option C, one or two changes) and the feature ideas later, or a larger rethink that starts from `:::plan` for the plan gate?

## Proposed next step

Approve option C with E as the direction. The Idea phase then grills it through the four levels of the design and writes the change. The feature ideas of the table above go on a list for later runs.
