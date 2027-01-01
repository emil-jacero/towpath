# Large work in several repos

Small work is one thread with one agent. Work that is too large for one plan, or that gives several repos something to do each, is **a main thread with parts**.

- **A part** is one repo and one thing that can be looked at afterwards. It is a thread of its own, with an agent, a plan and a branch of its own. Two parts can be in the same repo.
- **The main thread** holds them together. Its agent builds nothing. It keeps one list of the parts, passes on what they need from each other, checks the whole and brings it out.

## How it goes

1. Start Claude Code in the folder that holds the checkouts of your repos, and type `/towpath-idea` with your idea. The agent says whether it would take one thread or a main thread with parts, and you pick.
2. You settle the high level only: what it does, what it leaves out, which parts there are, and what passes between them.
3. With your approval of that plan you say who puts the questions of the parts: the main agent for all of them, or each part by itself. You also say whether you design the parts along, or let some or all of them [decide by themselves](#when-the-parts-decide-by-themselves).
4. **You send `/swarm` as a reply in the main thread, in the Inbox, and the parts start.** Before that nothing begins. All parts are designed at once. A part builds when you approved its plan, when what it needs is ready, and when not too many build already.
5. When all are ready, they are checked together. One yes, or one press, brings all of them out in the right order. When one merge fails, the rest stops, and you see what is out and what is not. Each repo's own rules say whether the agent may do it. [What you allow one thread](configuration.md#for-one-thread) counts for that part only: a press for the main thread opens no other repo.

**Your list in the Inbox shows one row for the whole work.** The parts have no threads there. Everything stands in the main thread, and what the agents say to each other stands behind its ghost.

The checklist at the bottom of the main thread shows each part. The list itself has a box for each part, ticked when it is out. A part that you give up loses its box, so the server and OpenSpec count the work as complete at the end.

**To change something on the way,** write it into the main thread. When it changes what several parts agreed on, each part that uses it is told, and a part that you had approved asks you again.

**To say something to one part,** answer one of its messages, or tell the main agent. A part that had stopped is started again for your answer, and the main agent hears what you said.

**When a part needs your permission for a command,** a card comes into the main thread: which part, in which folder, and the whole command.

- It runs only when you pick "Allow once" on that card, and one time only. There is no "always".
- With a note beside "Allow once" it does not run yet: the part reads your note, does what it says, and asks again. Words that you send together with the pick from the field below the thread count as a note, and so does a file.
- "Deny" stops it. What you write beside it goes to the part.
- A command that does not fit into the card stands in a file beside it. What cannot be seen, such as a hidden character or a long gap, is named. So is a rare letter, such as one of Arabic or an emoji, because it can be drawn so wide that it hides the end of the line.
- Words to the main agent do not count, also when they say yes. Neither does the answer of another agent.
- While the Inbox is off, the part waits. When a part is stopped or dropped, its card is taken back.
- The main agent is your own session. What it asks a permission for, it asks in its own window.

## When the parts decide by themselves

You settle the high level, and see the work again when the whole is ready.

- **One press starts it.** The main thread sends a card: each part, what its repo says today, what the part may do afterwards, and what you are still asked about. In a repo with several kinds of work it holds for the kind that the card names. The press covers the parts on that card and no other. A part that comes later needs its own. Where the file of a repo gives this freedom already, no press is needed.
- **It covers your yes to OpenSpec changes too.** Where a repo says `openspec = "approve"`, the card has a line for it, and such a part writes its changes without waiting for you. Where the repo does not ask for it and you wanted it for that one part, it stays, and the card says that.
- **You hear from such a part only about [critical decisions](configuration.md#how-far-the-agent-goes-kind)** that `ask` names, such as security or money. Everything else it decides, and writes down.
- **You review it with the whole.** The summary at the end names what the parts decided and a user would notice. Where the repo wants the documents of the review, there is one "Risks" and one "How it works" over all repos of these parts. The parts that you approved are not shown again. Your yes or your press is the first one for them, and nothing goes out before it.
- **For less freedom,** say which decisions should still come to you, or `design` in place of `full`: then also what changes the plan of the whole.
- **To take it back,** tell the main agent. That needs no press, and the part asks you from then on.

## When the threads are there already

Name them in your idea, such as `/towpath-idea Lead the threads step-files and gateway to one release`. The agent reads them, and proposes which one becomes which part.

- **Their journals and plans stay as they are.** That a thread is a part stands in a file of its own beside them, `part-of.md`. What you approved in it still holds, as far as the plan of the whole changes nothing in it.
- **The branch and the worktree stay too,** also at the end. Only what Towpath made for the large work is taken away.
- **Close the sessions that work on them first.** The program refuses a thread on which a session is at work, as far as the Inbox knows that session, and looks again before each agent starts. The session of the main agent does not count.
- **A thread needs a branch of its own.** One on the main branch, or on the branch that is open in your own checkout, is refused, so that no agent works where you do. A thread in which nothing is built yet gets one.
- **A closed thread** can stand in the list as a part that is out. It gets no agent. The program goes by the last line of the journal and by its `Next`, and names the line.
- **A thread that is dropped from the large work** goes on alone at once, without the freedom that it had as a part. Where Towpath made its worktree, that stays until the end of the large work, and longer when somebody works in it.
- **All parts go to the main branch of their repo.** A thread whose work goes to another branch can be a part, but the main thread cannot bring it out.

## When an agent stops

A small program, the watcher, compares the list with what the agents do. When an agent stands still while its part is at work by the list, it tells the main agent within two minutes. An agent whose helper is at work does not count as standing still. The watcher does the same when a part waits for you and nothing is open for you any more, and when only the main agent can go on and does not. The part goes on from its files, with the same agent or a new one. When the main agent does not help either, the watcher writes to you, once.

**What waits for you:** a question, a document with Approve, or a button. Works that began before January 2027 can also have a guided review. It is open for you until it has your verdict, you pressed the button in its message, or a newer round of it is there. A verdict on one of several leaves the others open, and so does anything else that you write.

**After you closed the terminal of the main agent,** or the next day, type `/towpath-lead <name of the thread>` in a new session in the folder of the workspace. It goes on from the list.

## What it needs

- The Inbox of Plannotator must run, with swarms switched on under Settings, Capabilities. The agents are reached through it, so the parts do not work without it.
- The agents are Claude Code or [Antigravity](agy.md#large-work), because Towpath starts them itself. How each is started, woken and stopped stands in `agent.py`, so that another one can be added. Antigravity has files of its own beside it for its guards and its parts. Codex 0.179 was tried on 2026-12-23 while Plannotator still started the agents: it read the guides, but it could not do a part.
- The parts run in the auto mode of their program, with your own rules and Towpath's guards. They never get the mode that skips permissions, also when Plannotator is set to give that to its agents.
- Your approval counts for a version. The rules of each repo about review and shipping hold for its parts too, and no setting of the workspace loosens them.

## Where things are

| What | Where |
| --- | --- |
| The list | `parts.md` in the thread folder of the main thread. You can change it by hand. The main agent hears of it, and reads your change before it writes |
| The work of a part | A worktree in `.towpath/` in the folder of the workspace, on the branch `<main thread>-<number>` |
| The journal, plan and reports of a part | `~/.towpath/threads/<repo>/<main thread>-<number>/` |
| Settings | The table [`[workspace]`](configuration.md#workspace) in `towpath.toml`, in the folder of the workspace |
| How each agent was started | `agents/` in the thread folder of the main thread |
| What each agent does now, of every large work | `towpath agents` |

After the end the agents, the watcher and the worktrees are gone. The branches and the thread folders stay. The main thread asks you once, with one card, unless [`archive`](configuration.md#the-end-of-a-thread-kind) says it already. Your "Archive and close" covers the whole work: the main conversation, those that parts have of their own, and the agents of all of them.

`guides/towpath-guards/parts.py` does all of this for the agents. Called with nothing, it prints what it can do. To see how a work stands in a terminal: `parts.py --thread <main thread> look`.

[`tests/parts.py`](../tests/parts.py) tries it with stand-ins for Plannotator, GitHub, a store and agy, in a few minutes. [`tests/forgejo.py`](../tests/forgejo.py) brings a large work out on a real Forgejo, with its list in an issue there. [The experiment](../research/experiments/ways-to-work/README.md) shows the four ways to hold parts together that were compared with real agents.

## Works that began before

Until December 2026 Plannotator started the agents, and each part had a row in your list. A work that began like that goes on like that to its end, and does not need `/swarm`.

The row of a part leaves the list when three things are true: the part is out or dropped, it has closed its thread, and its agent rests. It stays while something in it waits for you, such as a message that you have not read, and it is copied before it goes. You find it under the archived ones. A row that you take back stays. With `archive = "no"` in the settings of its repo, none leaves.

## Decided

| Decision | Why |
| --- | --- |
| Small work is one thread, and large work a main thread with parts. Any project may use it, also without `[workspace]` | The person picks each time, so a switch would only add a step |
| The agents talk through the Inbox of Plannotator, and not through Claude Code | Another agent can take a part later without a new design |
| Towpath starts the agents itself, and leads them through the swarm of the main thread | An agent that Plannotator starts gets a row of its own. On 2026-12-24 ten of twelve rows were parts |
| Not with the coordinators of Plannotator, which hide such rows too | They are experimental and off by default, and their rules let them answer parts in your name |
| The parts do not start before `/swarm` | Only you can begin a swarm, and without it nobody reaches them |
| A permission question names no agent as its writer | Else your next plain reply in the thread would go to that part, and not to the main agent |
| The watcher speaks behind the ghost, to the main agent by its name. So Plannotator counts it as a member of the swarm | What is written only to a thread goes to the agent that wrote there last, and in a trial that was a part. What is written only to a session can open a second row |
| Words that you write beside a guided review do not end its wait | In a real work a short question stood beside three open reviews, and answered none of them. What you write wakes the agent anyway |
| An open question counts for the part that it belongs to | All parts share one thread. In a trial an old question of one part hid that another one stood still |
| A note beside "Allow once" stops the command | It can be a condition, such as "but first tell part 3", and with a yes no word can reach the part |
| No "always allow" on that card | It would last beyond the command that you read. In auto mode few cards come |
| All parts are designed at once, and a part builds when what it needs is ready | The person can settle everything while they think about it. What parts give each other shows early |
| The list stands in one place: a file, an issue or an entry of a store. Only the main agent writes it | In earlier work the same agreement stood in nine journals, and they drifted apart |
| The overview in the Inbox is set by the program, never by an agent | An agent forgot it, or wrote one that said something else |
| A part's own approval says that its result is right. It brings nothing out | The parts go out together, after they were checked together |
| Only versions that were checked together go out. When one merge fails, the rest stops | Half of a change across repos can break what works today |
| The program that prints the person's button cannot ship | Auto mode of Claude Code stops an agent that calls something that also ships |
| A rule kept in the Inbox is no approval | In a trial an agent saved one that approved results in the person's name, and another agent used it |
| A part that decides by itself is reviewed with the whole, and its version waits for that yes | You see everything before it goes out, also when you don't want to hear of each part |
| The press for several parts writes one record for each of them | It ends with the part, and can be taken back for one part alone |
| The press holds for one kind of work, and the card names what is still asked | You allow what you read, and nothing beside it |
| That an existing thread is a part stands in a file beside its journal | Nothing that was written there changes, and the thread can go on alone again |
| A thread counts as closed by one sentence of its journal, and the program names the line | The bare word also stands where something else is closed |
| The main thread asks once whether all conversations leave the list | Else each part asks for itself |

## Open points

- **What the main thread names as the yes to the whole is not read.** `parts.py out approved=<id>` also takes a request for changes, or a verdict while other reviews are open. Only the guide says otherwise.
- **A part that decides by itself can note its version as `approved` by mistake.** Then `parts.py check` no longer names it as unseen, and it can go out without the yes to the whole.
- **`tests/parts.py` says little on a computer that is busy.** Its jobs that wait for the watcher end with "it did not happen in 20 s" or "in 60 s" then. `WAIT=4 python3 tests/parts.py` gives each wait, and the quiet time of the watcher, four times as long: with that it passed at a load of 100 on 24 cores.
- **Parts of hours or days** were never tried. Every trial had a few parts, each of a few minutes.
- **That a part waits for its turn, and that nobody saves a rule that approves,** is only said in the guides. No program checks it.
- **A change by hand in an issue** can be lost when it falls into the same second as a write of the main agent. The history of the issue keeps it.
- **An agent of a part has the rights that your own rules give,** in auto mode. Towpath does not narrow them for one part.
- **Some checks of Claude Code cannot be answered by a program.** After "Allow once" Claude Code can still ask in the window of the part, where nobody looks, and then turn it down by itself.
- **The card for a permission holds back a part that keeps to its rules, not one that sets out to get around them.** A part is a program on your computer, as your browser is. The Inbox takes an answer from any program there for yours: the trials answered cards like that. This is so for every card of Plannotator.
- **What a part takes for a critical decision** is its own judgement. The program only holds back a question that names none, and only when it goes through the main agent.
- **The main branch is the one that the server calls its default,** also when that is `next` and this computer does not know it yet. Work that goes to any other branch cannot be brought out by the main thread.
