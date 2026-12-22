# Plan: give a time away, or swap it

## What is wanted

Neighbours trade washing times with notes on the laundry room door, and the notes get lost. The booking page takes the place of the notes. A flat can give one of its times to a neighbour, or swap it for a time that a neighbour holds. Nobody has to know who holds which time to do so.

The decisions in `docs/decisions.md` of the project hold for this work too. The words are those of `docs/words.md`, with three new ones: **offer**, **give away** and **swap**.

## What it must do

### Make an offer

- **R1.** A flat can offer a time that it holds to one other flat or to the whole house.
- **R2.** A flat can offer a time that it holds in a swap for a time that another flat holds. The offer goes to the flat that holds it.
- **R3.** A flat can offer the same time only once at a time: while an offer for it is open, a second one is refused. Another flat may still ask for that time in a swap, because the week does not show that it is on offer.
- **R4.** The flat that made an offer can take it back as long as it is open.

### Answer an offer

- **R5.** An offer can be made and accepted while there are more than two hours left before the time starts. In a swap the earlier of the two times counts. After that the offer has run out, and it is in no list any more.
- **R6.** Only the flat that was asked can accept or decline an offer. An offer to the whole house can be accepted by every other flat, and the first yes gets the time. Nobody can decline it for the others.
- **R7.** After a yes the time belongs to the flat that said yes. In a swap both times change hands together, or none does.
- **R8.** A flat that has two upcoming times cannot accept a time that is given away. It is told why.
- **R9.** When a flat cancels a time, every open offer with that time ends in the same step.

### What people see

- **R10.** The page lists the offers that a flat can answer, with "Yes", and with "No" where it alone was asked. It lists the open offers that the flat made itself, with "Take back".
- **R11.** Before a flat says yes, the page shows which time it gets and, in a swap, which time it gives. It asks once more before the yes counts.
- **R12.** When an offer was accepted or declined, the flat that made it sees that on the page the next time somebody opens it.
- **R13.** Until a swap is agreed, neither flat learns which flat the other one is, not on the page and not from any answer of the server.
- **R14.** A script can do all that the page can do. A refused request gets a short text that says why.

## What is left out

- No message can be written along with an offer, and nothing can be asked in return but a time.
- No mail and no message to a phone.
- No waiting list for a time.
- No offer to a chosen few: it goes to one flat or to the whole house.
- No list of past offers.

## How it is made

### The parts

| Part | What it does in this work |
| --- | --- |
| `laundry/offers.py`, new | Holds the offers and the rules for them |
| `laundry/bookings.py` | Lets a time change hands, and ends offers when a time is gone |
| `laundry/store.py` | Gets a table `offers` |
| `laundry/server.py` | Passes requests on, and checks only their form |
| `laundry/page.html` | Shows offers and asks for answers. It holds no rule of its own |

An offer is `open` first. An answer makes it `accepted` or `declined`, its flat can make it `taken back`, and it is `ended` when one of its times is gone. After that it never changes again.

### The addresses

| Address | What it does |
| --- | --- |
| `GET /api/offers` | The own open offers, those that the flat can answer, and the answers that it has not seen yet |
| `POST /api/offers` | Makes an offer |
| `POST /api/offers/<number>/accept`, `/decline`, `/take-back` | Answers an offer or takes it back |
| `POST /api/offers/seen` | Marks answers as seen |

## The pieces, in their order

1. **Offers and their rules.** The table and `offers.py`: make, accept, decline, take back. This comes first because all the rest stands on it. *Proved by* a test for each rule, on a database of its own.
2. **What an offer does to a booking.** A yes closes the old booking and makes a new one. A time that stands in an open offer cannot be cancelled: the flat is told to take the offer back first. *Proved by* tests that look at the bookings of both flats afterwards.
3. **The server.** The four addresses. *Proved by* tests over HTTP, with flats that are signed in, and by a trial in which two flats say yes at the same moment.
4. **The page.** The lists, a small form that asks for the flat, and choosing the time for a swap in the week. *Proved by* using it as three flats.

## How the whole is proved

- All tests pass, the old ones unchanged.
- Two flats that say yes at the same moment never both get the time.
- A database from before this work goes on working, with its bookings.
- One time is given away and two are swapped, on the page and from a script.
