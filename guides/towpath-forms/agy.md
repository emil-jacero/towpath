# The guides in agy

The guides are written with the words of Claude Code. In Antigravity (`agy`) all of them hold, and this is called otherwise there.

| A guide says | In agy |
| --- | --- |
| Open a guide with the Skill tool | Read its `SKILL.md` in full, in the skills folder that you read this from, and do what it says. The person types `/towpath-<phase>` as they do in Claude Code |
| `$ARGUMENTS`, in the head of a guide | The words that stood behind the command |
| Start a helper with the Agent tool, as the type `towpath-worker` | Start a subagent of the type `towpath-worker`, and give it the same words. Its model is `inherit`, `flash` or `pro`: take `pro` for a larger model of Claude, `flash` for a smaller one |
| EnterWorktree | `git worktree add`, and `cd` into it |
| AskUserQuestion | Ask where the guide says. In a terminal, ask in the chat |
| `AGENTS.md`, `CLAUDE.md` | agy reads `AGENTS.md` and `GEMINI.md` by itself. Read `CLAUDE.md` yourself |

## Outside the sandbox

A command in agy's sandbox has no net and no login, cannot write outside the project, and runs an older git. So run these
**with `BypassSandbox` true**, each in a command of its own where you can:

- the programs of Towpath: `repo.py`, `parts.py`, `archive.py`, `forgejo.py`, `message.py`, `real_lines.py`, `check_list.py`, and `towpath`
- `plannotator`, `gh`, and `git push`, `git fetch` and what else reaches a server
- what writes into a thread folder under `~/.towpath/threads/`
- what writes into `.git`, such as `git add`, `git commit` and `git checkout`

Where your `run_command` has no `BypassSandbox`, there is no sandbox. Run them as they are.

## Messages to the person

Send them with `message.py`, as [the message form](message.md) says, alone on its line and with nothing that a shell reads, such as `~` or `$`: then agy asks nobody about it.
Only for what [cannot be sent that way](by-hand.md), take the tool of the server `plannotator-inbox`, such as `send_message`. Where you need the command, write the fields
as JSON into a file, and run `plannotator inbox call send_message --file <that file>` alone on its line. With a pipe before it, agy
asks the person about the line before they have your message, so Towpath's hook stops it.

## The guards

No head of a guide brings its guards in. Towpath's hooks stand in `~/.gemini/config/hooks.json`, and a session is noted by
the first words `/towpath-…`, or by its first call of a program of Towpath. When one of them stops a command, do as its words
say, and do not try the same in another way.
