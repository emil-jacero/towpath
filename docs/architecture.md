# The architecture of Towpath

> **Draft of 2026-12-22.** No part of this is approved yet. The open points stand at the end, each with what I lean to.

This document says which parts Towpath has, what each is for, and what each may know about the others. What it is for and for whom is in [What Towpath is](what-towpath-is.md). The words are in the [glossary](../GLOSSARY.md).

![The parts of Towpath, and what they talk to](../diagrams/parts.png)

## Five principles

1. **A thread is its folder.** Everything that the work needs to go on stands in files. A session is only the worker that has the folder open at the moment.
2. **Words for judgement, programs for the rest.** A guide says what to reach and why, and the agent finds the way. A program does two things only: it stops what cannot be taken back, and it saves what must not be lost.
3. **Use what is there.** Claude Code does the work, Plannotator talks with the person, git keeps the history. Towpath builds what none of them has.
4. **Decide once, and write it where the next thread looks.**
5. **A rule must earn its place.** It comes in after the same problem was seen twice, and it stays only if the recordings show that it helps.

### Why the first one carries the most

If a phase can start from the folder alone, four things follow from it.

```mermaid
flowchart LR
    F["Each phase can start from the folder alone"] --> A["A session can die, and a new one goes on"]
    F --> B["A copy of the folder is a recording"]
    B --> C["The eval suite can start at any phase"]
    F --> D["Verify reads the work with fresh eyes"]
```

It was also the riskiest one, so it got [the first experiment](../research/experiments/start-from-files/README.md). A fresh session could start Verify from files alone. What it found depended on the job that its guide gave.

### Where the line between words and programs goes

