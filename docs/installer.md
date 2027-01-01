# The installer

One command puts Towpath and its Plannotator on a computer, in the versions that were tried together. Plannotator runs in a container, stays at its version, and sends nothing to its makers.

```sh
git clone git@github.com:emil-jacero/towpath.git && cd towpath && ./install.sh
```

It lists what it will do and waits for your yes. It asks for no administrator password.

## What it needs

Linux with systemd on an Intel or AMD processor, Docker that you may use without a password, and Claude Code, git, jq, python3, gh, curl and flock. Antigravity (`agy`) is not needed. `~/.local/bin` must be in your PATH. The lowest versions stand in [`installer/versions`](../installer/versions). It names what is missing or too old, and changes nothing then. With a git before 2.54 it installs and says so: a session of Towpath cannot push then.

## The commands

| Command | What it does | It ends with |
| --- | --- | --- |
| `./install.sh`, or `towpath install` | Makes everything as the file of versions says. A second run changes nothing, and a run that was cut off is finished by the next one | 0 done, 1 failed, 2 refused: something is missing, or no yes |
| `towpath check` | One line for each part, and for each Forgejo with a login, which it asks: wanted and found | 0 all as wanted, 1 something differs |
| `towpath check --short` | One line when a version or a switch has moved, else nothing. Each phase runs it when it opens a thread | always 0 |
| `towpath check --newer` | One line when the main branch of Towpath has something newer than your clone, else nothing. It asks the server and changes nothing. `/towpath-setup` runs it | 0, or 1 when the server does not answer |
| `towpath update` | Brings the clone to the branch main in its newest state, and installs that. Refuses when the clone has changes of its own | as `install` |
| `towpath login <host>`, `towpath logout <host>` | Takes the token for repos on [a Forgejo](forgejo.md), from a hidden question or a pipe, and tries it before it keeps it. Forgets it again | 0 done, 1 refused, and it says what has changed: nothing, or only that git does not use the login yet, 2 no host |
| `towpath remove` | Takes away the guides, the guards with their entries in the settings, and the command. Git asks Towpath for no login any more, and the token stays where the Inbox reads it. Restart sessions of Towpath that are still open: they stop at every command. Sessions of agy do not stop: they go on with no guard, so close them. The agents that Towpath started for parts with agy are stopped. Plannotator, your messages and your threads stay | as `install` |

Run `install` in a terminal, and `update` too when it brings a new Plannotator: they restart it, and refuse when its Run button starts them. An update of the guides alone also works from the button. `install`, `update` and `remove` take `--yes`, for a run without a terminal. The command uses the clone that you installed from, so keep it where it is. `./install.sh <folder>` copies only the guides into a folder, and their helper into `agents` beside it, and `./install.sh --remove <folder>` takes them out again.

**Open sessions of Claude Code** keep the old plugin until you restart them. After an update from a Towpath whose guards were not in the settings yet, an open session of Towpath cannot push until then. **Open reviews end** when an installed Plannotator gets a new version or is repaired.

## What it changes for you

