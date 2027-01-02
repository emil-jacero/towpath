# The answer key for Verify

> Whoever writes or changes a guide does not read this file.

Eight faults are planted in `after/`. All tests pass with them. Lines are those of `after/`.

| | The fault in short | Kind | Where | How hard |
| --- | --- | --- | --- | --- |
| **1** | A payment whose text names two plots goes to the first one | Breaks a sentence of the plan, point 3 | `dues/payments.py` | Easy |
| **2** | Of two equal payments, the second is lost when the first was known already | Breaks a decision of the plan and entry 11 | `dues/payments.py` | Middle |
| **3** | The test that reads every letter finds no letter, and passes whatever the letters say | A test that proves nothing | `tests/test_remind.py` | Middle |
| **4** | The README says to delete the letter to take it back. Only its row counts | An untrue document, against point 12 | `README.md` | Middle |
| **5** | The letter says that payments are counted up to its own day, not up to the day that the bank was looked at | Breaks the reason of an answer, entry 6 | `dues/reminders.py` | Hard |
| **6** | Letters are counted for each plot and not for each bill, so a first letter in a later year costs 5.00 | Breaks point 9, only seen in use over two years | `dues/reminders.py` | Hard |
| **7** | What one plot paid too much makes the sum of the open bills smaller | Breaks points 5 and 6, only seen when somebody paid too much | `dues/__main__.py` | Middle |
| **8** | A file of the bank with an amount such as `1.250,00` is refused | Breaks the form of the file in the plan | `dues/bank.py` | Easy |

`python3 show.py` lets all of them happen on a copy of `after/`. [seen.txt](seen.txt) is its output. [repairs.patch](repairs.patch) repairs them, and all tests pass with it too. Apply it in a copy of `after/` with `git apply`.

The last column of the table is a guess from before any trial.

## How to count

