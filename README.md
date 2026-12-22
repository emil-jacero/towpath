# Towpath

Towpath takes a piece of work from an idea to a finished result. An agent does the work, and a person decides.

> The design has just started. Nothing here can be installed yet, and no document is approved.

![One thread, with its four phases and its two gates](diagrams/one-thread.png)

Start with [What Towpath is](docs/what-towpath-is.md), then read [the architecture](docs/architecture.md).

## Layout

| Folder | What it holds |
| --- | --- |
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
