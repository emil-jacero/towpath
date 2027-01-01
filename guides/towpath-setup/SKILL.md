---
name: towpath-setup
description: Towpath, the settings of a repo. Suggests its file towpath.toml, or looks after the one that is there.
argument-hint: "[what you want to be different, in your own words]"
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

# Setup

**What to reach.** This repo has the settings that the person wants, and they know what each one means for their day. That is a file `towpath.toml` on the main branch, or no file at all when the defaults fit.

What they typed, if anything: $ARGUMENTS

This is not a thread: make no thread folder and no journal. Where a form names one, the conversation with the person takes its place. Look first whether a setup of this repo was left half way: a conversation, a branch or an open pull request. Then go on with that one. It is about the one repo in which you stand, or about [the folder that holds several repos](#a-folder-that-holds-several-repos). Change nothing in it but `towpath.toml`. All fields stand in [the list of settings](settings.md).

## Look before you ask

- Run [`repo.py settings`](../towpath-guards/repo.py) in the repo. It says what counts now, whether there is a file, and what in it is not understood.
- How work gets to the main branch: by pull requests or by pushes, and who merges. The history and `gh pr list --state merged` show it.
- Whether a tool makes releases, and by which branch names and titles they can be known.
- Where decisions and words are kept.
- What `AGENTS.md`, `CLAUDE.md` or the README say about merging, releasing and asking.
- Whether there is an `i2c.yaml`. [More below](#a-repo-with-an-i2cyaml).
- Whether there is a folder `openspec`. [More below](#a-repo-with-openspec).
- Run `towpath check --newer` when this computer has the command. When it names a newer Towpath, your first message says so, with the command. It may bring settings that this guide does not know. **Never run the update yourself:** it changes the whole computer, also for the person's other work.

## Talk with the person

Messages and questions go as [the message form](../towpath-forms/message.md) and [the question form](../towpath-forms/question.md) say. A conversation of its own, with the subject "Towpath settings of <repo>". There is no thread folder, so you send everything [by hand](../towpath-forms/by-hand.md).

**One round, and at most four questions.** These four, unless the person already answered one of them today or in what they typed:

| | The question | The field |
| --- | --- | --- |
| 1 | How far does the agent go by itself? | `autonomy` |
| 2 | What does it always bring to you, however far it goes? | `ask` |
| 3 | How do you look at finished work? | `ship.review` |
| 4 | Who brings it out? | `ship.shipped_by` |

- **Walk one piece of work through all the choices,** the same one in all four questions, and one that could really come up in this repo. The names of the values mean nothing to somebody who has not used them. Say what the person does and what the agent does, at each value.
- **Say what counts today,** and recommend one with its reason in this repo. Without a reason from the repo or from their words, recommend what counts today. Something looser needs such a reason, and the question says what can then happen without them.
- **Everything else you do not ask.** After the questions comes one short list, "What I would write without asking", a line each with where you found it, such as the way to the main branch, releases, and the place of the decisions. One line names what stays at its default and could be different: the number of helpers, the end of the conversation, the models. They can object to each.
- **A wish that only one piece of work has** does not belong in the file. Say that a thread can differ: they tell the agent at its start.

## The file

Write **only what differs from the default.** A field that says the same as the default hides the ones that matter, and does not follow when the default gets better.

**When nothing differs, there is no file.** Say what counts then, that it counts already, and that `/towpath-setup` can be called again at any time. That is the end.

```toml
# How Towpath behaves in this repo. Set up with /towpath-setup, which knew the settings up to <day, as 2026-01-31>.
# Each field: https://github.com/emil-jacero/towpath/blob/main/docs/configuration.md
[default]
autonomy = "design"
```

- The day is the newest one in [the list of settings](settings.md), and not today: this guide can be older than the newest Towpath. The line stays in this form, because the next setup reads it.
- A comment stands only where the value does not say why it is there.
- Write it in a temporary folder first and run `repo.py settings --file <path>`, for each kind of work once more with `--kind <name>`. It prints what would count. Nothing may be named as not understood, and what counts must be what the person said.

**Send the whole file for approval,** as an attachment that is named in `approval`, with a table of what changes: the field, what counts today, what will count, and what that means for them. Nothing goes to the server before their yes.

## Bring it out

The file counts only on the main branch, and the person brings it there, whatever `ship.shipped_by` says or will say.

1. Make a branch from the main branch as the server has it, in a worktree of its own in a temporary folder. So the person's own files and branch stay as they are.
2. Commit the file and nothing else, in the way that the repo writes its commits. Push the branch and open a pull request with [its form](../towpath-forms/pull-request.md). It is not a draft.
3. Send the person the button that merges exactly this version, as [this form](../towpath-forms/by-hand.md#a-button) shows, in the way of merging that the server has as the default of the repo. Where work is pushed to the main branch, or the server is neither GitHub nor a Forgejo that this computer has a login for, the button pushes this commit there. In a repo without a server, it brings the commit to the main branch on this computer.
4. After the press, run `repo.py settings` again and look that it prints what they approved. Tell them so, and what it means for threads that are open now: who reviews and who ships counts at once, and the rest when the agent opens the thread the next time or begins its next phase. Remove your worktree and the branch.

A repo without a commit has no main branch yet. There the file goes in with the first commit, and that one is the person's: give them the file and say so.

## A repo that has a file

Its comment says up to which day the last setup knew the settings. What came **after** that day is new. Without such a line, everything is new that came **on or after** the day on which the file was made: the last line of `git log --format=%as <main branch> -- towpath.toml`.

Tell the person in one message:

- **What is not understood,** what has counted because of it, and the repair that you suggest. A repair can make things looser than they were until now, for example when a wrong letter in `shipped_by` kept the merges with the person. Say that where it is so.
- **What is new** and does not stand in the file, from [the list of settings](settings.md). For each, a line in the message itself: what it is for, what counts today without it, and whether you would set it here.
- **What they typed,** as a change of the file.

Ask only what they have to decide, in one round of at most four questions. **Everything else in the file stays as it is,** letter by letter: its values, its order and its comments, also where you would write it differently. When you see something there that surprises you, say it and leave it.

When nothing is wrong, nothing is new and they typed nothing, say so, say in a few lines what counts now in this repo, and that `/towpath-setup` with a wish behind it changes it, such as `/towpath-setup ask me less`. Then stop. Else go on as with a new file: the check, the whole file for approval, with what changed in it, and the button. The line with the day is brought up to date, and a file without one gets it.

## A folder that holds several repos

Large work across repos is led from there, and the table `[workspace]` says how. What each repo says about its own work stays in that repo, so here nothing else is asked or written, unless the folder is itself a repo with work of its own.

- **One question:** where the parts put their questions, `workspace.questions`. Walk one piece of work through both choices that two of these repos would share. The other three fields go into the list of what you would write without asking.
- **When the folder is a git repo with a server,** all goes on as above.
- **Else the file on the disk counts.** Send the whole file for approval all the same. After their yes write it there, with no branch, no pull request and no button. Then run `repo.py settings` in the folder and look that it prints what they approved. In a git repo without a server, only `[workspace]` counts from the disk: when the file holds more, it goes to the main branch too, as [above](#bring-it-out).

## A repo with OpenSpec

- **Suggest `build.openspec = "write"`** in the list of what you would write without asking, with what it brings: the repo keeps what was asked and designed for each piece of work, and its specs follow. Name `"approve"` beside it, for who wants to read each change first. When the repo has the folder and nobody has used it for months, say that and suggest nothing.
- **Look for the program too.** When this computer has no `openspec` and the repo pins none, say so: the setting needs it.
- **List the lines that nobody follows any more.** OpenSpec hands `context` and `rules` of `openspec/config.yaml` to every agent. Lines there, and in `AGENTS.md`, that belong to another way of working, such as the gates, skills, commands and slices of Idea to Code, are left out by the agents of Towpath, and each one has to be told apart from the rules of the project every time. One list with file and line, and what stays. Change none of it: cleaning them is work of its own, and you offer it as a thread.

## A repo with an `i2c.yaml`

It belongs to another tool, Idea to Code. **Read it for suggestions and never change it.** Towpath itself takes nothing from it, so a value counts only once it stands in `towpath.toml`.

| There | Here |
| --- | --- |
| `glossary`, `adr_folder`, the home of the decisions | `design.words`, `design.decisions` |
| `gates` for the plan and the result | `autonomy`, `ship.review`. Both on is the default |
| `autonomy` | `autonomy`, with other values: `step` is most like `phases`, and `run` like `gates` |
| The rule about merging | `ship.shipped_by`, `ship.way`, perhaps a kind of work with its own values |
| The rule about releases | `ship.release` |

- **The rules are written in words, with conditions.** A setting has none. Take the value that holds in every case that the rule names. When one case would need more care, the careful value holds for all, or a kind of work of its own when one sentence can say which work it is.
- **Name what has no setting here,** key by key through the whole file: each switch, each condition that is lost, and each rule that nobody would follow any more, such as the form of commits, the commands for the tests or the words that a pull request may have. One list, a line each. An agent of Towpath reads `AGENTS.md` and `CLAUDE.md`: say which of these rules stand there already. The others are the person's to move, and not part of this.
