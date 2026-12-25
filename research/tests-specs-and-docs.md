# Do the tests, the specs and the documents get better?

> Begun on 2026-12-25. The count at the end is due after five real software threads.

On 2026-12-25 three things came into Towpath: a separate agent that writes the tests before the code, [OpenSpec changes](../GLOSSARY.md) where a repo wants them, and a third helper in Verify for tests, specs and documents. Each costs time in every thread. They came in on the person's word and not because a comparison showed that they help, so this note says what there was before and what to count.

## Before

What Verify wrote about tests, specs and documents in the threads until that day. Read were all 29 reports on one computer, 22 of them about software. Faults of the code itself and words on a page are not counted.

| What was found | In how many of 22 |
| --- | --- |
| A document or a spec that was not true: a help text and a reference, a rule the wrong way round, new words that six places did not know, an old drawing, numbers in a design | 6 |
| Something about a test: one that broke after the last yes, a check that a comment could fool, behaviour without a test | 4 |
| A test that could never fail | 0, but no report says that anybody looked |

So the two older helpers find such things too, when they stumble on them. The third one has to find more than that.

## In the trials

On the laundry room, with small pieces of work, before it went live:

- **Three faults were planted** after a real build: a test that cannot fail, a sentence too much in the open spec, and a manual that nobody had touched and that was no longer true. The third helper found all three and named nothing that was not so. The first helper found the same three, and the second one of them. So an example this easy does not show that the third one is needed.
- **Tests from another agent** came before the code in each trial. In the piece where they were counted, 31 checks failed, and each because the behaviour was missing. In one trial of several the builder corrected a wrong one and wrote down why: it had taken exactly 12 hours for less than 12 hours.
- **Time:** Build and Verify took about 17 minutes each for one small piece, on a computer with much other work.

## What to count

In the first five real software threads that end after this went out:

| Question | Where it stands |
| --- | --- |
| What did only the third helper find, and what would have happened without it? | The saved sessions show which helper said what |
| How many tests did the builder correct, and who was right? | The journal, under Build |
| Did a fault reach the person or the main branch that a test or a spec should have caught? | What came after the thread: a second fix, something undone |
| How long did the test writer and the third helper take, and what did they cost? | The saved sessions |
| How many lines did the changes have, against the lines of code? Did anybody read them later? | The repo |

**What follows from it.** When the third helper found nothing in five threads that the others had not, its default becomes `"none"`, or its questions go into the first job. When the separate tests caught nothing and cost more than a few minutes a piece, the default becomes `"first"`. When a change is longer than its code again and again, the form is cut.
