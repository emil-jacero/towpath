# An OpenSpec change

The plan says what the person approved, in short. A change says exactly what one piece of it does, and stays in the repo. It counts only where `build.openspec` in the settings is `write` or `approve`.

**When the repo has no `openspec` folder, or there is no program `openspec`,** say so in Idea, in the first round of questions, and ask what to do. In a later phase, ask at once. Never write the files without the program: nothing would check them.

**Which program:** the version that the repo pins, else the one of this computer. Put `OPENSPEC_TELEMETRY=0` before each call, so that it sends no report.

**Which rules of the repo count:** `openspec instructions <file> --change <name> --json` prints the pattern of each file with the `context` and the `rules` of the repo. Follow what they say about the project and about what the files hold. Leave out what belongs to another way of working, such as gates, skills, slices with fixed fields or the order of a build of Idea to Code, also where `AGENTS.md` says it. Change nothing in these files. Say in the report which rules you left out.

## When there is one

- **Each piece that changes what the product does gets a change of its own,** written when the piece before it is proved, and not earlier. A large piece can have several. No change goes over two pieces.
- **A piece that changes nothing that somebody can see from outside** has none. The report says so.

## What stands in it

| File | What it holds |
| --- | --- |
| `proposal.md` | Why. What changes, and what does not |
| `specs/<name>/spec.md` | Each requirement that is new, changed or gone, with scenarios that a test can hold |
| `design.md` | How it is built, the decisions of the plan that it rests on with their reasons, and what else was possible |
| `tasks.md` | The steps of this change, for whoever builds it. Nothing about commits, pushes or the archive |

- **It is read by people who have only the repo.** So it says each decision in its own words. No path of this computer, no word of the thread folder, no link to a message, and nothing that the person said to you, word for word: the repo can be public.
- **Say each thing in one of the four, and once.** A second scenario stands there when it shows something that the first one does not. A small piece has a small change.
- **When it needs something else than the plan says,** the plan has turned out wrong. What the program said for a plan that turns out wrong says whether you ask. Never settle it only here.
- **A changed requirement replaces the old one as a whole.** Begin with its newest words: those of the last change of this thread that touches it, else those in `openspec/specs/`. Otherwise the words of the earlier change are lost, and no program says so.

## In Build

1. Write the four files. `openspec validate <name> --strict` passes. The line "Archive would refuse this delta" is right only when an earlier change of this thread, which is still open, adds that requirement.
2. Commit them. At `approve`, wait for [the yes](#the-yes).
3. The tests come from the scenarios, then the code from `tasks.md`. Tick each task when it is done.
4. **The change stays open,** also when the piece is proved. Write its name into the journal: the order of these entries is the order of the archive.

**Until the archive, a repair that changes what is described corrects the open change,** before the code.

## The yes

At `approve` the person says yes to each change, at every step of `autonomy`. The value that `repo.py settings` prints counts, also in a part of large work that decides by itself: the press for that part turns the `approve` of its repo into `write`, and it names its changes in its summary. An `approve` that the person wanted for this one thread, beyond its repo, stays.

Put the four files one after the other into one file, `changes/<name>.md` in the thread folder, and send it with `message.py plan --plan <it>`: then this file gets Approve in place of `plan.md`. The message says what somebody who uses the product will notice, and which piece of the plan it is. Write no test and no code of it before the yes. The yes holds for this text only: when it changes afterwards, also by a repair or by a wish that came with the yes itself, send it again in the same way, and wait again. A ticked task is no change of the text.

## In Ship, before the review

- **Take in the main branch first, when it has moved.** Compare each requirement that a change of this thread replaces with the one in `openspec/specs/`. Where that one has got other words since the change was written, bring them into the change: the archive drops them, and no program says so.
- Archive the changes of this thread in the order of the journal, `openspec archive <name> --yes`. In another order, older words can end up in the specs.
- `openspec validate --specs --strict` passes, and each requirement says what the last change that touched it says.
- All of it is one commit, after everything else that goes out.
- **When a remark of the person changes what is described,** take that commit back with `git revert`, correct the change, and archive again.
