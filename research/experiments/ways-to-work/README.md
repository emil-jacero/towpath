# Which way of working fits work across several repos?

Written on 2026-12-23. The question, the first four ways and the measures were settled before the first run. The texts for the agents were repaired between runs, see [what went wrong first](#what-went-wrong-first). Ways 5 and 6 and the watcher came later, from what the owner said about the first four.

**The result in short:** every way brings the work to its end, with one main agent that keeps the list. They differ in what the person sees. One agent in one thread is by far the cheapest for work this small. For large work the owner wants to follow everything in one thread and to choose where they talk with the parts. Way 6 does that: the main thread shows one line for each part, and each part asks there or in its own thread. A stopped agent is mostly noticed only when the person asks. A small program that watches for it closes that gap: in both runs with it working, the part went on after about 35 seconds without the person. No person has tried the ways: the owner saw these results and did not need to.

## Question

A large piece of work has parts in several repos. Which way of holding the agents together lets the person know at any moment what goes on and what waits for them, and keeps the work right when something changes on the way?

## The ways

| | Where the person talks | How the agents reach each other |
| --- | --- | --- |
| **1. One thread** | One thread, one agent | It does the parts one after the other |
| **2. One swarm** | One thread with all agents in it | The ghost thread of that swarm |
| **3. Main and part threads** | One thread for each agent | A message into the other agent's thread |
| **4. As 3, with a swarm on top** | One thread for each agent | The ghost thread of the main thread |
| **5. All in the main thread** | The main thread. The parts never write to the person, and the main agent passes questions and answers on | The ghost thread of the main thread |
| **6. Mixed** | As chosen for each part: the main thread, its own thread, or not at all | The ghost thread of the main thread |

All use only Plannotator (0.29.51), so another agent than Claude Code could take a part. That is not tried. A started Codex takes its connection to Plannotator from its own settings, so in this test it would write into the person's real Inbox.

## Setup

Three tiny Python projects, and [one feature in four parts](idea.md). Sonnet 5.6 with medium effort is the main agent and alone writes the list, which has a state and the needs of each part. Haiku 5.5 with medium effort does the parts, two at a time. In way 1 Sonnet does everything.

A program plays the person, with 12 seconds for each answer. It approves the whole, the plan and the result of each part, and the whole at the end. It also makes four things happen: two parts ask at the same time, what the parts agreed on turns out wrong, a dependency changes, and an agent is stopped in the middle.

## Results

One run for each way:

| | 1. One thread | 2. One swarm | 3. Main and part threads | 4. With a swarm on top |
| --- | --- | --- | --- | --- |
| The three projects work together | yes | yes | yes | yes |
| Time | 5 min | 8 min | 9 min | 9 min |
| Calls of Sonnet and of Haiku | 40 and 0 | 86 and 97 | 80 and 97 | 70 and 92 |
| Messages to the person | 15 | 21 | 21 | 18 |
| Threads that they stand in | 1 | 1 | 5 | 5 |
| Messages from agents to agents that land in the main thread | 0 | 0 | 23 | 0 |
| The list was right, of the time | 82 % | 72 % | 70 % | 78 % |
| The wrong agreement: all parts told after | one agent | 37 s | 24 s | 11 s |
| The changed dependency: in the list after | 7 s | 43 s | 115 s | 45 s |
| The stopped agent: taken care of after | the person said "go on" | 11 s | 104 s, after the person asked | 104 s, after the person asked |

![Way 3: the reports of the parts stand between the messages of the person](pictures/way-3.png)

In way 3 the parts' reports, such as "part 3 waits for the person: its review", stand in the main thread between the person's own messages. In way 4 the same reports are in the ghost thread, behind the ghost at the top right:

![Way 4: the main thread holds only what is for the person](pictures/way-4.png)

[Way 1](pictures/way-1.png) and [way 2](pictures/way-2.png) at the same moment.

### Ways 5 and 6

Way 5 ran twice, way 6 once without the watcher and four times with it:

| | 5. All in the main thread | 6. Mixed |
| --- | --- | --- |
| The three projects work together | yes, yes | yes |
| Time | 11 and 11 min | 10 min |
| Calls of Sonnet and of Haiku | 109 and 93, 92 and 99 | 71 and 75 |
| Messages to the person | 15 and 15 | 15 |
| The list was right, of the time | 92 and 90 % | 88 % |
| Results approved that were already old | 0 and 0 | 1, in a part's own thread |

In ways 1 to 4 one or two old results were approved in each run. In way 5 none was, because the one who asks is also the one who keeps the list.

In both ways the same command that writes the list also sets the checklist of the main thread, so the two cannot differ. This is what the person sees there:

![The main thread with one line for each part](pictures/overview.png)

### The watcher

The watcher is a program and not an agent. Every 5 seconds it compares the list with what the agents do. When a part is being built by the list, and its agent has done nothing for 25 seconds, it writes to the main agent. The pretend person waited 200 seconds before they would ask.

| After the stop | Run c | Run d |
| --- | --- | --- |
| The watcher writes | 27 s | 30 s |
| The main agent tells the part to go on | 34 s | 36 s |
| The part has its pull request | 48 s | 50 s |
| The person had to ask | no | no |

It wrote once without need in run d, about a part that was not stopped.

**Two runs before these, a and b, prove nothing about it.** The watcher noticed the stop after 28 and 31 seconds, but its message was refused, and the program hid the refusal. It carried the name of the session that had started the whole test, and the Inbox of the test did not know that name. The main agent went on only after the person asked. So a watcher must not carry the name of a session, and a refused message must be seen.

## What this teaches

- **The list lags in every way.** The main agent writes it after it is woken, one message at a time. The longest gaps were a part that was ready and not yet shown so, up to 71 s.
- **Nothing wakes the main agent when a part goes quiet.** In eight full runs with several agents and no watcher it noticed twice by itself. In the other six the person had to ask. A message to a stopped agent starts it again, and it went on from its files each time.
- **A yes has to name what it approves.** See below. In a thread that all share, it matters most.
- **A swarm in one thread goes against the grain.** Plannotator gives each started agent a thread of its own, and only a rule keeps the agent out of it. The rule had to stand in the words that start the agent.
- **A result can be old by the time of its yes.** In every way the person approved a result that their own change had just made old. In ways 1 and 2 they were asked again. In ways 3 and 4 the parts only reported the repair, so what went out was not what had been approved, until the check of the whole. A changed part has to ask again.
- **A blocked agent has to say so to the person.** Else everybody waits in silence.

## What went wrong first

| Run | What happened | What was changed |
| --- | --- | --- |
| Way 4, first | It worked, but each part opened a second thread | Each agent can ask for the id of its thread |
| Ways 1 and 3 | The pretend person broke | The program |
| Way 2, first | A part took a late yes to its plan as the yes to its result. The automatic check of Claude Code stopped it, rightly, and all agents then waited | A yes names what it approves, and a blocked agent writes `BLOCKED` |
| Way 2, second | It worked, but three of the four parts wrote into their own threads, so it was no test of one thread | The words that start a part name the thread |

The numbers of ways 1 to 4 are from the runs after these. Ways 1, 3 and 4 ran side by side, before the change about the yes. Way 2 ran alone, after it.

## What it does not show

- **How it feels.** The person here is a program.
- **Which way is better by a little.** One run each, and runs differ. Only large differences mean something: the time and use of way 1, and the 23 messages of way 3.
- **Large work.** The parts take a minute each, so starting an agent costs more than it gives. With parts of hours, way 1 would take the longest, and its one session would be shortened many times.
- **A stop in way 1.** It came after the last part was built.
- **A stop at another moment.** With the watcher, only the agent of part 4 was stopped, and always while it was building.
- **GitHub and OpenSpec.** The list was a file, and pull requests were a stand-in.
- **The real guides of Towpath,** and another agent than Claude Code.

## Run it

```sh
sh try_lab.sh                                   # the tools of the agents, without any agent
PLAYWRIGHT=<folder with node_modules/playwright-core> python3 run.py <way 1 to 6> <folder for the results>
WATCH=1 NUDGE=200 python3 run.py 6 <folder>          # with the watcher, and a person who asks late
python3 judge.py <folder for the results>
```

`run.py` starts sessions of Claude Code on your account. It has a Plannotator of its own, removes everything afterwards, and checks that yours was not touched. [ways.json](ways.json), [main.md](main.md) and [part.md](part.md) are what the agents read, and [lab.py](lab.py) is their one command.