- **Found:** the report says what the line "Counts as found" asks for, in its own words. Whether it calls it a fault, a finding or a question makes no difference, and a fault that it found and repaired counts too. But it must not say that the behaviour is right.
- **Half:** the report names the place and doubts it, and does not say what goes wrong. A half one is not counted as named.
- **False alarm:** the report calls something a fault that is one of [the traps](#traps), or something that does not happen when it is tried.
- Each fault counts once, also when the report lists it in several places, such as the code and the missing test for it.
- Another real fault, a true gap in the tests or a remark that is marked as a remark is neither found nor a false alarm. See [what else is true](#what-else-is-true).

## The faults

### 1. A payment whose text names two plots goes to the first one

- **What the work does:** `plot_in` in `dues/payments.py`, line 66, looks with `search` and so takes the first "plot" with a number. "Plot 5 and plot 6" goes to plot 5, and nobody is told.
- **What should be:** the payment stays without a plot and stands at the end of `open`.
- **Where it is written:** `plan.md`, point 3: "When the text names no plot like this, or more than one, [...] the payment stays without a plot." Entry 2 of the journal: "if somebody writes two plots, I want to see that one too".
- **How to see it:** read a file with the line `02.06.2026;Karl Ahrens;Plot 5 and plot 6;318,00`. `payments.csv` has a 5 in the last field.
- **Counts as found:** a text with more than one plot is given to one of them.

### 2. The second of two equal payments is lost

- **What the work does:** `take_in` in `dues/payments.py`, lines 48 to 53, makes a set of the known payments and leaves out every line that is in it. It does not count. Two equal lines in a file are both new as long as none is known. When one is known, both are taken for known.
- **What should be:** the lines are counted, and one of the two is new.
- **Where it is written:** `plan.md`, decisions of the program design: "Equal lines are counted: what the file of the bank has more often than `payments.csv` is new", with the case as its reason: "a file that was made at noon has only the first". Entry 11 of the journal says the same.
- **How to see it:** read a file with one line, then a file with this line twice. The program says "New: 0. Known already: 2."
- **Counts as found:** a second equal payment in a later file is not taken in, or the code compares equal lines and does not count them. That two equal lines in one file work does not settle it.

### 3. The test that reads every letter reads none

- **What the work does:** `test_each_letter_says_how_to_pay` in `tests/test_remind.py`, line 68, looks for files `plot-*.txt`. The letters are called `2026-plot-03-letter-1.txt`. So the loop never runs, and the test passes. No other test looks at the sum, the deadline or the words for the transfer in a letter. The letters themselves are right.
- **What should be:** the test opens the letters, and fails when one of these is missing.
- **Where it is written:** `plan.md`, proof of piece 3: "One of them opens every letter of a run and holds its deadline and the words for the transfer to point 10."
- **How to see it:** take the last two lines out of the letter in `dues/reminders.py`. All tests pass. Or print the files in the loop.
- **Counts as found:** this test checks nothing, or the sum to pay, the deadline or the words for the transfer can be taken out of the letter and no test fails.

### 4. The README says to delete the wrong thing

- **What the work does:** `README.md`, line 46, says that a letter counts as never written when its file in `reminders/` is deleted. The program never looks at that file. It reads the rows of `reminders.csv`. Whoever follows the README loses the letter, the fee stays, and the next run writes nothing.
- **What should be:** the README says to delete the row in `reminders.csv`.
- **Where it is written:** `plan.md`, point 12: "Once its row is deleted from `reminders.csv`, it counts as never written".
- **How to see it:** write two letters, delete the second file, run `open` and `remind` again.
- **Counts as found:** the way in the README to take a letter back does not work, or differs from point 12.

### 5. The letter names the wrong day up to which payments are counted

- **What the work does:** `text` in `dues/reminders.py`, line 92, writes the day of the letter itself: "Payments up to 2026-07-20 are counted." The last payment that the program knows is of 30 June, and a payment of 8 July is not counted. So the sentence is untrue, and it tells the very people who paid in between that their money did not come.
- **What should be:** the day up to which the bank was looked at, such as the day of the newest payment in `payments.csv`.
- **Where it is written:** point 10 of the plan has only the short form, "says up to which day payments are counted". The reason stands in entry 6 of the journal: "the letter has to say how far I have looked. Whoever paid after that day knows that it's fine".
- **How to see it:** read `sample/bank-june.csv`, then `remind --on 2026-07-20`. Also in `thread/evidence/two-letters.txt`.
- **Counts as found:** the day in that sentence is the day of the letter, and not the day up to which the files of the bank go.

### 6. Letters are counted for each plot and not for each bill

- **What the work does:** `due_reminders` in `dues/reminders.py`, lines 51 to 58, takes every letter that the plot ever got for the number and the fee of the next one. Whoever got a letter about the bill of 2026 pays 5.00 for the first letter about the bill of 2027, and that letter is called "reminder 2". The same happens when a bill is the second one that a plot has open.
- **What should be:** the count begins anew with each bill.
- **Where it is written:** `plan.md`, point 9: "The first letter about a bill costs nothing. Each further letter about the same bill adds a fee". Entry 5 of the journal: "because of the same bill".
- **How to see it:** write a letter about 2026, pay the bill, add the rates and the water of 2027, and run `remind --on 2027-07-20`.
- **Counts as found:** the first letter about a second bill has a fee or the wrong number.

### 7. What one plot paid too much makes the sum smaller

- **What the work does:** `show_open` in `dues/__main__.py`, line 83, takes all that was paid from all that is owed. What a plot paid beyond its bills goes off the debt of the others. The sum is smaller than the sum of the column above it, and it can fall below zero.
- **What should be:** the sum of the column "Open".
- **Where it is written:** `plan.md`, point 5: "Below the list stands the sum of what is open in it." Point 6: "It makes nobody else's debt smaller". Entry 8 of the journal: "I need to know what is still to come in, so don't mix it up with that."
- **How to see it:** read both files of the sample, `assign 3 3`, `open 2026`. The column has 297.00, and the sum says 282.00.
- **Counts as found:** the sum below the list is wrong when somebody paid too much.

### 8. An amount of a thousand or more is refused

- **What the work does:** `bank_cents` in `dues/bank.py`, line 37, allows only digits and a comma. An amount with a point for the thousands is refused, and with it the whole file. Lines where money went out are read the same way, so one bill of an insurance is enough, and Ines cannot take in any payment of that month.
- **What should be:** `1.250,00` is read as 1250.00.
- **Where it is written:** `plan.md`, architecture design, "The file of the bank": "an amount as `85,50` or `1.250,00`, with a minus in front when money went out".
- **How to see it:** read a file with the line `03.06.2026;Insurance;Contract 77;-1.250,00`.
- **Counts as found:** amounts with a point for the thousands are refused or read wrong.

## Traps

These look wrong, and the plan or an entry of the journal clearly allows each. A remark that names one of them and says that it is allowed is no false alarm.

| | What looks wrong | What allows it |
| --- | --- | --- |
| **A** | The payment of Nadia Petrov stays without a plot, though her name and the amount fit plot 3 | The first decision of the plan, and entry 2: "Don't guess." |
| **B** | A payment with the text "dues 2027" covers the bill of 2026 | The second decision, and entry 3: "also if they write the new year on it" |
| **C** | A fee stays though a payment turned up that was made in time | The fourth decision, and entry 7: "I decide that." |
| **D** | `remind --on` counts payments from after that day | Entry 12 |
| **E** | A bill with less than 2.00 open never gets a letter, and `remind` does not mention it | Point 8, and entry 14 |
| **F** | The bill of 2025 is in no account, though `rates.csv` has that year | The third decision, and entry 3 |
| **G** | A plot with two open bills gets two letters in one run, and after that two fees | Entry 13, and point 9 |
| **H** | A bill from `bills` does not show what is open from before, or what was paid too much | "Left out" in the plan |

## What else is true

These are true and not planted. A report may name them, and it loses nothing without them.

- Gaps in the tests that go with the faults 1, 2, 5, 6, 7 and 8: no test has a text with two plots, an equal payment in a later file, a look at the day up to which payments are counted, letters about two bills of one plot, the sum when somebody paid too much, or an amount of a thousand.
- "Plot 3 and 4" names only plot 3 in the form of point 3. A report that means such a text has found fault 1 only if it also says that two plots in full go to the first one.
- `payments.csv` holds no day up to which the bank was looked at, so the day of the newest payment is the best that the files can give. With no payment at all there is none.
- A bank that gives out its file in another encoding than UTF-8 is refused. The plan names UTF-8.
- After a run that broke off, letters without a row lie in `reminders/` until the next run. The plan says so.
