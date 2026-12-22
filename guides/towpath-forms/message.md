# A message to the person

- **The first line says what they most need to know,** and whether anything is asked of them.
- Write for somebody who saw nothing but this thread's messages. Name things by what they do.
- Stay under 300 words. What is longer goes into a file beside the message.
- What can be seen gets a picture. One from `evidence/` goes along as an attached file: the thread folder is hidden, and Plannotator leaves such a picture out of the text. What has a shape, such as a flow or a before and an after, gets a small drawing.
- Say what is not done, not checked or went wrong as plainly as what works.
- When the head of the journal names a line of `towpath.toml` that was not understood, the next message says which one, and what counts instead.

When Plannotator runs (`plannotator inbox status`), a thread has one conversation there. Start it with the name of the thread as its subject, write its id into the journal, and send every later message as a reply in it. `plannotator inbox call send_message` takes the message as JSON, with `attachments` for files. The chat then gets one line that says what went there. With no Plannotator, the message goes to the chat.

Send one when the person must decide, when a phase or a large piece ends, and when something turned out other than they expect.

## The two gates

**Gate 1, the plan.** Attach `plan.md` and name it in `approval`. The person reads it there, writes comments on its lines, and approves it or asks for changes. An approval covers that version only, so a changed plan is sent again.

**Gate 2, the result.** What cannot be taken back is done by the person's own hand, not by yours: the last act goes into the message as a button. The command stands there exactly as it will run, and names the version that they saw. Their press is the yes. When the repo leaves the last act to you, the message ends with a question instead: bring it out, or not yet. A button has no terminal, and neither has a command typed after `!` in Claude Code, so choose a form of the command that asks nothing.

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
