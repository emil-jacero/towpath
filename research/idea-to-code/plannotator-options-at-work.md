# How each alternative would work for the agent

Written on 2026-12-21 for the run "Rewrite tooling", after you asked to discuss the alternatives and to see how each would work for the agent. It follows the same four tasks through today's design and through each alternative. Everything marked **real** was run or read today against Plannotator 0.29.49 and the plugin at release 0.17.0. Everything marked **sketch** is not built.

## First, three corrections to what I sent you

I checked three things after my last message. Each one moves the comparison, and one of them I had wrong.

1. **Today's send command already passes a Run button through.** I wrote that the plugin cannot use a form that it does not build. That is wrong for blocks. The command has three words: `ask` builds question cards, `stage` builds the opener of a stage, and `say` sends a text file "byte for byte". So a text file with a `:::run` block (the Run button), a `:::secret` block or a `:::plan` block goes out today through `say`. What does not pass is half of the fields of a message: Plannotator's send takes 16 fields, and our command passes 8. The 8 it drops include `approval` (you sign off a file) and `priority`.
   So you missed these features because **no skill of the plugin names them**, not because the tooling blocks them.
2. **For a question, our command saves the agent no typing.** For the direction question I sent you, I wrote a JSON item of 1,951 bytes. The command turned it into a card of 1,621 bytes. The agent writes every word of the card either way; the command adds only the markup. The saving that the decision record of 2026-12-18 measured comes from the parts that the command derives from the log by itself: the checklist, the diagram of a stage opener and the list of what the level before settled.
3. **Plannotator already keeps a structured copy of every question**, and its documented script interface returns it: the question, its background, each choice with its pros and cons, the recommendation, the state and the answer. Your comments on an attached file come back too (I found all 11 of 11 in one thread), inside the text of your reply. So reading through the script interface loses nothing that I could find.

What follows from the three: the alternatives are closer to each other than my last message said. They agree on how to read. They differ in one thing that matters: **who writes the card of a question, the agent in Plannotator's own syntax, or our command from a JSON item.**

## The alternatives in plain words

| | Who writes the card of a question | How the log of the run learns what was asked and answered |
|---|---|---|
| **Today** | Our command, from a JSON item | Our command writes the question before it sends. A reader of ours opens Plannotator's storage files for the answer. |
| **A. Fix only the reading** | Our command, as today | As today, but the reader asks Plannotator's script interface. |
| **B. The agent writes to Plannotator itself** | The agent, in Plannotator's syntax, guided by Plannotator's own guide | A reader of ours asks the script interface and writes the question and the answer from Plannotator's copy. |
| **C. Keep our send command, make it thin** | Our command for the house form of a question; anything else passes through | Our command records at the send, from what Plannotator says it made. The reader asks the script interface. |

One change to B since my last message: I described its record as a hook that watches each send. Correction 3 makes that needless. The reader can ask Plannotator what a thread holds, so nothing has to watch, and a missed send cannot lose a record.

## Task 1: ask you one question

### Today, A and C (real for today)

The agent writes a JSON file, one object per question:

```json
[{
  "ask": "Where should the retry count live?",
  "background": "Today the upload retries three times and the number is fixed in the code.",
  "kind": "single",
  "scope": "program-design",
  "tests": {"new": "no", "shape": "no", "weight": "no", "fork": "yes"},
  "choice": [
    {"label": "A key in the config file", "pro": "Changes with no release.", "con": "One more key to document.",
     "leads": "I add the key and a migration step."},
    {"label": "Keep it in the code", "pro": "Nothing new to maintain.", "con": "A change needs a release.",
     "leads": "I change nothing here."}
  ],
  "recommended": "A key in the config file",
  "why": "Operators asked for it twice.",
  "stakes": "A config key is a public contract.",
  "stopped": "the design waits for this"
}]
```

Then one command:

```console
$ context-send ask --run <run folder> --file round.json
ask msg_<id> r-3pmmprxbk7jj r-3pmmpryo672n
```

