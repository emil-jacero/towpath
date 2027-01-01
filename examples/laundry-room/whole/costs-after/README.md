# The costs of the laundry room

Splits the cost of water and power of a month by how often each flat washed, and keeps a sheet for each month. Python 3.11 or later, no packages.

The list of the month comes from the booking page, whose folder `project` lies beside this one:

```sh
(cd ../project && python3 -m laundry month 2026-03) | python3 split.py 2026-03 84.50
```

It prints the sheet, and writes it to `sheets/2026-03.txt`. A second run for the same month takes the place of the first sheet, and says so. Sheets that are more than 13 months older than the month of the run are deleted. A month that has not begun, one in which nobody washed, and a cost of 0 or less give a message and no sheet. The cents that are left over by rounding go to the first flat of the list, which is the one that washed most.

## Run the tests

```sh
python3 -m unittest
```
