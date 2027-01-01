# A message to the person

They saw nothing of your work but the messages of this thread, and often read on a phone. Everything goes into one conversation, and each message asks for an answer in one place at most.

## 1. Write the text

Write it into a file in the thread folder.

- **The first line says what they most need to know,** and whether you need something from them.
- **300 words at most.** What does not fit goes into a file of its own. Only a round of questions may be longer.
- Plain words. Name things by what they do, not by their name in the code.
- **Say what is not done, not checked or went wrong** as plainly as what works.
- What can be seen gets a picture, as a file beside the message. What has a shape, such as a flow, gets a small drawing.
- **The first message of a thread** also says how far you go by yourself: the values of `autonomy` and `ask`, what they mean in a few words, and who set them (`towpath.toml`, this thread, or the default). When something waits for a press of the person, the card that `repo.py settings --thread <name>` prints stands in it [as it is](autonomy.md).
- When the head of the journal names a line of `towpath.toml` that was not understood, the next message says which one, and what counts instead.

## 2. Send it

```sh
"SKILLS_FOLDER/towpath-guards/message.py" <kind> --thread <name> <text file>
```

| The message | Kind | What the program adds |
| --- | --- | --- |
| The plan is ready | `plan` | `plan.md` with Approve |
| The work is ready | `result` | the documents of [the review](review.md), and the button or Approve |
| Something changed after they saw the result | `again` | the same, for the new version |
| You need an answer | `questions` | nothing. Each question is a block, as [its form](question.md) shows |
| Anything else that they should know | `news` | nothing |

- **Never write a button, a command or a version yourself.** The program knows them, and refuses a text that has a button.
- **When it refuses, nothing was sent.** It says what to put right. Do that, and run it again.
- `--show` prints the message and sends nothing. `--file <path>` sends one more file, such as a picture. `--kind <name>` is the kind of work, where the settings list some and `plan.md` does not name it.
- **A part of a larger work** and its main thread use the same command. [The form for the parts](parts.md#where-you-ask) says what the program does otherwise there.
- **The card for a looser setting** goes alone, with `news`. Never in a message that asks for another yes.
- **No thread folder yet,** a tag, or an act that no command can do: [by hand](by-hand.md).

Afterwards the chat gets one line that says what went to the Inbox, and no copy.

## When to send one

When the person must decide, when a phase or a large piece ends, and when something turned out other than they expect.

## The two gates

Only these are a yes: words of the person about this version, their Approve, or their press of the button. **A rule kept in the Inbox is none,** and you never save one that says so.

| | Gate 1: the plan | Gate 2: the result |
| --- | --- | --- |
| The text says | what you are least sure of, and the choices of yours that they would notice | the summary of Ship |
| Kind | `plan` | `result` |
| The yes holds for | the plan as it was sent | the version that the message names |
| After a change | send `plan` again | send `again` |

**At `autonomy = full`** nobody waits for a yes to the plan. The message goes out all the same before anything is built, and says also that you go on now, and how to stop you. When the settings list kinds of work, it names the one that you took. Your last words in the chat name the path of `plan.md` once more.

## When they answer

| They | You do |
| --- | --- |
| pressed the button, or approved | Write it into the journal with the version, and go on |
| approved, and wrote a comment that asks for a change | That is no yes to the change. Make it, and send `again` |
| wrote a comment or asked for a change | Answer at once what you will do. Say that the button of the old version must not be pressed. Make the change, and send `again` |
| pressed the old button before the change was there | The work is out. Say so, and propose the change as work of its own |
| wrote a rule, or something about other work | Answer it. It is no yes |

## With no Plannotator

`message.py` says so when it is not there. Run it again with `--show`, and write what it prints into the chat: the text, the paths of the files, and the command for the person to run.
