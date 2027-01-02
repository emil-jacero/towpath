# The thread folder and its journal

A thread is one piece of work from the idea to the finished result, and it is its folder: `~/.towpath/threads/<project>/<thread>/`. `<project>` is the name of the project's main folder, and `<thread>` is made of its name, such as `swap-a-booking`. A session can end at any moment, and the next one has nothing but these files.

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

**To open a thread,** run `"SKILLS_FOLDER/towpath-guards/repo.py" settings --thread <name> --phase <idea, build, verify or ship>` in the project. It finds the only open thread by itself, and says what holds and what to read. Without `--phase` it prints the bare values, for a main thread with parts. In that case look also whether `towpath check --short` prints a line, and tell the person that line.

**Only Idea starts a thread,** with `repo.py start`, which writes the head of the journal.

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
