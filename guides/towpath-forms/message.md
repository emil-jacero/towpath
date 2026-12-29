# A message to the person

- **The first line says what they most need to know,** and whether anything is asked of them.
- **The first message of a thread says how far you go by yourself in it:** the values of `autonomy` and `ask`, what they mean in a few words, and whether `towpath.toml`, this thread or the default says so. It is told, not asked. When something waits for the person's press, the card that `repo.py settings --thread` prints stands in this message, [as it is](autonomy.md).
- Write for somebody who saw nothing but this thread's messages. Name things by what they do.
- Stay under 300 words. Only a round of questions may be longer. What else is longer goes into a file beside the message.
- What can be seen gets a picture. One from `evidence/` goes along as an attached file: the thread folder is hidden, and Plannotator leaves such a picture out of the text. What has a shape, such as a flow or a before and an after, gets a small drawing.
- Say what is not done, not checked or went wrong as plainly as what works.
- When the head of the journal names a line of `towpath.toml` that was not understood, the next message says which one, and what counts instead.

When Plannotator runs (`plannotator inbox status`), a thread has one conversation there. Start it with the name of the thread in words as its subject, write its id into the journal, and send every later message as a reply in it. A part of a larger work writes nothing by itself, or into the main thread, as [the form for the parts](parts.md#where-you-ask) says: there the first message is a reply too. `plannotator inbox call send_message` takes the message as JSON, with `attachments` for files. A message with a button is written into a file first, as plain text, and sent with `jq -Rs '{reply_to: "<id>", body: .}' <file> | plannotator inbox call send_message -`. In a command that also runs `python3 -c` or the like, the guard takes the text of the button for a command and stops it. The chat then gets one line that says what went there, and no copy of it, because they would read everything twice. With no Plannotator, the message goes to the chat.

The question for [the name of a new thread](journal.md#the-name-of-a-new-thread) comes before there is a name. When the person began in the Inbox, it is a reply there. Else it begins the conversation, with the idea in a few words as its subject. After the answer, `plannotator inbox call rename_thread` gives the conversation the name in words, as its `subject`.

Send one when the person must decide, when a phase or a large piece ends, and when something turned out other than they expect.

## The two gates

A yes at a gate is a message of the person about this version, or their press. **A rule kept in the Inbox is none,** also when it says that such a thing may be taken as approved, and you never save one that does. How far you go without them is said by the settings only.

**Gate 1, the plan.** Attach `plan.md` and name it in `approval`. The person reads it there, writes comments on its lines, and approves it or asks for changes. An approval covers that version only, so a changed plan is sent again. 

At `autonomy = full` the message goes out all the same, before anything is built: the plan attached without `approval`, what you are least sure of, the choices of yours that somebody would notice, that you go on now, and how to stop you. When the settings list kinds of work, it names the kind that you took and who reviews and ships because of it. With no Plannotator, write it in the chat and go on in the same turn. The chat may shorten what stands between two acts, so your next message that ends a turn names the path of `plan.md` once more, and those choices.

**Gate 2, the result.** The message is the summary, and it names the version that would go out. How the person says yes depends on who does the last act:

- **They do:** the act stands in the message as a button, because what cannot be taken back is done by their own hand. The command stands there exactly as it will run, with that version in it. Their press is the yes. A button has no terminal, and neither has a command typed after `!` in Claude Code, so choose a form of the command that asks nothing. With several guided reviews the button comes later, as said [below](#a-guided-review).
- **You do:** the message ends with a question: bring it out, or not yet. With a guided review it has no question, because the review asks for the verdict.

````markdown
:::run
Merge the swap of bookings into the main branch
The page of the house shows it from the next start on. The way back is one more commit that undoes it.

```sh
gh pr merge 12 --squash --match-head-commit 3f2a9c1e5b7d4860a1c2e3f4a5b6c7d8e9f0a1b2
```
:::
````

In a repo on a Forgejo the command begins with the whole path of `forgejo.py`, as `repo.py settings` prints it, in place of `gh`. The rest is the same. A Forgejo knows five ways to merge: `repo view --json viewerDefaultMergeMethod` says which one this repo has, such as `--rebase-merge`.

A push to the main branch, or of a tag, needs another form, because the button can carry the settings of your session, and git would stop it there too: `env -u GIT_CONFIG_COUNT git push origin <commit>:<main branch>`.

What it printed comes back as a reply. An act that no command can do, such as sending a letter, is a `:::action` instead: what to do in the first line, then why. With no Plannotator, write the command in the chat for the person to run.

## A guided review

It goes with the summary in one message: `plannotator inbox call submit_guide` instead of `send_message`, with the summary as `body` and `review: true`. [Its own form](guided-review.md) says how it is written and cut, and when a change comes as several. Each verdict and its comments come back as a reply to the message of its review: hold the id against it, because an approval of an earlier round is no yes to a later one. Whether it is one or several is settled by the first round: a change that began with several stays so, also when only one comes again.

**One review:** when the last act is theirs, the button stands in the same message. Their press is the yes, also when they did not open the review. An approval without a press does nothing yet: say so there.

**Several reviews** go out one right after the other. The first message holds the summary, and says how many reviews there are and that the button, or what you do, comes when all are approved. The others say in one line what they cover.

- **No button before the last verdict.** A request for changes is a verdict too, and no yes. The yes is there when each review is approved, each for its files as this work last changed them, and no comment is left that asks for a change. Then send at once, without being asked, one short message: what is approved, the version, and the button. When the last act is yours, do it then.
- **A verdict that is missing is not a yes.** Wait for it. When they ask why there is no button, name the reviews that are open.

**When a comment asks for a change,** also one that came with an approval, deal with it before anything goes out.

- **Several reviews:** make the changes together when all verdicts are there, so that nothing moves under what they are reading. Answer the comment at once all the same: what you will do about it, and which open reviews it waits for. When they would rather have the change first, or when the comment makes the others worthless, make it now. Afterwards only the kinds in which this work changed a file since they were last shown get a new review, of [what changed](guided-review.md#the-patch). For the others the approval goes on holding. Name in the message the new version, the kinds that come again, and the ones that do not.
- **One review:** the new version comes with a new review of what changed and a new button.
- **A button that was sent already** works until the new version is pushed. After that, the one of a pull request merges nothing, because it names the old version. The one of a push still works, and the one of a [large work](parts.md) still brings out every part that stands before the changed one. So when you answer the comment, say plainly that the old button must not be pressed.
- **When they pressed before the new version was there,** the work is out. Say so, and propose the change as work of its own.

Plannotator adds words of its own to a verdict. "Nothing in it blocks the change" stands under every approval with a comment: read the comment itself. The instructions `review-recheck` come with every request for changes: where they say something else than this form, this form counts.

**When there can be no verdict:**

- `review` is refused when "Code review" is switched off in the settings of the Inbox. Send the guides without it. The question or the button then stands in the last message that you send with them, and their answer or press is the yes to all of it.
- With no Plannotator, the summary alone goes to the chat.
