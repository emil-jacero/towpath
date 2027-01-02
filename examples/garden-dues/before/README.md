# Garden dues

The yearly dues of an allotment club. The program reckons what each plot has to pay, and writes the bills.

It needs Python 3.11 or later and nothing else.

## The files of the club

All files are in one folder. Every command takes `--data` with that folder, and without it takes the folder in which you are.

| File | What it holds |
| --- | --- |
| `plots.csv` | The plots: number, name, size in square metres |
| `rates.csv` | For each year: the base, the price of a square metre and of a cubic metre of water, and the due day |
| `water.csv` | For each year and plot: the cubic metres of water |

Sums stand there as `12.50`, and days as `2026-06-30`.

## The commands

| Command | What it does |
| --- | --- |
| `python3 -m dues list 2026` | Shows what each plot has to pay for that year |
| `python3 -m dues bills 2026` | Writes the bills of that year to `bills/2026/`, a text file for each plot |

When something is not right, the program says in one line why, and ends with a status other than 0.

## Try it

`sample/` is the folder of a made-up club with eight plots. Work on a copy of it:

```sh
cp -r sample trial
python3 -m dues list 2026 --data trial
python3 -m dues bills 2026 --data trial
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
| `dues/files.py` | Reading CSV files |
| `dues/money.py` | Sums, in whole cents |
| `dues/tables.py` | Tables for the screen |
| `dues/__main__.py` | The commands |
| `docs/decisions.md` | What was decided earlier, and why |
| `docs/words.md` | The words that the project uses |
