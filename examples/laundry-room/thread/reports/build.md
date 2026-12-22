# Report of the build

All four pieces are built. All 37 tests pass, and the 19 old ones were not changed.

## What was built

1. **Offers and their rules.** `laundry/offers.py` makes an offer, accepts it, declines it and takes it back. The end of an offer is written down when the offer is made: two hours before the time starts, or before the earlier one in a swap. `flats.py` can now say whether a flat exists.
2. **What an offer does to a booking.** `move` in `laundry/bookings.py` closes the old booking as `moved` and makes the new one. `end_offers` ends the open offers with a time that was cancelled or that changed hands.
3. **The server.** The addresses are those of the plan. The README lists them, with an example of each body.
4. **The page.** It has a list of offers from others and a list of the flat's own. "Give away" and "Swap" stand beside each of the flat's times. The answers to its offers stand at the top.

`docs/words.md` has the three new words.

## What was tried

- **Two flats at once.** Flats 5 and 7 said yes to the same offer at the same moment, 200 times. One of them got the time each time, and the other one was told that the offer is closed. The script is [two-at-once.py](../evidence/two-at-once.py), and its output is [two-at-once.txt](../evidence/two-at-once.txt).
- **An old database.** A database that the program made before this work kept its bookings, and a time in it was given away: [old-database.txt](../evidence/old-database.txt).
- **The page.** A script pressed the buttons in a browser without a window, as flats 3, 5 and 7: a swap with a yes, a time given to one flat with a no, and an offer to the whole house that was taken back. The trial compared the times of the flats before and after, and looked for errors in the browser. It found none. Nobody has used the page on a phone yet.

## What was assumed

- A flat with two times still sees the offers of others. It is told why when it says yes, and it can cancel one of its own first.
- A flat can offer a time to a neighbour who has two times already. Whether it fits is checked at the yes.
- A time that a flat was given counts as one of its two times from the yes on.

## What departs from the plan

- The plan speaks of a small form that asks for the flat. The page uses the browser's own box instead. Entry 12 of the journal has the reason.

## What is left for later

- The decisions that later work needs go to `docs/decisions.md` in Ship.
