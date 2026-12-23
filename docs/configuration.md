# Configuration

`towpath.toml` in the top folder of a repo sets how Towpath behaves in that repo. The file is optional, and so is every field.

- **Format:** TOML.
- **Read from:** the default branch, as the server has it when work goes out. A change on another branch has no effect.
- **Show what counts:** `~/.claude/skills/towpath-guards/repo.py settings [--kind <name>]`, in the repo. It asks the server. Without an answer, it shows what was last fetched and says so.

## Every setting

This is the whole set. Each field stands here with its default, or with an example where it has none.

```toml
[default.build]
model = "sonnet"            # example. Not set: the model of the session
effort = "high"             # example. Not set: the effort of the session

[default.verify]
model = "opus"              # example. Not set: the model of the session
effort = "high"             # example. Not set: the effort of the session

[default.ship]
review = "guided"
shipped_by = "person"
way = "pull-request"

[default.ship.release]
dedicated = "person"
unified = "person"
branches = []
titles = []

[docs]                      # "docs" is an example of a name that the repo chooses
when = "only documents change"

[docs.ship]                 # also possible: docs.build, docs.verify, docs.ship.release, with the same fields as above
review = "approval"         # example. Only what differs from [default.ship]

[design]
decisions = "docs/adr/"      # example. Not set: the place in use, else docs/decisions.md
words = "GLOSSARY.md"        # example. Not set: the place in use, else docs/words.md

[workspace]                 # only in the folder that holds several repos
questions = "main"
at_once = 2
list = "file"
place = "house/laundry"     # example. Counts only with list = "issue" or "store"
```

## Structure

| Table | Name | Holds |
| --- | --- | --- |
| `[default.build]`, `[default.verify]`, `[default.ship]`, `[default.ship.release]` | fixed | Settings for all work |
| `[<kind>]` | chosen by the repo | A kind of work, such as `[docs]` or `[infra]` |
| `[<kind>.build]`, `[<kind>.verify]`, `[<kind>.ship]`, `[<kind>.ship.release]` | as the kind | Settings that differ for that kind |
| `[design]` | fixed | Where the project keeps its decisions and words, for all kinds |
| `[workspace]` | fixed | How work across several repos is held together |

`idea` has no settings.

## Kinds of work: `[<kind>]`

`<kind>` stands for a name that the repo chooses. **Towpath has no built-in kind but `default`.** `[docs]` in this document and in Towpath's own `towpath.toml` is such a chosen name. `when` says what it means.

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `when` | text | required | One sentence that says which work belongs to the kind |

- **Choice:** in Idea, the agent compares the work with each `when` and names the kind in the plan. The person approves it with the plan. No program checks it.
- **No match:** work that fits no kind is `default`. `default` has no `when`.
- **Inheritance:** a field that a kind does not set comes from `default`, else from the defaults below.
- **Number:** a repo can have any number of kinds, also none. A thread has one.
- **Names:** not possible: `default`, `design`, `workspace`, `idea`, `build`, `verify`, `ship`, `release`. A name with other signs than letters, digits, `-` and `_` stands in quotes: `["ui/ux"]`.

| Example | Effect |
| --- | --- |
| `[docs]` with `when = "only documents change"`, and `[docs.ship]` with `review = "automated"` | Documents go out without a review. Everything else is reviewed as `[default.ship]` says |
| `[infra]` with `when = "a server or a deployment changes"`, and `[infra.ship]` with `shipped_by = "person"` | The person ships changes to servers, also where the agent ships everything else |

In the next three parts, `<kind>` is `default` or a kind of the repo.

## `[<kind>.build]`, `[<kind>.verify]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `model` | `"opus"`, `"sonnet"`, `"haiku"`, `"fable"` | that of the session | Model that does the work of the phase |
| `effort` | `"low"`, `"medium"`, `"high"`, `"xhigh"`, `"max"` | that of the session | Effort of that model. Not every model has every level |

With one of them set for `build`, a helper agent builds. Without, the session does. Verify always runs in helpers. Its repairs run with the settings of `build`.

