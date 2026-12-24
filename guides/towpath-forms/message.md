# A message to the person

- **The first line says what they most need to know,** and whether anything is asked of them.
- **The first message of a thread says how far you go by yourself in it:** the values of `autonomy` and `ask`, what they mean in a few words, and whether `towpath.toml`, this thread or the default says so. It is told, not asked. When something waits for the person's press, the card that `repo.py settings --thread` prints stands in this message, [as it is](autonomy.md).
- Write for somebody who saw nothing but this thread's messages. Name things by what they do.
- Stay under 300 words. Only a round of questions may be longer. What else is longer goes into a file beside the message.
- What can be seen gets a picture. One from `evidence/` goes along as an attached file: the thread folder is hidden, and Plannotator leaves such a picture out of the text. What has a shape, such as a flow or a before and an after, gets a small drawing.
- Say what is not done, not checked or went wrong as plainly as what works.
- When the head of the journal names a line of `towpath.toml` that was not understood, the next message says which one, and what counts instead.

When Plannotator runs (`plannotator inbox status`), a thread has one conversation there. Start it with the name of the thread as its subject, write its id into the journal, and send every later message as a reply in it. A part of a larger work has its conversation already, and its id stands in the journal: there the first message is a reply too. `plannotator inbox call send_message` takes the message as JSON, with `attachments` for files. A message with a button is written into a file first, as plain text, and sent with `jq -Rs '{reply_to: "<id>", body: .}' <file> | plannotator inbox call send_message -`. In a command that also runs `python3 -c` or the like, the guard takes the text of the button for a command and stops it. The chat then gets one line that says what went there, and no copy of it, because they would read everything twice. With no Plannotator, the message goes to the chat.

Send one when the person must decide, when a phase or a large piece ends, and when something turned out other than they expect.

## The two gates

A yes at a gate is a message of the person about this version, or their press. **A rule kept in the Inbox is none,** also when it says that such a thing may be taken as approved, and you never save one that does. How far you go without them is said by the settings only.

**Gate 1, the plan.** Attach `plan.md` and name it in `approval`. The person reads it there, writes comments on its lines, and approves it or asks for changes. An approval covers that version only, so a changed plan is sent again. 

At `autonomy = full` the message goes out all the same, before anything is built: the plan attached without `approval`, what you are least sure of, the choices of yours that somebody would notice, that you go on now, and how to stop you. When the settings list kinds of work, it names the kind that you took and who reviews and ships because of it. With no Plannotator, write it in the chat and go on in the same turn. The chat may shorten what stands between two acts, so your next message that ends a turn names the path of `plan.md` once more, and those choices.

**Gate 2, the result.** The message is the summary, and it names the version that would go out. How the person says yes depends on who does the last act:

- **They do:** the act stands in the message as a button, because what cannot be taken back is done by their own hand. The command stands there exactly as it will run, with that version in it. Their press is the yes. A button has no terminal, and neither has a command typed after `!` in Claude Code, so choose a form of the command that asks nothing.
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

A push to the main branch, or of a tag, needs another form, because the button can carry the settings of your session, and git would stop it there too: `env -u GIT_CONFIG_COUNT git push origin <commit>:<main branch>`.

What it printed comes back as a reply. An act that no command can do, such as sending a letter, is a `:::action` instead: what to do in the first line, then why. With no Plannotator, write the command in the chat for the person to run.

**A guided review** goes with the summary in one message: `plannotator inbox call submit_guide` instead of `send_message`, with the summary as `body` and `review: true`. `plannotator inbox call get_guide_brief '{}'` says how the guide is written. Its `patch` is `git diff <main branch>...<version>`, with the main branch as the server has it, and never the files as they lie on the disk. The verdict and the comments come back as a reply.

- **After a change** the second review may show only what changed since the first one. Its message names the new version, because the yes holds for all of it.
- **When `review` is refused,** the person has "Code review" switched off in the settings of the Inbox. Send the guide without it, and end the message with the question or the button.
- When the last act is theirs, the button stands in the same message, and an approval without a press does nothing yet: say so there.
- With no Plannotator, the summary alone goes to the chat.
