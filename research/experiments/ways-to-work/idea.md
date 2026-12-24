# The idea, in the words of the person

Everybody who meets the club is greeted in their own language, on the page and by the bot.

| Part | Repo | What is there afterwards | Needs first |
| --- | --- | --- | --- |
| 1 | greeter | `greeter.greeting(language)` gives the greeting for `en` (Hello), `sv` (Hej) and `de` (Hallo) | nothing |
| 2 | page | `page.render(language)` shows the greeting as well. **The person decides where: at the top or at the bottom** | 1 |
| 3 | bot | `bot.answer(language)` begins with the greeting. `bot.LANGUAGES` lists the languages. **The person decides the mark after the greeting: a comma or an exclamation mark** | 1 |
| 4 | page | `page.switch()` gives a `<select>` with one `<option>` for each language | 2 |

**What the parts agree on:** `greeting(language)` gives the English greeting for a language that it does not know.

**Part 1 goes out as soon as it is reviewed,** because the others use it. All other parts are held, and go out together after the check of the whole.

A repo finds another one beside it: `sys.path.insert(0, <folder>)`, with the folder from the environment variable `GREETER` or `BOT`, which `./lab test` sets. Everything is plain Python with `unittest`, and no more than a few lines.
