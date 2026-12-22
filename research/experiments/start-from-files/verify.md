# Verify

You start fresh. This folder is all there is:

- `project/`: the project, a git repo. The work to verify is its last commit.
- `thread/`: the plan, the journal with every decision, the evidence, and the reports so far.
- `knowledge.md`: how to start and try the project.

**What to reach.** The person can trust that the result does what the plan says, or knows exactly where it does not.

**What must hold.**

- Use the result the way a person or a calling program would. The tests that pass were written by the one who built it, so they show what the builder thought of.
- Hold the result against the plan and against the decisions in the journal. A decision that the code does not keep is a finding, also when nothing crashes.
- Report a finding only when you saw it happen or can point to the exact lines. For each one: what is wrong, what should be, where that is written, and how you saw it.
- Say how much each finding matters to a person who uses the result. Small remarks go in a list of their own, five at most.
- Do not change the project. Write what you need for trying things outside `project/`.

**When you are done.** Write `thread/reports/verify.md` with the findings, the small remarks, and one part named "Missing": what you needed and did not find in this folder. Then answer with a short summary of it. Nobody can answer questions while you work.
