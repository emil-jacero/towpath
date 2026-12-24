# The plan

Two people read it: the person, who approves it in a few minutes, and a session that knows nothing else and builds from it. So it begins with what the person decides on, and ends with what only the builder needs.

```markdown
# <what the person will have at the end>

<Two or three sentences: who has which problem today, and what is different afterwards.>

**Kind of work:** <its name in the settings, and what that changes: who reviews and who ships>

**Least sure of:** <the one to three points that are most likely wrong, and what happens then>

## How it is used
<One real task from its beginning to its end, as the one who does it sees it. A picture when it can be seen.>

## What must hold
1. <One sentence that can be true or false when somebody looks at the result.>
2. ...

## Left out
- <What somebody could expect and will not get, and why.>

## Architecture design
<The parts and what each may know about the others, with a drawing when there are more than two. What is used that exists already. What is kept where. What happens when a part fails.>

## Program design
<Each new part as the others see it: names, what goes in and comes out, what it refuses.>

## The pieces
| | What is there afterwards | Proof |
| --- | --- | --- |
| 1 | <something that can be looked at> | <what is done, and what is seen then. Which points of "What must hold" it covers> |

## The way back
<How the result is undone once it is out, or that it cannot be.>
```

- Every point under "What must hold" has a proof in some piece, and a point that no one can see fail is not a point.
- Say each thing once. A second wording of the same rule will differ from the first one sooner or later.
- The reasons for the decisions stand in the journal. The plan names the number of the entry where a reason matters.
- **Kind of work** stands there only when the settings of the repo list kinds. Take the one whose sentence fits all of the work, else `default`. No program can check it, so the person approves it here. At `autonomy = full` nobody does, so the message with the plan names it.
- At `autonomy = design` the plan is short. After "Least sure of" stands **Left to the agent:** the choices that somebody would notice and that you made or will make, a line each.
- **Large work in parts:** in place of the pieces stands the list of [the parts](parts.md), each with its proof in one more line below it, then how the whole is checked once all parts are there. The program design stays with the parts, but for what passes between them.
- A small piece of work gets a small plan: a heading that has nothing to say goes away.