Two sources seem to say opposite things. [Anthropic's advice](../research/advice-from-anthropic.md) is to cut rules and trust the agent. The [research on threads](https://github.com/emil-jacero/loom-design/blob/main/research/what-a-thread-is.md) in the design of Loom lists many cases where a rule in words was not kept. Both hold, for different things.

| What went wrong in Idea to Code | What it is | What Towpath does |
| --- | --- | --- |
| A shortened conversation lost the name of the thread and the next step | Something was lost | A program saves it |
| An approval was bound to no version of the work, so the work could change after it | Something cannot be taken back | A program stops the merge or the push |
| A question card had no reason or no drawbacks | A matter of quality | Words: a pattern to follow |
| The agent asked too much, or in the wrong order | Judgement | Words: the guide of Idea |

The question to ask is: *if the agent gets this wrong once, can you take it back?* If yes, it stays words.

## The parts

| Part | What it does | What it is made of |
| --- | --- | --- |
| **Installer** | Puts Towpath and its Plannotator on the computer, in a fixed version. Checks them, updates them, removes them. Asks for a lowest version of what the computer brings itself | A program |
| **Guides** | One short text for each phase: what to reach, what must hold, and why | Text |
| **Forms** | One short pattern each for the journal, a question, a message, a plan, a report and the text of a pull request. One more says how far the agent goes by itself, and one how an OpenSpec change is written and archived | Text |
| **Guards** | Stop an act that cannot be taken back | Small programs that Claude Code and git call before an act |
| **Settings** | Say how Towpath behaves in one repo: how far the agent goes by itself, how many helpers it uses, who reviews and ships, which model builds and verifies, where decisions are kept. Every field is in [the reference](configuration.md) | The file `towpath.toml` in the repo, and one program that reads it |
| **Parts** | Hold large work together: the list of its parts, their agents, the watcher, the check of the whole and the way out. [Large work](large-work.md) says how it is used | One program, `parts.py`, with `agent.py` and `permission.py` beside it, one guide and one form |
| **Cluster** | Runs threads in a Kubernetes cluster: a command that makes one, a manager with a page, and a sandbox for each thread. [Towpath in a cluster](in-a-cluster.md) says how it is used, [the module](../cluster/module/README.md) how it gets into a cluster of your own | The folder `cluster/`: Python for the command, Go for the manager and the program in the sandbox, an OPM module |
| **Helper type** | `towpath-worker`: does one job of a phase, such as the whole of Build or one piece of it, with the model that the settings name. It talks with the agent that started it, never with the person | Text, with the guards and the keeper in its head |
| **Keepers** | Save what must not be lost, such as the state of the thread before a conversation is shortened | Small programs. Claude Code or a guide calls them at fixed moments |
| **Thread folder** | Everything about one piece of work | Files |
| **Project knowledge** | What later threads must know: decisions, words, standards, how to run and try the project | Files in the project |
| **Findings** | What was seen on the way and not fixed | Files |
| **Recordings** | Copies of a thread and its project, taken at the start of each phase | Files |
| **Eval suite** | Runs recordings again, with and without a change to Towpath, and compares | A program |

Three things in the picture are not part of Towpath: Claude Code, Plannotator, and the world that the work changes, such as a repo or a server.

### What each part may know

These limits keep a change in one place from spreading. The first one answers the problem that started this project: Plannotator changes often, and each change cost work in Idea to Code.

- **Only the forms know how Plannotator writes a question.** A guide says "ask", and never how. When Plannotator changes its format, one form changes. When Plannotator is off, the same question goes to the chat.
- **The form of `autonomy` says what each step means.** A guide names a step only where the agent does something else at that very place, such as the command to type at `phases`. So a new step changes the form, and the places that `grep -rn autonomy guides` shows.
- **Only the form for a pull request knows how GitHub is told about it.** A guide says when it is opened and what it shows.
- **Only the form `openspec.md` knows how an OpenSpec change is written, shown and archived.** The guides say when, and no program of Towpath reads or writes one. That the list of a large work can stand in an OpenSpec store is another matter, and `parts.py` knows that.
- **Who writes the tests has not seen the code, because it is not there yet.** The helper gets the thread folder with the plan, the project with the change, and the name of its piece. It hears nothing of how the builder wants to go about it. What the change says about the design it can read.
- **One program reads the settings,** `repo.py`, for the guides and for the guards. So the two cannot understand the file differently.
- **Only `parts.py` knows how the agents of [large work](large-work.md) are reached,** where their list is kept and how the overview is set. A guide says "tell part 3", and never how.
- **Only `agent.py` knows which program an agent is,** and how it is started, woken and stopped. `parts.py` asks it, and sees a number and a state.
- **`permission.py` knows the main thread and the number of its part,** and nothing of the list. It is the one other program that writes a question the way Plannotator reads it, because no agent may come between the command and the person.
- **Only `repo.py` brings work out for the agent.** A guide never writes a push to the main branch or a merge itself.
- **The settings of a repo know nothing of a thread.** Which kind of work a thread is stands in its plan. That a version was approved stands in a note in git.
- **Only the installer knows versions.** The journal form knows one command of it, `towpath check --short`, and the guide of the setup another one, `towpath check --newer`. Both pass on what it says.
- **Only the installer knows that Plannotator runs in a container.** For everything else it is the command `plannotator`.
- **Project knowledge knows nothing of Towpath.** The one file that does is `towpath.toml`. The rest is plain text that a person or another tool can read, and it stays useful if Towpath is removed.
- **A guide does not name another guide's inside.** What one phase hands to the next is in the thread folder, and nowhere else.
- **In a cluster, only the manager starts, wakes and puts to sleep.** The Inbox there can start no session, and a sandbox knows of no other one.
- **A sandbox holds no token.** Substrate's gateway puts them in on the way out, and the manager can write a token but not read it.
- **`towpath cluster` knows Hetzner and Talos, and the module does not.** So the module fits into a cluster that somebody else made.
- **The eval suite uses Towpath as a person's computer would.** It has no back door, so what it measures is what people get.

## Where things are kept

| Place | What is there | How long |
| --- | --- | --- |
| The computer, outside every project | The installed guides, forms, guards and tools | Until the next version |
| The thread folder, outside every repo | The journal, the plan, evidence, reports and saved sessions of one thread | For good, because later analysis reads it |
| `~/.towpath/to-archive/` | Which conversations of finished threads wait until the person has read or answered them | Until they are archived, or the person wants something else |
| `~/.towpath/allowed/`, outside every repo and thread folder | What the person allowed a thread by their press | Until the thread ends. Then it moves into the thread folder |
| The project | Decisions, glossary, standards, how to start and try it, and its settings for Towpath. With OpenSpec also its specs, and one change for each piece of work | As long as the project |
| This repo | The example recordings, all research and all experiments | For good |

### The thread folder

```text
<thread>/
  journal.md    what was asked, answered, decided and done, in every phase, and what comes next
  plan.md       what is wanted, how it is proved, and the pieces of the work
  thread.toml   what this thread wants to be different from the repo
  evidence/     research, experiments, pictures, and the output of each check on a real system
  findings.md   what was seen on the way and left alone
  reports/      what Build made and what Verify found
  saved/        the sessions, the messages and their files, copied at the end for later analysis
```

A thread can hold more than one change, in one repo or several. Then each change gets its own line in the plan.

### Decisions at their level

A decision is kept at the level where it was made. A thread reads the levels above its work first, and asks only what they leave open.

| Level | What is decided there | For a grant application it would be |
| --- | --- | --- |
| **Product design** | What it does for its user, and what it leaves out | What we want money for, and what we will not promise |
| **Architecture design** | The parts, and how they meet | The chapters, and which claim stands in which |
| **Program design** | One part, as the others see it | One chapter, with its sources |
| **The order of the work** | The pieces, and which comes first | What is written first, and who must read it |

## One thread, step by step

```mermaid
sequenceDiagram
    participant P as Person
    participant A as Agent
    participant T as Thread folder
    participant K as Project knowledge
    P->>A: an idea
    A->>K: what is already decided?
    A->>P: questions, only on what is open
    P->>A: answers
    A->>T: the plan
    P->>A: gate 1: the plan is right
    Note over A,T: a new session can take over here
    A->>K: for each piece: an OpenSpec change, where the repo wants it
    A->>T: Build, piece by piece, the tests first
    Note over A,T: and here
    A->>T: Verify: hold it to the plan, use it, look at tests, specs and docs, and report
    Note over A,T: and here
    A->>K: archive the changes, so that the specs follow
    P->>A: gate 2: the result is right
    A->>K: decisions that later threads need
    A->>T: findings, copies of the sessions and the messages
```

## How Towpath gets better

```mermaid
flowchart LR
    F["Findings from many threads"] -->|"the same thing twice"| C["A change to a guide, a form or a guard"]
    C --> R["Run the recordings, with and without it"]
    R -->|"better"| K["Keep it"]
    R -->|"no better"| D["Drop it"]
```

- **Inside a thread:** a decision or a correction is written down when it is made, and the next thread reads it.
- **Between threads:** the finished threads are read together, to see what happened again and again. What happened *after* a thread counts most: what had to be undone, what broke, what needed a second fix.
- **When a new model comes out,** the recordings run again. A rule that the new model does not need goes away.

## What is built first

**1. An experiment: can a phase start from files alone?** Done on 2026-12-22, and the answer is yes, with limits: [the experiment](../research/experiments/start-from-files/README.md). The plan for it was: take one finished change of Idea to Code in which Verify found a real fault. Put the repo and the thread folder back to the moment before Verify. Start a fresh session there, more than once, and see whether it finds the fault. There are two ways to compare: from the files alone, and from the stored session of Claude Code.

This uses a real thread, so its files stay on one computer. The result and the scripts go to `research/experiments/`.

**2. The four guides and the forms, with one example to try them on.** The example is a small software project with a recorded thread and planted faults. Whoever writes the guides does not see the answers. [A short script](../install.sh) puts the guides in place.

**3. The guards.** They are in: [guards and keepers](guards.md).

**4. The eval suite,** with a second example that is not software, and a pretend person who answers the questions of Idea. [Which tool runs it](../research/eval-tools.md) is looked into.

**5. The installer.** It is in: [the installer](installer.md).

## Decided

About the settings of a repo. What concerns the guards stands in [guards and keepers](guards.md#decided).

| Decision | Why |
| --- | --- |
| Settings stand under `[<kind of work>.<phase>]`, and the kind `default` counts for all work | One repo holds several kinds of work. Another kind names only what differs |
| The repo names its kinds itself, each with one sentence. The agent picks one, and the plan names it | No list of ours fits every repo. No program can check the choice, so the person approves it with the plan. At `autonomy = full` nobody does, and the message with the plan names it |
| The final review has three forms: guided, a summary to approve, or none. Without a file it is guided, and the person ships | The owner of a repo decides how much they look at. A repo that says nothing keeps everything with the person |
| From 500 added lines on, the guided review comes as up to three, for code, tests and docs, each with a verdict. Below that it is one | In 8 of the first 10 reviews, tests stood between the code. A small change split in three costs only presses. None of the changes so far had between 240 and 946 lines, so 500 is a guess between them |
| A chapter is one subject, the most important first, and each file stands there once. Not a chapter for each piece of the plan, as Idea to Code has it | You approve what goes out, not the way there. The pieces of a plan mostly change the same files |
| The top of a review says where the risk is, where the proof stands or that there is no test, and where one can stop. Each chapter of code and tests has the same map, with other marks | The person asked for the map in every chapter: it helps to find one's way, and shows what is critical |
| With several reviews the merge button comes when all are approved. With one it stands beside the review | In 6 of the first 10 reviews the merge came before the verdict, once after 1.2 minutes for 947 lines. The person wanted a small change to stay one press |
| No program cuts the change or checks a guide. Idea to Code has two for that, with about 800 lines | They need marks in the commits that Towpath does not make. `git diff` with lists of files does the same |
| A second agent holds each guided review against the change before you get it, also a small one. Not with `helpers = "none"` | Each time that this was tried, something in the review was not so, and mostly a fault of the change itself came out too. What a review calls safe is skipped. The person decided it |
| With `review = "automated"` the agent still asks when a fault is left, a point was not proved as the plan wants, or the result differs from the plan in what the person gets | The yes to the plan is the only one in this form. In a trial the agent brought out more than the plan held |
| How many helpers work is a setting of its own with four steps, and the checks of Verify are the default | Fresh eyes find what the builder does not see. In one trial more helpers took longer and cost more, and the main conversation stayed smaller where helpers built |
| A model or an effort that is named for a phase always means a helper | A running session cannot change its own model. Who wants no helper sets the name to `session` |
| The copies at the end of a thread are always made, and `archive` says only whether the conversation leaves the list. One with something unread stays | Claude Code deletes old sessions. At `full`, the summary in the conversation is all that the person gets |
| The plan is a form of our own, and OpenSpec changes hold the detail where a repo wants them. Not OpenSpec as the plan | The person approves something short, and it fits work that is not software. The repo still keeps what was asked and designed, and its specs follow |
| Each piece has a change of its own, written just before it is built | It rests on what is there, and not on a guess |
| Ship archives the changes, before the person reviews. Not Build, and not after the yes | Until then a repair corrects the open change. The yes holds for one exact version, and an archive afterwards would make another one |
| Another agent writes the tests, before the code. The builder may correct one that is wrong, and says so | It cannot copy a mistake from the code. A lock on test files in Idea to Code once blocked a fix |
| Verify has a third job, for tests, specs and documents | The two others are not told to look there. [Whether it is worth its price](../research/tests-specs-and-docs.md) is looked at after five real threads |
| Idea and Ship have no model of their own | Idea's session runs already when it reads the file, and Ship is mostly a talk with the person |
| A guide sets up the file with the person. It asks four things and shows the whole file. When the defaults fit, there is no file | The setup of Idea to Code asked about 30 questions for each repo |
| No setting is taken from `i2c.yaml` | It belongs to another tool. In trials the agent weighed the two against each other, and once did not ship because of it |
| How far the agent goes is one value for the whole thread, and no program checks it. In trials the agent kept to it | A program sees a merge, but not whether a choice was a critical one |
| Critical decisions go to the person at every step of autonomy, and a repo can leave each of the six kinds to the agent | A wrong one costs more than a question. In some projects the person wants even those decided |
| A value of `autonomy` that is not understood counts as `phases`, one of `ask` as all six, and so does a file that cannot be read | A wrong letter must not open a door |
| At `full`, work goes out without a review only when the plan went to Plannotator before | In trials the chat showed only a short version of what the agent wrote while it worked. Then nobody could stop the work before it was out |
| A thread can differ from the file. What is looser counts only after the person's press, never by words alone | In trials the agent took words for a yes also where its guide told it to ask first. A press can be checked by a program, [guards](guards.md) |
| What is more careful than the file counts without a press, and so does going back | Nobody has to confirm that they want to be asked |
| What a thread wants stands in its folder, and what the person allowed stands outside of it | The agent writes in the thread folder all the time. A wish there is not a permission |
| No field for the name of the main branch | The server knows it |

About [Towpath in a cluster](in-a-cluster.md):

| Decision | Why |
| --- | --- |
| Each session runs in a sandbox of [Substrate](https://github.com/agent-substrate/substrate), with its Inbox and its terminal in it | It has walls of its own, and sleeps without costing memory. A question can wait for days |
| Substrate has to be there before Towpath. The module does not bring it | Others may use it too. Without it the pod cannot start, so the message stands in the terminal of who installs, and not on the page |
| Projects and threads are objects of Kubernetes, and the manager keeps no list of its own | One truth for the page, `kubectl` and a cluster that is kept in git. It survives a restart without code of ours |
| A project has one or more repos, and one GitHub account | The gateway tells hosts apart, not repos. So one session cannot act as two accounts on github.com |
| Sessions act as the person's own GitHub account. The guides and the guards keep one from merging its own pull request, and nothing stops one that wants to | The person decided it. A second account, whose work the person approves, can come later |
| One thread is one agent there. `parts.py` refuses to start others | Plannotator would start them inside the sandbox of the main thread. The manager would not see them, and could put it to sleep while they work |
| Three places for work and one more for reading. Who waits gets a place in the order of the answers | The person wanted about three, and no more than the server can hold. A question must open also when all three work |
| Whether a session works is told by the hooks of Claude Code, and by its processes for commands | Nothing else knows it. An interruption and a helper in the background each have an event of their own, and both were missed at first |
| The page and the Inbox join the tailnet through Tailscale's library in the manager | Beside a pod without a network device, Tailscale's own program passes every port on to it. So each device of the tailnet could have gone around the login |
| Claude Code is in neither image. Each sandbox fetches the version that Towpath names | Its makers keep all rights. So both images can be public |
| The first process of a sandbox clears away what has ended | Git leaves many processes behind. In a real thread they made the session too slow to answer |
| Close deletes the journal, the plan and the evidence with the sandbox, and the page says so before | The person decided it for now. [Keeping them](https://github.com/emil-jacero/towpath/issues/35) comes together with saving work for a lost server |
| A server at Hetzner is made and removed with one command each, and never updated in place | It is for development and tests, and holds nothing that must last |

## Open points

| Point | What I lean to | What it waits for |
| --- | --- | --- |
| **One set of guides, or one for each kind of work?** | One set, in which the kind of work says what counts as proof | The first thread that is not software |
| **How the commands are named.** A command named just `ship` is not loaded, because Claude Code has [one of its own](https://code.claude.com/docs/en/skills) | `/towpath-idea`, `/towpath-build`, `/towpath-verify`, `/towpath-ship`, and `/towpath-setup` for the settings of a repo | The design of the interfaces |
| **The language of the programs** | `sh`, and Python where a file with structure is read or changed. The installer and the guards are made so | What the eval suite must do |
| **`/goal` of Claude Code** keeps the agent going until something is true. A person has to type it | Try it for Build, where "done" can be stated | An experiment |
| **How much one thread reads of the project knowledge** | Little: an index first, and the rest when it is needed | The recordings of the eval suite |
| **Docker for a session in a cluster** | A pod of its own beside the sandbox, reached over the network | [#22](https://github.com/emil-jacero/towpath/issues/22) |
| **Which websites a session in a cluster may reach.** Today it is every one over HTTPS | A list for each thread | [#24](https://github.com/emil-jacero/towpath/issues/24) |
| **Old templates in Substrate.** Each new image or setting makes one, and nobody removes the old ones | The manager removes those that no session uses | Somebody whose storage they fill |
| **A session in a cluster that wants to wake itself,** by a loop or a planned time, sleeps through it | The manager reads the time from Claude Code's `Stop` event, and wakes it then | The first thread that needs it |
