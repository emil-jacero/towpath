# The review of a change

The person says yes to a change after one short look. Two documents help them, and often a change needs only one or none: **Risks** shows where it could hurt, and they judge by it. **How it works** explains what is new, and asks for nothing.

Do the steps in their order. All files lie in the folder `review/` of the thread folder.

## 1. Could this change hurt?

Read the whole change: `git diff <main branch>...<version>`. Write this table into `review/could-hurt.md`, with **yes**, **no** or **not sure** for each question, and the place in the code.

| | Can a fault in this change … | Such as |
| --- | --- | --- |
| 1 | lose or overwrite data? | a file is deleted, a column gets a new meaning |
| 2 | let somebody in, or show something, that it should not? | a check of who asks, a password in a log |
| 3 | cost money? | a bill, a paid service that is called in a loop |
| 4 | stop something that people use today? | a command with a new name, a page that does not open |
| 5 | do something that cannot be undone? | a mail is sent, a version is published |
| 6 | do the wrong thing and nobody notices? | a sum that is wrong, a check that always says yes |

- **One yes or one "not sure" is enough:** write Risks.
- **Six times no:** write no Risks. The summary gets this line: `No Risks document: <why it cannot hurt, in a few words>. A second agent (<its model>) looked for a danger and found <none, or what it was, and that it is repaired>.`

Tests and documents that only people read cannot hurt. A text that an agent follows can, like code.

## 2. Is there something new to understand?

Write How it works when one of these is true:

- There is a new part, such as a program, a page, a command or a setting.
- Something happens in another order than before, or in another place.
- Something is kept that was not kept before.

Neither document: go on at step 5.

## 3. Write the drafts

`review/Risks - <what the change does>.draft.md` and `review/How it works - <what the change does>.draft.md`, with the same few words in both. They keep these names in every later round.

**You never type code.** Write where it stands, and a program puts it in:

| You write, in a line of its own | They see |
| --- | --- |
| `{{path/file.py:10-20}}` | these lines |
| `{{path/file.py:10-20 changed}}` | these lines, and above them the ones that they replaced |
| `{{path/file.py:10-20 removed}}` | lines that are gone, with their numbers from before |

Take only the lines that do it, 15 at most for one place. Copy this example and put your own content in:

````markdown
# Risks: swap a booking

Two flats can now swap their washing times. A fault would hurt in two places. The worst comes first.

```mermaid
flowchart TD
  ask["<b>NEW</b><br/>A flat asks for a swap"]
  yes["<b>CRITICAL</b><br/>The other flat says yes"]
  move["<b>CRITICAL</b><br/>Both times change hands"]
  list["<b>CHANGED</b><br/>The list of the month"]
  ask --> yes
  yes --> move
  move --> list
  classDef new fill:#14361f,stroke:#4ade80,color:#ffffff
  classDef changed fill:#3d2e0a,stroke:#fbbf24,color:#ffffff
  classDef critical fill:#451515,stroke:#f87171,color:#ffffff
  class ask new
  class list changed
  class yes,move critical
```

**CRITICAL:** a fault there would hurt. **CHANGED:** it was there before. **NEW:** it was not.

## 1. Both flats think they have the same time

The two times change hands in one step. When the second half fails, the first is taken back. Without that, two families stand at the same machine.

**Proof:** a test lets the second half fail, and both flats keep their old time.

{{laundry/offers.py:57-60}}

## 2. Somebody else says yes in the name of a flat

Only the flat that was asked may answer. The check looks at who is signed in, not at what the page sends.

**Proof:** No test. I tried it by hand with a third flat, and it was refused.

{{laundry/offers.py:45-50 changed}}
````

- **Five dangers at most,** the worst first. Each has its number, two or three sentences, its proof, and its code.
- **Where to look:** the places of step 1, what Verify found, and what `findings.md` left alone.
- **For the proof, search the tests for each danger, and read the one that you find.** It is a proof only when it fails as soon as the danger comes true.
- **No such test:** write `No test`, and how you tried it, or `No test. Not tried.` Reading the code is no try. Never leave out a known hole.
- **The map** has four to eight boxes, from top to bottom. The mark stands on top in bold, as in the example. A box that did not change has none.
- **How it works** begins with one sentence and `Nothing to approve.`, then the same map and the same line about the marks, letter by letter. Then it follows one real case through the change, with a heading for each box that has a mark: two or three sentences, and its code.
- **Say only what you saw** in the code, in the thread or in a trial. The person skips what you call safe.
- Plain words, 400 at most in each, without the code.

## 4. Let the program put the code in

```sh
"SKILLS_FOLDER/towpath-guards/real_lines.py" "<draft>" "<document>" <project> <main branch> <version>
```

`<document>` is the name without `.draft`. When it refuses, it says what to put right. Correct the draft, never the document. When it says that a place shows other code than in the last round, read your sentences above it again.

**The change goes over several repos:** in place of the last three, give `<name>=<folder> <main branch> <version>` for each, and begin each path with that name.

## 5. A second agent looks

It sees what you missed. Start it with the Agent tool, as the type `towpath-worker`, with the model and effort that `repo.py settings` names. Give it exactly this, and nothing about what you expect:

```text
Your job is the text SKILLS_FOLDER/towpath-ship/hold-against-the-change.md.
- Project: <its folder>
- Main branch and version: <main branch> <version>
- Thread folder: <its folder>
```

When the change goes over several repos, write a line `- Project:` and a line `- Main branch and version:` for each.

Keep its report as it came, as `evidence/second-look.md`. Without one about the version that goes out, `message.py` sends nothing. Then:

| It says | You do |
| --- | --- |
| Something in a document is wrong | Look yourself, correct the draft, and go back to step 4 |
| There is a danger that is missing | Write it into Risks. When there was no Risks, write it now |
| The change itself has a fault | Repair it as Verify does, and begin again at step 1 with the new version |
| You think that the second agent is wrong | Leave it, and say so in the summary with your reason |

After a correction the same agent looks once more, only at that: give it the new version. When it cannot be asked again, start a new one with the same words and the line `- Look only at: <what was corrected>`. With `helpers = none` there is no second agent, and the summary says: `Nobody else looked.`

**Done** when the documents that are needed stand in `review/`, and the second agent found nothing more that is serious. `message.py` sends them, and never you.

## When something changes after they saw it

Begin at step 1 for what changed since. Then:

| What changed | Risks | A second agent |
| --- | --- | --- |
| A new danger, or a place that Risks showed | comes again, with the same name | looks at what changed |
| Something else of this work, also when only line numbers moved | does not come again: leave its draft as it is | looks at what changed |
| Only the main branch came in, without a conflict | does not come again | does not look. The program sees that by itself |
