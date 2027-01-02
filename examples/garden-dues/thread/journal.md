# The treasurer sees who has paid, and writes the reminders

## Idea

"I get a file from the bank with all the transfers. Can the program not look by itself who has paid the dues, and write the reminders? I do that by hand, and last year two people got one who had paid."

### 1. Product design: How does the program know for which plot a payment is?
**Answer:** By the number in the text. "The bill asks them to write Plot and the number, and most do. Somehow. With a zero, in capitals, all in one word."

### 2. Product design: What if there is no number, but the name or the amount fits?
**Answer:** Then it stays open and Ines decides. "Don't guess. The grandson pays for his grandmother, and half the bills are about the same. And if somebody writes two plots, I want to see that one too. Show me those, I know my people."

### 3. Product design: Somebody owes for last year and pays now. Which bill is that for?
**Answer:** The oldest. "Always the oldest first, with the fees, also if they write the new year on it. That's in the rules of the club. And from 2026 on, please. What was before I have on paper, and it's settled."

### 4. Product design: When does a reminder go out?
**Answer:** After two weeks. "Two weeks after the due day I start. Not for a few cents, though. Under two euros I let it be, that isn't worth the paper."

### 5. Product design: What does a reminder cost?
**Answer:** The first one nothing, then five euros. "The first one is friendly, people forget. If I have to write again because of the same bill, it's five euros, each time. But they get their two weeks first."

### 6. Product design: Somebody may have paid while the letter is on its way. What should the letter say?
**Answer:** Up to which day the payments are counted. "I get the file from the bank every three or four weeks. So the letter has to say how far I have looked. Whoever paid after that day knows that it's fine, and doesn't ring me up."

### 7. Product design: A payment turns up later, and the letter was wrong. What happens to the fee?
**Answer:** Nothing by itself. "I decide that. Sometimes they were late all the same. But I must be able to take a letter back, as if I had never written it."

### 8. Product design: Somebody paid too much. Does the program set it off?
**Answer:** With their own next bill. "Show it to me, and count it for their next one. But I need to know what is still to come in, so don't mix it up with that."

### 9. Architecture design: Where are the payments and the letters kept?
**Decided by the agent:** in two more CSV files in the same folder, because decision 2 of the project says so, and Ines can repair a row by hand. Instead of a database.

### 10. Architecture design: In which order does `remind` write?
**Decided by the agent:** first all letters, then their rows in one step, because a fee without a letter is worse than a letter that is written twice. Instead of a row after each letter.

### 11. Program design: How does the program know a payment again?
**Decided by the agent:** by day, payer, text and amount, and it counts how often a line is there, because the bank gives no number and two halves of a sum on one day are two payments. Instead of leaving out every line that looks like a known one.

**Gate 1.** Ines read the plan and approved it: "Yes. That's how I want it."

## Build

### 12. Program design: May `remind` be run for a day that is not today?
**Decided by the agent:** yes, with `--on`, and every payment in `payments.csv` counts then, also one from after that day, because nobody should get a letter for money that is there. Instead of reckoning as if it were that day.

### 13. Product design: Does a plot with two open bills get one letter or two?
**Answer:** Two. "One for each bill, then it's clear what is for what."

### 14. Product design: Does `remind` say who gets no letter because less than 2.00 is open?
**Decided by the agent:** no, because `open` lists these bills like all others, and Ines looks there first.

**Done:** all four pieces. All 38 tests pass, 6 of them from before. [The report](reports/build.md) says what was built.

**Next:** Verify.
