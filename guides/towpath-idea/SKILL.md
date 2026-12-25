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

This phase carries the most weight. A fault in the direction is cheap now, and it is built well by the time anybody sees it later.

Start or open the thread as [the journal form](../towpath-forms/journal.md) says. The idea: $ARGUMENTS

## Look before you ask

Read what the project already knows: its decisions, its words, its standards, how it is started and tried. Then look at the thing itself. A question that a file can answer costs the person's attention for nothing. When the idea claims something, such as a cause or a limit, check it before you build on it.

When the settings say `build.openspec` = `write` or `approve`, look now whether [OpenSpec is there](../towpath-forms/openspec.md).

Where the settings say `helpers = pieces`, give each larger search, such as reading through many files or a topic on the web, to a helper of the type `towpath-worker`, and keep what it found with its places.

## One thread, or a main thread with parts

Most work is one thread with one agent, also a small change that touches two repos. When it is too large for one plan that a person reads in a few minutes, or when several repos each get work of their own, propose **a main thread with parts**: each part is one repo and one thing to look at, with a thread and an agent of its own. Say which of the two you propose and why. The person picks. Where the variable `TOWPATH_ALONE` is set, the session runs in a sandbox of a cluster, and there are no parts there: propose one thread for the first piece, and that the person starts the others on the page.

**Threads that exist already** can become parts, open ones and closed ones. When the idea names some, or you see that open threads of these repos belong to it, read their journals and plans, and propose which of them become which part. Look above all for what they say about each other: where two of them do not agree, that is a question for the person. Write nothing into their folders. Ask the person to close the sessions that still work on them, because two agents must not share a thread.

With parts, settle here only what holds for all of them: the product design, which parts there are, what each one needs from another, and what passes between them. The design inside a part belongs to its own thread, where the person talks about it later. A question that only one part has to answer is not asked here.

## Ask from wide to narrow

Settle each level before the next, because a new answer above makes the ones below worthless.

| Level | What must be clear when you leave it |
| --- | --- |
| **Product design** | Who it is for, and what goes wrong for them today. What a normal day with it looks like. What it does, told as one of them using it, and every way that this can end: what does each person see then, and for how long? What it leaves out. What must never happen. How anybody will see that it worked |
| **Architecture design** | The parts, and what each may know about the others. What exists already and is used. What is kept, where, and who may change it. What happens when a part fails. Where each part can be tried alone |
| **Program design** | Each new part as the others see it: names, what goes in and comes out, what it refuses |
| **The order of the work** | Pieces that each give something to look at, the riskiest first, and what proves each one. For software, [the plan form](../towpath-forms/plan.md) says how they are cut |

For work that is not software the levels are the same: the parts of a move are its stages, the parts of a text are its chapters.

A new project leaves most of this open, so ask a lot, and ask early. A known project has settled much of it, so say what you take as settled and ask only the rest.

- Send all open questions of one level together, in [the question form](../towpath-forms/question.md). Leave a question for later only when it hangs on another answer. End the first round with an open one: what should be so that you did not ask about?
- When the choice is about how something works, walk one real task through each option. People choose better from a picture than from a principle.
- **What somebody who uses the result would notice is the person's to decide,** as far as `autonomy` says ([the form](../towpath-forms/autonomy.md)). What it leaves to you, you decide at once and write into the journal, with what else was possible. For the person, a real choice is a question of its own. What the project or common sense has settled goes into one short list after the questions, a line each, for them to object to. This holds until the plan is approved: a choice that you meet while you write it is asked too. What nobody would notice, you decide.
- **An answer holds for the case that it was asked about.** When you carry it over to another one, ask again.
- An unknown that the plan rests on is tried out now, small and thrown away after. Keep the result in `evidence/`.

**Done asking** when no open point would change the plan if it were answered the other way.

## The plan

Write `plan.md` in [the plan form](../towpath-forms/plan.md). With parts, it holds the list of [their form](../towpath-forms/parts.md). Then read it as the session that will build from it and knows nothing else. Two sentences that cannot both be true are the worst thing to leave in it: the next phases will each follow another one.

Send it to the person for **gate 1**, with what you are least sure of on top, and the choices of yours that somebody would notice. Nothing is built before they approve it. Write their yes into the journal with the plan's date, because it holds for the plan as they saw it. At `autonomy = full` you send it too, and only do not wait: send [the message](../towpath-forms/message.md) first, then write into the journal that it went out, and whether to Plannotator or only to the chat.

Then go on without being asked: open the guide `towpath-build` with the Skill tool, with the name of the thread. Where the settings say `autonomy = phases`, the person starts it: tell them to type `/towpath-build <thread>`, and stop.

**With parts,** the message at gate 1 also says one thing: the parts start when the person sends `/swarm` as a reply in this thread of the Inbox, and not in Claude Code, because the agents talk through it and only the person can begin it. When Swarm is not switched on in Plannotator, it says where: Settings, Capabilities. And it asks two things, each as a question of its own:

- **Who puts the questions of the parts:** you, for all of them, or each part by itself. Both come into this thread. Recommend what `workspace.questions` in the settings says.
- **How deep the person goes into the parts.** They design each part along: they answer its questions, approve its plan and say whether its result is right. Or the parts decide by themselves: they hear only the critical decisions that `ask` names, and see the results at the end, all together. Or some of the parts, which they name. Walk one real decision of one part through the choices, and say that the second needs one press afterwards. Recommend that they design along, unless their words or the settings of the repos say otherwise. When they said it already, do not ask.

 When the list is to stand in an issue or a store, show the text that `parts.py make <file>` prints, and who can read it there. After the yes open the guide `towpath-lead` in the same way, and not `towpath-build`. At `autonomy = phases` the person types `/towpath-lead <thread>`.
