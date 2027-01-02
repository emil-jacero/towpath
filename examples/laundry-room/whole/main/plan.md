# The costs of a month in one step

Jonas splits the cost of water and power by the list of the month. Today he copies the numbers by hand, and the shares are sometimes a cent more or less than the bill. Afterwards one command prints the shares, they are together exactly the bill, and the sheet is kept.

**Kind of work:** default. Two parts, one in each repo. Part 1 is designed along with the person. Part 2 decides by itself.

## Product design

### What must hold
1. The list of the month begins with the flat that washed most. No flat that washed is missing in it. Washed means, as today: a time was booked and not cancelled.
2. The shares of all flats are together exactly the cost of the month.
3. The sheet of a month can be found again a year later, on the computer of Jonas. It has a backup each night, so the sheets do not go into git.

## The parts
See the list. Part 2 takes the list that part 1 prints.
