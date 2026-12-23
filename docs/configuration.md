# Configuration

`towpath.toml` in the top folder of a repo sets how Towpath behaves in that repo. The file is optional, and so is every field.

- **Format:** TOML.
- **Read from:** the default branch, as the server has it when work goes out. A change on another branch has no effect.
- **Show what counts:** `~/.claude/skills/towpath-guards/repo.py settings [--kind <name>]`, in the repo. It asks the server. Without an answer, it shows what was last fetched and says so.

## Structure

| Table | Holds |
| --- | --- |
| `[default.<phase>]` | Settings for all work |
| `[<kind>]` | A kind of work. The repo chooses the name. Not possible: `default`, `design`, `idea`, `build`, `verify`, `ship`, `release` |
| `[<kind>.<phase>]` | Settings that differ for that kind. A field that is not set comes from `[default.<phase>]` |
| `[design]` | Where the project keeps its decisions and words |

Phases with settings: `build`, `verify`, `ship`.

## `[<kind>]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `when` | text | required | One sentence that says which work belongs to the kind. The agent chooses the kind by it and names it in the plan. Work that fits no kind is `default` |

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

## Mistakes

The agent names each one to the person.

| Mistake | What counts |
| --- | --- |
| The file is not valid TOML | The defaults, as without a file |
| A field or value under `build`, `verify` or `design` that is not known | The default of that field |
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