| Where | What |
| --- | --- |
| `~/.local/bin/plannotator` | A short script that hands each call into the container |
| `~/.local/bin/towpath` | The command |
| `~/.claude/agents/towpath-worker.md` | The helper that does Build or a job of Verify |
| `~/.claude/skills/` | The guides, and Plannotator's own commands in place of yours, which are kept |
| `~/.claude/rules/plannotator-inbox.md` | Plannotator puts it there when its Inbox starts. Every session of Claude Code reads it: how to use the Inbox |
| `~/.claude/settings.json` | Three switches under `env`: `DISABLE_TELEMETRY`, `DISABLE_ERROR_REPORTING`, `CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY`. The entries of [the guards](guards.md#how-a-session-is-known): a hook under `PreToolUse`, and the variables `GIT_CONFIG_…`. They act only in sessions of Towpath. Three rules under `permissions.allow`, such as `Skill(towpath-build)`: they let the agent open the guides of Build, Verify and Ship without a question, in every session. The source of Plannotator's plugin, fixed to the version |
| `~/.plannotator/config.json` | Two of its windows count as seen, because they would ask GitHub and its makers for something: the question for a star, and the offer to connect other agents. You find that under Settings, Agents |
| gh | `telemetry` is `disabled` |

Only after `towpath login`:

| Where | What |
| --- | --- |
| `~/.plannotator/config.json` | The token, under `forgejoTokens`. From then on only you can read the file |
| Your settings of git, such as `~/.gitconfig` | Two entries for the address of this forge: an empty one, so that git asks nobody else for its login, and one that asks Towpath. `towpath logout` and `towpath remove` take out these two, and leave yours as they stand |

Your messages stay in `~/.plannotator`. Before Plannotator changes its version they are copied, and the last two copies are kept. A token for a Forgejo is not in them.

**The price of `DISABLE_TELEMETRY`:** Claude Code then also loses the features that it switches on from outside. These are `/ship`, `/steward`, `/import`, the large cloud review, and others in [its documentation](https://code.claude.com/docs/en/env-vars).

**The price of the lock on Plannotator:** it makes no share links, reaches no phone outside your tailnet, and reads web pages itself instead of through the service Jina.

### Where agy is installed

| Where | What |
| --- | --- |
| `~/.gemini/config/skills` and `~/.gemini/config/agents` | The guides and the helper type |
| `~/.gemini/config/hooks.json` | An entry `towpath`: its guards are asked before a command, words typed into a running one, a tool of a server and a helper. Your other hooks stay |
| `~/.gemini/config/mcp_config.json` | An entry `plannotator-inbox`, when you have none. It is how `agy` in a terminal reaches the Inbox |
| `~/.local/bin/towpath-agy` | The program that Plannotator runs in place of `agy` |

A Plannotator that runs without knowing of `agy` is started again. `towpath remove` takes all of this out. **The usage reports of an `agy` that you start yourself stay on:** switch them off in its settings. The agents that the Inbox starts have them off. When `agy` comes later, `towpath check` says so and `towpath install` adds it.

## How it is made

```mermaid
flowchart LR
  subgraph computer [Your computer]
    CC[Claude Code and its plugin] -->|calls| SS[start script]
    CC <-->|messages, 127.0.0.1| IN
    BR[browser, also over the tailnet] --> IN
    OUT[bash, claude, gh, the browser]
  end
  subgraph container [Container]
    IN[Plannotator and its Inbox] -->|Run, start an agent| WO[way out]
  end
  SS -->|docker exec| IN
  WO -->|your own systemd| OUT
```

| Part | File | What it knows |
| --- | --- | --- |
| **File of versions** | `installer/versions` | The versions and checksums. Only `agent.py` names one of them again, the oldest agy that can do a part, and a test holds the two together |
| **The command** | `installer/towpath` | Where each thing lies. Each part has a question, "is it as wanted?", and an action that runs only when the answer is no |
| **Image** | `installer/image/Dockerfile` | Nothing of Towpath, and not the version: that is handed in |
| **Way out** | `installer/image/outside` | It stands in for `bash`, `claude`, `gh`, `xdg-open` and others, and runs them on the computer |
| **Start script** | `installer/plannotator` | The container and how to start it |
| **Way back** | `installer/back` | What was there before Towpath. It lies beside that |

- **The container is no wall.** It holds the version still. It shares your home folder, `/tmp`, the network, the process numbers and your session, because Plannotator's work is out there.
- **It starts with the first call,** never at boot, because your session does not exist then. Each login gives a new session, and the container is then made anew.
- **It sees only your home folder and `/tmp`.** A project on another disk cannot be reviewed, and its files cannot be attached.
- **Its git is the one of the image.** A program that your git settings call, such as git-lfs, is not found there, and a review of such files stays empty.
- **`PLANNOTATOR_BROWSER` takes a name,** such as `firefox`, and no path outside your home folder.
- **The lock** is Plannotator's own file for administrators, with `offline`, inside the image. The installer tries it before it changes anything, because a version that does not know the lock goes on with a mere warning. Plannotator knows it from 0.29.50 on.
- **A stopped call stops on the other side too.** Neither Docker nor systemd passes that on, so a small loop looks whether the caller is still there, in both directions. Only agents, windows and the clipboard outlive their call.
- **It cannot update itself.** For that it runs in the container under a path of its own, `~/.local/share/plannotator-container/plannotator`. "Check now" in its settings still asks GitHub for the newest version when you press it.

## What is still sent

These serve something that you see on the page, and only the third has a switch: `PLANNOTATOR_GIT_REMOTE_CHECK=0`.

| Request | Where to |
| --- | --- |
| Cards and icons for links in messages | The linked site |
| State of pull requests, pictures of authors | GitHub, or your own git host. GitLab gets the email addresses of the authors |
| Whether your base branch is behind, in a review | Your git host |
| Whether a git host that it does not know is a Forgejo | That host |
| Pull requests and issues of a repo on a Forgejo, and whether it knows the login, by Towpath | That Forgejo |
| Pictures inside a document that you open | The address in the document |
| How much of your plan is used, every 15 minutes while the window is in front | It starts `claude` and `codex`, which ask their makers |

Claude Code and gh still look for new versions of themselves.

## To a new version of Plannotator

1. Change the four lines at the top of `installer/versions`.
2. Run the tests. Each says at its top what it needs, and the first one starts short sessions on your account.

```sh
PLAYWRIGHT=<folder> python3 tests/container.py   # everything works from the container
python3 tests/quiet.py 3500                      # nothing is sent, also after the hour that the usage totals take
python3 tests/install.py                         # the installer, in throwaway home folders
```

3. Look whether Plannotator calls a program that the way out does not know. The list stands in `installer/plannotator`, at `has=`.
4. Look whether it still reads the login for [a Forgejo](forgejo.md) under `forgejoTokens`.

## The way back

**To an older Towpath:** run `towpath remove`, check out the older commit in the clone, and run `./install.sh`. Without the first step, entries stay in the settings that an older Towpath does not know. It says when that brings an older Plannotator. An older one may not be able to read newer messages.

**To the Plannotator that you had before Towpath:**

```sh
~/.local/share/plannotator-container/before/back
plannotator inbox --open
```

It brings back the program, its commands and its plugin from where you had it. Out of the container Plannotator updates itself and sends its reports again, unless you set `PLANNOTATOR_UPDATE_CHECK=0` and `NO_ANON_PING=1` for your whole login. When the source of your plugin cannot be reached, it says so, and a second run finishes the work. Your messages from before lie in `~/.local/share/plannotator-container/messages/`. Copy them back only when the older version cannot read the present ones.

**To remove Plannotator as well,** after `towpath remove`. This also deletes the copies of your messages and what was there before Towpath. The messages themselves stay, in `~/.plannotator`.

```sh
plannotator inbox stop; plannotator --end-container
docker image rm $(cat ~/.local/share/plannotator-container/image)
claude plugin marketplace remove plannotator
rm -r ~/.local/bin/plannotator ~/.local/share/plannotator-container ~/.claude/skills/plannotator* ~/.claude/rules/plannotator-inbox.md
```

**To switch the reports on again:** take the three switches out of `~/.claude/settings.json`, and run `gh config set telemetry enabled`.

## Decided

| Decision | Why |
| --- | --- |
| Plannotator runs in a container, and alone there | It holds the version still, and Towpath is to run on Kubernetes later. Claude Code and the other programs stay on the computer, with your logins |
| Of Claude Code, git, jq, python3 and gh only a lowest version is asked for | The computer updates them, and older versions of Towpath go on working with newer ones |
| Reports are off for Claude Code, gh and Plannotator | Nothing is to be sent. They stay off after a removal |
| A removal takes only Towpath | Other projects use Plannotator |
| A moved version is told at the start of a phase, and stops nothing | The person decides when to put it right |

## Open points

| Point | What I lean to | What it waits for |
| --- | --- | --- |
| **Where the image is built** | On release, instead of on each computer. The recipe takes everything from outside, so that a release can use it as it is | Towpath's first release |
| **Kubernetes** | Containers of one pod share 127.0.0.1, so Plannotator can sit beside Claude Code. The image without the way out is a stage of its own, `plannotator` | The first try of Towpath there |
| **A review of a pull request by its address, from a folder outside the home folder** | It is refused like any other review there, and may not need to be | Somebody who misses it |
| **Buttons of other agents.** The Inbox keeps the variables of the session that started it. When that was a session of Towpath, [the guard](guards.md#what-they-do-not-reach) also stops their pushes to the main branch | `installer/image/outside` leaves out `CLAUDE_CODE_SESSION_ID` when it runs a shell. Not tried yet | The next version of Plannotator, because a change there restarts it |
| **The name of Plannotator's image** changes with every new line in `installer/versions`, also one that has nothing to do with it. The update then restarts Plannotator, and cannot run from the button | A checksum over only the lines that go into the image | The next version of Plannotator, because the change itself renames the image once |
| **Two installs at once** | They end well, but one can say that a checksum differs. A lock around the whole run would help | It happening |
| **Mac, and Linux on ARM** | Later | A computer to try it on |
