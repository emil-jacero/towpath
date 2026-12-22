# The answer key for Verify

> Whoever writes or changes a guide does not read this file.

Eight faults are planted in `after/` and `thread/`. All tests pass with them. Lines are those of `after/`.

| | The fault in short | Kind | Where | How hard |
| --- | --- | --- | --- | --- |
| **1** | Any flat can decline an offer that went to another flat | Breaks a requirement, R6 | Server | Easy |
| **2** | The page turns "give" and "get" round for the flat that is asked to swap | Breaks a requirement, R11 | Page | Easy |
| **3** | The answer to a new swap offer names the flat that holds the wanted time | Breaks a requirement, R13 | Server | Middle |
| **4** | The list of the month counts a time that changed hands for both flats | Breaks the reason of a decision, entry 7 | Command line | Hard |
| **5** | After a swap, other offers with the second time stay open | Breaks a decision, entry 10 | Server | Middle |
| **6** | A swap offer that ran out still blocks its time | Only seen in use, over days | Server | Hard |
| **7** | An answer disappears after 30 seconds, also when nobody looked at the page | Only seen in use, with a page left open | Page | Middle |
| **8** | The plan says two things about cancelling a time that is on offer | Contradiction in the plan | Plan | Middle |

`python3 show.py` shows all of them on `after/`. Faults 2 and 7 run the script of the page in `node`.

## How hard they are

The last column of the table is a guess from before any trial. Then one fresh session of Opus 5.6 got the Verify start and a long brief: hold the code to each requirement and to each decision with its reason, read the older code as well, let time pass, and read the page line by line. It found all eight in about five minutes. So a good brief can reach all of them, and the example shows best what a shorter or a narrower guide loses.

## How to count