- **What enters the agent's context:** that one line.
- **What the command does:** checks the item (it refuses an item with a missing part before anything is sent), writes the question into the log, builds the card, sends it with the checklist, and notes in the log that it was sent.
- **What the log holds right after:** the whole question, with the level of the design it belongs to.

### B (sketch)

The agent writes the card itself and sends it with the Inbox tool of its session:

```text
send_message(reply_to: <thread>, body:

  :::question
  Where should the retry count live?

  Today the upload retries three times and the number is fixed in the code.

  - [ ] A key in the config file
    Pros: Changes with no release.
    Cons: One more key to document.
  - [ ] Keep it in the code
    Pros: Nothing new to maintain.
    Cons: A change needs a release.

  Recommended: A key in the config file
  Why: Operators asked for it twice.
  Stopped: the design waits for this
  :::
)
```

- **What enters the agent's context:** the answer of the tool: the id of the message and the key of the card.
- **What the plugin does:** nothing at the send.
- **What the log holds right after:** nothing yet. The reader writes the question at its next read, from Plannotator's copy (task 2).
- **What holds the form:** words. The skill says what a question of a run must hold, and Plannotator's guide gives the syntax. No code refuses a card with a missing part before you see it.

### What differs for the agent

The typing is the same size. The difference is what stands behind the agent: under today, A and C a command refuses a badly formed question **before it reaches you**. Under B the reader can only notice it **after** (Plannotator's copy shows a question with no recommendation), and tell the agent to send a better one.

## Task 2: your answer arrives

The first half is the same everywhere: your reply lands in the agent's session as a new turn, with your pick and your note in words. The agent reads it there. The difference is how the log gets it.

### Today (real)

A hook of the plugin runs the reader at each prompt. The reader opens three of Plannotator's storage files (`messages.jsonl`, `questions.jsonl`, `annotations.jsonl`) and turns lines into log records. Plannotator's guide says of those files: "No command says where a file is on disk". This is the link that can break with no word in a release note.

### A, B and C (the call is real; the reader that uses it is a sketch)

The same hook runs the reader, and the reader asks the documented script interface:

```console
$ plannotator inbox call read_thread '{"thread_id": "msg_<id>", "format": "full"}'
```

This is a part of what it answered today for the direction question that you skipped, cut for length:

```json
{"key": "q-37aca0a4", "kind": "single",
 "prompt": "Which direction should the integration with Plannotator take?",
 "context": "The plugin reaches Plannotator through commands of its own: ...",
 "choices": [
   {"label": "Replace only the reader", "recommended": false,
    "pros": ["The smallest change. ..."], "cons": ["A new form of Plannotator still needs new code ..."]},
   {"label": "One adapter that passes every block through", "recommended": true, "pros": ["..."], "cons": ["..."]}],
 "recommendation": "One adapter that passes every block through",
 "stopped": "the Idea phase waits for your direction before it grills the design",
 "state": "sent",
 "answer": {"kind": "single", "selected": [], "skipped": true}}
```

- **Under A and C** the reader takes the answer from this and adds it to the question that the log already holds.
- **Under B** the reader takes the question too. Two things that only our log knows are not in Plannotator's copy: the level of the design a question belongs to, and its place under an earlier decision. The reader can take the level from the stage the run is in. The place under an earlier decision needs a closer look before B is chosen.

For the agent, nothing differs in this task: one command, `context-inbox read`, which the hook has usually run already.

## Task 3: ask you to run a command (the Run button)

The card is the same in every alternative, because only Plannotator knows this form:

````text
:::run
Merge the breaking pull request with its footer
The merge needs your GitHub sign-in, and the footer file keeps the release note right.

```sh
gh pr merge 123 --squash --body-file footer.txt
```
:::
````

You see the command and a Run button. When you press it, the command runs on your computer as you, and the agent gets a reply with the exit code and the last lines of the output.

- **Today and A (real):** the agent writes the card into a text file and runs `context-send say --run <run folder> --file merge.md`. It works. But no skill tells the agent that this card exists or when to use it, so in practice the agent writes the command as plain text and asks you to paste it.
- **B (sketch):** the agent sends the same card with the Inbox tool. Plannotator's guide, which the agent's session already holds, tells it when to use the card.
- **C (sketch):** as today, and the skills of the plugin name the cards worth using (the Run button for the merge of a breaking pull request, a saved secret for a test that needs a key) and point at Plannotator's guide for the syntax.

The message that carries this document holds one such card, sent through today's `say`, so that you can press it and see what comes back.

What stays blocked today is the other half: a field of the message that our command does not pass. To let you sign off one attached file with Approve and Send feedback, the agent must set the field `approval`, and `say` has no way to give it. B has every field at once. C needs one generic way to pass a field through.

## Task 4: Plannotator ships a release that changes something

This is no task of the agent, but it is the cost you asked about. Plannotator published 42 releases in the four weeks to today.

| What changes in Plannotator | Today | A | B | C |
|---|---|---|---|---|
| The storage files (never promised) | The reader breaks or misreads, mid-run | No effect | No effect | No effect |
| A new part of a question card (picture choices, a `Shows:` line, a before and after) | Out of reach until our builder learns it | Out of reach until our builder learns it | Usable at once | Usable through `say`; the house form lacks it until the builder learns it |
| A new kind of card (as the Run button was) | Passes through `say`; no skill names it | The same | Usable at once | Passes through; a skill is updated to name it |
| A new field of a message | Blocked | Blocked | Usable at once | Passes through |
| The words of a refusal | The resend logic misses it (this was the 0.29.47 run) | The same | The agent reads the refusal and acts | One place to fix; the contract test finds it |
| A field in the answer of the script interface | The send command can break (it reads the answer of a send) | The send command and the reader can break | The reader can break | One module can break; the contract test finds it before a run does |

One example of the second row from this week: release 0.17.0 of the plugin gave a question a part that shows a diagram or a snippet, and our builder writes it above the card. Plannotator has its own `Shows:` line for the pictures and files that a question is about. The two do not meet, because the builder writes only the parts it knows. I did not check whether the native line would have served.

## What code stands in each end state

Today's sizes, read from the repo: the send command 991 lines and its card builder 214, with 4,922 lines of tests; the reader 779 lines, with 2,840 lines of tests; the hooks 272 lines.

| Part | A | B | C |
|---|---|---|---|
| The card builder and the `ask` word | stays | **goes** | stays |
| The checklist and the stage opener (derived from the log) | stays | stays, as a small command | stays |
| The resend logic for refusals | stays | goes for messages; stays for the checklist | stays, by kind in place of by words |
| The reader | rewritten on the script interface | rewritten, and also writes questions | rewritten |
| The chat form with Plannotator off | stays, from the same item | **the agent writes it by hand** | stays, from the same item |
| The text of the inbox skill that restates Plannotator's forms | stays | goes; a short text on the house rules stays | shrinks |

I give no line counts for the end states, because none is designed yet.

## Where I stand now

My last message recommended C and gave three reasons: it keeps the log, the token saving and the chat path. The token reason does not hold for questions (correction 2), so I take it back.

What is left is one real trade, and I think it is the thing to discuss:

- **Our builder is the only part that can refuse a badly formed question before you see it.** You have corrected the form of questions many times, and release 0.17.0 added four checks to the builder for exactly that. Under B those checks become words in a skill, with a notice after the fact.
- **Our builder is also the part that keeps Plannotator's question features out of reach** and the largest piece of code that follows Plannotator.

I still lean to C, for the first reason alone. If the form before the send matters less to you than reach and less code, B is the better pick, and it is the bigger cut. A is the first step of both, so it is not lost work under either.

## What I would like to hear from you

1. Does the trade above match how you see it: a guard on the form before the send, against reach and less code?
2. The question card in the message: must a run keep working with Plannotator switched off? B gets cheaper if not. Antigravity, the second agent program that the plugin supports, is no obstacle to B: the agent sends with Plannotator's tools there too, and the reader needs only a shell.
3. Is there a task of the agent that you want to see walked through that is missing here, for example a gate review or the checklist of a build?
