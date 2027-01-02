# A message that the program cannot send

`message.py` needs a thread folder, and knows two last acts: a merge, and a push to the main branch. For these cases you write the message yourself. [The message form](message.md) says what the text is like.

| The case | How |
| --- | --- |
| The question for [the name of a new thread](../towpath-idea/new-thread.md) | A reply to the message that began it in the Inbox, else a new conversation with the idea in a few words as its subject. Afterwards `plannotator inbox call rename_thread` gives it the name in words, as its `subject` |
| The settings of a repo | A conversation of its own, with `subject` |
| A text that waits for a yes, without a thread | `attachments` with the file, and `approval` with the same path |
| A tag, or a merge without a thread | A button, as below |
| An act that no command can do, such as sending a letter, without a thread | A block `:::action`: what to do in the first line, then why |

## How to send it

Write the text into a file first, as plain text. In a command that also runs `python3 -c` or the like, the guard takes the words of a button for a command, and stops it.

```sh
jq -Rs '{reply_to: "<id>", body: .}' <text file> | plannotator inbox call send_message -
```

In Antigravity its hook stops such a pipe: [take its tool or a file](agy.md#messages-to-the-person).

For a new conversation, `subject: "<its name>"` takes the place of `reply_to`. Write the id that comes back into the journal.

## A button

The command runs when the person presses, exactly as it stands there. So it names the version, and it asks nothing, because a button has no terminal.

````markdown
:::run
Put the tag v1.4.0 on the main branch
The package is published from it. A published version cannot be taken back.

```sh
env -u GIT_CONFIG_COUNT git push origin 3f2a9c1e5b7d4860a1c2e3f4a5b6c7d8e9f0a1b2:refs/tags/v1.4.0
```
:::
````

| The act | The command |
| --- | --- |
| A tag | `env -u GIT_CONFIG_COUNT git push origin <commit>:refs/tags/<tag>` |
| A release at GitHub | `gh release create <tag> --target <commit> --notes-file <whole path of a file>` |
| A merge at GitHub | `gh pr merge <number> --<way> --match-head-commit <commit>` |
| A merge at a Forgejo | the same, with the whole path of `forgejo.py` in place of `gh` |

The way is what the server has as the default of the repo: `gh repo view --json viewerDefaultMergeMethod`. `env -u GIT_CONFIG_COUNT` must stand there, because else the button runs with the settings of your session, and the guard stops it.

What the command printed comes back as a reply.
