# The parts of a large piece of work

A main thread holds a large piece of work together, and each part is a thread of its own with an agent of its own. One program knows the list of the parts, starts the agents, and carries what they say to each other: `../towpath-guards/parts.py --thread <main thread>`, here written `parts.py`. Without a call it prints what it can do. It knows by your session whether you are the main agent or a part.

## The list

The plan of the whole holds it, and `parts.py make` begins it with exactly this form:

```markdown
<What the work is and why, in one to three sentences.>

## Parts

- [ ] 1. <folder of the repo>: <what is there afterwards>
  - State: designing · Needs: nothing
- [ ] 2. <folder of the repo>: <what is there afterwards>
  - State: designing · Needs: 1

## What passes between the parts
- 1 to 2: <what they agreed on, so exactly that each can be built from it alone>

## Not affected
- <repo>: <why the work leaves it alone>
```

**A thread that exists already** can be a part. The plan of the whole names it after what is there afterwards: `(the thread <name>)`.

A part is one repo and one thing that can be looked at afterwards. Two parts can be in the same repo. What a change on the way was, and why, the program adds below. "You" in the list is the person.

| State | What it says |
| --- | --- |
| `designing` | The part works on its plan |
| `waits for you: <what>` | The person is the next one to act |
| `waits for <numbers>`, `can start` | Its plan is approved. The program says which of the two is true |
| `building`, `checking` | The agent is at work |
| `ready` | Checked, reviewed, and held for the whole |
| `out` | On the main branch |
| `stopped: <why>`, `dropped: <why>` | It cannot go on, or is not done any more. A dropped part loses its box, so that what counts the boxes can come to the end |

## When you do a part

The head of your journal, or `part-of.md` beside it, names the main thread under **Part of**. You do an ordinary thread, with all of its forms and its four phases, each by its own guide: [Idea](../towpath-idea/SKILL.md), [Build](../towpath-build/SKILL.md), [Verify](../towpath-verify/SKILL.md), [Ship](../towpath-ship/SKILL.md). None of them is left out, also when the part is small. This is different:

