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

Do the steps in their order. Write into `journal.md` of the thread folder what you decide and what the person says, at once: the next session sees only the files.

## 1. Open the thread

The name of the thread: $ARGUMENTS

Run this in the folder of the project. With no name, leave `--thread <name>` out.

```sh
"SKILLS_FOLDER/towpath-guards/repo.py" settings --thread <name> --phase ship
```

It prints what holds in this thread, and which files to read now. Keep its lines at hand: the steps below say "as the program said" where they count. Open no other form than the ones that it or a step names.

**When the line `Next` of the journal waits for the person, and they answered,** go on with [after their answer](after-their-answer.md), and do not begin here.

## 2. Does a known fault break the plan?

Read "What does not" in `reports/verify.md`, and `findings.md`. Hold each fault against "What must hold" and the decisions of the plan. Then read the file with the decisions of the project, and hold the work against them too. Write the answer for each into the journal.

| The fault | You do |
| --- | --- |
| breaks a point or a decision, and you can repair it | Repair it now: a test that fails because of it, the repair, all tests, a commit of its own. Write into `reports/verify.md` that it is repaired |
| breaks one, and you cannot repair it, or the repair would change what the person gets | Send no result. Ask what to do, and stop until they answer |
| is a contradiction: two things that the person said or approved, or the work and a decision of the project, and nobody asked them which one holds | Do as the program said about contradictions. When you have to ask: send no result, ask which one holds, and stop until they answer. Do not choose yourself, also when one seems newer or more exact |
| breaks nothing in the plan | Name it in the summary |

**A result with a fault that breaks the plan never goes out with a button,** also when the summary names it: they would get something else than they approved.

**To ask,** write the question as [its form](../towpath-forms/question.md) shows, and send it with `"SKILLS_FOLDER/towpath-guards/message.py" questions --thread <name> <text file>`.

## 3. Write down what the project should remember

It goes out with the work. A small change mostly has nothing of this. The program said where decisions and words are kept.

- **A decision,** with its reason, when a later thread would do harm without it.
- **A word** that got a fixed meaning.
- **How to start and try the project,** when that changed.

**A decision that stands there already is the person's.** Never change it here, also when the plan that they approved goes against it: they may not know that it is there. That is a contradiction, and step 2 says what to do. Change it only when they were asked about it and said which one holds.

## 4. Commit, and push the branch

What you push now is the version that would go out. When there is no pull request, leave out the push.

## 5. Make what the person reads

When the program said that documents are made, follow [the review](../towpath-forms/review.md), all its steps. Then come back here.

## 6. Write the summary

Into `summary.md` in the thread folder. The person decides by it without reading anything else. 300 words at most, in plain words. Leave out a line that has nothing to say, but never the faults.

```markdown
<What they get now that they did not have before. Nothing is asked but the yes below.>

- **Try it:** <how, in a minute>
- **What breaks:** <for those who use it today. Or: nothing>
- **Risks:** <the worst one, in a sentence. The others stand in the document>
- **Known faults:** <each one, also the small ones. Or: none>
- **Not checked:** <each point, and why>
- **Other than the plan:** <what, and why>
- **Decision changed:** <which one of the project, how, and where they said so. Mostly this line is left out>
- **Who looked:** <the model of the second agent, such as Haiku 5.5, what it found, and what of it you did not take in. Or: Nobody else looked>
- **When you say yes:** <exactly what happens, and the way back>
```

When `reports/verify.md` says that nobody looked with fresh eyes, the summary says so too.

## 7. Make the pull request ready

Its text is the summary without the line "When you say yes". Everybody can read it: no names of people, no path of a home folder, no `@` before a word.

```sh
gh pr edit <number> --body-file <file>
gh pr ready <number>
```

## 8. Send it

```sh
"SKILLS_FOLDER/towpath-guards/message.py" result --thread <name> <summary>
```

It adds the documents, the version and the one place for the yes, and writes into the journal what you wait for. Never write a button or a command yourself. When it refuses, nothing was sent: put right what it says, and run it again. When it says that Plannotator is not there, run it with `--show`, and write what it prints into the chat.

Then write one line in the chat that says what went to the Inbox, and end your turn. Their answer starts the next one: then go on with [after their answer](after-their-answer.md).
