# Verify: Swap a booking

**Settled since this was written:** Marta answered the question about cancelling (entry 15 of the journal). What the program does is what she wants, and the plan says only that now.

**In short:** The build did not do what the plan says in seven places. All seven are repaired in commit `Repair what Verify found`, and after that the server keeps every requirement that could be tried. The repairs to the page were only read, never seen in a browser. One contradiction in the plan is open, and only Marta can settle it.

Three helpers with fresh eyes looked at the build: one held it to the rules, one used it as several flats, one checked tests and documents. All three found the same main faults. The agent that led them repaired the faults and looked at the repairs itself, so nobody with fresh eyes has seen the repairs.

## What holds

All 50 tests pass: [repairs-tests-after.txt](../evidence/repairs-tests-after.txt).

| Point | How it was seen |
| --- | --- |
| R1 to R4: make an offer, one at a time, take it back | Tests, and over HTTP |
| R5: until two hours before, the earlier time in a swap | Tests at the exact second, for both times of a swap |
| R6: who can answer | Tests, and over HTTP. Repaired for "decline" |
| R7: both times change hands or none | Tests. Two flats at the same moment, 200 rounds, run again after the repair: one yes each time. A helper also tried yes against take back, yes against cancel, crossed swaps, and one flat with two offers, 60 rounds each, before the repair |
| R8: a flat with two times is refused and told why | Test, and over HTTP |
| R9: a cancelled time ends its offers | Test, on both sides of an offer. See the open question |
| R10: the lists | The server's lists by tests. The buttons on the page were only read |
| R11: which time a flat gets and gives, and asked once more | Only read, in `page.html`. Repaired for swaps |
| R12: the answer is shown to the flat that offered | The server by tests. The page was only read. Repaired |
| R13: no flat is named before a swap is agreed | Tests, and over HTTP against every taken time of a week: [verify-use-after-repair.txt](../evidence/verify-use-after-repair.txt). Repaired |
| R14: a script can do everything, and a refusal says why | Over HTTP |
| Journal 1 to 14 | Held one by one against the code. 7, 9 and 10 needed repairs |
| An old database goes on working | A database made by the version before this work kept its bookings, and a swap in it worked. The list of the month stayed at 2, 1 and 2 |
| The old tests are unchanged | All 19 of them |

## What was fixed

The most serious first. Numbers 1 and 3 to 6 each have a test that failed before the repair ([repairs-tests-before.txt](../evidence/repairs-tests-before.txt)). The faults themselves are shown in [rules-broken.txt](../evidence/rules-broken.txt) and [verify-use.txt](../evidence/verify-use.txt).

1. **Asking for a swap told who holds the time.** The answer to `POST /api/offers` held `to_flat`. With an offer and a take-back, a script could learn the holder of every taken time. Against R13, journal 2, and decision 3 of the project. The answer is now only the number of the offer.
2. **The page told the flat that was asked for a swap the wrong way round.** It read "You give" for the time that it would get. Against R11. No test holds this, because the project has none that runs the page.
3. **The list of the month counted a time twice when it changed hands.** Jonas would have charged both flats. Against journal 7. It now counts once, for the flat that has it.
4. **Any flat could decline an offer to another flat.** The flat that offered was then told that the neighbour had said no. Against R6.
5. **After a swap, other offers with the time that was asked for stayed open.** Against journal 10.
6. **A swap offer that had run out went on blocking the time.** It could not be offered again, nor the old offer taken back. Against R3, R5 and journal 9.
7. **The answer to an offer vanished after 30 seconds at most,** also from a tab that nobody looked at. Against R12. It now stays until the page is opened anew, and a hidden page leaves it alone (journal 16). No test holds this.

There are 13 more tests. Besides the repairs, they hold rules that were kept but that no test noticed when a helper broke them. One test of this work was split, because it seemed to check that an offer is made too late and did not. One was made stricter: it now looks at the answer to a new swap. The README now describes the lists of offers and the count of the month correctly.

## What is left

**The plan contradicts itself about cancelling.** R9 says: "When a flat cancels a time, every open offer with that time ends in the same step." Piece 2 says: "A time that stands in an open offer cannot be cancelled: the flat is told to take the offer back first." Marta approved both. The program does what R9 says, and the report of the build did not mention it. It is entry 15 of the journal, and the question was sent to Marta. Her answer decides which sentence of the plan goes, and whether `cancel` in `laundry/bookings.py`, its test and `docs/words.md` change.

Smaller remarks, and what Ship must write into `docs/decisions.md`, are in [findings.md](../findings.md).

## Not checked

- **The page in a browser or on a phone.** There is no browser and no JavaScript engine here. Repairs 2 and 7 were made and checked by reading only. Needed: one swap on the page with two flats, reading the line under "From others" and the question after "Yes", and then the answer as the flat that offered.
- **The build's trial of the page.** Its script is not in `evidence/`, so it could not be repeated, and it ran before the page was changed.
- **Several days on the real clock.** The server was started again with a later `--now` instead.
