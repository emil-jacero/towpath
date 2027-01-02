# A folder that holds several repos

Large work across repos is led from there, and the table `[workspace]` says how. What each repo says about its own work stays in that repo. So here nothing else is asked or written, unless the folder is itself a repo with work of its own. The steps of [the setup](SKILL.md) hold, with these differences.

**Step 2, ask one question:** where the parts put their questions, `workspace.questions`.

| The value | What it means |
| --- | --- |
| **`main`**, the default | all in one conversation, with the number of the part in front |
| `parts` | each part has a conversation of its own, and the main one shows which part waits |

Walk one piece of work that two of these repos would share through both choices. The other fields of `[workspace]` stand in [the list of settings](settings.md), and go into the list of what you would write without asking.

**Steps 4 and 5, when the folder is a git repo with a server:** as they stand.

**Else the file on the disk counts.** There is no branch, no pull request and no button. Send the text and the table without the block `:::run`, and name the file in `approval` too: `attachments: ["<path>"], approval: "<path>"`. After their yes, write the file into the folder, run `repo.py settings` there, and look that it prints what they approved.

In a git repo without a server, only `[workspace]` counts from the disk. When the file holds more, it goes to the main branch too, as step 4 says.
