# Things to research and try

The running list of subjects to look into before they are designed. What Towpath should be able to do later stands in the [issues with the label enhancement](https://github.com/emil-jacero/towpath/issues?q=is%3Aissue+label%3Aenhancement). Add a new subject at the end. When a subject gets a note or an experiment of its own, link it from its row. When it is settled, move it to the second table and say where the result is.

## Open

| Subject | What to find out | Note or source | Added |
| --- | --- | --- | --- |
| A harder example for Verify | Every try finds all 8 faults in the laundry room, so it cannot show whether a change to the guide helps. Find one whose faults are missed half of the time. A candidate is the installer as it stood after Build, commit `6e80d49`: ten real faults are known. Most need Docker to be seen, and a session under test has none. | [The first guides](experiments/first-guides/README.md), [the first real thread](experiments/first-real-thread/README.md) | 2026-12-22 |
| A fair test of the Idea guide | It was changed after seeing the laundry room. Try it on a project that it was not written against, and up to the finished plan. | [The first guides](experiments/first-guides/README.md) | 2026-12-22 |
| The second example | Which work that is not software makes a good recorded thread. The owner wants one of each, and the software one first. | | 2026-12-22 |
| How results are compared | What the eval suite measures: known faults found, questions asked, time that the person waits or is waited for, and tokens. | [How many runs it takes](eval-tools.md#how-many-runs-a-comparison-needs) | 2026-12-22 |
| `/goal` in Build | Whether it keeps the agent going to a stated end, and how a person starts it with little effort. | [Advice from Anthropic](advice-from-anthropic.md) | 2026-12-22 |
| Which acts a guard can stop | A rule matches the text of a command, so another spelling can slip through. Find out what a hook can see, and what must be stopped somewhere else, such as on GitHub. | [Advice from Anthropic](advice-from-anthropic.md) | 2026-12-22 |
| Keeping a pinned version pinned | Plannotator can be installed in a fixed version, and it also has an `update` command. Find out what can move the version, and whether running it in a container helps. | [Features of Plannotator](plannotator/features.md) | 2026-12-22 |
| One thread with several changes | How the thread folder holds several changes in several repos, and what each change needs from the whole, and what can go on at the same time. | [Issue 3](https://github.com/emil-jacero/towpath/issues/3), [the Software Factory](https://github.com/emil-jacero/loom-design/blob/main/docs/software-factory.md#a-thread-with-several-changes) | 2026-12-22 |
| Work that is not software | Take one real operations task and one text through the four phases, and see where they do not fit. | [What Towpath is](../docs/what-towpath-is.md#not-only-software) | 2026-12-22 |
| What moves over from Idea to Code | Which skills are good as they are. Each is held against the advice on rules, and changed little. | [What to remove](idea-to-code/what-to-remove.md) | 2026-12-22 |
| Tests, specs and documents | **Due after five real software threads.** Whether the third helper of Verify finds what the others do not, and whether tests from another agent are worth their time. What to count stands in the note. | [What there was before](tests-specs-and-docs.md) | 2026-12-25 |
| Before this repo is public | Read every research note for private names and for numbers that say too much. The notes on Idea to Code name other projects of the owner. | | 2026-12-22 |

## Settled

| Subject | Result | Where it is written | Settled |
| --- | --- | --- | --- |
| The plan: OpenSpec or a form of our own | Both, without a comparison: a short plan that the person approves, and an OpenSpec change for each piece where a repo wants it | [Decided](../docs/architecture.md#decided) | 2026-12-25 |
| Verify in one session or two | Two jobs. On a hard case each finds real faults that the other misses | [The first guides](experiments/first-guides/README.md#one-job-or-two) | 2026-12-22 |
| The four phases on real work | They work. Five gaps in the guides were closed | [The first real thread](experiments/first-real-thread/README.md) | 2026-12-22 |
| All four phases from files alone | They can | [The first guides](experiments/first-guides/README.md) | 2026-12-22 |
| A tool to run the recordings | Harbor, when a pretend person is needed. A short script until then | [Eval tools](eval-tools.md) | 2026-12-22 |
| Starting Verify from files alone | It works. What is found depends on the job that the guide gives | [The experiment](experiments/start-from-files/README.md) | 2026-12-22 |
| What Plannotator can do | A list of every feature, and when each came | [Features](plannotator/features.md), [history](plannotator/history.md) | 2026-12-21 |
| Who writes the question cards | The agent, in Plannotator's own format, with a short form to follow | [The options at work](idea-to-code/plannotator-options-at-work.md) | 2026-12-21 |
| What to cut from Idea to Code | Start over with four short guides, forms and guards | [What to remove](idea-to-code/what-to-remove.md) | 2026-12-22 |
| The name | Towpath | [The names that were checked](names.md) | 2026-12-22 |
| The place next to Loom | Towpath takes the place of the Software Factory, and starts for one person around Claude Code | [What Towpath is](../docs/what-towpath-is.md#where-it-comes-from-and-where-it-goes) | 2026-12-22 |
