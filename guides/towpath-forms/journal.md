# The thread folder and its journal

A thread is one piece of work from the idea to the finished result, and it is its folder: `~/.towpath/threads/<project>/<thread>/`. `<project>` is the name of the project's main folder, and `<thread>` is made of [the name of the thread](#the-name-of-a-new-thread), such as `swap-a-booking`. A session can end at any moment, and the next one has nothing but these files.

| File | What it holds |
| --- | --- |
| `journal.md` | what was asked, answered, decided and done, and what comes next |
| `plan.md` | what is wanted, how it is proved, and the pieces of the work |
| `thread.toml` | what this thread wants to be different from the repo. Only `repo.py override` writes it |
| `evidence/` | the output of what was tried, pictures, research |
| `findings.md` | what was seen on the way and left alone |
| `reports/` | `build.md` and `verify.md` |
| `review/` | the documents that the person gets with the result, their drafts, and `could-hurt.md`. [The review](review.md) says how they are made |
| `part-of.md` | only in a thread that became a part of a larger work later: of which one. `parts.py` writes it |
| `saved/` | the messages, their files and the sessions. `archive.py` copies them at the end |

**In Antigravity (`agy`)** read [what is called otherwise there](agy.md) before the first command of a thread.

**To open a thread:** read `journal.md` from the top, then `plan.md`, then go on at `Next`. With no name given, list the threads of this project that are not closed. One: open it. Several: ask which.
**When the head of the journal says `Part of`, or `part-of.md` does,** the thread is one part of a larger piece of work. Read [the form for the parts](parts.md) before you go on: it says what is different in each phase.
**A new thread gets [its name](#the-name-of-a-new-thread) first,** and then its folder.
**With no thread at all,** Build, Verify and Ship have nothing to do. Say so in one line, name `/towpath-idea` as the way to start one, and make no folder and no change. Only Idea starts a thread.
**To start one:** make the folder and write the head of the journal, before you look anything up. Then run [`archive.py --waiting`](../towpath-guards/archive.py) once: it archives the conversations of finished threads that the person has read or said yes to by now. When it prints what they wrote there, read all of it. It says which command to run when that agrees, or needs nothing from anybody. Anything else you tell them in your first message, with the name of that thread, and leave it alone. What it says of a thread that was merged and is not closed: do what that line says, and no more.
**Either way,** run `towpath check --short` once, when this computer has that command. When it prints a line, a tool has moved away from the version that Towpath was tried with: tell the person that line in your next words to them, and go on with the work.
**What this repo wants to be different** can stand in its file `towpath.toml`. Run [`repo.py settings --thread <name>`](../towpath-guards/repo.py) in the project each time you start or open the thread, and again with `--kind <name>` as soon as you see which kind of work it is, in Idea before the first question. It also knows what the person allowed this thread. A thread folder in another place is named by its path. A kind can have its own `autonomy`. The guides say what follows from the values. What `autonomy` and `ask` mean stands in [its form](autonomy.md): read it before you ask, wait or go on for the first time. The settings of another tool, such as `merge` in an `i2c.yaml`, are not meant for you: do not weigh them against these, also when they say something else. Write each line that begins with `Not understood` into the head of the journal, until the file is right. When a line begins with `Not up to date`, tell the person, and ask the program again before Ship. Change the file only when the person asks for it.

## The name of a new thread

The person reads the name in words, such as `Swap a booking` or `VM metrics`: two to four of them, with a capital only for the first letter and for real names. The folder and the branch are made of it: small letters, digits and single hyphens, with a plain letter for one with a mark, such as `overblick-for-matare` for `Överblick för mätare`.

- **When the line `The name that I picked: <name> (folder <folder>)` stands at the end of the idea,** also before a list of files, take both as they stand, and ask nothing about it. The line is no part of the idea.
- **When the person says that you choose the name, or at `autonomy = full`,** choose one, and say in your first message which. `repo.py settings` without `--thread` says what counts before there is a folder.
- **Else offer three, before you make the folder.** They come from the person's words, say what the work is about, and the project has no thread of that name yet. Send them as one question by itself, in [the question form](question.md), each with its folder, and say that they can also write a name of their own, or ask for three others. Then stop. No other question goes along, and nothing is written before the answer. When it is a name of their own, take it as they wrote it.
- **When the project has a folder of that name already,** never write into it: ask for another name in the same way, or choose one when the choice is yours.

The name in words stands in the head of the journal and is the subject of the conversation. Everything else, such as a command with the name of a thread, takes the folder.

## The journal

```markdown
# <what the person will have at the end, in one line>

**Name:** <the name in words, as the person picked it>
**Project:** <folder, with its whole path> · **Branch:** <name> · **Pull request:** <its number, once there is one, and on a Forgejo its whole address. `nothing to bring out` when the work changed nothing in git> · **Messages:** <where the thread talks with the person>
**Part of:** <only in a part, and `parts.py` writes it: its number, and the folder of the main thread>
**Not understood in `towpath.toml`:** <each such line, else leave this out>
**Next:** <the phase, and the very next act, so that a session that knows nothing can start>

## Idea
<the idea in the person's own words>

### 1. <level>: <the question, as it was asked>
**Answer:** <the choice>. "<their words, when they said more>"

### 2. <level>: <what was to be decided>
**Decided by the agent:** <the choice>, because <the reason>. Instead of <what else was possible>.

## Build
...
```

The level is Product design, Architecture design, Program design or Order of the work. It tells a later session how far the decision reaches, and Ship which of them the project must remember.

Write each entry when it happens, because a session that is cut short keeps only what is on the disk. Keep `Next` true at every stop. An entry that a later one replaces stays, with `Replaced by <n>` at its end. What a program would print anyway, such as a list of commits, stays out.
