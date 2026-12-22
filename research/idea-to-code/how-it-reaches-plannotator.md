# How the plugin reaches Plannotator today

Read on 2026-12-21 at commit `f4d834b2` of idea-to-code (release 0.17.0), against Plannotator 0.29.49. Each row names where the fact was read.

## The links

| # | Link | What the plugin does | What it rests on in Plannotator | Documented there? | Source in the repo |
|---|---|---|---|---|---|
| 1 | Send | `context-send ask`, `stage`, `say` build a message and run `plannotator inbox call --session <id> send_message -` | The script command, the fields of `send_message`, the JSON of its answer (message id, the cards with their keys) | Yes: "Scripting the Inbox" | `skills/context/context-send.py:587` |
| 2 | Checklist | `context-send` builds the checklist from the log and `tasks.md`, folds it to twelve steps, sends it with each message and alone with `inbox call steps` | The `steps` field and action, the limit of 12 steps and 80 characters, the capability `checklist` | Yes | `skills/context/context-send.py:449`, `:633` |
| 3 | Refusals | `context-send` sends again when the answer is `validation_error`, `invalid_arguments` with the prefix `steps:`, or `invalid_supersedes` | The code and the words of three refusals | Partly: the codes are named, the words are not promised | `skills/context/context-send.py:576` |
| 4 | Block text | `context_cards.py` writes `:::question` and `:::question-multi` blocks with `Pros:`, `Cons:`, `Recommended:`, `Why:`, `Stakes:`, `Stopped:`, `Holds up:`, `Replaces:`; `context-send` writes a Mermaid diagram for a stage opener | The block syntax of the Inbox | Yes | `skills/context/context_cards.py:63`, `:164` |
| 5 | Read | `context-inbox read` opens `messages.jsonl`, `questions.jsonl` and `annotations.jsonl` under `<data folder>/inbox/projects/<project>/` and turns lines into log records | The storage files: their place, the line envelope (`v`, `seq`, `kind`, `id`, `record`) and fields such as `sent_reply_id`, `answer`, `ack.settled_seq`, `sent_sha256` | No. The guide says "No command says where a file is on disk" | `skills/context/context-inbox.py:119`, `:157`, `:225` |
| 6 | Wake-up | The hook `context-capture` reads the first line of a reply, `Plannotator Inbox: <subject> (<reply id>)` | The words of the wake-up message | Named in the tool text, not promised | `skills/context/context-capture.py:43` |
| 7 | Session tool | The session sends three things itself: the first message of a thread, the review of a gate (`get_guide_brief`, `submit_guide`), every send of the debt skill | The Inbox tool of the harness | Yes | `skills/inbox/SKILL.md` |
| 8 | Skill text | The inbox skill restates the question form, the action item of a gate, the thread name, the Board card, the checklist | Plannotator's own guide says the same things, in its own words, and changes them with each release | Yes, as its guide | `skills/inbox/SKILL.md`, `openspec/specs/plannotator-inbox/spec.md` |
| 9 | Switch | `global.plannotator` in `i2c.yaml`; every link has a second path for `off` | Nothing | n/a | `skills/context/context_key.py` |

## The size

| Part | Lines of code | Lines of tests | Requirements in its spec |
|---|---|---|---|
| `context-send.py` with `context_cards.py` | 991 + 214 | 4,922 | 28 |
| `context-inbox.py` | 779 | 2,840 | 25 |
| `context-capture.py` (hooks) | 272 | 1,155 | (spec `context-capture`) |
| The inbox skill | 1 file | none | 30 |

325 fixture files stand under `maintainer/fixtures/context/`.

## The history

- `context-inbox.py` arrived on 2026-12-18 (`e200ec71`), `context-send.py` on 2026-12-19 (`24a98759`). ADR-002, which chose the send command, is dated 2026-12-18.
- One compatibility change so far: `94774271` of 2026-12-21, two resend paths for refusals that Plannotator gives from 0.29.38 on. Its run took six verify passes and five fix rounds (the cost was in the verify loop, not in the code).

## What the script interface gives in place of link 5

`plannotator inbox call read_thread '{"thread_id": "...", "format": "full", "after": <cursor>}'`, run on 2026-12-21, answers one JSON value. A message holds `questions`, and a question holds `key`, `prompt`, `choices`, `state`, `answer` (`kind`, `selected`), `sent_reply_id`, `picked_by`, `superseded_by`. A message also holds `attachments` (with `sent_sha256`), `review_verdict`, `guide_reviewed`, `idempotency_key` and `supersedes`. The answer carries a `cursor` for the next read. Not seen in that answer: the annotation lines (comments on message text) and the reactions, which link 5 reads from `annotations.jsonl` and from the `ack` of a message.

## What the plugin does not use

No skill and no command of the plugin uses: `:::run`, `:::secret`, `:::plan`, `:::question-text`, the `approval` of a file, picture choices, `Shows:`, `Prototype:`, `Details:`, the `Decided:` line and `plannotator inbox decided`, `add_rule` and `plannotator inbox rules`, `answered_in_reply`, `search`, `resolve_message`, `snooze_thread`, `key` and `archive` of attachments, `priority`.