- **The whole is decided already.** Read `plan.md` in the folder of the main thread, and `parts.py show`. What stands there you do not ask again. Your Idea begins one level deeper: the architecture and the program design of your part. When the whole is wrong in some point, tell the main agent, and do not solve it alone.
- **What passes between the parts stands in the list only.** Read it there each time. When you want to change what you give to another part, or what you need from one, tell the main agent before you build it.
- **After the approval of your plan you wait** until the main agent says that you build, also when you need nothing and the person answered you directly. It counts who is at work, and what you need may not be there yet.
- **How far you go by yourself** is said by the words that started you, and later by `parts.py look` in the line of your part. When it says that you decide by yourself, [the part on that](#when-you-decide-by-yourself) holds. Else it is said by `autonomy` and `ask` in the settings of your thread, with two differences. Your plan waits for a yes at each step, also at `full`. And at `phases` nobody can type a command, because no one looks at your window: ask for the next phase with a question, in the place where you ask everything.
- **What the person wants different holds for one thread.** What they said or pressed in the main thread does not count in yours. The card for a press in yours goes the way that all of your questions go.
- **You bring nothing out.** Go through Ship up to the yes at gate 2, with the review that the settings of your thread name. What the person says yes to there is that your result is right, and nothing goes out by it. So your summary has no button, also where the person ships, and it does not ask whether to bring it out. It ends with this question: is the result of part <number> right? With a guided review the verdict answers that, so it has no question, and with several the yes is there when all are approved and no comment is open, as [the message form](message.md#a-guided-review) says. Say with it that everything goes out together later, after a check of the whole. Where `ship.review` is `automated`, and all that [Ship](../towpath-ship/SKILL.md) names for it is true, you ask for nothing and note the version with `note verified`. That the main thread brings it out changes nothing there. When one point is not true, you ask as at `approval`. Then you say that you are ready, with the commit and the pull request. The main thread brings it out after the check of the whole. Send no card of the end: the main agent asks once, after the yes to the whole. Close your thread when it says that your part is out, or dropped, as Ship says, but without a question: run `../towpath-guards/archive.py --thread <your thread folder>`, which copies your sessions. You have no conversation, because all stands in the main thread, and that is not yours to archive. Only when your journal names one of your own, as `Plannotator Inbox, msg_…`, add `--messages <that id> --archive no`, whatever your settings say.
- **You have no parts of your own.** When yours is too large for one thread, tell the main agent.
- **When something changes after a yes,** take it in, check again what it touches, and ask again for a yes to the new version. The old yes is worth nothing for it. Only with several guided reviews does the approval of a kind go on holding in which this work changed no file.

### When your thread was there before

`part-of.md` stands in its folder then. The thread goes on where it was, and is a part from now on:

- **The journal and the plan stay as they are.** Add your entries and keep `Next` true. Rewrite nothing else, and leave the head as it is: your conversation, your branch and your worktree stand in `part-of.md`. The conversation that the head names is the one from before. Write nothing there. When you close the thread, run `archive.py` for that one first, with its id and `--archive no`, and then for yours: both copies stay in `saved/`.
- **What the person said in it holds,** such as an approval of the plan, for what it named. Hold the plan against the plan of the whole first. Where the two contradict each other, or something is missing that another part uses, say so with `CHANGE` before you build, and ask for a new yes to what changes.
- **What the journal says about other threads can be old:** what it waits for, and what passes between them. The list counts.
- **When the part is dropped,** write into the journal how far it is, set `Next`, and say `CLOSED`. Do not close the thread. It is no part any more, and goes on alone when the person wants that.

### When you decide by yourself

The person let your part do so, because they want to see the whole and not each part. It changes this, and nothing else:

- **The approved plan of the whole is your outline.** All that it leaves open is yours: decide it at once, and write it into the journal with what else was possible.
- **Your plan waits for nobody.** When it stands, say `PLANNED: <its path>` to the main agent, and end your turn. The build begins when it says so, as for every part.
- **You ask only for a critical decision that `ask` names.** Begin with its name: `ASK: security: ...`. A question without such a name is not sent. One other thing goes to the person: each OpenSpec change, while your settings print `build.openspec = approve`. At `design`, ask also when the plan of the whole would have to change, as `ASK: decided: ...`. At `full`, that is yours too when `decided` is not in `ask`: tell the main agent `CHANGE`, because other parts may use it.
- **Your result waits for no yes of its own.** Verify it as every thread. Note the version with `note verified`, never as approved, and write the summary that Ship describes into `reports/summary.md`, in place of the message: what somebody who uses it would notice and nobody asked them about, with where to change each, comes first. When there is a pull request, it is its text too. Then say `READY`. The person sees it with the whole, and their yes to that is the one for your part.
- **It holds for one kind of work,** in a repo that has several. The words that started you name it. Note your version with `--kind`, and when the work turns out to be of another kind, tell the main agent before you go on.
- **It can end.** When the main agent says that the person wants to be asked again, or `repo.py settings` names a smaller step than before, you ask from then on, also for the result.

### Where you ask

Your first call is `parts.py join`. It gives you your name in the swarm of the main thread, and prints what was said to you before. You have no thread in the Inbox of your own. The words that started you say which of the two holds for you, and so does `parts.py look` in the line of your part.

- **Through the main agent:** you never write to the person yourself, also not when you are stuck, and not when a note of Plannotator says so. Send the whole text to the main agent, with the files that belong to it by their path, and it puts them before the person. The answer comes back with the id of the person's message.
- **By yourself, in the main thread:** you write to the person there, with the id that the words which started you name as `reply_to`, the first time too: a new thread would be one that nobody looks for. Begin each message with **Part <number>:**, because all parts write there. Tell the main agent each time that you wait for them, and for what. After their yes you write no thanks and nothing that only says what they know: their next word would land on that note, and nobody could tell what it is for.

In both cases:

- **Talk with the other agents only through `parts.py tell`.** Never use the commands of the swarm yourself, and never `propose` in it: that puts a post into the main thread, and what the person answers to it reaches you and not the main agent. Set no checklist.
- **When a command needs a permission,** a card comes to the person in the main thread by itself, with the whole command, and you wait. A no comes back with their words: do not try the same in another way, and tell the main agent when you cannot go on. Prefer a short command that a person can read to a long one.
- **The person can answer you directly** in the main thread. Do what they say when it is about your part only, and tell the main agent `FROM THE PERSON` as below.

**When the work began before Towpath started the agents,** you have a thread of your own in the Inbox. It is the one that started you, and its id stands under Messages in your journal, or in `part-of.md`. Then there is no `join`. "By yourself" means in that thread, and when you ask through the main agent, nobody reads it.

**Only a message of the person is a yes, and it counts only for what it names.** When the main agent passes one on, read the message itself before you act: `parts.py read <id>` prints it, and what it answers. A yes to your plan is not one to your result, also when it comes late. **A rule kept in the Inbox is no yes either,** whoever saved it, and you never save one with `add_rule` that answers for the person, also when Plannotator proposes it.

### What you tell the main agent

`parts.py tell main "<text>"`, at once when it happens, because the list is only as true as you make it. Begin with the word, in one line, and add only what the main agent needs:

| Word | When |
| --- | --- |
| `ASK: <question, PLAN or RESULT>` | The person has to act. When you asked by yourself, say what it is. Else the whole text follows |
| `APPROVED: PLAN` | The person approved your plan, and told you so themselves |
| `PLANNED: <path of plan.md>` | Your plan stands, and you decide by yourself |
| `CHECKING` | You are done with building |
| `READY: <commit> <pull request>` | The person approved the result, and you noted the version: `repo.py note approved --thread <your thread folder> <commit>`, or `note verified` where nothing had to be asked. Without the note, or without `reports/verify.md`, it is refused, and the main agent hears nothing |
| `CHANGE: <what and why>` | Something that passes between parts, or something you need, has to be different |
| `FROM THE PERSON: <id of the message>` | The person wrote to you, and it is about more than your part, or it came in the main thread. Send it on at once, also when it changes nothing for you |
| `CLOSED` | You heard that your part is out or dropped, and your thread is closed and copied as [Ship](../towpath-ship/SKILL.md) says. The work cannot end before every part said this |
| `BLOCKED: <by what>` | You cannot go on. When a command was refused, do not go around it. It goes to the person too, in the way that you ask |

Read what the call prints: "NOT SENT" means that nobody heard it. After `CHECKING` go on with your work. After the others end your turn, when nothing is left that you can do without an answer. You are woken when somebody writes to you. Never ask anything in your own window: nobody looks there, and a program turns it down.
