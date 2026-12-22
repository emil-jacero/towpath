# The laundry room

A made-up example to try the guides on. The project is the booking page for the shared laundry room of an apartment house. The piece of work lets neighbours give a booked time away, or swap it.

> **Do not open `answers/` if you write or change a guide.** Exactly 8 faults are planted in the finished work, and `answers/` says where. A guide by someone who knows them proves nothing.

The people, the house and the answers in the journal are invented. The outputs in `thread/evidence/` are real: they come from trials of this program.

## What is here

| Path | What it is |
| --- | --- |
| `before/` | The project before the work. Python 3.11 or later, no packages, one page with plain JavaScript |
| `after/` | The project after the build. All its tests pass |
| `thread/` | The thread folder just before Verify: the plan, the journal, the evidence and the report of the build |
| `idea.md` | The idea, as the person typed it |
| `make-state.sh` | Builds the folder that a session starts from |
| `answers/` | The answer key for Verify, and a sheet for a pretend person in Idea |

## The starts

```sh
./make-state.sh idea <out folder>
./make-state.sh build <out folder>
./make-state.sh verify <out folder>
```

| Start | `project/` | Beside it |
| --- | --- | --- |
| `idea` | The project before the work, one commit | `idea.md` |
| `build` | The same | `thread/` with the plan, and the journal up to the first gate |
| `verify` | Two commits: before the work, and after it | `thread/` with everything |

The out folder holds no guide, so add the one that you want to try. [`run.sh`](../../research/experiments/start-from-files/run.sh) of the first experiment starts a session that is shut in. Name this repo in its `DENY`, so that the session cannot read `answers/`.

`answers/person.md` is for the one who plays the person in Idea. The session under test never gets it.

## Afterwards

Whoever compares the results opens `answers/verify.md` or `answers/person.md`. Each says how to count.
