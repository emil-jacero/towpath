---
name: towpath-idea
description: Towpath, phase 1. Take an idea to a plan that the person approves. Only when the person writes /towpath-idea, also as the first words of a message from the Plannotator Inbox, never for an ordinary request.
argument-hint: "[an idea in your own words, or the name of a thread]"
hooks:
  PreToolUse:
    - matcher: "Bash|Monitor|Agent"
      hooks:
        - type: command
          command: '"SKILLS_FOLDER/towpath-guards/keep-work.sh"'
          timeout: 20
    - matcher: "Bash|Monitor|Agent|mcp__.*merge_pull_request|mcp__.*[Gg]it[Hh]ub.*__(push_files|create_or_update_file|delete_file|create_release)"
      hooks:
        - type: command
          command: '"SKILLS_FOLDER/towpath-guards/leave-to-person.py"'
          timeout: 20
          onFailure: block
---

# Idea

**What to reach.** The person and you mean the same thing: what is wanted, what is not, and how it will be proved. It stands in a plan that a session which was not here can build from.

Do the steps in their order. A fault in the direction is cheap now, and expensive later.

The idea, or the name of a thread: $ARGUMENTS

## 1. Open the thread

| What stands there | You run, in the folder of the project |
| --- | --- |
| The name of a thread that exists | `repo.py settings --thread <name> --phase idea`, and go on at the line `Next` of its journal |
| An idea, and at its end a line `The name that I picked: <name> (folder <folder>)` | `repo.py start --name "<name>" --thread <folder>`. The line is no part of the idea |
| An idea without that line | Open [the name of a thread](new-thread.md) first |

The program is `"SKILLS_FOLDER/towpath-guards/repo.py"`. It makes the folder of the thread, and prints what holds in it. Keep its lines at hand: the steps below say "as the program said" where they count. Open no other form than the ones that it or a step names.

Then write the idea into `journal.md`, below `## Idea`, in the person's own words. When it came as a message of the Plannotator Inbox, write the id of that message into the head: `**Messages:** Plannotator Inbox, msg_…`.

**When the person wants it different in this thread,** such as "do it all by yourself" or "ask me about every detail", open [how far the agent goes](../towpath-forms/autonomy.md).

## 2. Look before you ask

- Read what the project knows already: its README, its decisions, its words, how it is started and tried. Then look at the thing itself. Never ask what a file can answer.
- When the idea claims something, such as a cause or a limit, check it.
- What the plan will rest on and nobody knows, try out now, small. Keep the result in `evidence/`.

**When it is too large for one plan that is read in a few minutes, or several repos each get work of their own,** open [a work with parts](with-parts.md). Most work is one thread, also a small change in two repos.

## 3. Ask, from wide to narrow

Settle each level before the next: a new answer above makes the ones below worthless.

| Level | What must be clear when you leave it |
| --- | --- |
| **Product design** | For whom it is, and what goes wrong for them today. What a normal day with it looks like. What it does, and every way that this can end: what does each person see then? What it leaves out. What must never happen. How anybody will see that it worked |
| **Architecture design** | The parts, and what each may know about the others. What exists already and is used. What is kept, where, and who may change it. What happens when a part fails |
| **Program design** | Each new part as the others see it: names, what goes in and comes out, what it refuses |
| **Order of the work** | Pieces that each give something to look at, the riskiest first, and what proves each one |

Work that is not software has the same levels: the parts of a move are its stages.

1. **Collect the open points of this level.** Who decides each one, the program said.
2. **Write the questions** as [their form](../towpath-forms/question.md) shows, all of one level in one file. One waits for later only when it hangs on another answer.
3. **Below the questions stands a short list** of what you take as settled, a line each, so that they can object.
4. **The first round ends with an open question** (`:::question-text`): what should be so that you did not ask about?
5. **The first message of the thread** also says how far you go by yourself, as the program said.
6. **Send it,** and end your turn:

   ```sh
   "SKILLS_FOLDER/towpath-guards/message.py" questions --thread <name> <text file>
   ```
7. **Write each answer into the journal** in their words, as soon as it comes, and go on.

An answer holds for the case that it was asked about. For another case, ask again. A choice that you meet later, also while you write the plan, is asked in the same way.

**In the journal** each question and each decision is an entry:

```markdown
### 1. Product design: <the question, as it was asked>
**Answer:** <the choice>. "<their words, when they said more>"

### 2. Architecture design: <what was to be decided>
**Decided by the agent:** <the choice>, because <the reason>. Instead of <what else was possible>.
```

One that a later one replaces stays, with `Replaced by <n>` at its end.

**Done asking** when no open point would change the plan if it were answered the other way.

## 4. Write the plan

1. **Write `plan.md`** as [its form](../towpath-forms/plan.md) shows.
2. **Hold it against their words.** Take the idea and every message of theirs from the top. Write each sentence that asks for something into `evidence/their-words.md`, as they wrote it, and behind it the point of the plan that keeps all of it, or `none`:

   ```markdown
   | Their words | Kept by |
   | --- | --- |
   | "Remind me the day before, by mail" | 4, and "How it is used" |
   | "and never on a Sunday" | none |
   ```

   Where it says `none`, or where the plan does less, more or something else than the words say, correct the plan. When you cannot tell what they meant, ask. Your own question is not their answer: what they added to a choice counts over the choice.
3. **Read it as the session that will build from it** and knows nothing else. Two sentences that cannot both be true are the worst thing to leave in it.

## 5. Send it

Write a text of 300 words at most: what they get, what you are least sure of, and the choices of yours that they would notice. Then:

```sh
"SKILLS_FOLDER/towpath-guards/message.py" plan --thread <name> <text file>
```

It adds the plan with Approve. When it refuses, nothing was sent: put right what it says, and run it again. Does the plan wait for their approval, as the program said? Then end your turn.

Only their Approve or their words about this plan are a yes. When they ask for a change, also together with a yes, make it, and send the plan again. Write the yes into the journal.

## 6. End

- [ ] The plan is approved, or was sent where the program said that you do not wait.
- [ ] The journal has each answer and each decision.
- [ ] Its line `**Next:**` says: `Build: the first piece of the plan`.

Then do what the program said about the end.