## `[<kind>.ship]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `review` | `"guided"` | yes | Summary of the result, and a guided review of the changes. The person approves or gives feedback. Work without changes in git gets the summary only |
| | `"approval"` | | Summary of the result: major changes, what breaks, risks, known faults, what was not checked. The person approves |
| | `"automated"` | | No review. The summary comes afterwards. Falls back to `"approval"` when Verify left a fault that breaks the plan, when a point of the plan was not proved in the way that the plan names, or when the result differs from the approved plan in a way that changes what the person gets. With `shipped_by = "person"`, the summary comes with the button |
| `shipped_by` | `"person"` | yes | The person merges or pushes, with a button |
| | `"agent"` | | The agent merges or pushes exactly the version that was approved, or verified with `review = "automated"` |
| `way` | `"pull-request"` | yes | The work is merged through a pull request. Build opens it as a draft and adds each finished piece |
| | `"push"` | | The work is pushed to the default branch. Nothing is merged, so a release tool that works with pull requests cannot be used |

- The agent merges in the way that GitHub has as the default of the repo, and only when no check failed, was cancelled or is still running. A cancelled check counts as passed when the same check passed in another run.
- A change to `towpath.toml` always needs the approval of the person, also with `review = "automated"`.
- `"guided"` needs "Code review" switched on in the settings of the Plannotator Inbox. Without it, the guide is shown without a verdict, and a question follows. Without Plannotator, the summary goes to the chat.
- Always stopped, with every setting: a forced push to the default branch.

## `[<kind>.ship.release]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `dedicated` | `"person"`, `"agent"` | `"person"` | Who merges a pull request that holds only a release, pushes a tag, or makes a release on GitHub |
| `unified` | `"person"`, `"agent"` | `"person"` | Who ships work that makes a release by going out. `"agent"`: as `shipped_by` says |
| `branches` | list of patterns | `[]` | Branch names that mark a dedicated release |
| `titles` | list of patterns | `[]` | Titles of a pull request or a commit that mark a unified release |

- In a pattern, `*` stands for any text. The case of the letters does not matter.
- With both lists empty, no release is recognised. A tag and a release on GitHub are, in any case.
- With `dedicated = "agent"`, a release needs no review. The agent merges it only when GitHub calls it ready to merge and all of its commits are from the release tool.
- The agent makes a release on GitHub with one plain `gh release create <tag>`. Changing or deleting one stays with the person.
- A tag from the agent has to be new, and on work that the default branch has. For tags and releases on GitHub, `[default.ship.release]` counts.

## `[design]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `decisions` | path in the repo | the place in use, else `docs/decisions.md` | File or folder for decisions with their reasons |
| `words` | path in the repo | the place in use, else `docs/words.md` | File for words with a fixed meaning |

A path counts from the top folder of the repo. Not possible: a path that begins with `/` or `~`, or that holds `..`.

## `[workspace]`

For [large work](large-work.md), a main thread starts an agent for each part and keeps a list of the parts. This table stands in the `towpath.toml` of the folder that holds the repos.

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `questions` | `"main"` | yes | The questions of all parts come into the main thread |
| | `"parts"` | | Each part asks in a thread of its own. The main thread shows which part waits, and links to it |
| `at_once` | number from 1 on | `2` | How many parts build and check at the same time. Parts that are designed or wait for you do not count |
| `list` | `"file"` | yes | The list of the parts stands in the folder of the main thread |
| | `"issue"` | | It stands in an issue on GitHub |
| | `"store"` | | It stands in an entry of an OpenSpec store |
| `place` | text | none | For `"issue"` the repo, `"owner/repo"`. For `"store"` the name of the store |

- **Read from:** a folder that is a git repo with a server: its default branch, as everywhere. Any other folder: the file on the disk, and only this table of it.
- `questions` can be another one for one piece of work or for a single part. Tell the main thread.
- The table never changes what a repo says about review and shipping.

## Mistakes

The agent names each one to the person.

| Mistake | What counts |
| --- | --- |
| The file is not valid TOML | The defaults, as without a file |
| A field or value under `build`, `verify`, `design` or `workspace` that is not known | The default of that field |
| `list = "issue"` or `"store"` without a fitting `place` | `list = "file"` |
| A field or value under `ship` that is not known | For that kind, the person reviews and ships |
| A kind without `when`, or with a field that is not known | For that kind, the person reviews and ships |
| One of these two under `default` | For all work, the person reviews and ships |
| Anything else at the top of the file | For all work, the person reviews and ships |

## Example

```toml
[default.build]
model = "sonnet"
effort = "high"

[default.ship]
review = "guided"
shipped_by = "agent"
way = "pull-request"

[default.ship.release]
dedicated = "agent"
unified = "person"
branches = ["release-please--*"]
titles = ["feat*", "fix*"]

[docs]
when = "only documents change"

[docs.ship]
review = "automated"

[design]
decisions = "docs/adr/"
words = "GLOSSARY.md"
```

`towpath.toml` is not related to `i2c.yaml`. Towpath takes no setting from that file.
