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
