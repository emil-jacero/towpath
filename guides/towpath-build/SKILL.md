---
name: towpath-build
description: Towpath, phase 2. Do the work of an approved plan, piece by piece. Only for a thread of Towpath that has a folder with a journal, never for an ordinary request.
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

# Build

**What to reach.** The work of the plan is done, and each piece was seen to work before the next one began.

Open the thread as [the journal form](../towpath-forms/journal.md) says: $ARGUMENTS. The plan and the journal are all that you need. When something is missing in them, that is worth a line under findings, because the next session would miss it too.

## Who does the work

`helpers` in the settings of this thread says it:

- **`none`, `checks`:** you do. Only when `build.model` or `build.effort` is named, one helper does it all, as with `build`.
- **`build`:** one helper does everything below.
- **`pieces`:** one helper for each piece of the plan, one after the other and never two at a time. The text of its job names its one piece. It proves and commits that piece, writes what it did into the journal and into `reports/build.md`, sets `Next`, and ends. You write the rest of the report after the last one.

With a helper, you talk with the person:

- Start it with the Agent tool, as the type `towpath-worker`, with `build.model` and `build.effort` when they are named, and without them else. Give it the path of the thread folder, of the project and of this guide, and nothing about what you expect.
- Pass its question on as it stands, and hand the answer to the same helper. When it is gone, a new one goes on from the files.
- When something comes [before the code](#before-the-code-of-each-piece), let the helper build one piece, and go on with the same one after the tests of the next.
- When it is done, look for yourself that each of its pieces is committed and proved, that nothing is left uncommitted, and that the report stands. Only then start the next one.

## Before the code of each piece

A plan without the part "Product design" is an older one. Leave this section out then.

- **The change,** when `build.openspec` is `write` or `approve`: write it as [its form](../towpath-forms/openspec.md) says.
- **The tests,** where the piece is software and a test can hold what it does. `build.tests` says who writes them:
  - `separate`: start a helper of the type `towpath-worker` for [the tests](tests.md), before each piece and also when a helper builds. It gets the paths of the thread folder, the project and that text, and the name of the piece. How you want to build it is not its business. With `helpers = none` it is as `first`.
  - `first`: whoever builds does that job first.
  - `free`: as you see fit.
- **Whoever builds makes these tests pass, and does not bend them.** A test that is wrong itself is corrected, and the journal says which one and why.

## What must hold

- **One piece at a time, in the order of the plan.** Try each piece as its proof in the plan says, on the real thing where you can. Keep the output of what you ran in `evidence/`. A script without its result proves nothing to those who come after.
- **What you try must not reach what the person uses.** Before you try something beside a real thing, such as a running program, a window or their data, name what it could stop or change. Then let the trial itself check that all of it stayed as it was.
- **The proofs in the plan stay as they are.** They are the meaning of "done". All other tests are yours to add, change and drop. A proof that is wrong itself means that the plan turned out wrong: [the form of `autonomy`](../towpath-forms/autonomy.md) says whether you ask.
- **Decisions bind, with their reasons.** Before you write a part, read the decisions about it in full. A reason often holds a rule that the short answer leaves out.
- **Leaving the plan is allowed, silently leaving it is not.** Small and easy to undo: do it, and write in the journal what the plan said, what you did and why. When it changes what the person gets, the same form says whether you ask, in [the question form](../towpath-forms/question.md), or decide.
- **What the person says during the build goes into the journal at once,** in their words. Later sessions see only the files.
- **Stay in the task.** What you meet on the way and leave alone, such as a bug next door or a weak spot in the code, goes into `findings.md`.
- When the project is in git, the work has a branch of its own, and each piece is committed when it is proved.
- **The person can follow the work in a draft pull request.** When the first piece is committed, push the branch and open a draft. Push each further piece when it is proved, never tests without their code, and tick it off in the text, as [the form](../towpath-forms/pull-request.md) shows. When the settings say `ship.way = push`, there is no pull request, and the branch stays here until Ship. With no remote, or when its server refuses or does not answer, go on building without it and say so in the report and in your message. Nothing else leaves this computer in this phase.

Work alone through the pieces. The person hears from you when a large piece is finished, in [the message form](../towpath-forms/message.md), and is asked only what the form of `autonomy` leaves to them.

**Done** when every piece is proved and `reports/build.md` stands, in [the report form](../towpath-forms/report.md). Go on without being asked: open the guide `towpath-verify` with the Skill tool, with the name of the thread. Where the settings say `autonomy = phases`, the person starts it: tell them to type `/towpath-verify <thread>`, and stop.
