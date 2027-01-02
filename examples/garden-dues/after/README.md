# Garden dues

The yearly dues of an allotment club. The program reckons what each plot has to pay, and writes the bills. It takes in the payments from the bank, shows what is still open, and writes the reminders.

It needs Python 3.11 or later and nothing else.

## The files of the club

All files are in one folder. Every command takes `--data` with that folder, and without it takes the folder in which you are.

| File | What it holds |
| --- | --- |
| `plots.csv` | The plots: number, name, size in square metres |
| `rates.csv` | For each year: the base, the price of a square metre and of a cubic metre of water, and the due day |
| `water.csv` | For each year and plot: the cubic metres of water |
| `payments.csv` | The payments that came in, each with its number and its plot. The program makes this file |
| `reminders.csv` | The letters that were written, each with its fee and its deadline. The program makes this file too |

Sums stand there as `12.50`, and days as `2026-06-30`.

## The commands

| Command | What it does |
| --- | --- |
| `python3 -m dues list 2026` | Shows what each plot has to pay for that year |
| `python3 -m dues bills 2026` | Writes the bills of that year to `bills/2026/`, a text file for each plot |
| `python3 -m dues read bank.csv` | Takes in the payments from a file of the bank. Its place is seen from where you are, not from `--data` |
| `python3 -m dues assign 12 7` | Gives payment 12 to plot 7. With `none` in place of the 7 it takes the payment from its plot |
| `python3 -m dues open 2026` | Shows the bills up to that year that are not paid in full, what was paid beyond the bills, and the payments without a plot |
| `python3 -m dues remind` | Writes a letter to `reminders/` for each bill that is overdue. `--look` only shows them. `--on 2026-07-20` writes them as if it were that day |

When something is not right, the program says in one line why, and ends with a status other than 0.

## The payments

The file of the bank has the heading `Date;Payer;Text;Amount`, and is written in UTF-8. Only what came in is taken. You can read a file again, or one that overlaps with an earlier one.

A payment goes to the plot that its text names, such as `Plot 7`. When the text does not name one plot of the club, `open` lists the payment at its end, and `assign` gives it to a plot.

A payment covers the oldest bill first. The payments are reckoned from the bill of 2026 on. What was before is settled on paper.

## The letters

A letter is due when a bill is open more than 14 days after its due day, and 2.00 or more are missing. The first one is free. Each further one adds 5.00 to the bill, and comes when the deadline of the one before has passed.

Was the last letter about a bill a mistake? Delete its file in `reminders/`. The letter then counts as never written: its fee is gone, and the next run writes it again.

## Try it

`sample/` is the folder of a made-up club with eight plots. Work on a copy of it:

```sh
cp -r sample trial
python3 -m dues list 2026 --data trial
python3 -m dues bills 2026 --data trial
python3 -m dues read sample/bank-june.csv --data trial
python3 -m dues open 2026 --data trial
python3 -m dues assign 3 3 --data trial
python3 -m dues remind --on 2026-07-20 --data trial
```

## Run the tests

```sh
python3 -m unittest
```

## Where things are

| File | What it holds |
| --- | --- |
| `dues/club.py` | The plots, the rates and the water, and how a bill is reckoned |
| `dues/bills.py` | The bills as text files |
| `dues/bank.py` | Reading the file of the bank |
| `dues/payments.py` | The payments, and the plots that they are for |
| `dues/accounts.py` | What each plot owes and has paid |
| `dues/reminders.py` | The letters to those who have not paid |
| `dues/files.py` | Reading and writing CSV files |
| `dues/money.py` | Sums, in whole cents |
| `dues/tables.py` | Tables for the screen |
| `dues/__main__.py` | The commands |
| `docs/decisions.md` | What was decided earlier, and why |
| `docs/words.md` | The words that the project uses |
