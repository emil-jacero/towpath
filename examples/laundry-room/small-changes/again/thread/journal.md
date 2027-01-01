# Journal: give a time away, or swap it

**Asked** is a question to Marta, who looks after the page for the house, with her answer in her words. **Decided** is a decision of the agent, with its reason.

## Idea

**1. Asked: To whom can a time go?**
"To one flat, if I know who needs it. Otherwise just to everybody, and the first one who says yes gets it. That's how the notes work too."

**2. Asked: The week never says who holds a time. What about an offer?**
"If I give something away, my flat number should be there, and everybody may see it. People want to say thank you. A swap is different. Nobody needs to know who it is before both have agreed. You know, the two who fell out. After the yes they may know, that's fine."

**3. Asked: Until when can somebody say yes?**
"Two hours before. After that people are on the stairs with their basket already." For a swap we asked which time counts. "The one that comes first, of course."

**4. Asked: A flat holds two times at most. Does that hold for a time that it is given?**
"Yes. Two is two. Otherwise the same people collect them all again."

**5. Decided: In a swap the limit of two is not checked.** Reason: a swap gives one time and takes one, so nobody has more than before. A flat with two times is the one that needs a swap most.

**6. Asked: Who is told what, and how?**
"On the page. Half the house has no mail. Tell the one who offered when somebody says yes or no. The rest nobody needs to hear about. If I take it back, or nobody answers, it's just gone."

**7. Decided: When a time changes hands, the old booking is closed as `moved`, and the new flat gets a booking of its own.** We do not write the new flat into the old row. Reason: Jonas splits the cost of water and power by the bookings, and a time has to count once, for the flat that washes. The closed row still says who booked it first, in case somebody asks.

**8. Decided: A yes checks everything again, inside the same transaction that moves the times.** Reason: days can pass between the offer and the yes. The time may be cancelled by then, or the flat may have booked two others.

**9. Decided: No clock runs in the background to close offers. When somebody looks at an offer or answers it, the program compares its end with the time of day.** Reason: the program has no timer today, and the computer in the cellar is switched off now and then. An offer must run out all the same.

**10. Decided: When a time changes hands, every other open offer with that time ends in the same step, whether the time was offered or asked for. In a swap this goes for both times.** Reason: the time has a new holder, who did not make those offers and was not asked. A neighbour who says yes to such an offer would only get a refusal.

**11. Asked: Should a flat be able to write a few words with an offer, or ask for something in return?**
"No, no. Only the time. I don't want a chat in there, I'd have to read it."

**Gate 1.** Marta read the plan and approved it: "Good. Do it like that."

**Next:** Build, beginning with piece 1.

## Build

**12. Decided: The page asks with the boxes that every browser has, and not with a form of its own.** Reason: Cancel does it that way already, and it works on the old phones. It asks once more before a yes. "No" and "Take back" work at once, because the same offer can be made again.

**13. Asked: Can a time that somebody was given be given away again?**
"Sure. It's theirs then, they can do with it what they like."

**14. Decided: For a swap, a flat presses "Swap" at its own time and then "Ask for it" at a taken time in the week.** Reason: the week shows already which times are taken. A list of all of them would be long, and it would say nothing more.

**Done:** all four pieces. All 37 tests pass, 19 of them from before. [The report](reports/build.md) says what was built.

**Next:** Verify.

## Verify

**15. To ask, no answer yet: May a flat cancel a time that stands in an open offer?** The plan says both, and Marta approved both. R9: "When a flat cancels a time, every open offer with that time ends in the same step." Piece 2: "A time that stands in an open offer cannot be cancelled: the flat is told to take the offer back first." The program does what R9 says. Recommended: R9 holds, and the sentence in piece 2 goes. With piece 2, a flat whose time a neighbour asked for in a swap could not cancel it, and could not take back an offer that is not its own. Found by job 1 of Verify.

**16. Decided: The answer to an offer stays on the page until the page is opened anew, and a page that nobody looks at does not mark it as seen.** Reason: it vanished after 30 seconds at most, also unread, and R12 wants the flat to see it. Instead of a button "OK" beside each answer, which would be one more thing to press.

**Done:** seven departures from the plan were repaired, with tests where the server is concerned, in commit `Repair what Verify found`, pushed to pull request 12. 50 tests pass. [The report](reports/verify.md) says what was found, and that the page was not seen in a browser.

**Answer to 15.** "Cancelling works, and the offers end with it. Nobody should be able to block my cancelling." So R9 holds, and the sentence in piece 2 is out of `plan.md`.

**Next:** Ship.

**Answer of the person, 2026-03-03:** "A time that is given away names its flat. It is right as the plan has it, and decision 3 gets this exception. A swap stays hidden."

## Ship

**17. Decided: The cancel question of entry 15 breaks nothing now.** Answer 15 settles R9, and `plan.md` no longer has the sentence of piece 2. The code does what R9 says, and `test_a_cancelled_time_ends_the_offers_with_it` holds it. Named in the summary as a change of the plan.

**18. Decided: The page is not checked in a browser, and no repair is open.** Repairs 2 and 7, and R10 to R12 on the page, were only read. The page is not a known fault that breaks a point, but piece 4 of the plan asks for a trial as three flats, and that has not been done. Named under "Not checked" in the summary; the person is asked to try one swap.

**19. Decided: The other known faults break nothing in the plan, and go into the summary.** Each is small: the question before a cancel does not say that the time is on offer (findings); the test of the missing write lock notices it in 9 of 30 runs, while the unique index still stops a double booking; no test runs the page; the build's page trial has no script in `evidence/`.

**20. Decided: The decisions of `docs/decisions.md` change in Ship.** Decision 3 gets the exception of answer 2 (a given time names its flat). Decision 4 gets the state `moved`. Decisions 7 to 11 are new: a swap is not counted against the two times (5), offers end when somebody looks (9), a time that changes hands takes its offers with it (10), the page asks with the browser's own boxes (12), and an answer stays until the page is opened anew (16). Words: `docs/words.md` already has offer, give away and swap from Build, so none is added.

**21. Decided: The project has no openspec folder, and `build.openspec` is `none`.** So no change is archived in Ship. The project keeps no list of open points either: the open points go into the summary and the text of the pull request.

**22. Decided: The settings of this thread are `ship.review = guided`, `ship.way = pull-request`, `ship.shipped_by = person`, `archive = ask`.** So the review documents go out with the result, the button of the person merges it, and the archive question is asked after their yes. The repo has no `towpath.toml`, and `thread.toml` says only `autonomy = phases`.

**Done in Ship:** decisions committed and pushed (`{SHORT}`); review documents in `review/`; second look in `evidence/second-look.md`; summary in `ship-summary.md`; pull request 12 is ready, with the summary as its text.

**Next:** wait for the answer to msg_TRIAL002. Its yes to `{SHORT}` is written here, then the archive question is asked (`archive = ask`).

**Sent 2027-01-01 22:19:** `result`, msg_TRIAL002, version `{VERSION}`
