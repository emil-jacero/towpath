# A repo with OpenSpec, or with an `i2c.yaml`

What you find here goes below the questions of step 2, into the list of what you would write without asking. No question is added.

## With a folder `openspec`

- **Suggest `build.openspec = "write"`,** with what it brings: the repo keeps what was asked and designed for each piece of work, and its specs follow. Name `"approve"` beside it, for who wants to read each change first. When nobody has touched the folder for months, say that and suggest nothing.
- **The setting needs the program.** When this computer has no `openspec` and the repo pins none, say so.
- **List the lines that nobody follows any more.** OpenSpec hands `context` and `rules` of `openspec/config.yaml` to every agent. Lines there, and in `AGENTS.md`, can belong to another way of working, such as the gates, skills, commands and slices of Idea to Code. The agents of Towpath leave them out, and have to tell them apart from the rules of the project every time. Make one list with file and line, and say what stays. Change none of it: cleaning them is work of its own, and you offer it as a thread.

## With an `i2c.yaml`

It belongs to another tool, Idea to Code. **Read it for suggestions and never change it.** Towpath itself takes nothing from it, so a value counts only once it stands in `towpath.toml`.

| There | Here |
| --- | --- |
| `glossary`, `adr_folder`, the home of the decisions | `design.words`, `design.decisions` |
| `gates` for the plan and the result | `autonomy`, `ship.review`. Both on is the default |
| `autonomy` | `autonomy`, with other values: `step` is most like `phases`, and `run` like `gates` |
| The rule about merging | `ship.shipped_by`, `ship.way`, perhaps a kind of work with its own values |
| The rule about releases | `ship.release` |

- **Its rules are written in words, with conditions.** A setting has none. Take the value that holds in every case that the rule names. When one case needs more care, take the careful value for all. Or give it a kind of work of its own, when one sentence can say which work it is.
- **Name what has no setting here,** key by key through the whole file, a line each: each switch, each condition that is lost, and each rule that nobody would follow any more, such as the form of commits, the commands for the tests, or the words that a pull request may have. An agent of Towpath reads `AGENTS.md` and `CLAUDE.md`, so say which of these rules stand there already. To move the others is the person's, and not part of this.
