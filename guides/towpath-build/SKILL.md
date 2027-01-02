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

Do the steps in their order.

## 1. Open the thread

The name of the thread: $ARGUMENTS

Run this in the folder of the project. With no name, leave `--thread <name>` out.

```sh
"SKILLS_FOLDER/towpath-guards/repo.py" settings --thread <name> --phase build
```

It prints what holds in this thread, and which files to read now. Keep its lines at hand: the steps below say "as the program said" where they count. Open no other form than the ones that it or a step names. When a helper builds, follow the page that it names in place of steps 2 and 3.

When something is missing in the plan and the journal, write that into `findings.md`: the next session would miss it too.

## 2. Make a branch

When the project is in git, the work has a branch of its own, with the name of the thread's folder. Write it into the head of the journal, after `**Branch:**`.

## 3. Build one piece after the other

In the order of the plan. Take the next one only when this one is done.

1. **Read the decisions about it in full,** with their reasons. A reason often holds a rule that the short answer leaves out.
2. **The tests come first,** as the program said. When another helper writes them, start it with the Agent tool and exactly this text:

   ```text
   Your job is the text SKILLS_FOLDER/towpath-build/tests.md.
   - Project: <its folder>
   - Thread folder: <its folder>
   - Piece: <its number and name in the plan>
   ```

   Work that is no software has none.
3. **Build it, and make the tests pass.** Do not bend a test. A wrong one is corrected, and the journal says which and why.
4. **Try it as its proof in the plan says,** on the real thing where you can. Keep the output in `evidence/`. What cannot be tried on this computer stands in the report under "Not checked", with what you tried in its place, and the work goes on. Before you try something beside a real thing, such as a running program or their data, name what it could stop or change, and let the trial check that all of it stayed as it was.
5. **Run all tests, and commit the piece.**
6. **Bring it to the server,** as the program said. [The form of the pull request](../towpath-forms/pull-request.md) shows its text. Never push tests without their code.
7. **Write into the journal** that the piece is done and how it was seen. Then change the line `**Next:**` at the top of the journal to the next piece. That line stands there once: write no second one further down.

**While you build:**

| What you meet | You do |
| --- | --- |
| The plan cannot be done as it stands | The plan turned out wrong. Do as the program said, and correct the plan |
| Two sentences of it cannot both be kept | It is a contradiction. Do with it as the program said, and never settle it in silence |
| Another way is better, small, and easy to undo | Do it. The journal says what the plan said, what you did, and why |
| The proof in the plan is wrong | The plan turned out wrong, as above. Never change the proof in silence: it is the meaning of "done" |
| A fault next door, or a weak spot | Write it into `findings.md`, and leave it alone |
| The person says something | Write it into the journal at once, in their words |

**Before you ask,** look for the answer in the plan and the journal. What the person settled there is settled, also when one sentence of theirs settles many cases, such as "the plan holds". Do not ask whether you may write down or carry out what they said already.

**To ask,** write the question as [its form](../towpath-forms/question.md) shows, and send it with `"SKILLS_FOLDER/towpath-guards/message.py" questions --thread <name> <text file>`. It stops only what hangs on it.

When a large piece is finished, tell the person in a few lines, with `message.py news`.

## 4. Write the report

Write `reports/build.md` as [the form](../towpath-forms/report.md) shows.

## 5. End

- [ ] Each piece of the plan is proved, and its proof lies in `evidence/`.
- [ ] All tests pass, and nothing is left uncommitted.
- [ ] `reports/build.md` stands.
- [ ] The line `**Next:**` at the top of the journal says: `Verify: the build is finished, see reports/build.md`.

Then do what the program said about the end.
