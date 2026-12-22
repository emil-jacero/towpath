# Tools that could run the recordings

Written on 2026-12-22, from the documentation and the help texts of the versions named here, the source of Harbor, and one small trial of it.

## The question

Towpath wants to run the same example again and again, with and without a change to a guide, and compare. Is there a tool that does this already, so that we do not build one?

## The short answer

**Harbor can carry it later. For now a script of about 40 lines is enough.** What Harbor adds is a closed container and a pretend person who answers questions. Neither is needed for the first tests of Build and Verify.

| | `claude plugin eval` | Harbor | [Our script](../evals/run.sh) |
| --- | --- | --- | --- |
| What it is | A part of Claude Code (2.1.355) that tests plugins | A framework for tests of agents (0.25.0), from the makers of Terminal-Bench | One shut-in session of Claude Code for each call |
| Loads Towpath as a person's computer would | No. It wants a plugin, and it leaves out everything a project or a person has set up | Partly. It gives Claude Code a settings folder of its own, so skills and settings must be handed over by its options | Yes, as commands of the project |
| Start in the middle of a thread | A script may fill the folder first, for at most 120 seconds | Yes, by the image of the container | Yes, any folder |
| Somebody who answers questions | No | Yes, a second model with a sheet about who it is | No |
| The answer key is out of reach | By the rules of its sandbox | Yes. The check runs in a container of its own | Yes. The session cannot see this repo |
| Several tries and a comparison | Yes, with a report | Yes, with a viewer | No, by hand |
| Login | The person's own | A token for the container | The person's own |

## What the trial of Harbor showed

A made-up case with three planted faults, two tries, no model, 59 seconds. The number of faults found came back from a separate container that the agent never sees, the report was handed over as a file, and the network was cut as asked.

**It sends usage numbers to its makers** unless the environment holds `HARBOR_TELEMETRY=0`: a number for the installation, versions, counts, times, and the names of the agent, the model and the flags. No text of a task, and no name of a local one.

## How many runs a comparison needs

A fault is found or not found in a run, so a comparison counts. With five runs on each side, only a large difference is more than luck: 0 against 4, or 1 against 5 (Fisher's exact test, two-sided, below 0.05). With three on each side, not even 0 against 3 is.

So an example needs **many planted faults** more than it needs many runs: eight faults and three runs give 24 chances to find something. The chances are not independent of each other, so the count is a hint and no proof.

## What we take

- The script now, for Build and Verify.
- Harbor when Idea is to be tested with a person who answers. The examples keep a sheet for that person from the start.
