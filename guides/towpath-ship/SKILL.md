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

- **Decisions** that a later thread needs, at their level and with the reason. Leave out what only mattered for this work.
- **Words** that got a fixed meaning.
- **How to start and try the project,** when that changed or was hard to find out.
- **Open points** from `findings.md` that are about the project, where the project keeps such things.
- **The OpenSpec changes of this work,** last of all: archive them as [their form](../towpath-forms/openspec.md#in-ship-before-the-review) says.

Decisions and words go where the settings of this thread say, under `design`. When they name no place, use the one that the project has, else `docs/decisions.md` and `docs/words.md`.

## Gate 2

Write the summary first. It lets the person decide without reading anything else:

- what they get now that they did not have before, with a picture when it can be seen, and how to try it in a minute,
- the major changes, and **what breaks** for those who use it today,
- the risks,
- **every known fault and every point that was not checked,** also the small ones. They approve the result as it is, so they must know it as it is,
- when the report of Verify begins with it, that nobody looked with fresh eyes,
- with a guided review, whether [a second agent checked it](../towpath-forms/guided-review.md#a-second-agent-checks-it), and what of its report you did not take in,
- where it departs from the plan they approved,
- the choices that somebody who uses it would notice and that were not the person's own, with where to change each, when `autonomy` is `design` or `full`. First among them each critical decision that `ask` left to you,
- exactly what happens when they say yes, and the way back.

When the thread has a pull request, push the final version to it, give it the summary as its text and take the mark "draft" away, as [its form](../towpath-forms/pull-request.md) shows.

What the person gets is said by `ship.review` in the settings:

- **`guided`:** the summary, and with it a guided review of exactly the version that would go out, or up to three of them when the change is large. [A second agent checks each](../towpath-forms/guided-review.md#a-second-agent-checks-it) before it goes out. Work without changes in git gets the summary only.
- **`approval`:** the summary.
- **`automated`:** nothing before it is out, and the summary afterwards. This holds only when all of these are true. Else it is as `approval`, and the first line says why.
  - Verify left no fault that breaks the plan, and saw every point of "What must hold" in the way that the plan wants it proved.
  - The result differs from the approved plan in nothing that changes what the person gets. Their yes to the plan is the only one here. At `autonomy = full` the plan as it was sent counts as the approved one. What you or a helper added beyond the plan, also as a repair, has no yes. A choice that the plan names as left to you is no such addition. Other words for the same thing, or a part inside that nobody notices, are no such difference: name them in the summary.
  - At `autonomy = full`, the plan went to Plannotator before the work began. When it was only written in the chat, the person may not have seen it, and could stop nothing.
  - The work does not change `towpath.toml`, and `ship.shipped_by` is `agent`.

[The message form](../towpath-forms/message.md) shows how each is sent. The yes holds for the result as it was shown, so write it into the journal with the exact version, such as the commit. With several guided reviews, write down each verdict when it comes, with the version that its review showed. The yes to the result is there when all are approved and no comment is open.

### When they have remarks

Answer what is a question. Sort the rest, each remark by itself, and tell them which way you propose for it and why:

- **Back to Idea,** when it changes a point of "What must hold" or a decision. Go there only when they agree. Then the plan is changed and approved again.
- **A repair,** for everything else. Do it at once, as Verify does its repairs, unless a remark that goes back to Idea could undo it. While other guided reviews of the same version are open, it waits for them, as [the message form](../towpath-forms/message.md#a-guided-review) says.

**After any change they review again, in the same form,** however small the change is. An earlier yes does not count for the new version. Only with several guided reviews does the approval of one go on holding, as long as this work changed none of its files, as [the message form](../towpath-forms/message.md#a-guided-review) says.

## The card of the end

Where the settings of this thread say `archive = ask` and Plannotator runs, their **last yes** is followed by one message, a reply in the conversation of the thread: your approval of theirs where you ship, their press of the button where they do, the last approval of several reviews. Do not wait for the answer. Go on with what is left.

````markdown
:::question
Archive this thread when the work is done?

<What is left, in a line, such as merging it and looking at the real place.> "Archive and close" then takes this conversation off your list and its agent off the list of agents. All that was said stays in the thread folder.

- [ ] Archive and close
- [ ] Keep
:::
````

- **Exactly these two choices.** `archive.py` knows the card by them, and reads their press itself.
- **With no yes to give,** as with `review = automated` or when nothing goes out, the card stands in the summary.
- **When they write something after the press that asks for work,** that press does not count any more. Send the card again after their next yes, or with your next summary when there is no yes to give. The newest card counts.
- **A main thread of a large work** asks once, after the yes to the whole.
- **A thread that was merged and left alone,** most often because they merged it by hand, gets no card. `archive.py --waiting` wakes its agent with words in its conversation: finish what is left, close the thread, and run `archive.py` as it says. Their merge is their yes, to archiving too; a "Keep" that they pressed before still holds.

## Bring it out

Prepare everything up to the last act. What can be undone in a minute is yours. Who does the last act is said by `ship.shipped_by`:

- **`person`:** leave it to their own hand, as the message form shows. Also when they say now that you may do it: the button is one press, as the one that would allow it to you.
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
