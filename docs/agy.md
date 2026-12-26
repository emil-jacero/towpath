# Towpath in Antigravity

Towpath runs in [Antigravity](https://antigravity.google/) (`agy`) as it does in Claude Code: the same guides, the same thread folders, the same gates and the same messages. This says what is different there.

## To start

`towpath install` sees that `agy` is there and does what is needed; [the installer](installer.md) says what it changes. Then type `/towpath-idea` with your idea, in `agy` or in a new message of the Plannotator Inbox to an Antigravity agent.

## To go over from one program to the other

A thread stands in files, so either program can go on with it. Type the command of its phase with the name of the thread, such as `/towpath-build swap-a-booking`, in the other one. When the thread ends, what was said in both is copied into `saved/`. The messages stay in one thread of the Inbox only when the new agent is told its id, which stands in the head of `journal.md`.

## What is different

| | In agy |
| --- | --- |
| The words of the guides | They are written for Claude Code. [`forms/agy.md`](../guides/towpath-forms/agy.md) says what each is called in agy |
| The mode | `agy` as Plannotator starts it asks before each command. `towpath-agy`, a small program in the middle, puts the session into auto mode |
| The sandbox | A command in it has no net and no login, and cannot write outside the project. The guides run what needs more outside of it |
| The guards | One hook of agy before each command, words typed into a running one, tool of a server and helper, in place of the hooks of Claude Code. It runs the same programs. See [the guards](guards.md#in-agy) |
| Helpers | The type `towpath-worker`, as in Claude Code. Its guards come from the hook |
| Usage reports | Off in the agents that the Inbox or Towpath starts. For `agy` that you start yourself, no program can switch them off: do it once, in its settings |

## Large work

A part, or the lead of a [large work](large-work.md), can be `agy`. Say it in your words, such as "let the second part be done by Antigravity"; the lead starts it with `parts.py start <n> agent=antigravity`. Without it a part is Claude Code.

| | For a part of agy |
| --- | --- |
| How it runs | A unit of your systemd holds `towpath-agy part`, which talks to `agy acp`. So it goes on when the lead's session ends |
| Words to it | They wait in a file of the main thread until its turn has ended, because nothing else wakes it |
| Your permission | The same card as for a part of Claude Code. Its two calls to the lead, `join` and `tell main`, need none |
| A model and an effort | `opus` and `sonnet` are taken over where agy offers them, `max` as `xhigh`. Else agy keeps its own |

`towpath agents` lists the agents of the parts of both programs, with `--json` for a program. `towpath agents --stop <id>` stops one of agy, and a word to the part starts it again.

## Open points

- **A model for each helper,** as `towpath.toml` names them for Claude Code. agy knows `inherit`, `flash` and `pro`.
- **A large work with a part of each program,** run with real agents. Stand-ins try it, and the trial of 2026-12-26 had an agy lead and one agy part.
