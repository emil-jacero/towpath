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

Do the steps in their order. This is no thread: make no thread folder and no journal. Change nothing in the repo but `towpath.toml`.

What they typed, if anything: $ARGUMENTS

## 1. Look before you ask

Run this in the repo, or in the folder that holds several repos:

```sh
"SKILLS_FOLDER/towpath-guards/repo.py" settings --phase setup
```

It prints what counts now, what the repo shows, and how the file goes out. Open each page that it names under `Open also:`. Such a page says what is different in the steps below. What stands under `Tell the person:` goes into your first message. When that names a command that updates Towpath, pass it on and do not run it: it changes the whole computer.

Then read what `AGENTS.md`, `CLAUDE.md` and the README say about merging, releasing and asking.

## 2. Ask, in one round

Ask these four questions, and no other. Leave out one that they answered already, today or in what they typed.

| The question | The field | What each value means. The default is bold |
| --- | --- | --- |
| How far does the agent go by itself? | `autonomy` | `phases`: they decide what a user would notice, approve the plan, and start each phase. **`gates`**: the same, but the phases follow each other. `design`: they decide the outline and approve a short plan. `full`: the agent decides, and does not wait for a yes to the plan |
| What does it always bring to you, however far it goes? | `ask` | a list of: `irreversible` (cannot be undone, or others see it), `spending` (costs money), `decided` (changes what was decided), `security` (access, passwords, private data), `breaking` (breaks what others use), `dependency` (something new that the project needs). **All six** |
| How do you look at finished work? | `ship.review` | **`guided`**: a summary, and documents that show where a fault would hurt and how it works. `approval`: the summary. `automated`: nobody looks before it is out |
| Who brings it out? | `ship.shipped_by` | **`person`**: they press a button. `agent`: it does so after their yes |

1. **Write the questions** as [their form](../towpath-forms/question.md) shows, one block each, all in one text file. The one about `ask` is a `:::question-multi`.
2. **Walk one piece of work through all the choices,** the same one in all four questions, and one that could really come up in this repo. Say what the person does and what the agent does. The names of the values mean nothing to them.
3. **Say what counts today,** and recommend one. Without a reason in this repo or in their words, recommend what counts today. When you recommend something looser, say what can then happen without them.
4. **Below the questions stands a list, "What I would write without asking":** a line for each other field that should differ from its default, with where you saw it. For example `ship.way = "push"`, when the work here goes straight to the main branch. Each field stands in [the list of settings](settings.md): open it only when you need one. The list ends with this line: "All else stays as it is, such as the number of helpers, the models, and what happens to a finished conversation. Say so if you want one of them different."
5. **Send it** as [a message](#a-message), and end your turn.

What they want for one piece of work only does not belong in the file. They tell the agent at the start of that work.

## 3. Write the file

Write **only what differs from the default,** into `towpath.toml` in a new temporary folder:

```toml
# How Towpath behaves in this repo. Set up with /towpath-setup, which knew the settings up to <day>.
# Each field: https://github.com/emil-jacero/towpath/blob/main/docs/configuration.md
[default]
autonomy = "design"

[default.ship]
review = "approval"
```

- `<day>` is the one that the program printed as the day for the comment, and not today.
- **When nothing differs, there is no file.** Tell them what counts, that it counts already, and that `/towpath-setup` can be typed again at any time. Then stop.

**Check it:** `repo.py settings --file <path of the file>`, and once more with `--kind <name>` for each other kind of work in it. No line may begin with `Not understood`, and each value must be what the person said.

## 4. Put it on a branch

The person's own files and branch stay as they are. Run one command after the other, in the repo. Take the address of the server as the program named it:

```sh
git fetch origin
git worktree add --no-track -b towpath-settings <new temporary folder>/settings origin/<main branch>
cp <path of the file> <that worktree>/towpath.toml
git -C <that worktree> add towpath.toml
git -C <that worktree> commit -m "<a title, as this repo writes them>"
git -C <that worktree> push -u origin towpath-settings
gh pr create --head towpath-settings --title "<the title>" --body "<what changes for who works here, in two sentences>"
git -C <that worktree> rev-parse HEAD
```

The last line prints the commit for the button. The pull request is no draft, and its text names no person and no path of this computer.

| The program said | What is different |
| --- | --- |
| The file goes out by a pull request | nothing. When it named `forgejo.py`, that takes the place of `gh` |
| by a push to the main branch | no push here, and no `gh pr create` |
| on this computer | the same, and no fetch. The worktree begins at `<main branch>` |
| This repo has no commit yet | no branch. The file goes in with the first commit, which is the person's: give them the file, say so, and stop |

## 5. Send it with the button

Their press is the yes to the file. **You never merge it yourself,** whatever `ship.shipped_by` says. Write this text, of 300 words at most:

````markdown
<What changes for them, in one or two sentences, and that the button makes it count.>

| What | Today | From now on | What that means for you |
| --- | --- | --- | --- |
| <one line for each field of the file> |

The whole file is attached. If something is not right, write it here and do not press.

:::run
Make these settings count in <repo>
They count as soon as the file is on the main branch. The way back is one more commit.

```sh
<the command>
```
:::
````

| The file goes out | The command |
| --- | --- |
| by a pull request | `gh pr merge <number> --<way> --match-head-commit <commit>`. The way is `squash`, `merge` or `rebase`, as `gh repo view --json viewerDefaultMergeMethod` says |
| by a push to the main branch | `env -u GIT_CONFIG_COUNT git push origin <commit>:refs/heads/<main branch>` |
| on this computer | `git merge --ff-only <commit>` when the main branch is checked out there, else `git fetch . <commit>:<main branch>` |

Send it as [a message](#a-message) with the file, and end your turn. When they want something different, change the file, check it, commit and push it on the same branch, and send the message again with the new commit.

## 6. After the press

1. Run `repo.py settings` again. It must print what they approved.
2. Send them [a message](#a-message), and not only a line in the chat: the settings count now. In threads that are open, who reviews and who brings it out counts at once. The rest counts when the agent next opens the thread or begins a phase.
3. Remove what you made: `git worktree remove <that worktree>`, `git branch -D towpath-settings`, and `git push origin --delete towpath-settings` when it was pushed.

## A message

Write the text into a file first. The questions begin a conversation of their own. Run this in the repo. It refuses a question that lacks something, and says what:

```sh
"SKILLS_FOLDER/towpath-guards/message.py" questions --new "Towpath settings of <repo>" <text file>
```

Each later one is a reply. Leave out `attachments` when no file goes along:

```sh
jq -Rs '{reply_to: "<id of their last message>", body: ., attachments: ["<path of the file>"]}' <text file> | plannotator inbox call send_message -
```

With no Plannotator, write the text into the chat, with the command for them to run.
