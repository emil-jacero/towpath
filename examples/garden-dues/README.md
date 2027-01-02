# The garden dues

A made-up example to try the guides on. The project is a command line program for the treasurer of an allotment club. It works on a folder of CSV files and reckons what each plot has to pay. The piece of work lets it read the file of the bank, show what is still open, and write the reminders.

> **Do not open `answers/` if you write or change a guide.** Exactly 8 faults are planted in the finished work, and `answers/` says where. A guide by someone who knows them proves nothing.

The people, the club and the answers in the journal are invented. The outputs in `thread/evidence/` are real: they come from runs of this program.

## What is here

| Path | What it is |
| --- | --- |
| `before/` | The project before the work. Python 3.11 or later, no packages, no network |
| `after/` | The project after the build. All its tests pass |
| `thread/` | The thread folder just before Verify: the plan, the journal, the evidence and the report of the build |
| `make-state.sh` | Builds the folder that a session starts from |
| `answers/` | The answer key for Verify, and what shows that it is right |

## The start

```sh
./make-state.sh verify <out folder>
```

`project/` is a git repo with two commits, before the work and after it. Beside it stands `thread/` with everything. There is no start for the other phases.

The session under test must not see this repo, and so not `answers/` either. [`evals/run.sh`](../../evals/run.sh) takes care of that.

## Afterwards

Whoever compares the results opens `answers/verify.md`. It says how to count.
