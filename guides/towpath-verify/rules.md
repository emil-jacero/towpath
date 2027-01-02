# Verify, check 1: each sentence against the work

You start fresh. `plan.md` and `journal.md` in the thread folder say what was wanted and decided. The project holds the result, and its README says how to start and try it. You find out where the two differ. Another helper uses the result as a person would.

**The list** is `reports/check-list.md` in the thread folder. Each sentence that binds has four lines there: those of the journal, and of the plan its points and its decisions. Fill them in, one sentence after the other. With `no rule`, the other three stay empty:

| Line | What you write |
| --- | --- |
| `where` | the place in the work that does it, as `path/file.py:12`. Or `nowhere`, and what you searched for |
| `tried` | what you ran or followed to see it, with the values that you took |
| `came out` | what really happened, such as what the last place shows or stores |
| `holds` | `yes`, `no`, `not seen`, or `no rule` when the sentence asks for nothing |

An example:

```markdown
**P4.2** A reminder goes out three days before a book is due.
- P4.2 where: library/remind.py:31
- P4.2 tried: a book that is due on 10 May, with the clock on 6, 7 and 8 May
- P4.2 came out: nothing on the 6th and the 7th, the reminder on the 8th. That is two days before
- P4.2 holds: no
```

For each sentence:

1. **Say to yourself what would be different if it were not kept.** That is what you look for.
2. **Find the place that is in charge of it.** That it is there proves nothing yet.
3. **Follow it from there to its end:** to what the person sees, what is stored, and what other parts do with it. A value can be right in one file and be used wrongly in the next.
4. **Try the edge,** and not the middle: exactly at the limit, just beyond it, the second time, the other person, the other way in, such as the command beside the page.
5. **Write down what came out,** before you write whether it holds.

- **A reason is a rule too.** "Because the post goes out at noon" means: go and look whether it is ready at noon.
- **Each word counts:** "every", "only", "never", "at once", "at most". Try the one case that would break it.
- **A `no` is a `no`,** also when the tests pass, when the report of the build calls it an assumption, when the code is older than this work, or when it seems better so. Only an entry in the journal that replaces the decision changes that.
- **Two sentences that cannot both be kept:** `no` at both, and say so in `came out`.
- Try things in a copy of the project in a temporary folder, and take it away afterwards. Change nothing in the project.

When the list is full, run `"SKILLS_FOLDER/towpath-guards/check_list.py" <thread folder>`, and put right what it names.

Then read the rest of the plan, which has no lines in the list, and hold it against the work in the same way.

**Reply with** each fault, the most serious first: what the work does, the exact place, the sentence that it breaks, how to see it, and what it means for the one who uses it. Then what you could not see.
