# Configuration

`towpath.toml` in the top folder of a repo sets how Towpath behaves in that repo. The file is optional, and so is every field.

- **Format:** TOML.
- **Read from:** the default branch, as the server has it when work goes out. A change on another branch has no effect.
- **Show what counts:** `~/.claude/skills/towpath-guards/repo.py settings [--thread <name>] [--kind <name>]`, in the repo. It asks the server. Without an answer, it shows what was last fetched and says so.
- **Set it up:** type `/towpath-setup` in the repo, or in the folder that holds several repos. It looks at the repo, asks you up to four questions, and brings the file as a pull request. In a repo that has a file, it names what is not understood and what is new since the last time.
- **Try a file before it is on the main branch:** `repo.py settings --file <path>` prints what would count.
- **For one thread:** each field but `when` can be different, as [the part on threads](#for-one-thread) says.

## Every setting

This is the whole set. Each field stands here with its default, or with an example where it has none.

```toml
[default]
autonomy = "gates"
ask = ["irreversible", "spending", "decided", "security", "breaking", "dependency"]
helpers = "checks"
archive = "ask"

[default.build]
model = "sonnet"            # example. Not set: the model of the session
effort = "high"             # example. Not set: the effort of the session
openspec = "none"
tests = "separate"

[default.verify]
model = "opus"              # example. Not set: the model of the session
effort = "high"             # example. Not set: the effort of the session
tests_and_docs = "helper"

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
autonomy = "design"          # example. Only what differs from [default]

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
| `[default]` | fixed | How far the agent goes by itself, what it always asks, how many helpers it uses, and what becomes of the conversation at the end, for all work |
| `[default.build]`, `[default.verify]`, `[default.ship]`, `[default.ship.release]` | fixed | Settings of one phase, for all work |
| `[<kind>]` | chosen by the repo | A kind of work, such as `[docs]` or `[infra]`, with the same fields as `[default]` |
| `[<kind>.build]`, `[<kind>.verify]`, `[<kind>.ship]`, `[<kind>.ship.release]` | as the kind | Settings that differ for that kind |
| `[design]` | fixed | Where the project keeps its decisions and words, for all kinds |
| `[workspace]` | fixed | How work across several repos is held together |

`idea` has no settings.

## Kinds of work: `[<kind>]`

`<kind>` stands for a name that the repo chooses. **Towpath has no built-in kind but `default`.** `[docs]` in this document and in Towpath's own `towpath.toml` is such a chosen name. `when` says what it means.

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `when` | text | required | One sentence that says which work belongs to the kind |

- **Choice:** in Idea, the agent compares the work with each `when` and names the kind in the plan. The person approves it with the plan. No program checks it. At `autonomy = "full"` nobody approves it, and the agent only names it. So think twice before a repo has both `"full"` and a kind with a lighter review.
- **No match:** work that fits no kind is `default`. `[default]` has no `when`.
- **Inheritance:** a field that a kind does not set comes from `default`, else from the defaults below.
- **Number:** a repo can have any number of kinds, also none. A thread has one.
- **Names:** not possible: `default`, `design`, `workspace`, `idea`, `build`, `verify`, `ship`, `release`. A name with other signs than letters, digits, `-` and `_` stands in quotes: `["ui/ux"]`.

| Example | Effect |
| --- | --- |
| `[docs]` with `when = "only documents change"`, and `[docs.ship]` with `review = "automated"` | Documents go out without a review. Everything else is reviewed as `[default.ship]` says |
| `[infra]` with `when = "a server or a deployment changes"`, and `[infra.ship]` with `shipped_by = "person"` | The person ships changes to servers, also where the agent ships everything else |

In the next five parts, `<kind>` is `default` or a kind of the repo.

## How far the agent goes: `[<kind>]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `autonomy` | `"phases"` | | You decide what a user of the result would notice, and approve the plan. Then you start each phase yourself |
| | `"gates"` | yes | The same decisions and the same approval. After it, the agent goes on by itself to the checked result |
| | `"design"` | | You decide the outline: for whom it is, what it does, what must never happen. You approve a short plan. The agent decides the rest |
| | `"full"` | | The agent decides, and sends you the plan without waiting for a yes |
| `ask` | list of `"irreversible"`, `"spending"`, `"decided"`, `"security"`, `"breaking"`, `"dependency"` | all six | Critical decisions that come to you at every value of `autonomy`. `[]` means none |

`autonomy` ends at the checked result. Who looks at it and who brings it out is said by `review` and `shipped_by`, so the two never speak about the same act. A repo with `autonomy = "full"` and nothing else still leaves the review and the merge to you.

The example: tenants of a house shall be able to swap laundry bookings.

| | You decide | The agent decides |
| --- | --- | --- |
| `"phases"`, `"gates"` | That bookings can be swapped, and also how long an offer stays open and who sees which flat asked | How it is stored, which parts the program gets |
| `"design"` | That bookings can be swapped, and that nobody ever loses one without agreeing | Also how long an offer stays open, and what the button says. It names such choices in the plan or the summary |
| `"full"` | The idea | Everything else but what `ask` names, and says what a tenant would notice |

**Critical decisions** are choices that cost much when they are wrong. `ask` names those that come to you, also at `"full"`:

| Name | What comes to you |
| --- | --- |
| `irreversible` | What cannot be undone, or what others see, such as deleting data or publishing |
| `spending` | What costs money, such as a paid service |
| `decided` | A change of something that you or the project decided |
| `security` | Who gets access, and what is stored about people |
| `breaking` | What stops working for those who use the project today |
| `dependency` | A library or a service that the project then relies on |

- The names that you leave out are the agent's to decide. It goes on, and the summary names each such decision.
- With a shorter list, `"phases"` and `"gates"` still ask what a user of the result would notice. So `ask` makes the most difference at `"design"` and `"full"`.
- The two together: `autonomy = "full"` with `ask = ["spending"]` is an agent that comes to you only about money.
- `ask` is not about shipping. `review` and `shipped_by` say that, and [the guards](guards.md) hold it.

Each of the two counts for a whole thread. No program checks them: the agent keeps to them, as to every other word of the guides. The first message of a thread names both.

## How many helpers: `[<kind>]`

A helper is a second agent that the agent starts for one job. It begins without your conversation, reads the plan and the journal, does its job, and gives back a report. It never talks with you: its questions reach you through the agent that you talk with.

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `helpers` | `"none"` | | The agent that you talk with does everything, the checks too. The report says that nobody looked with fresh eyes, and no second agent checks a guided review |
| | `"checks"` | yes | It builds. Helpers check the result, one against the plan, one by using it, and for software [a third one](#the-third-job-kindverify) the tests, specs and documents. One more holds each guided review against the change before you get it. The two values below do that too |
| | `"build"` | | Another helper builds, and one more repairs what the checks find |
| | `"pieces"` | | One helper for each piece of the plan, one after the other, one for the repairs, and one for each larger search in Idea. The searches can run at the same time |

- **More helpers** take longer and cost more, because each one reads the plan again. With `"build"` and `"pieces"`, the conversation that you have stays smaller, which is meant for long work. In one trial of a small change, one run for each value, `"none"` took 12 minutes, `"checks"` 14, `"build"` 23 and `"pieces"` 44, and `"pieces"` cost three times as much as `"none"`. That was before there was [a helper for the tests](#before-the-code-kindbuild) and a third one in Verify.
- **The check of a guided review** took 3 to 4 minutes for a small change and 16 for a large one, with 110,000 to 190,000 tokens each time. A second look at the corrections comes on top. The message with the review says whether a second agent checked it. When it says nothing of that, ask. It has the model and the effort of `verify`, where they are named. It makes a review better, and not certain: in a trial with ten known mistakes it found four of them, and four new ones.
- **Fewer helpers** are quicker and cheaper. With `"none"`, the one who built the work also checks it, and sees less of its own faults.
- A model or an effort that is named [for a phase](#kindbuild-kindverify) always means that a helper does that phase, also with `"none"` and `"checks"`. The value `"session"` there takes such a name away, for a kind of work or for one thread.
- [The guards](guards.md) hold in helpers too.

## `[<kind>.build]`, `[<kind>.verify]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `model` | `"opus"`, `"sonnet"`, `"haiku"`, `"fable"`, `"session"` | that of the session | Model that does the work of the phase. `"session"` names none: for a kind of work or a thread, where the rest of the repo has one |
| `effort` | `"low"`, `"medium"`, `"high"`, `"xhigh"`, `"max"`, `"session"` | that of the session | Effort of that model. Not every model has every level. `"session"` as above |

With one of them set to anything but `"session"`, helpers do that phase, whatever `helpers` says. The repairs of Verify run with the settings of `build`. With none set, `helpers` alone says who does the work, and a helper has the model of the session.

## Before the code: `[<kind>.build]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `openspec` | `"none"` | yes | Towpath writes no OpenSpec changes. It touches the specs of the repo only when the repo's own rules ask for it |
| | `"write"` | | Each piece of the plan that changes behaviour gets an OpenSpec change of its own, just before it is built: proposal, specs, design and tasks. Ship archives them, just before you review the result |
| | `"approve"` | | The same, and each change waits for your yes before anything of it is built |
| `tests` | `"separate"` | yes | Another agent writes the tests of each piece before the code, from the plan and the change, and sees them fail |
| | `"first"` | | The agent that builds writes the tests first, and sees them fail |
| | `"free"` | | The agent decides whether and when it writes tests |

- **The plan stays what you approve,** at each value. A change holds the detail, and stays in the repo as a record. When a change would need something else than the plan says, the plan has turned out wrong, and `autonomy` says whether you are asked.
- **`openspec` needs OpenSpec** in the repo, set up, and its program on the computer. Towpath brings neither. When one is missing, the agent tells you at the start.
- **`"approve"` waits at every value of `autonomy`,** also at `"full"`, as the review does. Only a part of large work that you let [decide by itself](large-work.md#when-the-parts-decide-by-themselves) does not wait. The card for that press says so.
- **`"separate"` costs one more agent for each piece.** It holds for software, where a test can hold what a piece does. With `helpers = "none"` there is no other agent, so it counts as `"first"`.
- **The agent that builds may correct a test that is wrong.** It writes down which one and why, and Verify looks at it.

## The third job: `[<kind>.verify]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `tests_and_docs` | `"helper"` | yes | A third helper of Verify asks whether each test would notice its fault, whether the specs say what the code does, and which documents are no longer true |
| | `"none"` | | Nobody is told to look at that |

It holds for software. With `helpers = "none"`, the agent that you talk with does it.

## `[<kind>.ship]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `review` | `"guided"` | yes | Summary of the result, and a guided review of the changes, or up to three from 500 added lines on: code, tests and docs. The person approves each or gives feedback. Work without changes in git gets the summary only |
| | `"approval"` | | Summary of the result: major changes, what breaks, risks, known faults, what was not checked. The person approves |
| | `"automated"` | | No review. The summary comes afterwards. Falls back to `"approval"` when Verify left a fault that breaks the plan, when a point of the plan was not proved in the way that the plan names, or when the result differs from the approved plan in a way that changes what the person gets. With `autonomy = "design"`, what the plan leaves to the agent is no such difference. With `"full"`, the plan as it was sent takes the place of the approved one, and it must have gone to Plannotator before the work began. With `shipped_by = "person"`, the summary comes with the button |
| `shipped_by` | `"person"` | yes | The person merges or pushes, with a button. It stands beside the summary, also with one guided review, and the press is the approval. With several guided reviews it comes when all are approved |
| | `"agent"` | | The agent merges or pushes exactly the version that was approved, with several guided reviews when all are approved, or verified with `review = "automated"` |
| `way` | `"pull-request"` | yes | The work is merged through a pull request. Build opens it as a draft and adds each finished piece |
| | `"push"` | | The work is pushed to the default branch. Nothing is merged, so a release tool that works with pull requests cannot be used |

- The agent merges in the way that the server has as the default of the repo, and only when no check failed, was cancelled or is still running. A cancelled check counts as passed when the same check passed in another run.
- A change to `towpath.toml` always needs the approval of the person, also with `review = "automated"`.
- After a comment, a guided review shows only what the work changed since then, and not what others brought onto the main branch. With several, the change is made when all verdicts are there, and only those come again in which the work changed a file, and the approval of the others goes on holding. An approval with a comment that asks for a change brings nothing out: the change comes first.
- `"guided"` needs "Code review" switched on in the settings of the Plannotator Inbox. Without it, the guides are shown without a verdict, and a question or the button follows with the last one. Without Plannotator, the summary goes to the chat. With "Chapter diagrams" switched off there, the maps of the chapters stay folded.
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
- With `dedicated = "agent"`, a release needs no review. The agent merges it only when GitHub calls it ready to merge and all of its commits are from the release tool. On a Forgejo it always goes to the person.
- The agent makes a release on GitHub with one plain `gh release create <tag>`. Changing or deleting one stays with the person. On a Forgejo there is only the tag.
- A tag from the agent has to be new, and on work that the default branch has. For tags and releases on GitHub, `[default.ship.release]` counts.

## The end of a thread: `[<kind>]`

| Field | Values | Default | Description |
| --- | --- | --- | --- |
| `archive` | `"ask"` | yes | After your last yes, a card asks: "Archive and close" or "Keep" |
| | `"yes"` | | No card. It leaves the list by itself, and its agent too |
| | `"no"` | | It stays, and so does the agent |

- **With every value, the copies are made.** The messages with their files, each as it was sent, and the sessions of Claude Code and the conversations of agy that worked on the thread, are copied into `saved/` in the folder of the thread, `~/.towpath/threads/<project>/<thread>/`. A program compares each copy with its original.
- **"Archive and close" counts once the work is done.** The conversation leaves your list, also with the last message unread, and the agents that worked on the thread are taken off the list: of `claude agents`, and [for agy as far as that goes](agy.md#the-end-of-a-thread). When the work is not done, nothing happens.
- **It stays all the same** while you wrote something that no agent has read, also a note on the card, while something that you typed or commented is not sent, a question or a task is open, you pinned it or put it off, or a copy failed. It leaves when a later thread starts or ends and that is over.
- **An agent goes only when every thread that it worked on is archived.** One with unsaved work stays, and you are told. One in a terminal window of yours is never removed. A removed one opens again with `claude --resume`, or `agy --conversation`.
- **Your words are never archived unseen.** When you write there, also while the agent writes its last message, an agent reads all of it first. That can be the agent of a later thread. A yes or a "thanks" lets the conversation go. Anything else keeps it in your list, for good when you ask for that, and you hear of it.
- **A main thread with parts asks once,** for its own conversation and those of its parts. The value of the main thread counts for all of them. The row of a finished part leaves on the way only when you have read it.
- **A merge by your own hand is noticed** when the next thread starts or ends and no agent of the merged one is at work. Its agent is woken, does what is left, closes the thread and archives it. No card comes: your merge is the yes. The same happens when an agent merged and never got to the end. A "Keep" that you pressed before still holds, and with `archive = "no"` nobody is woken. When that agent is not in the list any more, you are told.
- **What you write into a finished thread** is shown, once, to an agent of a thread that starts or ends after it. The Inbox has no reply box in an archived conversation: take it out of the archive to write. A removed agent does not come back.
- **Archived is not deleted.** You find the conversation in the Inbox under the archived ones, and can open it again there.
- **The copies hold all that was said and read in these sessions,** also what a program printed. They stay on this computer, and only your account can read them.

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
| `questions` | `"main"` | yes | The main agent puts the questions of all parts, and gives your answers back |
| | `"parts"` | | Each part asks by itself, in the main thread, with its number in front. Your answer goes straight to it |
| `at_once` | number from 1 on | `2` | How many parts build and check at the same time. Parts that are designed or wait for you do not count |
| `list` | `"file"` | yes | The list of the parts stands in the folder of the main thread |
| | `"issue"` | | It stands in an issue on GitHub or on [a Forgejo](forgejo.md) |
| | `"store"` | | It stands in an entry of an OpenSpec store |
| `place` | text | none | For `"issue"` the repo, `"owner/repo"`, and on a Forgejo `"git.example.org/owner/repo"`. For `"store"` the name of the store |

- **Read from:** a folder that is a git repo with a server: its default branch, as everywhere. Any other folder: the file on the disk, and only this table of it.
- `questions` can be another one for one piece of work or for a single part. Tell the main thread.
- The table never changes what a repo says about review and shipping.

## For one thread

A thread can differ from the file. Tell the agent in your own words, such as "ask me about every detail" or "do it all by yourself". It says which values follow from that, and writes them down for this thread.

- **More careful than the file:** it counts at once.
- **Looser than the file:** it counts once you press a button in the Plannotator Inbox, or run its command in a terminal of your own. The button comes with a table of what changes. Until your press, the values of the file count. Words never take the place of the press, whatever they say.
- **Anything else:** it counts at once.

| Field | Looser is |
| --- | --- |
| `autonomy` | a step from `"phases"` towards `"full"` |
| `ask` | a list in which a name is missing that the file has |
| `build.openspec` | `"write"` or `"none"` in place of `"approve"` |
| `ship.review` | a step from `"guided"` towards `"automated"` |
| `ship.shipped_by`, `ship.release.dedicated`, `ship.release.unified` | `"agent"` in place of `"person"` |
| `ship.way` | `"push"` in place of `"pull-request"` |
| `ship.release.branches` | any other list. One pattern less hides a release, and one more lets work go out without a review where the agent makes releases |
| `ship.release.titles` | a list in which a pattern is missing that the file has |

`helpers`, `archive`, `build.model`, `build.effort`, `build.tests`, `verify.model`, `verify.effort`, `verify.tests_and_docs`, `design.decisions` and `design.words` are never looser.

- **In large work,** one press can cover [several parts](large-work.md#when-the-parts-decide-by-themselves). The card names each of them.
- **A press holds** for the values that the button showed, for that kind of work, in that thread, until it ends. When a value changes before you press, the button does nothing and says so.
- **Back again:** tell the agent. It needs no press. To go further once more, it does.
- **Another list** than the one you pressed for, as when `ask` gets one name in place of another, needs a new press. What it adds to `ask` or `titles` counts at once.
- **When the file changes,** the thread keeps what differs. A value that has become looser than the file waits for your press.

The agent does it with these commands, in the project:

| Command | What it does |
| --- | --- |
| `repo.py settings --thread <name>` | Prints what counts in this thread, what waits for a press, and the text of the button |
| `repo.py override --thread <name> autonomy=design ask=spending,security` | Writes down what the thread wants. A list has commas, and `ask=none` is the empty one. `--drop <field>` goes back to the file |
| `repo.py allow --thread <name> <fingerprint>` | Your press. It refuses when a session of Claude Code or agy runs it |
| `repo.py close --thread <name>` | Ends what the thread wants and what you allowed, at the end of the thread |

What the thread wants stands in `thread.toml` in its folder. What you allowed stands outside of it, in `~/.towpath/allowed/<project>/<thread>.json`, and both move into its folder `saved/` when the thread ends. `<name>` can also be the path of the thread folder. This protects against mistakes and habits, not against intent, [as the guards do](guards.md): a program with your rights can write that file.

## Mistakes

The agent names each one to the person.

| Mistake | What counts |
| --- | --- |
| The file is not valid TOML | The defaults, as without a file, and `autonomy = "phases"`. The default of `ask` is all six |
| The file or the main branch cannot be read, as when git is damaged, or when the server is out of reach and was never asked before | The same. A folder without git and a repo with nothing in it yet are no mistake |
| `autonomy` or `ask` in a table where it does not belong, such as `[default.build]`, `[build]` or `[Default]` | `"phases"` and all six for that kind, else for all work, where the right place does not say them |
| A value of `autonomy` that is not known | `"phases"` for that kind. Who reviews and ships stays as the file says |
| Anything in `ask` that is not one of the six names, or no list | All six for that kind |
| A value of `helpers` that is not known | `"checks"` for that kind |
| A value of `archive` that is not known | `"ask"` for that kind |
| A value of `openspec` that is not known | `"approve"` for that kind |
| Any other field or value under `build`, `verify`, `design` or `workspace` that is not known | The default of that field |
| `list = "issue"` or `"store"` without a fitting `place` | `list = "file"` |
| A field or value under `ship` that is not known | For that kind, the person reviews and ships |
| A kind without `when` | For that kind, the person reviews and ships |
| A field that is not known, right under a kind | The same, and `"phases"` and all six where the kind does not say them, because the field may have been meant as one of the two |
| One of these under `default` | The same for all work |
| Anything else at the top of the file | For all work, the person reviews and ships. For a field there also `"phases"` and all six, where `[default]` does not say them |
| A field or value in `thread.toml` that is not known, or a file that cannot be read | The value of the repo, for that field or for all |
| The record of what you allowed cannot be read | Nothing is allowed. What is looser waits for a new press |

## Example

```toml
[default]
autonomy = "gates"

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
autonomy = "design"

[docs.ship]
review = "automated"

[design]
decisions = "docs/adr/"
words = "GLOSSARY.md"
```

`towpath.toml` is not related to `i2c.yaml`. Towpath takes no setting from that file. Only `/towpath-setup` reads it, for suggestions, and never changes it.
