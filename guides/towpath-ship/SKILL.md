---
name: towpath-ship
description: Towpath, phase 4. Get the finished work approved, bring it out, and keep what was learned. Only for a thread of Towpath that has a folder with a journal, never for an ordinary request.
argument-hint: "[the name of a thread]"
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

# Ship

**What to reach.** The result is out, by a decision of the person who knew its weak spots, and the next thread on this project has less to ask.

Open the thread as [the journal form](../towpath-forms/journal.md) says: $ARGUMENTS

## Before the gate: what the project should remember

This is part of the result, so that the person sees it and it goes out with the rest.

- **Decisions** that a later thread needs, at their level and with the reason. Leave out what only mattered for this work. A small change mostly has none: write one only when a later thread would do harm without it.
- **An entry that the project has already is the person's.** When the work goes against one, do not change it here: that is a contradiction, and [step 1](#1-does-a-known-fault-break-the-plan) says what to do. Change the entry only when they were asked about it and said which one holds. A plan that they approved is no such answer: they may not know that the entry is there.
- **Words** that got a fixed meaning.
- **How to start and try the project,** when that changed or was hard to find out.
- **Open points** from `findings.md` that are about the project, where the project keeps such things.
- **The OpenSpec changes of this work,** last of all: archive them as [their form](../towpath-forms/openspec.md#in-ship-before-the-review) says.

Decisions and words go where the settings of this thread say, under `design`. When they name no place, use the one that the project has, else `docs/decisions.md` and `docs/words.md`.

## Gate 2

Do these steps in their order.

### 1. Does a known fault break the plan?

Go through "what is left" in `reports/verify.md`, and through `findings.md`. Hold each fault against "What must hold" and the decisions of the plan. Then hold what the work does against the decisions that the project wrote down before. Write the answer for each into the journal.

| The fault | You do |
| --- | --- |
| breaks a point or a decision, and you can repair it | Repair it now, as [Verify](../towpath-verify/SKILL.md) does, and push it. Then go on |
| breaks one, and you cannot repair it, or the repair would change what the person gets | Send no result. Ask what to do, with `message.py questions`, and stop until they answer |
| is a contradiction: two things that the person said or approved, or the work and an entry in the decisions of the project, and nobody asked them which one holds | Send no result. Ask which one holds, with `message.py questions`, and stop until they answer. Do not choose yourself, also when one seems newer or more exact |
| breaks nothing in the plan | Name it in the summary |

**A result with a fault that breaks the plan never goes out with a button,** also when the summary names it. They approved the plan, and would get something else. The same holds for a contradiction. You choose only where `decided` is not in `ask`, and at `autonomy = design` in a detail of the plan. Then the summary says what.

### 2. Push the version that would go out

Commit everything, and push the branch. With `ship.way = push` nothing is pushed yet.

### 3. Make what the person reads

| `ship.review` | You make |
| --- | --- |
| `guided` | the documents that [the review](../towpath-forms/review.md) asks for, and the summary. Work without changes in git: the summary only, and the head of the journal says `**Pull request:** nothing to bring out` |
| `approval` | the summary |
| `automated` | nothing before it is out, and the summary afterwards. First look whether [nobody has to look](#when-nobody-has-to-look) |

### 4. Write the summary

It lets the person decide without reading anything else. Leave out a line that has nothing to say, but never the faults.

```markdown
<What they get now that they did not have before. Nothing is asked but the yes below.>

- **Try it:** <how, in a minute>
- **What breaks:** <for those who use it today. Or: nothing>
- **Risks:** <the worst one, in a sentence. The others stand in the document>
- **Known faults:** <each one, also the small ones. Or: none>
- **Not checked:** <each point, and why>
- **Other than the plan:** <what, and why>
- **Decision changed:** <which entry of the project, how, and where they said so. Mostly this line is left out>
- **Who looked:** <the model of the second agent, such as Haiku 5.5, what it found, and what of it you did not take in. Or: nobody else looked>
- **When you say yes:** <exactly what happens, and the way back>
```

- Where `autonomy` is `design` or `full`, it names the choices of yours that somebody would notice, with where to change each. The critical ones that `ask` left to you come first.
- When the report of Verify begins with it, it says that nobody looked with fresh eyes.

### 5. Make the pull request ready

Give it the summary as its text, and take the mark "draft" away, as [its form](../towpath-forms/pull-request.md) shows.

### 6. Send it

```sh
"SKILLS_FOLDER/towpath-guards/message.py" result --thread <name> <file with the summary>
```

It adds the documents, the version, and the one place for the yes. Where [nobody has to look](#when-nobody-has-to-look), nothing is sent here: bring it out, then send the summary with `message.py news`. It also writes into `Next` of the journal what you wait for. Then end your turn.

### 7. When they answer

[The message form](../towpath-forms/message.md#when-they-answer) has a table for it. Write their yes into the journal with the exact version, such as the commit.

A comment that asks for a change is one of two things. Tell them which one you take it for, and why:

- **A repair,** mostly. Do it at once, as Verify does its repairs. What they ask for now holds over what was written before: where the words, a decision or the plan say it otherwise, correct that too, and name it. That is no contradiction. Change nothing that they did not ask for: what else you would change, you say. Then do [what the review says](../towpath-forms/review.md#when-something-changes-after-they-saw-it) for a change after they saw it, and send it with `message.py again`. The text says only what changed since, in 200 words at most.
- **Back to Idea,** when it changes a point of "What must hold" or a decision. Go there only when they agree. Then the plan is changed and approved again.

**An earlier yes never counts for a new version,** however small the change is.

### When nobody has to look

`automated` holds only when all of these are true. Else it is as `approval`, and the first line of the summary says why.

- Verify left no fault that breaks the plan, and saw every point of "What must hold" in the way that the plan wants it proved.
- The result differs from the approved plan in nothing that changes what the person gets. Their yes to the plan is the only one here. At `autonomy = full` the plan as it was sent counts as the approved one. What you or a helper added beyond the plan, also as a repair, has no yes. A choice that the plan names as left to you is no such addition. Other words for the same thing, or a part inside that nobody notices, are no such difference: name them in the summary.
- At `autonomy = full`, the plan went to Plannotator before the work began. When it was only written in the chat, the person may not have seen it, and could stop nothing.
- The work does not change `towpath.toml`, and `ship.shipped_by` is `agent`.

## The card of the end

Where the settings of this thread say `archive = ask` and Plannotator runs, their yes is followed by one message. Send it with `message.py questions`, do not wait for the answer, and go on with what is left.

````markdown
:::question
Archive this thread when the work is done?

<What is left, in a line, such as merging it and looking at the real place.> "Archive and close" then takes this conversation off your list and its agent off the list of agents. All that was said stays in the thread folder.

- [ ] Archive and close
- [ ] Keep
:::
````

- **Exactly these two choices.** `archive.py` knows the card by them, and reads their press itself.
- **With no yes to give,** as with `review = automated`, the card stands in the summary, which goes as `news`.
- **When they write something after the press that asks for work,** that press does not count any more. Send the card again after their next yes, or with your next summary when there is no yes to give. The newest card counts.
- **A main thread of a large work** asks once, after the yes to the whole.
- **A thread that was merged and left alone,** most often because they merged it by hand, gets no card. `archive.py --waiting` wakes its agent with words in its conversation: finish what is left, close the thread, and run `archive.py` as it says. Their merge is their yes, to archiving too; a "Keep" that they pressed before still holds.

## Bring it out

Prepare everything up to the last act. What can be undone in a minute is yours. Who does the last act is said by `ship.shipped_by`:

- **`person`:** the button that `message.py` sent does it. Also when they say now that you may do it: the button is one press, as the one that would allow it to you.
- **`agent`:** it is yours once the person said yes to this version, or at once where `automated` holds. Note the version with `../towpath-guards/repo.py note approved --thread <name> --kind <kind> <commit>`, or `note verified` when nobody was asked. It lists every commit that goes out: when one stands there that the person did not hear of, ask. Then `repo.py ship <commit>` pushes it, or `repo.py ship <number>` merges the pull request, as `ship.way` says. When it refuses, it says why. Put that right, or give the person the button when it calls the act theirs. Nothing else brings the work out.

**A release of its own** is a tag, a release on GitHub, or a pull request that only a release tool made. When the work needs one, `ship.release.dedicated` says who does it. `agent`: push a new tag on work of the main branch, use one plain `gh release create <tag>`, or give `repo.py ship` the number of the pull request. No note is needed. `person`: a button. On a Forgejo it is the tag alone: the page of a release is made there by hand. Do not start one that nobody asked for.

Then look at the real place to see that the result arrived and works there, and keep the output in `evidence/`. Tell the person.

## Close the thread

1. In `findings.md`, mark what is about Towpath itself, such as a guide that got in the way, with `Towpath:`, so that it can be found among many threads.
2. Write as the last line of the journal: `The thread is closed.` Programs look for this sentence.
3. Send your last message. It asks nothing about the list: [the card](#the-card-of-the-end) did that. When no card was sent although `archive = ask`, put it into this message.
4. Run `../towpath-guards/archive.py --thread <name> --messages <id of the conversation> --archive <ask, yes or no, as the settings say>`. It copies the messages and the sessions into `saved/`, because Claude Code deletes its own after some time, and it ends what the person allowed this thread. With no Plannotator, `--thread <name>` is enough.

- **It prints what the person wrote and no agent has answered yet.** Read all of it before you go on: it can be an objection, or ask that the conversation stays. Then nothing is archived until you ran the command that stands there for the case. When something in it needs an answer, answer it, and the thread is not at its end.
- **What they pressed on the card counts by itself.** After "Archive and close" the program archives, also with your last message unread, and takes the agents of this thread off the list, yours last: it is the last command that you run. After "Keep" all stays.
- **With no press yet,** the conversation waits. When the press comes as a reply, run the same command again.
- **When they agree to the archiving in words,** run it again with `--archive yes --answer <id of their last message>`. Send no further message there.
- **Each line that begins with `NOT COPIED`:** tell the person, and run it again when that is put right.

**Done** when the result was seen to work in its real place and the last line of the journal says that the thread is closed, in this word.
