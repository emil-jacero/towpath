# Towpath

Towpath takes a piece of work from an idea to a finished result. An agent does the work, and a person decides.

> A first version of the guides and guards can be tried. No document is approved yet.

![One thread, with its four phases and its two gates](diagrams/one-thread.png)

Start with [What Towpath is](docs/what-towpath-is.md), then read [the architecture](docs/architecture.md).

## Try it

```sh
./install.sh     # lists what it will do, and waits for your yes
towpath check    # what differs from the versions that were tried together
towpath remove   # takes the guides away again
```

It brings Plannotator along, in a container and in a fixed version, and switches off the reports that Claude Code, gh and Plannotator send. [The installer](docs/installer.md) says what it needs, what it changes and what that costs.

Then start Claude Code, or [Antigravity](docs/agy.md), in a project and type `/towpath-idea` with your idea. Or press New message in the Plannotator Inbox, pick the project and begin with the same words: that works from a phone too. The agent first offers three names for the work, and you pick one or write your own. After your yes the agent goes on to the next phases by itself. To go on with a thread in a new session, type the command of its phase with the name of the thread: `/towpath-build swap-a-booking`. Threads are kept in `~/.towpath/threads/`.

Work that is too large for one thread, or that goes across several repos, gets [a main thread with parts](docs/large-work.md): start in the folder that holds the repos.

The repo can lie at GitHub or on [a Forgejo](docs/forgejo.md). `towpath login <host>` gives the computer its login there.

In such a session, [small programs](docs/guards.md) save work that git does not hold yet, and leave merges, releases and pushes to the main branch to you, unless the repo's own file `towpath.toml` says that the agent does them, or you allow it to one thread with a button. It also says how you review finished work, which model builds, and how many helpers the agent uses. Type `/towpath-setup` in a repo to get such a file, or to look after the one that is there. [The reference](docs/configuration.md) has every setting.

## Layout

| Folder | What it holds |
| --- | --- |
| `guides/` | What the agent reads: one folder for each phase, `towpath-lead/` for large work, `towpath-setup/` for the settings of a repo, `towpath-forms/`, the helper `towpath-worker.md`, and the programs in `towpath-guards/`. All of it gets installed. |
| `installer/` | The command `towpath`, the versions, and the image of Plannotator. |
| `examples/` | Small projects with a recorded thread, to try the guides on. Whoever writes guides does not open an `answers/` folder in it. |
| `evals/` | `run.sh` runs a phase on an example. `small.py` does it some times with a model of your choice, also on a server of your own, and prints what was right. |
| `tests/` | The tests of the programs. |
| `docs/` | Design documents, one file for each subject. |
| `diagrams/` | `towpath.html` holds the diagrams, and `export.sh` writes the pictures from it. |
| `research/` | What was found about a subject. [`topics.md`](research/topics.md) is the running list of what to look into. |
| `research/experiments/` | One folder for each experiment: the question, the scripts and the outcome. |
| `mocks/` | Mock screens and example messages, one folder for each. |

The words of the design are defined in [GLOSSARY.md](GLOSSARY.md).

## Rules

- A document shows the design itself. Options and open questions go to a section named "Open points" at its end.
- A research note says when it was written and what it rests on.
- A file that is a dated copy carries its date in its name.
- An experiment keeps its question, its scripts and its outcome, also when it failed.
- No file holds a private name, the path of a home folder, or a session of a real thread.

## Licence

Apache License 2.0. See [`LICENSE`](LICENSE).
