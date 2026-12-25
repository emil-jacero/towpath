# The plan

Two people read it: the person, who approves it in a few minutes, and a session that knows nothing else and builds from it. So it begins with what the person decides on, and ends with what only the builder needs.

```markdown
# <what the person will have at the end>

<Two or three sentences: who has which problem today, and what is different afterwards.>

**Kind of work:** <its name in the settings, and what that changes: who reviews and who ships>

**Least sure of:** <the one to three points that are most likely wrong, and what happens then>

## Product design

### How it is used
<One real task from its beginning to its end, as the one who does it sees it. A picture when it can be seen.>

### What must hold
1. <One sentence that can be true or false when somebody looks at the result.>
2. ...

### Left out
- <What somebody could expect and will not get, and why.>

### Decisions
| Decision | Why |
| --- | --- |
| <What was decided. "(yours)" where the person said it> | <The reason> |

## Architecture design
<The parts and what each may know about the others, with a drawing when there are more than two. What is used that exists already. What is kept where. What happens when a part fails.>

### Decisions
| Decision | Why |
| --- | --- |
| ... | ... |

## Program design
<Each new part as the others see it: names, what goes in and comes out, what it refuses.>

### Decisions
| Decision | Why |
| --- | --- |
| ... | ... |

## The pieces
| | What is there afterwards | Proof |
| --- | --- | --- |
| 1 | <something that can be looked at> | <what is done, and what is seen then. Which points of "What must hold" it covers> |

## The way back
<How the result is undone once it is out, or that it cannot be.>
```

- Every point under "What must hold" has a proof in some piece, and a point that no one can see fail is not a point.
- Say each thing once. A second wording of the same rule will differ from the first one sooner or later.
- **Each of the three levels ends with its decisions:** those that could have gone another way and that a builder has to know, each with its reason. Where a point already says the rule, the row names the point and words nothing again. The OpenSpec changes rest on them. What else was possible, and what was said, stays in the journal.
- **How software is cut into pieces:** the first one is a thin whole, one simple case through everything from what the user does to what is kept, because parts that do not fit show there first. Each later piece adds one behaviour that can be tried, the riskiest first. A piece that is only a layer, such as the database, shows nobody anything. Work that is one piece, or that changes no behaviour, is not cut like this.
- **Kind of work** stands there only when the settings of the repo list kinds. Take the one whose sentence fits all of the work, else `default`. No program can check it, so the person approves it here. At `autonomy = full` nobody does, so the message with the plan names it.
- At `autonomy = design` the plan is short. After "Least sure of" stands **Left to the agent:** the choices that somebody would notice and that you made or will make, a line each.
- **Large work in parts:** in place of the pieces stands the list of [the parts](parts.md), each with its proof in one more line below it, then how the whole is checked once all parts are there. The program design stays with the parts, but for what passes between them.
- A small piece of work gets a small plan: a heading that has nothing to say goes away. "Product design" stays, because the later phases tell a new plan from an older one by it.
