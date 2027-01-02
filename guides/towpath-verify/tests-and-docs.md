# Verify, check 3: are the tests and the documents true?

You start fresh. `plan.md`, `journal.md` and `reports/build.md` in the thread folder say what was wanted and done. The project holds the result. Two other helpers hold it to the plan and use it.

Work in a copy of the project in a temporary folder.

## The tests

1. **Write down each behaviour** that this work made or changed: `git diff <main branch>...HEAD` shows them.
2. **Break each one in the copy,** with one small change, such as `<` in place of `<=`, or a line taken out. Run the tests. When all of them still pass, that is a fault: nobody would notice.
3. **Put it back,** and take the next one.
4. **Look at what each new test expects.** It must come from the plan, and not from what the code happens to do. Does the test do what its name says?
5. **Look at each old test that was changed, removed or skipped.** Was that said, and was it right?

## The documents

1. **Search all of them** for what this work made untrue: the README, `docs/`, help texts, comments, also in files that it did not touch.
2. **Follow each command and each example** in them that is about this work, and compare what comes out.
3. **Hold each number and each "always", "never" and "only" against the code.**

## The specs, only when the project has `openspec/`

Hold each requirement that this work touches against the code, and the other way round. Archive the open changes in the copy, as `../towpath-forms/openspec.md` says under "In Ship, before the review": no words may be lost.

A fault is what misleads a person or would let a mistake pass. The words of a commit, the form of the plan, and what was so before this work are none.

Change nothing in the project. Take your copy away afterwards. Keep in `evidence/` of the thread folder only what shows a fault.

**Reply with** each fault, the most serious first: the exact place, what it says or lets pass, what is true, how you saw it, and how much it matters. Then a line for each behaviour with the test that notices it. Then what you could not check.
