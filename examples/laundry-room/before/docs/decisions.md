# Decisions

What was decided earlier, and why. A new piece of work keeps to these, or says openly that it changes one.

## 1. The clock of the house

All times are written as the wall clock in the house shows them, without a time zone. The server runs on a small computer in the cellar, so its clock is the clock of the house.

**Why:** everybody who washes here stands in front of the same door. A time zone would only add a way to be wrong.

## 2. Two times for each flat

A flat holds at most two times that have not started yet. A time can be booked 14 days ahead.

**Why:** before this page there was a paper list. A few flats filled in every Saturday for months.

## 3. The week does not say who holds a time

The page and the server say that a time is taken, and never by which flat. A script gets no more than the page shows.

**Why:** two neighbours fell out over who always gets the evenings. Since the names are gone, nobody counts any more.

## 4. No row is deleted

A cancelled time keeps its row in the database, with the state `cancelled`.

**Why:** at the end of each month Jonas, the caretaker, splits the cost of water and power with `python3 -m laundry month`. When somebody asks about their share, he can look it up.

## 5. Every change takes the write lock first

A change checks the rules and writes in one transaction that starts with `BEGIN IMMEDIATE`. The function `write` in `store.py` does that.

**Why:** on Sunday evenings many people book at once. Two of them once got the same time, because both checks ran before the first write.

## 6. Only the network of the house

The page runs without a certificate, and a flat signs in with its number and a code of four digits. All people of a flat share the code, and a browser stays signed in for a year.

**Why:** the computer cannot be reached from outside the house. A forgotten password would cost Jonas more time than a wrong booking does. The page also has to work on old phones, so it uses plain JavaScript and asks for new data every 30 seconds.
