# Second look of the review documents

Version `{SHORT}`, against `main`. The report of the second agent, as it came back:

**Faults of the change:** None found. The code at `{SHORT}` passes all 50 tests. It read the full diff of `laundry/offers.py`, `bookings.py`, `store.py`, `server.py` and `page.html`, and checked the plan's rules R1 to R14 against them. Two things were confirmed by running code in a temporary copy: a second-move failure inside `accept` rolls back and leaves both flats with their old times and the offer open, and the write lock is what serialises the two-flats-at-once case.

**Dangers that are missing:** None that can be demonstrated in the server code. The one gap is the page: `drawOffers`, `offerName`, `answerName` and `drawAnswers` have no test and were only read. A regression there would pass all tests.

**What is not true in the documents:**
1. `review/could-hurt.md`: "Two yes" should be "Three yes", since rows 2, 5 and 6 are yes.
2. Risks item 3: "every swap offer that a flat can see" was too broad; the test checks one swap offer as both flats see it.
3. Risks item 2: the lock test failed 11 of 30 times in the second agent's run with the lock removed, against 9 of 30 in the build. "About a third of runs" is the safer figure.
4. Risks item 4: Jonas splits by the bookings, not by the list of the month command. Minor.
5. Risks was about 408 words outside the code. Minor.

**Not checked:** the page in a browser (there is none in this sandbox), the old-database trial and the two-at-once trial (recorded output read, not re-run).

**Can it go as it is?** Not yet. Corrections 1 to 5 are made, and the page gap is now a danger of its own in Risks, with "No test. Not tried."

**How the corrections were checked:** the second agent could not be called again, so the corrections were checked by reading the documents against the code at `{SHORT}`, and the real code lines were put in again by `real_lines.py`.
