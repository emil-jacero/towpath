# Findings that were left alone

- **For Ship, `docs/decisions.md`:** decision 3 says that a flat is never named. An offer to give a time away now shows the flat that gives it, as Marta wants (journal 2). Decision 4 knows only the state `cancelled`, and there is also `moved` now.
- The question before a cancel does not say that the time is on offer. What it should say hangs on the answer to entry 15 of the journal.
- `test_two_flats_at_once_get_one_offer` noticed a missing write lock in only 9 of 30 runs. `evidence/two-at-once.py` notices it better. The unique index stops a double booking in any case.
- The project has no test that runs the page, so a wrong text there passes all tests.
- A helper could not remove its temporary copy: `/tmp/tp.yNvzmX/claude-1000/use.q2ZQ` can be deleted.
