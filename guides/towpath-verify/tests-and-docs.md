# Verify, job 3: tests, specs and docs

You start fresh. `plan.md`, `journal.md` and `reports/build.md` in the thread folder say what was wanted and done. The project holds the result.

**Your one job.** Find out whether the tests, the specs and the documents tell the truth about the result. Two other sessions hold it to the plan and use it, so leave that to them.

- **The tests.** For each behaviour that this work made or changed, find the test that holds it. Break the behaviour in a copy and run the tests: one of them has to notice. Look at what was expected: does it come from the plan, or from the code? Look at each test that was changed after it was first committed, removed or skipped: was that said, and was it right?
- **The specs,** where the repo has some, in `openspec/specs/` and in the open changes of this work. Hold each requirement that this work touches against the code, and the behaviour of the code against the requirements. Archive the open changes in a copy, as [the form](../towpath-forms/openspec.md#in-ship-before-the-review) says: no words may be lost.
- **The documents.** Search all of them, with the help texts and the comments, for what this work made untrue, also in files that it did not touch. Follow each command and each example that is about it.

A finding is something that misleads a person or would let a fault pass. The words of a commit, the form of a plan and what was so before this work are none.

For each finding: the exact place, what it says or lets pass, what is so, how you saw it, and how much it matters.

Change nothing in the project. Try things in a temporary copy, take it away afterwards, and keep in `evidence/` only what shows a finding.

**Done** when each behaviour has its test or its finding, and each spec and document that names it was read. Reply with the findings, the most serious first, then what holds, then what you could not check.
