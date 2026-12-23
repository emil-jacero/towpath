# Large work in several repos

Small work is one thread with one agent. Work that is too large for one plan, or that gives several repos something to do each, is **a main thread with parts**.

- **A part** is one repo and one thing that can be looked at afterwards. It is a thread of its own, with an agent, a plan and a branch of its own. Two parts can be in the same repo.
- **The main thread** holds them together. Its agent builds nothing. It keeps one list of the parts, passes on what they need from each other, checks the whole and brings it out.

## How it goes

1. Start Claude Code in the folder that holds the checkouts of your repos, and type `/towpath-idea` with your idea. The agent says whether it would take one thread or a main thread with parts, and you pick.
2. You settle the high level only: what it does, what it leaves out, which parts there are, and what passes between them.
3. With your approval of that plan you say where the parts ask their questions: all in the main thread, or each part in its own.
4. All parts are designed at once. A part builds when you approved its plan, when what it needs is ready, and when not too many build already.
5. When all are ready, they are checked together. One yes, or one press, brings all of them out in the right order. When one merge fails, the rest stops, and you see what is out and what is not. Each repo's own rules say whether the agent may do it. [What you allow one thread](configuration.md#for-one-thread) counts for that part only: a press for the main thread opens no other repo.

The checklist at the bottom of the main thread shows each part. You never have to open the thread of a part to know how it stands. The list itself has a box for each part, ticked when it is out. A part that you give up loses its box, so GitHub and OpenSpec count the work as complete at the end.

**To change something on the way,** write it into the main thread. When it changes what several parts agreed on, each part that uses it is told, and a part that you had approved asks you again.

**When you send `/swarm` once in the main thread,** the agents talk behind the ghost of Plannotator. Without it their messages stand in the threads, between yours. Swarms are switched on in Plannotator under Settings, Capabilities.

## When an agent stops

A small program, the watcher, compares the list with what the agents do. When an agent stands still while its part is at work by the list, it tells the main agent within two minutes. An agent whose helper is at work does not count as standing still. The watcher does the same when a part waits for you and nothing is open for you any more, and when only the main agent can go on and does not. The part goes on from its files, with the same agent or a new one. When the main agent does not help either, the watcher writes to you, once.

**After you closed the terminal of the main agent,** or the next day, type `/towpath-lead <name of the thread>` in a new session in the folder of the workspace. It goes on from the list.

## What it needs

- The Inbox of Plannotator must run. The agents are started and reached through it, so the parts do not work without it.
- The agents have to be Claude Code. `parts.py start` takes another one with `agent=`, and Codex 0.179 was tried on 2026-12-23: it reads the guides, but it cannot do a part yet. Plannotator turns down its changes of files without asking you, and its sandbox closes the thread folders, `.git` and the Inbox.
- Your approval counts for a version. The rules of each repo about review and shipping hold for its parts too, and no setting of the workspace loosens them.

## Where things are

| What | Where |
| --- | --- |
| The list | `parts.md` in the thread folder of the main thread. You can change it by hand. The main agent hears of it, and reads your change before it writes |
| The work of a part | A worktree in `.towpath/` in the folder of the workspace, on the branch `<main thread>-<number>` |
| The journal, plan and reports of a part | `~/.towpath/threads/<repo>/<main thread>-<number>/` |
| Settings | The table [`[workspace]`](configuration.md#workspace) in `towpath.toml`, in the folder of the workspace |

After the end the agents, the watcher and the worktrees are gone. The branches and the thread folders stay. The main thread asks you once whether its conversation and those of the parts leave your list, unless [`archive`](configuration.md#the-end-of-a-thread-kind) says it already.

`guides/towpath-guards/parts.py` does all of this for the agents. Called with nothing, it prints what it can do. To see how a work stands in a terminal: `parts.py --thread <main thread> look`.
