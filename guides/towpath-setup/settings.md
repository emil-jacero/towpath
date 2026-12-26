# The settings

Each field with its values, the default in bold, and the day on which it came to the main branch of Towpath. One that is added gets a later day than all others here, because the setup knows by it what is new. What a wrong value does is said by `repo.py settings --file <path>`. The whole reference: https://github.com/emil-jacero/towpath/blob/main/docs/configuration.md

A field stands under `[default]` for all work, such as `[default.ship]` for `ship.review`. It can also stand under a kind of work that the repo names itself, such as `[docs]` with `when = "only documents change"`, and `[docs.ship]`. Only `design`, `workspace` and `cluster` have a table of their own, such as `[design]`, for all work.

**`[workspace]` counts only in the folder that holds several repos,** and says how [large work across them](https://github.com/emil-jacero/towpath/blob/main/docs/large-work.md) is held together. In any other repo its fields are neither suggested nor named as new.

**`[cluster]` counts only for sessions that run in a cluster.** Suggest it, and name it as new, only when the person runs Towpath in one.

| Field | Values | What it changes for the person | Since |
| --- | --- | --- | --- |
| `autonomy` | `phases`, **`gates`**, `design`, `full` | How far the agent goes by itself, up to the checked result. `phases`: they decide what a user would notice, approve the plan, and start each phase. `gates`: the same, but the phases follow each other. `design`: they decide the outline and approve a short plan. `full`: the agent decides, and sends the plan without waiting | 2026-12-23 |
| `ask` | a list of `irreversible`, `spending`, `decided`, `security`, `breaking`, `dependency`. **All six** | Which critical decisions come to them, also at `full`. `[]` is none. It makes the most difference at `design` and `full` | 2026-12-23 |
| `helpers` | `none`, **`checks`**, `build`, `pieces` | How many other agents take part. A flat can swap its laundry time, for example. `none`: the agent that they talk with builds and checks it, which is quick, and nobody else looks. `checks`: it builds, and others look with fresh eyes, one against the plan, one by swapping a time, and in software one at the tests, specs and documents. One more holds each guided review against the change, also with `build` and `pieces`. `build`: another agent builds, and the one that they talk with only leads, which keeps the conversation small in long work. `pieces`: a new agent for each piece of the plan, such as the offer and then the answer to it. The last two take longer and cost more | 2026-12-23 |
| `archive` | **`ask`**, `yes`, `no` | Whether the conversation of a finished thread leaves their list in the Plannotator Inbox. The copies are made at every value | 2026-12-24 |
| `build.model`, `verify.model` | `opus`, `sonnet`, `haiku`, `fable`, `session`. **Not set** | The model for that phase. A helper then does the phase. Not set, it is the model of the session. `session` takes a named one away, for one kind of work | 2026-12-22, `session` 2026-12-23 |
| `build.effort`, `verify.effort` | `low`, `medium`, `high`, `xhigh`, `max`, `session`. **Not set** | The effort of that model, in the same way | 2026-12-22, `session` 2026-12-23 |
| `build.openspec` | **`none`**, `write`, `approve` | Whether each piece of work that changes behaviour is written down as an OpenSpec change before it is built. `write`: the repo keeps a record of what was asked and designed, and its specs follow. `approve`: they also say yes to each change first. Only for a repo that has OpenSpec | 2026-12-25 |
| `build.tests` | **`separate`**, `first`, `free` | Who writes the tests, and when. `separate`: another agent, before the code, so a test cannot copy a mistake from it. `first`: the same agent, before the code. `free`: as the agent sees fit | 2026-12-25 |
| `verify.tests_and_docs` | **`helper`**, `none` | Whether a third helper looks if the tests would notice a fault, if the specs fit the code, and which documents are no longer true | 2026-12-25 |
| `ship.review` | **`guided`**, `approval`, `automated` | How they look at the result. `guided`: a summary, and a guided walk through the changes. `approval`: the summary. `automated`: nobody looks before it is out | 2026-12-22 |
| `ship.shipped_by` | **`person`**, `agent` | Who merges or pushes. `person`: they press a button. `agent`: it does so once the work is approved, or checked with `automated` | 2026-12-22 |
| `ship.way` | **`pull-request`**, `push` | How work gets to the main branch | 2026-12-22 |
| `ship.release.dedicated` | **`person`**, `agent` | Who merges a pull request that is only a release, pushes a tag, or makes a release on GitHub | 2026-12-22 |
| `ship.release.unified` | **`person`**, `agent` | Who brings out work that makes a release by going out. `agent`: as `ship.shipped_by` says | 2026-12-22 |
| `ship.release.branches` | patterns, such as `release-please--*`. **None** | Branch names by which a release is known | 2026-12-22 |
| `ship.release.titles` | patterns, such as `feat*`. **None** | Titles by which work is known that makes a release. Without both lists, only tags and releases on GitHub are | 2026-12-22 |
| `design.decisions`, `design.words` | a path in the repo. **Not set** | Where decisions and words with a fixed meaning are kept. Not set, it is the place in use, so it is only needed when there are two, or an unusual one | 2026-12-22 |
| `workspace.questions` | **`main`**, `parts` | Where the agents of the parts put their questions. `main`: all in one conversation, with the number of the part in front. `parts`: each part has a conversation of its own, and the main one shows which part waits | 2026-12-24 |
| `workspace.at_once` | a number from 1 on. **`2`** | How many parts build and check at the same time. More is quicker, costs more at once and brings more to look at on one day | 2026-12-24 |
| `workspace.list` | **`file`**, `issue`, `store` | Where the list of the parts stands: in the thread folder on this computer, in an issue on GitHub that others can read too, or in an entry of an OpenSpec store | 2026-12-24 |
| `workspace.place` | text. **None** | Only for the last two, and they need it: the repo as `owner/repo`, or the name of the store | 2026-12-24 |
| `cluster.setup` | text. **None** | The command that makes a fresh copy of the repo ready in a sandbox, such as `mise install`. Without it, the session has to find out by itself which tools are missing | 2026-12-25 |
