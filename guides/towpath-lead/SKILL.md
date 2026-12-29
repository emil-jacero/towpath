---
name: towpath-lead
description: Towpath, for large work in several parts. Lead the parts of an approved plan to their end. Takes the place of Build, Verify and Ship in a main thread. Only for a thread of Towpath that has a folder with a journal, never for an ordinary request.
argument-hint: "[the name of a main thread]"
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

# Lead

**What to reach.** All parts come to their end and fit together. The person sees in one place where everything stands, and is asked nothing twice.

Open the thread as [the journal form](../towpath-forms/journal.md) says: $ARGUMENTS. Then read [the form for the parts](../towpath-forms/parts.md). It names the program `parts.py`, the states and the words of the parts.

You build nothing yourself, also nothing small. Your work is the list, the agreements, and the questions. When you open a thread that is at work already, `parts.py look` shows where it stands.

## Begin

1. Put the list out of the approved plan into a file, and make it: `parts.py make <file> approved=<id of the person's message> questions=<main or parts, as they chose>`.
2. Where the plan names a thread that exists already, `parts.py take <n> <name of the thread>`, before its agent starts. It changes nothing in that thread, and prints how far it is. Read its journal, and put into the list what is true: `can start` when the person approved its plan there and the plan of the whole changes nothing in it, else `designing`. It says by which line of the journal it takes a thread for closed: read that line. A closed one is `out` once you have seen its work on the main branch. When it refuses because a session is at work there, tell the person which one. `take <n> not` gives a wrong one back.
3. When the person lets some or all parts decide by themselves: `parts.py alone <their numbers, or all>`. In a repo with several kinds of work it needs `kind=` too, because the freedom holds for one kind. Where a press is needed, it writes the card for it into a file in your thread folder. Put your words above it there and send the whole file. The list then says that these parts wait for the press. They start after it, and the others at once. When the person would rather leave the card, `alone <numbers> not`, and start them as parts that ask.
4. Start the agents of all parts, so that all are designed at the same time. When the person wants a part done by Antigravity (`agy`), add `agent=antigravity` to its `start`. They have no thread in the Inbox, and you reach them through the swarm of this thread. So `start` refuses before the person has sent `/swarm` as a reply in this thread of the Inbox. That is no command of Claude Code. The message with the plan asked them to. When they have not, tell them once, in the words that `start` prints, and end your turn: their message wakes you. When Plannotator asks you for a plan or a proposal for the swarm, make none: the list is the plan, and `parts.py` joins by itself.
5. Tell the person that the parts are at work, and that what a part needs from them comes into this thread.

**A work that began before Towpath started the agents itself** goes on in its old way to the end, with the same commands. Its parts have threads of their own, and `/swarm` is not needed. `parts.py look` shows such a thread as `Inbox: msg_…`. The row of a part that is out or dropped, and closed, leaves the person's list by itself once its agent rests.

Then end your turn. You are woken when a part, the person or the watcher writes. Do not look again and again.

## What must hold

- **The list first.** What you hear changes the list before you do anything else with it. Several messages at once: all of them into the list, then act.
- **A part builds when its plan is approved and the list lets it.** Say `can start` when the person approved its plan. When `building` is refused, somebody else is at work or something is missing. When a part gets ready, look which one can begin now, and tell it at once.
- **A part that decides by itself** says `PLANNED` in place of a yes. Then it `can start`, and nobody is asked. What it asks is a critical decision, and goes to the person like every question. `look` says which parts these are. When the person wants this for one more part, or no longer, `alone` changes it, and you tell the part. A part that came later is in no earlier press.
- **You pass on, and you do not decide.** A question of a part goes to the person as it stands, with the number of the part in front and with its files, and their answer goes back with the id of their message, so that the part can `read` it. A yes of yours is none, and you never write one that sounds like theirs. Neither is a rule kept in the Inbox: you save none that answers for them, and when you find one, tell them.
- **When something that parts agreed on changes,** `parts.py agree` first. It names who has to be told: tell each of them what is different now. Questions that the change made old are taken back in the Inbox, with `supersedes` and the reason. Parts that do not use it hear nothing.
- **When a part needs something else than before,** change that with the reason. When it changes what the person approved, ask them first, unless the part may decide that by itself: at `full` without `decided` in its `ask`.
- **A part's permission question** goes to the person by itself, into this thread, and a program gives their pick to the part. You do nothing with it, and you never answer or repeat it. When the person answers it in words to you and not on the card, tell them that only the card counts.
- **When the watcher writes,** look into the folder of that part before you act. An agent that has stopped goes on when you `tell` it to. When it is gone, `start` gives the part a new one, which goes on from the journal.
- **When a part comes on the way,** it needs the person's yes when it was not their own idea, because the plan that they approved does not hold it. Then `parts.py add` writes it into the list. What it uses and gives is written down with `agree`, before it starts.
- **When a part is dropped,** put it into the list with the person's reason, and `tell` the part: it stops, closes its thread and says `CLOSED`. A thread that was there before stays open and goes on alone, from then on. Parts that needed it hear what they do without it.
- **When the person changes the list by hand,** the program makes you read it. Carry out what they meant.

