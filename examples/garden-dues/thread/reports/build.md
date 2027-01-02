# Build: the treasurer sees who has paid, and writes the reminders

**In short:** All four pieces are built. All 38 tests pass, and the 6 old ones were not changed. On the sample club the program went from the first file of the bank to the second letter.

## What was built

1. **`read` and `open`.** `dues/bank.py` reads the file of the bank, and `dues/payments.py` says which payments are new and finds their plot. `dues/accounts.py` reckons for each plot what it owes, what it has paid and what is open.
2. **`assign`.** It writes the plot into the row of the payment.
3. **`remind` and its first letter.** `dues/reminders.py` says which letters are due. `--look` prints the same table and leaves out the writing.
4. **Further letters.** The fee stands in the row of the letter, and `accounts` adds it to the bill.

The README has the new commands, and `docs/words.md` the new words. `sample/` has two files of the bank, for June and for July.

## What holds

| Points | How it was seen |
| --- | --- |
| 1, 2, 3, 4 | `tests/test_read.py`. The two files of the sample overlap by three payments, and those were known: [two-letters.txt](../evidence/two-letters.txt) |
| 5, 6, 7 | `tests/test_open.py`, and the sample |
| 8, 9, 10, 11, 12 | `tests/test_remind.py`, and both letters of plot 2 in the sample |
| 13 | `tests/test_read.py` for the files of the bank, and the class `Refusal` in `tests/test_remind.py` for the line and the status |
| 14 | The old tests. `list` and `bills` print and write the same as before for both years of the sample: [old-commands.txt](../evidence/old-commands.txt) |

A run of `remind` that broke off after the letters left no row and no fee, and the next run wrote the letters again: [broken-off.txt](../evidence/broken-off.txt).

## Other than the plan

Nothing. What was decided during the build stands in the entries 12 to 14 of the journal.

## Not checked

- No file of a real bank was there to try. The two in `sample/` are written by hand, after the description in the plan.
- The letters were not printed.
- The decisions that later work needs go to `docs/decisions.md` in Ship.
