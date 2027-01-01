The sheet of each month is kept in `sheets/`, and the shares are together exactly the cost.

**Decided without asking:**
- **Sheets that are older than 13 months are deleted.** To change it: `MONTHS` in `split.py`.
- The cents that rounding leaves over go to the flat that washed most. To change it: `shares` in `split.py`.
- A second run for the same month takes the place of the first sheet, and says so. To change it: the end of `split.py`.
- A month that has not begun, one in which nobody washed, and a cost of 0 or less give a message and no sheet.

**What breaks:** the command needs the month as its first word now: `split.py 2026-03 84.50`. The old form stops with an error.
**Known faults:** none.
**Not checked:** the real bills of Jonas.
