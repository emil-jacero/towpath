# Things to research and try

The running list of subjects to look into before they are designed. Add a new subject at the end. When a subject gets a note or an experiment of its own, link it from its row. When it is settled, move it to the second table and say where the result is.

## Open

| Subject | What to find out | Note or source | Added |
| --- | --- | --- | --- |
| Verify in one session or two | Whether one session can hold the work to its rules and also use it as a person, or whether that takes two. Use a case that the writer of the guide has not seen. | [Starting from files](experiments/start-from-files/README.md) | 2026-12-22 |
| Build and Ship from files alone | Whether these two phases can start from the thread folder as Verify can, and what else they need in it. | [Starting from files](experiments/start-from-files/README.md) | 2026-12-22 |
| The plan: OpenSpec or a form of our own | Write the plan of the same two tasks both ways, a small one and a large one, and compare what the person must read and what the agent uses. | [First sketch](first-sketch-2026-12-21.md) | 2026-12-22 |
| Example projects for the recordings | Which small project is new and which already has code, so that a recorded thread is short, real enough, and free of private data. | | 2026-12-22 |
| How results are compared | What the eval suite measures: known faults found, questions asked, time that the person waits or is waited for, and tokens. How many runs it takes before a difference means something. | [Advice from Anthropic](advice-from-anthropic.md) | 2026-12-22 |
| `claude plugin eval` and other eval tools | Whether a tool that exists can run the recordings, so that we do not build one. | | 2026-12-22 |
| `/goal` in Build | Whether it keeps the agent going to a stated end, and how a person starts it with little effort. | [Advice from Anthropic](advice-from-anthropic.md) | 2026-12-22 |
| Which acts a guard can stop | A rule matches the text of a command, so another spelling can slip through. Find out what a hook can see, and what must be stopped somewhere else, such as on GitHub. | [Advice from Anthropic](advice-from-anthropic.md) | 2026-12-22 |
| Keeping a pinned version pinned | Plannotator can be installed in a fixed version, and it also has an `update` command. Find out what can move the version, and whether running it in a container helps. | [Features of Plannotator](plannotator/features.md) | 2026-12-22 |
| One thread with several changes | How the thread folder holds several changes in several repos, and what each change needs from the whole. | [The Software Factory](https://github.com/emil-jacero/loom-design/blob/main/docs/software-factory.md#a-thread-with-several-changes) | 2026-12-22 |
| Work that is not software | Take one real operations task and one text through the four phases, and see where they do not fit. | [What Towpath is](../docs/what-towpath-is.md#not-only-software) | 2026-12-22 |
| What moves over from Idea to Code | Which skills are good as they are. Each is held against the advice on rules, and changed little. | [What to remove](idea-to-code/what-to-remove.md) | 2026-12-22 |
| Before this repo is public | Read every research note for private names and for numbers that say too much. The notes on Idea to Code name other projects of the owner. | | 2026-12-22 |

## Settled

| Subject | Result | Where it is written | Settled |
| --- | --- | --- | --- |
| Starting Verify from files alone | It works. What is found depends on the job that the guide gives | [The experiment](experiments/start-from-files/README.md) | 2026-12-22 |
| What Plannotator can do | A list of every feature, and when each came | [Features](plannotator/features.md), [history](plannotator/history.md) | 2026-12-21 |
| Who writes the question cards | The agent, in Plannotator's own format, with a short form to follow | [The options at work](idea-to-code/plannotator-options-at-work.md) | 2026-12-21 |
| What to cut from Idea to Code | Start over with four short guides, forms and guards | [What to remove](idea-to-code/what-to-remove.md) | 2026-12-22 |
| The name | Towpath | [The names that were checked](names.md) | 2026-12-22 |
| The place next to Loom | Towpath takes the place of the Software Factory, and starts for one person around Claude Code | [What Towpath is](../docs/what-towpath-is.md#where-it-comes-from-and-where-it-goes) | 2026-12-22 |
