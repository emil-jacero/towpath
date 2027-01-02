# Ship, when more of it is yours

Only when `repo.py settings --phase ship` named this page.

## When nobody has to look

`ship.review = automated` holds only when all of these are true. Else make no documents, send the summary as a result, and say in its first line why.

- Verify left no fault that breaks the plan, and saw every point of "What must hold" in the way that the plan wants it proved.
- The result differs from the approved plan in nothing that changes what the person gets. Their yes to the plan is the only one here. At `autonomy = full` the plan as it was sent counts as the approved one. What you or a helper added beyond the plan, also as a repair, has no yes. A choice that the plan names as left to you is no such addition. Other words for the same thing, or a part inside that nobody notices, are no such difference: name them in the summary.
- At `autonomy = full`, the plan went to Plannotator before the work began. When it was only written in the chat, the person may not have seen it, and could stop nothing.
- The work does not change `towpath.toml`, and `ship.shipped_by` is `agent`.

When it holds: bring the work out as below, and send the summary afterwards with `message.py news`. Nobody answers then, so go on at once with "After the yes" in [after their answer](after-their-answer.md): the card of the end, the look at the real place, and closing the thread.

## When you bring it out

Only after the person said yes to this version, or at once where nobody has to look. Prepare everything up to the last act.

1. Note the version: `"SKILLS_FOLDER/towpath-guards/repo.py" note approved --thread <name> --kind <kind> <commit>`. Where nobody was asked, it is `note verified`. It lists every commit that goes out: when one stands there that the person did not hear of, ask.
2. `"SKILLS_FOLDER/towpath-guards/repo.py" ship <number of the pull request>` merges it. With `ship.way = push`, `repo.py ship <commit>` pushes it.
3. When it refuses, it says why. Put that right, or give the person the button with `message.py result` when it calls the act theirs. Nothing else brings the work out.

Then go on with "Look at the real place" in [after their answer](after-their-answer.md).

## A release

**A release of its own** is a tag, a release on GitHub, or a pull request that only a release tool made. When the work needs one, `ship.release.dedicated` says who does it. `agent`: push a new tag on work of the main branch, use one plain `gh release create <tag>`, or give `repo.py ship` the number of the pull request. No note is needed. `person`: a button. On a Forgejo it is the tag alone: the page of a release is made there by hand. Do not start one that nobody asked for.
