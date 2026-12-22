# A question to the person

They come from other work, have not seen what you saw, and may read it on a phone. A good question can be answered without opening anything else.

- **Say what it is about first:** what exists today, what goes wrong or is open, and what the answer changes for the people who use the result. Two to four short sentences in plain words. Explain a name before you use it, or do without it.
- **Give each choice what it leads to:** what they get, and what it costs. When the choice is about how something works, walk one real case through each.
- **Say what you would take, and why.** Keep the choices in their natural order.
- **Say whether you wait for it.**
- A choice that needs a picture gets one. A question that needs more than half a page has its details in an attached file.

When Plannotator runs (`plannotator inbox status`), the question goes to the thread's messages there: one message for the whole round, one block for each question.

```markdown
:::question
What happens to a booking when its owner moves out?

Today it stays in the calendar, and nobody else can take the time. Last month four mornings were blocked like this.

- [ ] It is freed at once — the time can be booked again, and the owner is not asked
  Pros: no blocked mornings
  Cons: a mistake in the list of tenants deletes a real booking
- [ ] The caretaker decides — a notice goes to the caretaker, who frees it
  Pros: nothing is lost by mistake
  Cons: one more thing to do, and the time stays blocked until then

Recommended: It is freed at once
Why: the list of tenants is changed twice a year, and a booking is quick to make again.

Stopped: I cannot write the plan until this is settled
:::
```

`:::question-multi` is for several picks, and `:::question-text` for an answer in words. Leave out the line `Stopped:` when you can go on. `plannotator inbox --help` has every other form.

With no Plannotator, ask the same in the chat, with the choices as A, B and C.

Then write the question and the answer into the journal, in their words.
