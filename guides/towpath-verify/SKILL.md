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

Do the steps in their order. Write into `journal.md` of the thread folder what you decide and what the person says, at once: the next session sees only the files.

## 1. Open the thread

The name of the thread: $ARGUMENTS

Run this in the folder of the project. With no name, leave `--thread <name>` out.

```sh
"SKILLS_FOLDER/towpath-guards/repo.py" settings --thread <name> --phase verify
```

It prints what holds in this thread, and which files to read now. Keep its lines at hand: the steps below say "as the program said" where they count. Open no other form than the ones that it or a step names.

## 2. Make the list

```sh
"SKILLS_FOLDER/towpath-guards/check_list.py" <thread folder>
```

It cuts the plan and the journal into single sentences. The first check fills in what became of each.

## 3. Let others check

Whoever built it reads what they meant, and not what stands there. So each check goes to a helper that starts fresh, as the program said. Start all of them at the same time, each with exactly this text, and nothing about what you expect:

```text
Your job is the text SKILLS_FOLDER/towpath-verify/<file>.
- Project: <its folder>
- Thread folder: <its folder>
```

| The file | The check |
| --- | --- |
| `rules.md` | each sentence of the plan and the journal against the work |
| `use.md` | using the result as a person would |
| `tests-and-docs.md` | whether the tests and the documents are true. Only for software |

Only those that the program named. When it said that you do the checks yourself, do their texts one after the other.

Afterwards run the command of step 2 again. It names each line that is still empty. Give those to the helper of `rules.md` once more. What is empty after that, fill in yourself.

## 4. Look at each finding yourself

A finding is each `no` in the list, and each fault that a helper reports. Write all of them into one table in the journal first, so that none gets lost. Then see each one happen, or read its lines, and take the first row that fits:

| What you see | You do |
| --- | --- |
| Two sentences that the person said or approved cannot both be kept | It is a contradiction. Do with it as the program said. Never settle it in silence, also when one side seems newer or more exact, or when the build chose a side already |
| The work departs from the plan, a decision, its reason, or a word of the person | Repair it in step 5 |
| A test would let a fault pass, or a document says what is not true | Repair it in step 5 |
| Nothing is broken, but it could be better | Write it into `findings.md`, and change nothing |
| You cannot see it happen | It goes into the report, under "Not checked", with what you tried |

**To ask the person,** write the question as [its form](../towpath-forms/question.md) shows, and send it with `"SKILLS_FOLDER/towpath-guards/message.py" questions --thread <name> <text file>`. An open question stops only the repairs that depend on it.

## 5. Repair

For each fault, the most serious first:

1. Write a test that fails because of it, where a test can hold it.
2. Repair it. Change nothing else. Of the tests that were there, change only one that is the fault itself.
3. Run all tests.
4. Commit it alone, and bring it to the server when the program said so.

When the program said that a helper makes the repairs, start one of the type `towpath-worker` with this text:

```text
Your job is step 5 of SKILLS_FOLDER/towpath-verify/SKILL.md, for these faults: <their lines from the table in the journal>.
Run the command of its step 1 first. You repair yourself, and start no helper.
- Project: <its folder>
- Thread folder: <its folder>
```

Then look again at what the repairs touched, and only there. **Two rounds at most:** later rounds mostly find faults in the repairs. What is left then goes into the report.

## 6. Write the report

Write `reports/verify.md` as [the form](../towpath-forms/report.md) shows. **Every finding stands in it, also each one that is repaired:** what was wrong, where, which sentence it broke, and whether it is repaired or left.

## 7. End

Done is when all of this is true:

- [ ] The command of step 2 names no empty line.
- [ ] `reports/verify.md` stands, and has every finding.
- [ ] All tests pass, and nothing is left uncommitted.
- [ ] The line `**Next:**` at the top of the journal says: `Ship: Verify is finished, see reports/verify.md`, and names each question that is still open.

Then do what the program said about the end.
