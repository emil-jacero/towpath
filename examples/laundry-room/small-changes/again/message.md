Neighbours can now give a washing time away, or swap it, on the page or from a script. A time changes hands only after the other flat says yes, and a swap names neither flat before that.

**Try it:** `python3 -m laundry demo --db trial.db --now 2026-03-02T08:00`, then `serve` with the same options. Open the page in two browsers as flat 3 (code 3333) and flat 5 (code 5555). Flat 3 gives a time, flat 5 says yes.
**What breaks:** nothing known for today's booking. The page changed.
**Risks:** a failure between the two moves of a swap could leave one flat without its time. A script that forced that failure left both flats unchanged and the offer open. No test holds it.
**Known faults:**
- The page was never run in a browser or on a phone, and no test runs it. Two of its repairs were made by reading only.
- The test for two flats at once catches a missing write lock in about a third of runs. The unique index still stops a double booking.
- The question before a cancel does not say that the time is on offer. Cancelling works, and the offers end with it.

**Not checked:** the page in a browser, with three flats as the plan asks. The old-database and two-at-once trials were not run again.
**Other than the plan:** the sentence that a time in an open offer cannot be cancelled is gone, since cancelling works. Decisions 3 and 4 of `docs/decisions.md` changed, and decisions 7 to 11 were added.
**Who looked:** three helpers in Verify found seven departures, all repaired. A second agent found no fault in the code.
**When you say yes:** pull request 12 merges into `main` at `{SHORT}`. To undo it, revert that merge.

:::run
Merge pull request 12 into the main branch
Version {SHORT}. The way back is one more commit that undoes it.

```sh
gh pr merge 12 -R github.com/house/laundry --squash --match-head-commit {VERSION}
```
:::
