# A guided review

The person reads it to see where a fault would hurt, and to say whether the result is right. So it leads them to the risk first, and tells them where they can stop. How it is sent, and what their verdict means, stands in [the message form](message.md#a-guided-review).

`plannotator inbox call get_guide_brief '{}'` gives the fields of a guide. Where it says something else than this form, this form counts.

## How many

Count the added lines of the whole change, tests and docs included.

- **Fewer than 500: one review** of everything.
- **500 or more: one review for each kind that has files,** sent in this order. Each has its own verdict.
  1. **Code** is what does the work. Guides that an agent follows, settings and build files are code too.
  2. **Tests** are files that only try it.
  3. **Docs** are what people read about it.

A file that fits two kinds goes to the first of them, and one that fits none to the code. Later rounds keep the shape of the first one, also when the change grows over the limit.

## The patch

`git diff <main branch>...<version> -- <the files of the kind>`, with the main branch as the server has it, and never the files as they lie on the disk. Each changed file stands in one chapter of one review. Before you send, compare the files of all your patches with `git diff --name-only --no-renames <main branch>...<version>`: none is missing, and none is there twice. A file that was deleted, or that is not text, counts too. **A file that was moved stands in that list with both names. Put both into the same cut,** with the kind of the new one. Else git shows it as wholly new, and nobody sees that the old one is gone.

**For the whole of a large work** the limit counts for all repos of the patch together, and a kind goes over all of them. Cut it in the folders in which `parts.py check` laid the versions, one after the other: `git diff --src-prefix=a/<repo>/ --dst-prefix=b/<repo>/ <main branch, at the commit that check named> HEAD -- <the files of the kind>`. Together the pieces hold what `evidence/whole.patch` holds. After remarks, the two versions to compare are those of the part that changed, because `check` makes the folders anew.

**After remarks,** a review shows only what this work changed since the last round. What others brought onto the main branch meanwhile is not in it, also when you took it in:

```sh
main=$(git merge-base <main branch> <version now>)
before=$(git merge-tree --write-tree --no-messages <version before> $main | head -1)
git diff ${before:?a version is not there} <version now> -- <the files of the kind>
```

A kind in which nothing changed there gets no new review. One that has files for the first time comes whole.

When Plannotator refuses a guide, nothing was sent. Mend what it names and send it again.

## A second agent checks it

**Before a guided review goes to the person, a helper that did not write it holds it against the change.** Every time: also a small one, one after remarks, one of a part, and one that asks for no verdict. Only where the settings say `helpers = none` it does not happen.

- Start it with the Agent tool, as the type `towpath-worker`, with `verify.model` and `verify.effort` when they are named. It gets the guides with their patches as files, the version, the path of the thread folder and of the project, and [its job](../towpath-ship/hold-against-the-change.md), and nothing about what you expect. Several reviews that go out together go to one helper, because one of them names the proof that stands in another.
- Keep its report in `evidence/`, as it came. Look at each finding yourself, and correct the review.
- **When it found a fault of the change,** repair it as Verify does, and write the review anew for the new version. A fault that you leave goes into the summary and to the risks at the top.
- Let the same helper look once more at what you changed, and only there. When it still says that the review cannot go out, put that right too. What you think is wrong in its report you may leave, but not in silence.
- **The message always says in one line whether a second agent checked the review,** and what it found in the change. Each serious finding that you did not take in stands there too, with your reason. Without that line the person cannot see that the check was left out.

## What it says

- **Title:** `<thread>: <what the change does>`. With several reviews it ends in `, code`, `, tests` or `, documentation`. After remarks, `(round 2)` and so on stands after the name of the thread.
- **Intent:** one line of 90 characters at most, because Plannotator shows it as a heading.
- **Texts:** headings, bullets, bold, code marks and the box `> [!WARNING]`. Plannotator draws no table, no numbered list and no code block there, and no code marks inside bold.
- **Short.** They read it beside the code, and a long text hides the risk again. The top has 200 words at most, its list of chapters not counted, and the text of a chapter 140, its part on the map included. What does not fit is left out, the least important first. Better one risk fewer than a line that only the writer understands.
- Call a chapter by its whole name in quotes, never by a number, also from another review.
- **Say only what is so.** The person skips what you call safe. Take it from the patch, the files of the thread or a trial, and hold each "always", "only" and "everything" against the code. What an agent did in a trial is not what its text tells it to do.
- The message says what the person gets. The guide says where to look.

### The top

The field `overview.text`. For the code review, and for a single one:

```markdown
## Where the risk is

- **<What could go wrong, for whom.>** <What the change does about it.> Code: chapter "<name>". Proof: <chapter "<name>", or test review, chapter "<name>", or: no test>.
- **<The next one, when its code and its proof are both those of the line above.>** <...> Same chapters. <When there is no test, say here too: Proof: no test.>

> [!WARNING]
> <One box, and only when a risk has no test or a hole in it: what is not covered, and how it was tried instead.>

## The chapters

- "<name>": <n> lines
- You can stop here
- "<name>": <n> lines
```

- A risk is something that the person would regret, such as lost data, an open door, or a wrong act that nobody sees. To find them, take each thing that the change promises, and look in the code for a way around it: a value that is missing, a program that does not answer, an agent that writes the note itself. What Verify found and what was left alone belongs here too. The worst comes first, and five are enough. **A hole that you know of and that no test covers is never left out for its length:** a risk that is proven gives way to it. When there is no risk, say so in one line.
- **A test is a proof only when you can say what would have to break for it to fail,** and that is the risk itself. A test that runs through the same place is none: then it is "no test".
- The lines are the added ones. "You can stop here" stands after the last chapter that holds the code of a risk. What follows can be skimmed.

The top of a test review says what is **not** proven, then how the tests run, then the chapters. The top of a docs review says what a reader finds there now, then the chapters. In both, "You can stop here" stands after the last chapter worth reading slowly. In a single review, the chapter of the tests begins with what is not proven.

**After remarks,** every top begins with `## Your comments`: each comment in a few words, and what became of it, also when nothing was changed and why. Then come the risks of what changed, and the chapters.

### The chapters

- **One subject each, the most important first.** A subject is something that the change does, not a folder and not a piece of the plan. Ten chapters at most, and in a single review five are mostly enough. Small leftovers of one kind share its last chapter.
- **Code, tests and docs never share a chapter.** In a single review the code comes first, then the tests, then the docs.
- The name has 45 characters at most. A chapter of code with a risk says so in it: `Closing a thread (critical: lost words)`.
- The text says in one to three sentences what is true now, then in up to three bullets what to read slowly and what is easy to miss. When nothing is, it has no bullets. In a chapter of tests, up to seven short bullets may say instead which checks prove what.
- Each file has one line that says what changed in it. A note on lines stands where a decision, a risk or a guess lies, and says what the line does not. It lies within one hunk. Eight in a chapter are many.
- A file stands in one chapter only, also a long one that holds several subjects. There the chapter has the name of the most important one, and the notes lead through it.

### The map

**Every chapter of code and of tests has one,** in its field `diagram`, also a small one. When a chapter touches no box, the map has no mark and no legend, and the text says so. It is one picture of the parts that the change touches and of what they hand to each other, and the person learns it once. So draw it first, without marks, and copy the same boxes and arrows into each chapter. Hold every arrow and every mark against the code, because a wrong map misleads more than none. Six to ten boxes are enough, with short words that say what each does. Where the change is a text for an agent, a box is what the agent does by it. Cut the boxes so that what a test reaches and what rests on an agent's judgement are never in the same one. The arrows have no words.

Only the marks differ. A mark says what the files of this chapter change or try, also when it is not their main subject:

| In | Mark | Meaning |
| --- | --- | --- |
| Code | `NEW`, `CHANGED` | made or changed in this chapter |
| Code | `CRITICAL` | made or changed in this chapter, and a risk from the top lies in it. It takes the place of the other two |
| Tests | `PROVEN` | what the tests of this chapter are there to try. When they try only a part of it, the text says which |
| Tests | `NO TEST` | holds a risk, and no test of the change reaches it. The same boxes in every chapter of tests |

A mark stands as a word in its box, so that nobody needs the colour, and the ones in use stand once more in a legend:

```text
flowchart LR
  ask["Asks for<br/>the booking"]
  swap["Swaps two<br/>bookings<br/>[CRITICAL]"]
  mail["Tells both<br/>people<br/>[NEW]"]
  ask --> swap
  swap --> mail
  subgraph Legend
    lnew["NEW"]
    lcritical["CRITICAL"]
  end
  classDef new fill:#14361f,stroke:#4ade80,color:#ffffff
  classDef critical fill:#451515,stroke:#f87171,color:#ffffff
  class mail,lnew new
  class swap,lcritical critical
```

The other three:

```text
  classDef changed fill:#3d2e0a,stroke:#fbbf24,color:#ffffff
  classDef proven fill:#14361f,stroke:#4ade80,color:#ffffff
  classDef notest fill:#451515,stroke:#f87171,color:#ffffff,stroke-dasharray:6 4
```

Plannotator does not refuse a map with a mistake in it. The person then sees these lines instead of a picture. So keep to the shapes of the example, and where this computer can draw Mermaid, look at one map before you send.

The text of the chapter ends with `### How to read the map`: one short bullet for each mark with the boxes that have it and why, and one for the boxes without. Say "not changed here" only of a box for which it is true.
