# The text of a pull request

Everybody who can see the repo can read it, now and later. So it stays with the work: no names of people, no path of a home folder, nothing from the journal but the pieces, and no `@` before a word.

While the work is built, it is a draft that shows how far the work is:

```markdown
<What there will be at the end, and for whom. One or two sentences.>

**In work.** A piece is ticked off when it was seen to work.

- [x] 1. <what is there now, in a few words>
- [ ] 2. <what comes next>
```

All pieces of the plan stand there from the start. The title says what the whole change does, in the way that the project writes its titles.

- **Open it** when the first piece is committed: push the branch, then `gh pr create --draft --title "<title>" --body-file <file>`. A thread has one pull request, so look into the head of the journal first, and write its number there at once.
- **After each piece:** push, then `gh pr edit <number> --body-file <file>` with the piece ticked off.
- **For the review of the result:** push the final version, replace the whole text by the summary of Ship, without its line "When you say yes" and without what the first lines of this form rule out, then `gh pr ready <number>`. A draft cannot be merged.
- **In a repo on a Forgejo** the program is `../towpath-guards/forgejo.py`, here and wherever a guide says `gh`. `repo.py settings` says when that is so. It takes the same words, and names those that it knows when it refuses one. Write the whole address of the pull request into the journal and into messages: a short `<owner>/<repo>#12` is taken for one at GitHub.
- **When this computer has no login there,** the person gives it one with `towpath login <host>`, in a terminal of their own. Never ask them for the token itself. Go on building until then.
- The file for the text lies in the thread folder or a temporary one, never in the project.
