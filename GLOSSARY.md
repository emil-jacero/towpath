# Towpath

The words of Towpath, each with one meaning. Where [Loom](https://github.com/emil-jacero/loom-design/blob/main/GLOSSARY.md) has the same thing, the word is the same.

## Language

### The work

**Thread**:
One piece of work from the idea to the finished result, with everything that belongs to it. It outlives every session. Towpath always says thread, in its guides, documents, issues and messages. Idea to Code calls the same thing a run, and the notes about it in `research/` keep that word.
_Avoid_: Run, task, ticket

**Main thread**:
A thread that carries work too large for one thread. It holds the plan of the whole and the list of the parts, and brings them out together. It builds nothing itself.
_Avoid_: Parent, epic, project

**Part**:
One thread of a larger piece of work, in one repo and with an agent of its own. The list of the parts says where each one stands and what it needs.
_Avoid_: Subthread, child, subtask

**Swarm**:
How the agents of one large work talk with each other, behind the ghost of the main thread in the Inbox. Only the person can begin it, with `/swarm`. It is a part of Plannotator, and Towpath uses it as it is.

**Workspace**:
The folder that holds the checkouts of several repos. A main thread stands there, and the table `[workspace]` in its `towpath.toml` says how the parts are held together.
_Avoid_: Monorepo, project

**Forge**:
A server that holds repos with their pull requests and issues. In the documents of Towpath it is a Forgejo of one's own, and GitHub is called by its name.
_Avoid_: Instance, git host

**Agent program**:
What runs the agent: Claude Code or Antigravity (`agy`). A thread can go from one to the other.
_Avoid_: Harness, client, tool

**Phase**:
One of the four large parts of a thread: Idea, Build, Verify and Ship.
_Avoid_: Step, stage

**Gate**:
A point where the thread waits for a decision of the person. There are two: the plan and the result. A repo can leave out either.
_Avoid_: Checkpoint, approval step

**Autonomy**:
How far the agent goes by itself, from the idea to the checked result. It has four steps: `phases`, `gates`, `design` and `full`. Who reviews and who ships is not part of it.
_Avoid_: Mode, level

**Risks**:
The document of a result that the person judges by. It names the few places where a fault would hurt, five at most, each with its code and its proof. A change that could not hurt has none.
_Avoid_: Guided review, code review

**How it works**:
The document that explains what a result brings that is new. It follows one real case through the change, and asks for nothing.
_Avoid_: Walkthrough, tour

**Critical decision**:
A decision that costs much when it is wrong, such as one that spends money or cannot be undone. There are six kinds. The setting `ask` says which of them go to the person at every step of autonomy.

**Level**:
How far a decision reaches: Product design, Architecture design, Program design, or the order of the work.
_Avoid_: Layer

**Kind of work**:
What sort of result a thread makes, such as a software change, an operation or a text. It says what counts as proof. A repo can name kinds of its own in its settings, and say who reviews and ships each.
_Avoid_: Category, domain

**OpenSpec change**:
A folder in the repo that says exactly what one piece of the work does: why, the behaviour with its scenarios, the design and the tasks. It is written only where the settings ask for it, and archived in Ship. The plan says the same in short, and is what the person approves.
_Avoid_: Proposal, spec

**Thin whole**:
The first piece of software work: one simple case through everything, from what the user does to what is kept.
_Avoid_: Walking skeleton, tracer bullet, slice

**Session**:
One conversation of an agent, from its start to its end. A thread can have many.
_Avoid_: Thread, run

**Person**:
The human who decides. The plural is people.
_Avoid_: User, owner, human

### The parts

**Guide**:
A short text for one phase: what to reach, what must hold, and why. It does not list steps.
_Avoid_: Skill, prompt, instruction

**Form**:
A short pattern for one kind of writing: a question, a message, a plan or a report.
_Avoid_: Template, format

**Guard**:
A small program that stops an act that cannot be taken back.
_Avoid_: Rule, check, lint

**Helper**:
An agent that another agent starts for one job, such as the whole of Build. It talks with the agent that started it, never with the person.
_Avoid_: Subagent, worker

**Settings**:
What a repo says in its file `towpath.toml` about how Towpath behaves there. A thread can differ from it. What gives the agent more freedom counts only once the person has pressed a button for it.
_Avoid_: Options, preferences

**Card of the end**:
The question with "Archive and close" and "Keep" that follows the person's last yes. After "Archive and close" the conversation leaves their list, and the agents of the thread leave the list of agents.
_Avoid_: Archive prompt, closing question

**Keeper**:
A small program that saves something that would be lost.
_Avoid_: Capture, logger

**Installer**:
The program that puts Towpath and its Plannotator on a computer, in a fixed version. It asks for a lowest version of what the computer brings itself.
_Avoid_: Setup, plugin

### What is kept

**Thread folder**:
The folder that holds everything about one thread. A session can start from it alone.
_Avoid_: Run folder

**Journal**:
The file in the thread folder that says what was asked, answered, decided and done, and what comes next.
_Avoid_: Log, ledger

**Project knowledge**:
What a project keeps for later threads: decisions, words, standards, and how to start and try the project.
_Avoid_: Memory, context

**Finding**:
Something that the work saw and that is worth knowing later: a smell, a weakness, a broken tool, a rule that got in the way.
_Avoid_: Issue, lead

**Debt**:
A finding about the project that was not fixed. Only a person starts work on it.
_Avoid_: Backlog

### Getting better

**Recording**:
A copy of a thread folder and its project, taken at the start of a phase, from which that phase can be run again.
_Avoid_: Snapshot, fixture

**Eval suite**:
The program that runs recordings again, with and without a change to Towpath, and compares the results.
_Avoid_: Tests, benchmark