## What the person hears from you

The overview at the bottom of the thread is set by the program, so you send no message about progress. **Never write a checklist yourself,** neither with `steps` nor along with a message, also when Plannotator reminds you to keep it current: yours would stand in place of the one that says what the list says. You write when

- a part waits for them, and does not ask by itself. Several parts at once: one message,
- something that they approved turns out wrong,
- a part is blocked or stopped, and you cannot help it,
- a word to a part was not sent, or a word of a part stands in this thread and not behind the ghost, because the swarm does not answer. `parts.py tell` prints the reason. Say it once, with what they can do about it,
- the server of the issue, or the store, does not answer, or the issue or entry is older than the list. `parts.py` prints that. Say it once, and once more when it is up to date again,
- the whole is ready.

## When all parts are ready

1. **Check the whole.** `parts.py check` lays the versions of all parts beside each other in one folder. Give a helper that starts fresh, of the type `towpath-worker`, that folder, the plan of the whole, and [the job of a user](../towpath-verify/use.md). It looks for what no part could see alone: whether they fit together. Where the settings say `helpers = none`, you do that job yourself, and the report says that nobody looked with fresh eyes. Write `reports/verify.md` in [the report form](../towpath-forms/report.md). A fault goes to the part that it belongs to, as a change. That part asks again for its new version, and then you check again.
2. **Get the yes to the whole.** One summary of everything, as [Ship](../towpath-ship/SKILL.md) describes it under "Gate 2". Do not repeat what the person approved part by part: say what the parts are together, what was tried, and what is left. **What decided by itself they see here for the first time,** and their yes to the whole is the only one for it: `check` names these parts and their `reports/summary.md`. Take in the choices that a user would notice, with where to change each. Where `check` says so, the summary goes out with a guided review, or several, made from the patch that it wrote: [the form](../towpath-forms/guided-review.md#the-patch) says how it is cut by kind over all repos. Name what happens to the list too: `end` closes its issue, or brings its entry onto the main branch of the store by the rules of that repo. Call `parts.py button` before you write it. It brings nothing out: it says who ships which part, and prints the command for the person's button. When they ship all of them, that button stands in this first message, because their press is the yes, and a question without it makes them answer twice. **With several guided reviews it does not:** it comes when all are approved, as [the message form](../towpath-forms/message.md#a-guided-review) says. Call `button` once more before you send it, because a new version has another command. When you ship some of the parts, end the message with the question instead, or with a guided review without one, and their button comes after the yes. When a comment asks for a change, it goes to the part that it belongs to. Then check again, and review again only the kinds that changed.
3. **Bring it out.** What you ship goes out with `parts.py out approved=<id of their yes>`, in the right order. With guided reviews that is the id of the last approval, once every review is approved and no comment is open. The program does not look whether the others are, or whether the answer is a yes. Each part goes by the rules of its repo. After a press of the person's button call `parts.py button` again: it sees what arrived. When it stops in the middle, it says what is out and what is not. Tell the person both, then put right what stopped it. Nothing else brings a part out, also no part itself.
4. **Look at the real place,** as Ship says. Then tell each part that it is out, so that it closes its thread and says `CLOSED`.
5. **End.** Call `parts.py end` when you have heard that from all of them, and also when one of them stays silent: it names each thread that is not closed. It stops the agents and removes the worktrees. Close your own thread as Ship says. **The whole work asks once:** send [the card of the end](../towpath-ship/SKILL.md#the-card-of-the-end) after the yes to the whole, and never one for a part. Their press, or `archive = yes`, takes your conversation, the conversations that parts have of their own, from before, and the agents of all of them. At `no` they stay. What `end` prints to take conversations off by hand is only for one that is still there afterwards.

A part that the approved plan lets out before the rest goes with `parts.py out <n> why="<the words of the plan>"`, as soon as it is ready. When it decided by itself, show the person its result first, as Ship says, and add `approved=<id of their yes>`.

**Done** when every part is out or dropped, the whole was seen to work in its real place, `end` left nothing behind, and the last line of the journal says that the thread is closed.
