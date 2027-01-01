# A repo on a Forgejo

Towpath works in a repo on a [Forgejo](https://forgejo.org) as it does at GitHub: pull requests, the merge of exactly the version that was approved, the list of a [large work](large-work.md) in an issue, and [the guards](guards.md). In a repo at GitHub Towpath goes on calling `gh`, with the same words. This document says how a computer gets to know a forge, and what is different there.

## Connect a forge

On the forge, once:

1. **Make an account for the agents,** or use the one that is there. All agents on all computers share it, and it stands behind everything that Towpath does there. Give it the right to write in the repos, and no more: it is no owner and no administrator.
2. **Protect the main branch,** so that only a pull request changes it. The guards of Towpath stop slips, and what must hold in any case has to stand at the forge.

**The forge does not see who merges.** Your button uses the account of the agents, so that account may merge, and between an agent and a merge of its own stands [the guard](guards.md) alone, as at GitHub. It reads the text of commands, and only in a session in which a guide of Towpath was opened. A merge from a script, or by a function around `curl`, [goes past it](guards.md#what-they-do-not-reach), and every agent on the computer can use the login. To have the forge hold that too, let the protection ask for one approval, and take approvals back when something new is pushed ("Dismiss stale approvals"). Then no version is merged before another account, such as your own, said yes to it on the page of the pull request, and the button comes after that.

Then for each computer:

3. **Make a token** as that account, under Settings, Applications, with the rights `write:repository` and `write:issue`, and nothing else. One for each computer, so that you can take back a single one.
4. **Hand it over:**

```sh
towpath login git.example.org                       # asks for the token, and does not show it
make-a-token | towpath login git.example.org        # or it comes by a pipe
```

It tries the token first. When the forge does not know it, or a right is missing, it says so, and the login from before stays. When the token may do more than Towpath needs, it takes it and names what is too much: with `write:organization`, for example, an agent could make repos. It also warns when it sees that the account may change the settings of a repo there. That is so for your own account, and you are probably logged in as yourself when you make the token.

From then on git, Towpath and the Inbox use this login. `towpath check` has a line for it, and `towpath logout git.example.org` takes it away again. Git then goes there as before. The token itself works until you delete it on the forge.

**You can go to the same repos as yourself with git over SSH.** What Towpath does there still goes as the agents' account.

## What is different there

| | At GitHub | On a Forgejo |
| --- | --- | --- |
| The program | `gh` | `forgejo.py`, beside the other programs of Towpath. It takes the words of `gh` that the guides use. `repo.py settings` tells the agent when it is this one, and where it is |
| Who does it | Whoever is logged in to `gh` | The agents' account. That is so for your button too, so only the Inbox shows that it was you who pressed |
| A draft | A mark | A title that begins with `WIP:`. It goes away with `pr ready` |
| Its name in a message | `house/laundry#12` | The whole address. The Inbox takes the short form for GitHub in some places |
| Ways to merge | Three | Five: also a rebase with a merge commit, and "fast-forward only". The way of the repo counts |
| A check that failed | Stops Towpath's merge | The same. The forge itself would merge, unless the protection of the branch asks for the check |
| The place of a list, in `towpath.toml` | `house/laundry` | `git.example.org/house/laundry`, as in [the settings](configuration.md) |
| A release | A tag, and a page with `gh release create` | A tag. The page is made by hand |

**When the forge is set back to a backup,** it gives out its numbers a second time, and pull request 12 can then be another one. So Towpath changes a pull request only from the branch that it belongs to, and takes a thread for merged only when the branch is its own. A merge asks for the approved commit, so it never takes the wrong one. An issue that holds a list is not compared. So look at it after such a day, before a main agent works on: else Towpath can close the issue of somebody else, or write over the list of another work.

## When something does not work

| It says | What to do |
| --- | --- |
| `… does not answer` | Nothing happened, or it says what is not known: then look at the page first. Try again later. Agents go on in their clones, and the list of a large work goes on in the thread folder until the forge is back |
| `… does not know the login of this computer` | The token was deleted, or has run out. Make a new one and call `towpath login` |
| `… lacks the right …` | The same, with both rights |
| `… has another name on … now` | The repo was renamed or moved. `git remote set-url origin <its new address>` |
| `main has work that it does not have …` | The repo takes only fast forwards, and somebody was faster. Take in the main branch, and have the new version approved |
| `this computer has no login for …` | `towpath login`. An agent goes on building meanwhile, and opens the pull request when the login is there |
| `git does not use it`, in `towpath check` | Something else in git's settings comes first, or the entry is gone. `towpath login` puts it back, and `git config --show-origin --get-regexp '^credential'` shows them all |

## How it is made

```mermaid
flowchart LR
  G[guides, repo.py, parts.py, archive.py, your button] --> Q{does this computer have a login for the host of the repo?}
  Q -->|no| GH[gh] --> HUB[GitHub]
  Q -->|yes| F[forgejo.py] -->|its interface, over https| FORGE[Forgejo]
  GIT[git push, fetch, clone] -->|asks for the login| F
  C[(~/.plannotator/config.json)] --> F
  C --> INBOX[the Inbox]
```

- **A repo is on a Forgejo when this computer has a login for its host.** There is nothing to set in the repo.
- **An address for SSH can have another name than the forge.** Then Towpath asks each forge that it knows whether it has the repo and calls that address its own. When one does not answer, it says so, and does not guess. GitHub's own addresses are not asked about.
- **The token stands in one file,** `~/.plannotator/config.json`, under `forgejoTokens`, because the Inbox reads it there. Only you can read the file from the first login on. The token goes to that address only, over `https` only, except to a forge on the computer itself, and it is taken out of everything that is printed. The copies of Plannotator's folder that an update makes hold none.
- **Git gets it from the same place.** `towpath login` writes two lines for this address into your settings of git: an empty one, so that git asks nobody else, and one that names `forgejo.py`.
- **A merge is looked at once more afterwards.** When its answer is lost, `forgejo.py` says which of the three it is: merged, not merged up to now, or not known.

## How it was tried

[`tests/forgejo.py`](../tests/forgejo.py) starts a real Forgejo in a network that holds nothing else, so GitHub is out of reach, and lets real commands run against it: whole threads from the login to the merge, a large work with its list in an issue, and everything that must be refused. It needs Docker for the first run of a version. `FORGEJO=17.0.5 python3 tests/forgejo.py` takes another version. The login, with all that is around it in a home folder, is tried in [`tests/install.py`](../tests/install.py), and the guard in [`tests/guards.py`](../tests/guards.py). Tried are the versions 15.0.15 and 17.0.5. On 2026-12-29 an agent in an empty home folder, which was given the guides and a small approved plan and nothing else, took that plan on such a forge from Build to the button, and the button merged it.

## Decided

| Decision | Why |
| --- | --- |
| A program of our own speaks to a Forgejo | Looked at on 2026-12-29: `fj` cannot merge an exact version and gives no data, `tea` was given up, and its successor asks for a newer Gitea |
| The button merges with the account of the agents | It works from the phone as at GitHub, and no login of yours lies beside theirs. The price stands [above](#connect-a-forge) |
| It takes the words of `gh`, and `gh` stays for GitHub | The guides and the habits of agents go on holding. One program for both would touch what works |
| It is called by its path, and never stands in for `gh` in the search path | As with [the guards](guards.md#decided) |
| One login, where Plannotator has it | Two copies of a token differ sooner or later |
| A token that lacks a right is not taken, and one with too many is | The first fails in the middle of the work. The second works, and it is your account |
| `towpath check` asks the forge, and the look at the start of each phase does not | A forge that is down would hold up every thread, also those at GitHub |
| `towpath remove` leaves the token where it is, and takes it from git | The Inbox goes on using it |

## Open points

- **The state of a pull request in the Inbox** was not seen. Plannotator 0.29.56 can show it for a Forgejo, by its source.
- **Forgejo 19** is not out yet.
- **A Forgejo under a path,** such as `example.org/git/`, is not known. Plannotator does not know it either.
- **A tool of an MCP server for a Forgejo** is stopped only when `merge_pull_request` stands in its name. One that writes a file or makes a release is not, nor one that merges under another name, such as `pull_request_write` of Gitea's own server. For GitHub all are.
- **A pull request of a release tool** goes to the person, also with `dedicated = "agent"`. No such tool was tried on a forge.
