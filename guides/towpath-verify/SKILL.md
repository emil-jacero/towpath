---
name: towpath-verify
description: Towpath, phase 3. Find out whether the finished work does what the plan says. Only for a thread of Towpath that has a folder with a journal, never for an ordinary request.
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

# Verify

**What to reach.** The person can trust that the result does what the plan says, or knows exactly where it does not.

Open the thread as [the journal form](../towpath-forms/journal.md) says: $ARGUMENTS

## Three jobs, with fresh eyes

Whoever built it reads what they meant and not what stands there. So give each job to a helper that starts fresh, of the type `towpath-worker`, with `verify.model` and `verify.effort` when the settings of this thread name them. It gets the path of the thread folder, the path of the project, and the text of its job, and nothing from you about what to expect.

1. [rules.md](rules.md): hold the work to every requirement and every decision.
2. [use.md](use.md): use the result the way a person would.
3. [tests-and-docs.md](tests-and-docs.md): do the tests, the specs and the documents tell the truth? Only for software, and not when `verify.tests_and_docs` is `none` or the plan has no part "Product design".

Where the settings say `helpers = none` and name neither `verify.model` nor `verify.effort`, you do the jobs yourself, one after the other, and start no helper. Then the first lines of the report say that nobody looked with fresh eyes, or that you did when a helper built it, and so does the summary of Ship. Hold the sentences of the plan against each other too. Where the result keeps one and breaks another, that is a contradiction in the plan, and no remark, also when you saw it while you built and settled it for yourself.

They are apart because each one crowds out the others. A session that was told to do the first two did mostly the second.

## What you do with the findings

- Look at each finding yourself before you act on it: see it happen, or read the lines.
- Fix what breaks the plan, with a test that keeps it fixed where that is possible, and commit it like any other piece of the work. A repair that changes what an open [OpenSpec change](../towpath-forms/openspec.md) says corrects that first. With `helpers = build` or `pieces`, or when the settings name a model or an effort for Build, a helper does the repairs, with those values when there are some. When the thread has a draft pull request, push it there too. Then look again at what the fix touched, and only there. Two rounds at most. What is left after that goes to the person, because more rounds mostly find faults in the fixes.
- When the plan contradicts itself, [the form of `autonomy`](../towpath-forms/autonomy.md) says who decides which side holds. Then correct the plan.
- A remark that breaks nothing goes into `findings.md`.

**Done** when `reports/verify.md` stands, in [the report form](../towpath-forms/report.md): what holds and how that was seen, what was fixed, what is left, and what could not be checked here. Go on without being asked: open the guide `towpath-ship` with the Skill tool, with the name of the thread. Where the settings say `autonomy = phases`, the person starts it: tell them to type `/towpath-ship <thread>`, and stop.
