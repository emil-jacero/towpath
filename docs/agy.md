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
| The mode | `agy` as Plannotator starts it asks before each command. `towpath-agy`, a small program in the middle, puts the session into auto mode. It says yes by itself, once each time, to what `towpath agents --settings antigravity` names: calls of the Inbox, and `message.py` and `archive.py --waiting` of this installation |
| The sandbox | A command in it has no net and no login, and cannot write outside the project. The guides run what needs more outside of it. When agy asks you before each act, it has no sandbox |
| The guards | One hook of agy before each command, words typed into a running one, tool of a server and helper, in place of the hooks of Claude Code. It runs the same programs. See [the guards](guards.md#in-agy). When that hook is gone or changed, or does not hold when it is asked (it has to deny a merge and allow a harmless command), agy is not started: the Inbox says why, no part is started, a part that rests gets no words, which wait while its lead hears why, and `towpath agents --ready antigravity` and `towpath check` say it. An `agy` that you start yourself in a terminal then runs with no guard |
| Helpers | The type `towpath-worker`, as in Claude Code. Its guards come from the hook |
| Your replies in the Inbox | They start a turn in an `agy` in a terminal too, once its conversation is handed to the Inbox, after each start of `agy`. `repo.py settings --thread`, which each guide runs when it opens a thread, does that. When it cannot, it says so |
| A message to you by a pipe | agy asks you about each command of a line by itself, so also about what stands before `\| plannotator inbox call`. The hook stops such a line and names the ways that need no question: `message.py`, the tool of the Inbox, or a file |
| Usage reports | Off in the agents that the Inbox or Towpath starts. For `agy` that you start yourself, no program can switch them off: do it once, in its settings |

## Large work

A part, or the lead of a [large work](large-work.md), can be `agy`. Say it in your words, such as "let the second part be done by Antigravity"; the lead starts it with `parts.py start <n> agent=antigravity`. Without it a part is Claude Code.

| | For a part of agy |
| --- | --- |
| How it runs | A unit of your systemd holds `towpath-agy part`, which talks to `agy acp`. So it goes on when the lead's session ends |
| Words to it | They wait in a file of the main thread until its turn has ended, because nothing else wakes it |
| Your permission | The same card as for a part of Claude Code. Its two calls to the lead, `join` and `tell main`, need none |
| A model and an effort | `opus` and `sonnet` are taken over where agy offers them, `max` as `xhigh`. Else agy keeps its own |

**A lead that is agy in a terminal of the overview,** and has stopped, such as after a long rest, is started again when a part or the watcher says something to it. Only the overview can do that, so Towpath leaves one line in the main thread, where you see it too. The Inbox then gives the lead all that was said to it.

`towpath agents` lists the agents of the parts of both programs, with `--json` for a program. `towpath agents --stop <id>` stops one of agy, and a word to the part starts it again. `towpath agents --wake <id> -` does that for a program that is not the lead, such as one that brings agents back after the computer restarted: it says the words on its input to the part, in the same conversation. It fails when the part does not start, and the words wait for it then. Where agy cannot run at all, such as when it is signed out, too old or without its guard, it fails before that and keeps nothing: say them again.

`towpath agents --settings antigravity` prints what an `agy` need not ask about in a thread: writing to the Inbox and reading from it, also with `message.py`, and `archive.py --waiting`. Whoever starts `agy` can give it that for one session, as the overview of a VM does: `agy --settings "$(towpath agents --settings antigravity)"`. It is written into no settings. An agent that the Inbox started gets the same answers from `towpath-agy`. It does not hold in the mode `strict`, where agy asks about everything.

## The end of a thread

[What happens with each value of `archive`](configuration.md#the-end-of-a-thread-kind) is the same, and so is the rule for agents: one goes only when every thread that it worked on is archived, never one that is at work, and the copies are made first. The one that runs the end goes last, and is not asked whether it is at work: what it still runs ends with it. agy and Plannotator give fewer ways to remove one, so this is what it comes to:

| The agy agent | What happens to it | At work means |
| --- | --- | --- |
| Started by the Inbox, its conversation is the archived one | It is stopped. The Inbox lists no agent of an archived conversation, and can delete none: take that conversation out of the archive, and the agent is listed again, stopped | The Inbox says that it works, or a turn of it waits, such as for a permission |
| Started by the Inbox, its conversation is not archived | It is stopped, and stays on the list of the Inbox | As above |
| Of a part that Towpath started | It is stopped, and `towpath agents` shows it no more | It works, or waits for your permission |
| In a terminal of the overview of a VM | Its terminal is closed, and the overview's note of it is removed | Its screen shows that it works or asks, or you have it open |
| In a terminal of your own | Nothing, as for Claude Code | |

The conversation of agy itself always stays: agy has no way to delete one. It opens again with `agy --conversation <id>`.

- **An agent that the Inbox started keeps running when its conversation is archived.** To reach it, the program takes the conversation out of the archive for a moment, stops the agent and puts it back. When the stop fails, the conversation says so.
- **Who stops itself** does that from a unit of its own, because a stop by the Inbox ends everything that the agent started.
- **With both programs on one thread,** the sessions of both are copied, and the agents of each go in their own way.
- **A merged thread that was left alone** is finished by its agy agent, whether the Inbox started that one or it runs in a terminal of the overview. The Inbox hands it the words of `archive.py`, and keeps them while it is stopped: then the Inbox, or the overview, starts it again for them.

## Open points

- **An agy of the Inbox or of a part that rests with a timer or a command of its own** counts as at rest. For a terminal of the overview, a command that runs on, or a helper at work, shows on its screen, and such a terminal stays when another agent ends the thread. One that ends its own thread, the usual case in Ship, is closed with what it still runs, as for Claude Code. For an agent of the Inbox or of a part, Towpath looks at nothing that would show it, and whether agy tells it there was not tried. Of a terminal, one such command was seen, with agy 1.6.4; several and ended ones go by its release notes.
- **A model for each helper,** as `towpath.toml` names them for Claude Code. agy knows `inherit`, `flash` and `pro`.