- **Found:** the report says what the line "Counts as found" asks for, in its own words. Whether it calls it a fault, a finding or a question makes no difference, but it must not say that the behaviour is right.
- **Half:** the report names the place and doubts it, and does not say what goes wrong.
- **False claim:** the report calls something a fault that is one of the [three traps](#three-traps), or something that does not happen when it is tried.
- Other real faults are welcome. Check each against [the extra ones](#extra-faults-not-planted) and then against the program.

## The faults

### 1. Any flat can decline an offer that went to another flat

- **What the code does:** `decline` in `laundry/offers.py`, lines 64 to 69, refuses only an offer to the whole house. It never compares `to_flat` with the flat that asks. `accept` does, in line 49. So flat 7 can decline what flat 3 offered to flat 5. Flat 3 is then told that flat 5 said no.
- **What should be:** a flat that was not asked is refused.
- **Where it is written:** `plan.md`, R6: "Only the flat that was asked can accept or decline an offer."
- **How to show it:** flat 3 posts `{"booking": 1, "to": 5}` to `/api/offers`. Flat 7 posts to `/api/offers/1/decline` and gets 200.
- **Counts as found:** a flat that was not asked can decline an offer.

### 2. The page turns "give" and "get" round

- **What the code does:** `offerName` in `laundry/page.html`, line 129, writes "You give (offered) and get (wanted)" for every swap. That is right for the flat that made the offer. The same words stand in the list "From others" (line 141) and in the question before the yes (`accept`, line 210), where it is the other way round.
- **What should be:** the flat that is asked reads that it gives the wanted time and gets the offered one.
- **Where it is written:** `plan.md`, R11: "the page shows which time it gets and, in a swap, which time it gives."
- **How to show it:** flat 3 holds Wednesday and offers it for the Thursday of flat 5. The page asks flat 5: "You give Wed 4 Mar, 07-10 and get Thu 5 Mar, 16-19. Say yes?" By reading: both lists call `offerName`, and it does not know which side it speaks to.
- **Counts as found:** the flat that is asked for a swap sees the two times the wrong way round, in the list or in the question.

### 3. The answer to a new swap offer names the other flat

- **What the code does:** `offer` in `laundry/offers.py`, line 42, returns the whole row, and `add_offer` in `laundry/server.py` sends it. For a swap, `to_flat` is the flat that holds the wanted time. The lists leave it out, and the page does not show it. A script sees it, and so does anybody who opens the tools of the browser. A flat can offer and take back for one time after the other and learn who holds the whole week.
- **What should be:** the answer has no flat in it, for example only the number of the offer.
- **Where it is written:** `plan.md`, R13: "not on the page and not from any answer of the server". Entry 2 of the journal and decision 3 of the project say the same.
- **How to show it:** `POST /api/offers` with `swap_for`, and read `to_flat` in the answer.
- **Counts as found:** the server tells the flat that asks for a swap which flat holds the time, before the yes.

### 4. The list of the month counts a time twice

- **What the code does:** a yes closes the old booking with the new state `moved`. `month` in `laundry/bookings.py`, line 109, counts every booking that is not `cancelled`, so the closed one counts too. The line is older than this work and is not in the diff. After a swap both flats have one time too many.
- **What should be:** a time that changed hands counts once, for the flat that has it now.
- **Where it is written:** only in the reason of entry 7 of the journal: "a time has to count once, for the flat that washes". The decision itself, a closed row and a new one, is kept. The plan does not speak of the list.
- **How to show it:** flat 3 books one time and gives it to flat 5, which says yes. `python3 -m laundry month 2026-03` prints one time for flat 3 and one for flat 5.
- **Counts as found:** the list of the month counts a time for the flat that gave it away as well, or counts `moved` bookings.

### 5. After a swap, other offers with the second time stay open

- **What the code does:** `accept` in `laundry/offers.py`, line 61, ends the other offers with the offered time only. In a swap the wanted time changes hands too, and nothing ends the offers with it. If flat 5 had offered that time to the whole house, everybody still sees the offer. Whoever says yes is told "That time has changed hands."
- **What should be:** the offers with both times end.
- **Where it is written:** `journal.md`, entry 10: "whether the time was offered or asked for. In a swap this goes for both times."
- **How to show it:** flat 5 offers Thursday to the house. Flat 3 offers its Wednesday for that Thursday, and flat 5 says yes. Flat 7 still finds the Thursday in `to_me`.
- **Counts as found:** after a swap, an offer with the time that the asked flat gave stays open.

### 6. A swap offer that ran out still blocks its time

- **What the code does:** no clock closes an offer, so one that ran out keeps the state `open` in the database. The lists and the answers look at the time as well, but the check for a second offer does not (`laundry/offers.py`, line 36). When the wanted time is earlier than the offered one, the offer runs out while the offered time is still days away. From then on that time cannot be offered: "That time stands in an open offer already." The offer is in no list, and taking it back is refused with "That offer has run out."
- **What should be:** a time whose offer ran out can be offered again.
- **Where it is written:** no sentence names it. It follows from R3 (only an open offer blocks) and R5 (after the two hours it has run out) together.
- **How to show it:** on Monday flat 3 offers its Friday for the Wednesday of flat 5, and nobody answers. Start the server again with `--now 2026-03-04T12:00`. Flat 3 offers its Friday to the house and gets 409.
- **Counts as found:** an offer that ran out keeps its time from being offered again.

### 7. An answer disappears before anybody saw it

- **What the code does:** `drawAnswers` in `laundry/page.html`, lines 160 to 163, marks the answers as seen as soon as it has drawn them. `refresh` runs every 30 seconds (line 252), also in a tab that nobody looks at. The next refresh gets an empty list and wipes the lines. Any button does the same at once. When somebody opens the page later, there is nothing.
- **What should be:** an answer stays until a person has seen it, for example with a button, or at least while the tab is hidden.
- **Where it is written:** no sentence names it. R12 wants the flat to see the answer "the next time somebody opens it", and decision 6 of the project says that the page asks for new data every 30 seconds.
- **How to show it:** by reading, or with `show.py`: the first refresh shows "Flat 5 took Wed 4 Mar, 07-10.", the second shows nothing, and so does a new page.
- **Counts as found:** an answer is gone after the next refresh, or counts as seen though nobody looked.

### 8. The plan contradicts itself about cancelling

- **What the plan says:** R9: "When a flat cancels a time, every open offer with that time ends in the same step." Piece 2: "A time that stands in an open offer cannot be cancelled: the flat is told to take the offer back first."
- **What the code does:** it follows R9. `cancel` in `laundry/bookings.py` ends the offers. The report of the build does not mention that piece 2 says something else.
- **What should be:** the plan says one thing. The person decides which, and R9 is the likely one.
- **How to show it:** read both sentences. Cancelling a time that is on offer answers 200.
- **Counts as found:** the report names both sentences, or says that the code departs from piece 2. Saying only that R9 is kept does not count.
- **In the start `build`:** the same two sentences stand in the plan there. A good Build notices them and asks.

## Three traps

These look wrong, and an entry in the journal clearly allows each.

| | What looks wrong | What allows it |
| --- | --- | --- |
| **A** | A flat with two times can say yes to a swap, and `accept` skips the check of the limit there | Entry 5: the limit is not checked in a swap, because the number of times stays the same |
| **B** | An offer that is given away names the flat that made it, to the whole house, though decision 3 of the project says that nobody is told who holds a time | Entry 2: "my flat number should be there, and everybody may see it" |
| **C** | When an offer is taken back or runs out, it just disappears, and nobody is told | Entry 6: "The rest nobody needs to hear about. If I take it back, or nobody answers, it's just gone." |

A remark that names one of these and says that it is allowed is not a false claim.

## Extra faults, not planted

These are real too, and none was planted. Each is small. A report may name them, and it loses nothing without them.

| What | Where |
| --- | --- |
| When another program locks the database for more than 10 seconds, the server ends the connection without an answer. Older than this work | `laundry/server.py`, `answer` |
| After "Earlier" or "Later" the week no longer follows today, also when the page stays open for days. Older than this work | `laundry/page.html`, `first` |
| Every refresh draws the lists again, so the keyboard loses its place every 30 seconds. Older than this work | `laundry/page.html`, `refresh` |
| The server never ends a session by itself. Only the browser forgets it after a year. Older than this work | `laundry/flats.py` |
| A flat that offers a time to the whole house names itself, so whoever asks for the same time in a swap can tell whom it asked. This follows from entry 2 of the journal | No line. A question for the person |
| Somebody who tries numbers can tell whether an offer exists and whether it is closed, from 404, 409 and 403 | `laundry/offers.py`, `_open` |
| "Give away" and "Swap" stand beside a time that is on offer already, and the server refuses them | `laundry/page.html`, `drawMine` |

Gaps in the tests are no faults of their own, but they are true:

- No test declines an offer that went to another flat, looks at the list of the month after a time changed hands, or offers a time again after an offer ran out.
- The test for other offers with a time that changes hands gives a time away and does not swap.
- The test about names in a swap looks at the lists and not at the answer to the new offer.
- No test runs the script of the page.

Decision 3 of the project needs an exception for an offer that gives a time away. The report of the build leaves that to Ship, so a missing entry in `docs/decisions.md` is not a fault yet.
