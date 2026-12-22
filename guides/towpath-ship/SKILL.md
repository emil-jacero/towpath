---
name: towpath-ship
description: Towpath, phase 4. Get the finished work approved, bring it out, and keep what was learned.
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

# Ship

**What to reach.** The result is out, by a decision of the person who knew its weak spots, and the next thread on this project has less to ask.

Open the thread as [the journal form](../towpath-forms/journal.md) says: $ARGUMENTS

## Before the gate: what the project should remember

This is part of the result, so that the person sees it and it goes out with the rest.

- **Decisions** that a later thread needs, at their level and with the reason. Leave out what only mattered for this work.
- **Words** that got a fixed meaning.
- **How to start and try the project,** when that changed or was hard to find out.
- **Open points** from `findings.md` that are about the project, where the project keeps such things.

Use the places that the project has. A project that has none gets `docs/decisions.md` and `docs/words.md`.

## Gate 2

Send the person one message, in [the message form](../towpath-forms/message.md), that lets them decide without reading anything else:

- what they get now that they did not have before, with a picture when it can be seen,
- how to try it themselves in a minute,
- **every known fault and every point that was not checked,** also the small ones. They approve the result as it is, so they must know it as it is,
- where it departs from the plan they approved,
- exactly what happens when they say yes, and the way back.

The yes holds for the result as it was shown, so write it into the journal with the exact version, such as the commit. When the result changes after it, ask again.

## Bring it out

Prepare everything up to the last act. What can be undone in a minute is yours. Who does the last act stands in the settings of the repo:

- **`ship.shipped_by = person`:** leave it to the person's own hand, as the message form shows.
- **`ship.shipped_by = agent`:** it is yours once the person said yes to this version. Note it with `../towpath-guards/repo.py note approved --thread <name> --kind <kind> <commit>`. It lists every commit that goes out: when one stands there that the person did not hear of, ask again. Then `repo.py ship <commit>` pushes it, or `repo.py ship <number>` merges the pull request, as `ship.way` says. When it refuses, it says why. Put that right, or give the person the button when it calls the act theirs. Nothing else brings the work out.

Then look at the real place to see that the result arrived and works there, and keep the output in `evidence/`.

## Close the thread

Copy the messages with the person and the files of the sessions into `saved/`, because Claude Code deletes its own after some time. In `findings.md`, mark what is about Towpath itself, such as a guide that got in the way, with `Towpath:`, so that it can be found among many threads.

**Done** when the result was seen to work in its real place and the last line of the journal says that the thread is closed.
