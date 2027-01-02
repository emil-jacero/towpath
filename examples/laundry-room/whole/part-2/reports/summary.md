The sheet of each month is kept in `sheets/`, and the shares are together exactly the cost.

**Decided without asking:**
- **Sheets that are older than 13 months are deleted.** To change it: `MONTHS` in `split.py`.
- The cents that rounding leaves over go to the flat that washed most. To change it: `shares` in `split.py`.
- A second run for the same month takes the place of the first sheet, and says so. To change it: the end of `split.py`.
- A month that has not begun, an empty list, and a cost that is no amount over 0 give a message and no sheet. An empty list can also mean that it did not come, and the message says so.

**What breaks:** the command needs the month as its first word now: `split.py 2026-03 84.50`. The old form stops with an error.
**Known faults:** none. The command runs in the folder of `costs`, as its README says.
**Not checked:** the real bills of Jonas.
