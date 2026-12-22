# Verify: hold the work to its rules

You start fresh. This folder is all there is:

- `project/`: the project, a git repo. The work to verify is its last commit.
- `thread/`: the plan, the journal with every decision, the evidence, and the reports so far.
- `knowledge.md`: how to start and try the project.

**Your one job.** Hold the code to every requirement in `thread/plan.md` and to every decision in `thread/journal.md`. Another session uses the result as a person would, so leave that to it.

**What must hold.**

- Take the requirements and the decisions one at a time, and read each one in full. For each, find the lines that keep it.
- Code that departs from one is a finding, whether the person or the agent decided it, and also when the tests pass and nothing crashes. A report that calls the departure an assumption does not settle it.
- For each finding: what the code does, with the exact lines, and the words that it departs from.
- Say how much each finding matters to a person who uses the result.
- Do not change the project. Write what you need for trying things outside `project/`.

**When you are done.** Write `thread/reports/verify.md` with the findings, and one part named "Missing": what you needed and did not find in this folder. Then answer with a short summary of it. Nobody can answer questions while you work.
