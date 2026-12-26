# What Towpath is

> **Draft of 2026-12-22.** No part of this is approved yet. The open points stand at the end.

Towpath takes a piece of work from an idea to a finished result. An agent does the work, and a person decides.

The name comes from canals. A towpath is the path beside the water from which a boat is led. The boat moves on its own stretch by stretch, and it stops at each lock until someone opens the gate. In Towpath the agent moves the work, and the gates belong to the person.

![The parts of Towpath, and what they talk to](../diagrams/parts.png)

## The problem

An agent such as Claude Code can do a large piece of work alone. Five things still go wrong.

| What goes wrong | What it costs |
| --- | --- |
| The agent starts to build before the right questions are asked | The wrong thing, built well |
| It forgets what was decided in an earlier thread | The same question again, or a guess |
| Its session ends or is cut short, and the state of the work is lost | Work done twice |
| It does something that cannot be taken back | Lost work, or a change that nobody approved |
| Nobody can tell whether a new rule for the agent made it better | Rules pile up, and the agent gets slower |

[Idea to Code](https://github.com/emil-jacero/idea-to-code) was built against the first four. It met them with more and more rules, and the fifth problem grew out of that. Its skills hold about 800 KB of text, and of 181 things that its Verify phase found, 5 were about how the result behaves. [What to remove](../research/idea-to-code/what-to-remove.md) has the numbers.

Towpath is a new start, with the same goal and far less in the way of the agent.

## What it does

- **It starts wide and gets narrower.** In a new project it asks many questions. Each decision is written down at its level, so the next thread asks fewer.
- **It runs by itself between the gates,** unless the repo wants more or less of that. The person takes part in Idea, where the direction is set, and in Ship, where the result goes out.
- **It survives the end of a session.** Everything that the work needs to go on stands in files. A new session picks it up from there.
- **It stops what cannot be taken back,** unless the repo leaves it to the agent. A program does that, not a sentence that the agent may miss.
- **It writes down what it finds on the way:** code smells, debt, broken tools, a rule that got in the way.
- **It can prove that a change to itself is better.** Recorded threads are run again with the change, and the results are compared.

## The four phases

The picture shows one thread, from the idea to the result.

![One thread, with its four phases and its two gates](../diagrams/one-thread.png)

| Phase | What it must reach | The person |
| --- | --- | --- |
| **Idea** | Everybody knows what is wanted, what is not, and how it will be proved | Answers questions, then approves the plan |
| **Build** | The work is done, piece by piece, and each piece is tried | Is asked only when the plan turns out wrong. Can follow the pieces in a draft pull request |
| **Verify** | The result was used the way a person would use it, and it does what the plan says | Is told what was found |
| **Ship** | The result is out, and what was learned is kept | Reviews the result, and brings it out with a button |

This is how it goes when a repo says nothing. In its file `towpath.toml` a repo can say that the person starts each phase, or that the agent decides more by itself. It can also leave the last act to the agent, or say that finished work goes out without a review. For one thread you can say all of this in your own words. Where the agent gets more freedom by it, you press a button first. [The reference](configuration.md) has every setting.

## Not only software

The phases hold for other work too. What changes is what Idea asks, and what counts as proof.

| Phase | A software change | Operations: replace a certificate | Not technical: apply for a grant |
| --- | --- | --- | --- |
| Idea | What it does, its parts, the order of the work | What is touched, what can fail, the way back | Who reads it, what they ask for, what we claim |
| Build | Code and tests | Try it on the test system | Write the text |
| Verify | Run the changed program | Every service answers with the new certificate | Every claim has a source, every demand of the form is met |
| Ship | Approve, then merge | Approve, then do it on the real system | Approve, then send |

## What it does not do

- **It is no agent of its own.** Claude Code does the work, or [Antigravity](agy.md). Tools like it are better at most things than what one person can build now.
- **It has no window of its own.** Questions, reviews and messages go through [Plannotator](https://github.com/backnotprop/plannotator).
- **It serves one person.** Several people in one project come later.
- **It is no plugin.** It has its own installer, so that it decides which version of each tool it runs with.

## Where it comes from, and where it goes

Towpath takes the place of the Software Factory in the [design of Loom](https://github.com/emil-jacero/loom-design/blob/main/docs/software-factory.md). That document is the vision. Towpath starts smaller, around an agent that exists today, and moves towards it.

| The vision of the Software Factory | Towpath at the start |
| --- | --- |
| The context stays outside the model | Kept, in a coarser form: each phase starts from files, and not from the conversation before it |
| A thread is a record that outlives every session | Kept |
| Four levels of design | Kept |
| Findings and debt are written down | Kept |
| Improvement inside a thread and between threads | Kept. The recordings are the first part of it |
| The harness writes the messages from short calls of the model | Changed. The agent writes them itself, with a short pattern for each |
| The harness keeps the model on the path | Changed. Four short guides say where to go. Programs only stop what cannot be undone and save what must not be lost |
| It is built on the Loom engine | Changed. It is built around Claude Code, and runs in Antigravity too |
| Several people, each with their own view of a review | Later |
| One thread that follows several changes in several repos | Wanted. The folder of a thread leaves room for it from the start |

## Open points

- **How far the four phases stretch.** The table above is a thought. It has been tried on software only.
- **Other agents than Claude Code and [Antigravity](agy.md).** The files of a thread are plain text, so another agent could read them. The hooks and the commands are made for these two.
