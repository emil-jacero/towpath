# Ship, after their answer

Only these are a yes: words of the person about this version, their Approve, or their press of the button. A rule kept in the Inbox is none. A yes holds for this version, and never for a later one, however small the change is.

| They | You do |
| --- | --- |
| pressed the button, or approved | Write it into the journal with the version. Go on with "After the yes" |
| asked for a change, also together with a yes | "A remark", below |
| pressed the old button before the change was there | The work is out. Say so, and propose the change as work of its own |
| wrote a rule, or something about other work | Answer it. It is no yes |

## A remark

Tell them at once what you will do, and that the button of the old version must not be pressed any more. Then take one of the two:

- **It needs a design of its own,** such as a new part: say so, and ask whether you go back to Idea with it. Do so only when they agree.
- **Anything else is a repair,** and you do it now:
  1. Change exactly what they asked for. Where a word, a decision or the plan says it otherwise, correct that too, and name it: what they say now holds. What else could change, such as the same word in another place, you only name in the message: do not ask first.
  2. Run all tests, and commit. With a pull request, push the branch and bring its text up to date.
  3. When documents are made, follow "When something changes after they saw it" in [the review](../towpath-forms/review.md#when-something-changes-after-they-saw-it).
  4. Write a new file that says only what changed since, in 200 words at most. Send it with `"SKILLS_FOLDER/towpath-guards/message.py" again --thread <name> <text file>`, and end your turn.

## After the yes

1. **The card of the end,** only when the program said so. Send it with `message.py questions`, and go on without waiting:

   ````markdown
   :::question
   Archive this thread when the work is done?

   <What is left, in a line.> "Archive and close" then takes this conversation and its agent off your lists. All that was said stays in the thread folder.

   - [ ] Archive and close
   - [ ] Keep
   :::
   ````

   Take exactly these two choices: a program reads the press. When more work comes after it, send the card again after their next yes.
2. **Bring it out,** only when the program said that this is yours: [by yourself](by-yourself.md) says how. Else their button did it.
3. **Look at the real place.** Did the result arrive, and does it work there? Keep what you saw in `evidence/`. When it did not, tell the person at once.

## Close the thread

1. In `findings.md`, write `Towpath:` before each line that is about Towpath itself.
2. Write as the last line of the journal: `The thread is closed.`
3. Send your last message, with `message.py news`: that it is out, and what you saw.
4. Run this. It copies the messages and the sessions into `saved/`. `<conversation>` stands in the head of the journal, after "Messages".

   ```sh
   "SKILLS_FOLDER/towpath-guards/archive.py" --thread <name> --messages <conversation> --archive <ask, yes or no, as the program said>
   ```

| It prints | You do |
| --- | --- |
| something that the person wrote and nobody answered | Read all of it, and answer what needs an answer. Then run the command that it names for the case |
| that the press has not come yet | Nothing. When it comes as a reply, run the same command again |
| a line that begins with `NOT COPIED` | Tell the person. Run it again when that is put right |
| that it is archived | You are done |

When they agree to the archiving in words, run it with `--archive yes --answer <id of their last message>`, and send nothing more there.

**A thread that they merged by hand** gets no card: their merge is their yes, to the archiving too. Look at the real place, and close it, with `--archive yes` where the program said `ask`.
