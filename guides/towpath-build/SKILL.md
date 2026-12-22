---
name: towpath-build
description: Towpath, phase 2. Do the work of an approved plan, piece by piece.
argument-hint: "[the name of a thread]"
disable-model-invocation: true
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

## What must hold

- **One piece at a time, in the order of the plan.** Try each piece as its proof in the plan says, on the real thing where you can. Keep the output of what you ran in `evidence/`. A script without its result proves nothing to those who come after.
- **What you try must not reach what the person uses.** Before you try something beside a real thing, such as a running program, a window or their data, name what it could stop or change. Then let the trial itself check that all of it stayed as it was.
- **The proofs in the plan stay as they are.** The person approved them as the meaning of "done". All other tests are yours to add, change and drop. When a proof itself is wrong, ask.
- **Decisions bind, with their reasons.** Before you write a part, read the decisions about it in full. A reason often holds a rule that the short answer leaves out.
- **Leaving the plan is allowed, silently leaving it is not.** Small and easy to undo: do it, and write in the journal what the plan said, what you did and why. When it changes what the person gets, stop and ask, in [the question form](../towpath-forms/question.md).
- **What the person says during the build goes into the journal at once,** in their words. Later sessions see only the files.
- **Stay in the task.** What you meet on the way and leave alone, such as a bug next door or a weak spot in the code, goes into `findings.md`.
- When the project is in git, the work has a branch of its own, and each piece is committed when it is proved.
- **The person can follow the work in a draft pull request.** When the first piece is committed, push the branch and open a draft. Push each further piece when it is proved, and tick it off in the text, as [the form](../towpath-forms/pull-request.md) shows. When the settings say `ship.way = push`, there is no pull request, and the branch stays here until Ship. With no remote, or when its server refuses or does not answer, go on building without it and say so in the report and in your message. Nothing else leaves this computer in this phase.

Work alone through the pieces. The person hears from you when a large piece is finished, in [the message form](../towpath-forms/message.md), and is asked only when the plan turns out wrong.

**Done** when every piece is proved and `reports/build.md` stands, in [the report form](../towpath-forms/report.md). Go on with `../towpath-verify/SKILL.md` without being asked.
