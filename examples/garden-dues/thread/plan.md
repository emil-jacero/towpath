# The treasurer sees who has paid, and writes the reminders

Ines, the treasurer, ticks off the payments on a printed list, line by line from the bank statement, and writes each reminder by hand. That takes her two evenings a month, and last year two gardeners got a reminder though they had paid. Afterwards the program reads the file of the bank, shows what is open, and writes the letters.

**Least sure of:** how many people write the number of their plot into the transfer. When few do, Ines gives many payments to their plots by hand.

## Product design

### How it is used

Every few weeks Ines gets a file from her bank and runs `read` on it. `open 2026` shows her which bills are not paid in full, and at the end the payments that have no plot. She knows that the one from "N. Petrov" is for plot 3, and types `assign 3 3`. In the middle of July she runs `remind --look`, sees who would get a letter, runs it again without `--look`, prints the letters and puts them into the letter boxes at the garden gate.

### What must hold

1. `read <file>` takes in every payment that came in and keeps it in `payments.csv`. Lines where no money came in are left out. It says how many were new, known already and left out.
2. A payment is taken in once, also when the same file is read again or when two files overlap.
3. A payment goes to the plot that its text names: the word "plot", in capitals or small letters, and behind it the number, with or without spaces between them and zeros in front. When the text names no plot like this, or more than one, or one that the club does not have, the payment stays without a plot.
4. `assign 12 7` gives payment 12 to plot 7, and `assign 12 none` takes it from its plot. A later `read` does not change that.
5. `open 2026` lists each bill up to that year that is not paid in full, with its plot, year and name, the bill, the fees, what was paid and what is open. The plots stand in order. Below the list stands the sum of what is open in it.
6. What a plot has paid beyond its bills up to that year stands in a list of its own. It makes nobody else's debt smaller, and it counts for the next bill of that plot.
7. The payments without a plot stand at the end of `open`, with number, day, payer, amount and text.
8. `remind` writes a letter for each bill that is open more than 14 days after its due day. A bill with less than 2.00 open gets none.
9. The first letter about a bill costs nothing. Each further letter about the same bill adds a fee of 5.00 to that bill, and comes only when the deadline of the one before has passed.
10. A letter shows the bill, the fees, what was paid and what is open, and says up to which day payments are counted. It names a deadline 14 days after the day of the letter, and asks for the words `Plot <number>` in the text of the transfer.
11. `remind --look` shows the letters that a run would write, with the same sums, and writes nothing.
12. The last letter about a bill can be taken back. Once its row is deleted from `reminders.csv`, it counts as never written: its fee is gone, and the next run writes it again if it is still due.
13. A command that is refused says why in one line, ends with a status other than 0, and leaves `payments.csv` and `reminders.csv` as they were. A file of the bank with one line that cannot be read is refused whole, and the line is named.
14. `list` and `bills` do what they did before, and every command works in a folder from before this work.

### Left out

- Nothing is sent by mail. Half of the gardeners have no mail address, and the letter boxes are at the gate.
- The bills do not show what is open from before, or what was paid too much. `open` shows both, and Ines wants the bills as they are.
- A payment is not split between two plots. It happens once a year, and the two settle it among themselves.
- Nothing is done for a plot that changes hands. Ines settles the old account on paper that day, as today.

### Decisions

| Decision | Why |
| --- | --- |
| The program never picks a plot by the name of the payer or by the amount (yours) | A grandson pays for his grandmother, and many bills are nearly the same |
| A payment covers the oldest bill first, with its fees, whatever year its text names (yours) | That is the rule of the club |
| The payments are reckoned from the bill of 2026 on (yours) | What was before is settled on paper |
| A fee stays until Ines takes the letter back, as point 12 says, also when a payment turns up later (yours) | She wants to decide that herself |

## Architecture design

`read` turns the file of the bank into payments. `open` and `remind` both ask the same part, `accounts`, what each plot owes and has paid. The letters that were written count there too, because of their fees.

| File in the folder of the club | What it holds |
| --- | --- |
| `payments.csv`, new | `number,date,payer,text,amount,plot`. The plot is empty when there is none |
| `reminders.csv`, new | `date,plot,year,letter,fee,deadline`, a row for each letter |
| `reminders/`, new | The letters, such as `2026-plot-03-letter-1.txt` |

**The file of the bank** is a CSV file in UTF-8 with semicolons and the heading `Date;Payer;Text;Amount`. A day stands there as `30.06.2026`, and an amount as `85,50` or `1.250,00`, with a minus in front when money went out.

### Decisions

| Decision | Why |
| --- | --- |
| What a plot owes and has paid is reckoned anew each time, and kept nowhere | When Ines gives a payment to another plot or repairs a row, every sum is right at once |
| `payments.csv` and `reminders.csv` are written beside the old file, which is then replaced in one step | When the computer stops halfway, the old file is still whole |
| `remind` writes the letters first and their rows after that | A row without a letter would be a fee for a letter that nobody got. Letters without a row are written over by the next run |

## Program design

| Part | What it does |
| --- | --- |
| `dues/bank.py`, new | Reads the file of the bank, and refuses what it cannot read |
| `dues/payments.py`, new | Loads and saves the payments, says which ones are new, and finds the plot in a text |
| `dues/accounts.py`, new | Gives for each plot its bills with fees, paid and open, and what was paid too much |
| `dues/reminders.py`, new | Says which letters are due, writes them and keeps their rows |
| `dues/files.py` | Gets a function that writes a CSV file |
| `dues/__main__.py` | Gets the commands `read`, `assign`, `open` and `remind` |

### Decisions

| Decision | Why |
| --- | --- |
| Two lines are equal when day, payer, text and amount are the same. Equal lines are counted: what the file of the bank has more often than `payments.csv` is new | The bank gives its lines no number. Some people pay in two halves of the same sum on one day, and a file that was made at noon has only the first |
| `remind` takes `--on` with a day, and without it the day is today | Ines writes the letters on a Sunday and dates them on the Monday. And a trial needs it |

## The pieces

| | What is there afterwards | Proof |
| --- | --- | --- |
| 1 | `read` takes in a file of the bank, and `open` shows what is open | Tests for points 1, 2, 3, 5, 6, 7 and 13. The two files of the bank in `sample/` are read one after the other |
| 2 | `assign` gives a payment to a plot | Tests for point 4, with a `read` afterwards |
| 3 | `remind` writes the first letter, and `--look` shows it | Tests for points 8, 10 and 11. One of them opens every letter of a run and holds its deadline and the words for the transfer to point 10 |
| 4 | Further letters with their fee, and a letter that is taken back | Tests for points 9 and 12, and a run that breaks off before the rows are written |

For point 14 the old tests stay as they are and pass, and `list` and `bills` are compared on `sample/` between the two versions.

## The way back

The old version goes on working in the same folder. It does not look at the new files.
