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
| The guards | One hook of agy before each command, tool of a server and helper, in place of the hooks of Claude Code. It runs the same programs. See [the guards](guards.md#in-agy) |
| Helpers | The type `towpath-worker`, as in Claude Code. Its guards come from the hook |
| Usage reports | No program can switch them off. Do it once, in agy's settings |

## Open points

- **Large work** with parts that agy does.
- **A model and an effort for each helper,** as `towpath.toml` names them for Claude Code. agy knows `inherit`, `flash` and `pro`.
