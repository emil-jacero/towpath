# Decisions

What was decided earlier, and why. A new piece of work keeps to these, or says openly that it changes one.

## 1. Money is reckoned in whole cents

The program turns each sum into whole cents when it reads it, and back when it shows it.

**Why:** with fractions, a bill once differed by a cent from the sum on the bank statement, and the treasurer looked for that cent for an evening.

## 2. The data is a few CSV files in one folder

There is no database. Each file has a heading, and a person can read and repair it with a text editor.

**Why:** the treasurer changes every few years. Whoever comes next must be able to go on, also without this program.

## 3. What is not right is refused, and never guessed

When a line in a file cannot be read, the program stops and names the file and the line. It does not leave the line out and go on.

**Why:** a bill that is wrong is worse than a bill that comes a day later.
