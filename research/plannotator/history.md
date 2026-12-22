# Plannotator: when each agent-facing feature arrived, and how fast the contract moves

Researched 2026-12-21 against version 0.29.49 (release of 2026-12-21). Sources, all primary: the GitHub releases of `backnotprop/plannotator` (`gh release list`, `gh api repos/backnotprop/plannotator/releases`, 275 releases, v0.1.0 of 2025-12-29 to v0.29.49), and a full clone of the repo (23,075 commits, 283 tags) searched with `git log -S` and `git tag --contains`. The repo has no changelog file; the release notes are the changelog. The release list and bodies are saved beside this file as `releases.json` and `bodies.jsonl`.

Release URL form: `https://github.com/backnotprop/plannotator/releases/tag/<tag>`.

How sure:
- **stated** = a release note names the feature and the release.
- **source** = no note found; first commit that adds the string, mapped to the first tag containing that commit (the commit title is given).
- **both** = note and source agree.

## Feature table

| Feature | First release | Date | Source URL | How sure |
|---|---|---|---|---|
| `:::run` block (Run button) | v0.29.2 | 2026-11-22 | release v0.29.2; PR #3675; commit 35455af99a | both |
| `:::secret` block (saved secrets; `Uses:` line on a run block) | v0.29.2 | 2026-11-22 | same | both (`Uses:` is in the repo guide `docs/agent-guides/inbox-run-and-secrets.md`; the note says "`$NAME`") |
| Commands inside `:::action` items get a Run button | not in a note found | 2026-12-08 (guide text) | `docs/agent-guides/inbox-run-and-secrets.md`; v0.29.42 note says "Commands in an action item. Their results are no longer messages" | source (release not pinned) |
| `:::action` items (to-dos only the person can do) | v0.28.26 | 2026-10-22 | release v0.28.26 ("Action items and reply drafts in the Inbox", PR #2059) | both |
| Action items as a checklist | v0.28.27 | 2026-10-23 | release v0.28.27 | stated |
| `:::plan` block (a plan to start) | v0.29.28 | 2026-12-10 | release v0.29.28 ("An agent can send a plan for you to start", PRs #4844, #4869, #4875) | both |
| Approval of a file | v0.29.28 | 2026-12-10 | release v0.29.28 ("Approve a file an agent sends you") | stated |
| `:::question` in a plan or document (checkbox choices, `Recommended:`) | v0.27.23 | 2026-09-30 | release v0.27.23 (PR #1637) | both |
| `:::question-multi`, `:::question-text` | v0.27.23 | 2026-09-30 | commit de9af7f505 (PR #1637) holds both strings; the note names only `:::question` | source |
| Questions in the Inbox (click to answer) | v0.28.8 | 2026-10-07 | release v0.28.8 | stated |
| Picture choices; `Stakes:`, `Shows:`, `Why:`, `Reversible:` lines | v0.28.31 | 2026-10-26 | release v0.28.31 (PR #2144) | stated |
| `Where:`, `Before:`, `After:` lines (Now and After pair) | v0.29.1 | 2026-11-19 | release v0.29.1 (PR #3714) | stated |
| `Pros:`, `Cons:`, `Prototype:` lines | v0.28.56 | 2026-11-09 | release v0.28.56 (PR #2965) | stated |
| Scenario tables in a question | v0.29.4 | 2026-11-25 | release v0.29.4 (PR #3912) | stated |
| Live `html` and `svg` blocks in a message | v0.28.36 | 2026-10-28 | release v0.28.36 | stated |
| `mermaid` fence (plan/annotate reader) | v0.6.8 | 2026-01-29 | release v0.6.8 | stated (reader, not Inbox) |
| `dot` (Graphviz) fence | v0.19.12 | 2026-05-11 | release v0.19.12 | stated (reader); diagrams in Inbox messages: v0.28.8 note lists "Mermaid, Graphviz" files |
| `Decided:` line (agent settles what it can undo) | v0.29.34 | 2026-12-16 | release v0.29.34 | stated |
| The Inbox itself (preview) | v0.28.8 | 2026-10-07 | release v0.28.8 (PRs #1745 to #1758) | stated |
| Inbox server, MCP and `inbox` subcommand, no UI | v0.28.7 (code only) | 2026-10-06 commit | commit 56d0a03f7e (#1745); the v0.28.7 note does not mention it | source |
| `plannotator_inbox` tool in Claude Code | v0.28.8 | 2026-10-07 | release v0.28.8 ("gets a `plannotator_inbox` tool, on by default") | stated |
| Wake of a session on a reply | v0.28.8 | 2026-10-07 | release v0.28.8 ("Your reply wakes the agent that asked") | stated |
| `wait_for_reply` removed | v0.28.45 | 2026-11-02 | release v0.28.45 ("Behavior change: the Inbox no longer has `wait_for_reply`") | stated |
| `plannotator inbox mcp` (stdio) | v0.28.8 | 2026-10-07 | release v0.28.8 | stated |
| `plannotator inbox call <action> '<json>'` | v0.28.45 | 2026-11-02 | release v0.28.45 (PR #2462) | stated |
| `plannotator inbox --help` as the agent guide | v0.28.x (commit 2026-10-10) | 2026-10-10 | commit e1de79bcee (#1822) | source |
| `inbox_help` tool for MCP agents | v0.29.9 | 2026-12-01 | release v0.29.9 (PR #4251) | stated |
| `steps` (thread checklist), off by default | v0.28.49 | 2026-11-04 | release v0.28.49 (PRs #2565 to #2583) | stated |
| Checklist on for every agent | v0.29.19 | 2026-12-05 | release v0.29.19 | stated |
| Board and `card` tool (off by default) | v0.28.32 | 2026-10-27 | release v0.28.32 (commit 69f207ac90 on 2026-10-20 added the card MCP tool) | stated |
| `plannotator card create` | v0.28.50 | 2026-11-05 | release v0.28.50 | stated |
| Initiatives on the Board | v0.28.50 | 2026-11-05 | release v0.28.50 (renamed Tag in v0.28.63) | stated |
| `thread_pulls` and `pulls` field; `plannotator inbox pulls` | v0.28.57 | 2026-11-09 | release v0.28.57 | stated |
| Ship (pull request taken to merged), off by default | v0.29.4 | 2026-11-25 | release v0.29.4 | stated |
| "Ship it" button | v0.29.34, removed v0.29.36 | 2026-12-16 | releases v0.29.34, v0.29.36 | stated |
| `add_rule` (agent saves a rule) | v0.29.33 | 2026-12-15 | release v0.29.33 | stated |
| Rules for your agents (person's own rules in Settings) | v0.28.62 | 2026-11-12 | release v0.28.62 | stated |
| `plannotator inbox rules` (list, add, change, remove, restore) | v0.29.38 | 2026-12-17 | release v0.29.38 | stated |
| Routines; `plannotator routine` | v0.28.66 (routines), v0.29.0 (agent commands) | 2026-11-16, 2026-11-18 | releases v0.28.66, v0.29.0 | stated |
| Swarm (experimental, off) | v0.29.26 | 2026-12-08 | release v0.29.26 | stated (the repo's earlier "swarm" hit, v0.4.8, is unrelated) |
| Coordinator (experimental, off) | v0.29.20 | 2026-12-05 | release v0.29.20 | stated |
| Canvas in every thread | v0.29.9 | 2026-12-01 | release v0.29.9 | stated (Mermaid/Graphviz diagram canvas of v0.27.16 is a different thing) |
| Decision mode (experimental) | v0.28.31 | 2026-10-26 | release v0.28.31 (PR #2141) | stated |
| `plannotator inbox capability` | v0.29.4 | 2026-11-25 | release v0.29.4; commit 15f7bc5b8f | both |
| Guided review (code review) | v0.22.0 | 2026-07-05 | release v0.22.0; commit d6b98f0c0d (#993) | both |
| Guided review sent into an Inbox thread; `submit_guide`, `get_guide_brief` | v0.28.8 | 2026-10-07 | release v0.28.8; commit 4bbc34c601 (#1758) | both |
| `walkthrough` (Code Tour, a guided walkthrough of a PR) | v0.19.0 | 2026-04-22 | release v0.19.0 | stated (not an Inbox action; no `walkthrough` Inbox command found) |
| Cloud agents (pair Grok Bot and others) | v0.28.63 | 2026-11-13 | release v0.28.63; commit ff0544085d | both |
| Linked machines (`plannotator inbox link`) | v0.28.42 | 2026-10-31 | release v0.28.42 | stated |
| Phones (phone page, tailnet) | Inbox phone page in v0.28.42 (commit 2026-10-31 "phone page canvas"); `plannotator inbox phones` command v0.29.38 | 2026-10-31, 2026-12-17 | release v0.29.38; commit 2fb3a81946 | source for the first phone page; stated/source for the command |
| `agents` section; agent list | v0.28.58 | 2026-11-10 | release v0.28.58 | stated |
| Start an agent from the Inbox (New message) | v0.28.52 | 2026-11-08 | release v0.28.52 | stated |
| Message an agent from the Inbox | v0.28.21 | 2026-10-15 | release v0.28.21 | stated |
| `agents` and `subagents` by command (list, show, stop, start, write, rename, delete) | v0.29.38 | 2026-12-17 | release v0.29.38; commit f041a27f45 ("Agents and subagents by command") | both |
| Tidy | v0.28.37 | 2026-10-29 | release v0.28.37 (v0.28.21 had "Tidy sidebar projects", a different thing) | stated |
| Combine projects; `plannotator inbox projects` | v0.28.43 | 2026-11-01 | release v0.28.43 | stated |
| Tags (thread tags) | v0.28.63 | 2026-11-13 | release v0.28.63 | stated |
| Snooze (person) | v0.28.46 | 2026-11-02 | release v0.28.46 | stated |
| `snooze_thread` (agent, when asked) | v0.28.50 | 2026-11-05 | release v0.28.50 | stated |
| `rename_thread` | v0.29.21 | 2026-12-06 | release v0.29.21 | stated |
| `read_thread` of a linked computer's thread; `fetch_file` | v0.29.2 | 2026-11-22 | release v0.29.2 | stated |
| T3 Code | v0.28.19 (Ask this session in T3 Code); Inbox for T3 Code v0.28.65 | 2026-10-13, 2026-11-14 | releases v0.28.19, v0.28.65 | stated |
| Script interface for the whole window (`plannotator inbox questions|plans|agents|rules|settings|threads|...`) | v0.29.38 | 2026-12-17 | release v0.29.38 | stated |
| `plannotator inbox approvals` | v0.29.42 | 2026-12-17 | release v0.29.42 | stated |
| Hand off a whole thread to another agent | v0.29.38 (UI); "handing a thread to another agent" in v0.28.37 title | 2026-12-17 | releases v0.29.38, v0.28.37 | stated |
| `plannotator inbox status`, `stop`, `restart` | v0.28.36 | 2026-10-28 | release v0.28.36 | stated |
| Turn the Inbox off for one session (`PLANNOTATOR_INBOX=off`, `/plannotator-inbox off`) | v0.29.8, v0.29.10 | 2026-11-29, 2026-12-01 | releases v0.29.8, v0.29.10 | stated |
| `plannotator inbox --review` (code-review-only Inbox) | v0.29.7 | 2026-11-28 | release v0.29.7 | stated |
| `review --guide <id>`, `--gate --json` with `closedBy` | v0.29.18 | 2026-12-04 | release v0.29.18 | stated |

Not found: a note or commit for a "scenario table" before v0.29.4, for `Replaces:` before v0.29.4 (v0.29.4 says "`supersedes` or `Replaces:` ... now works when the key is clear", so `Replaces:` is older; the first release was not searched out), for a `walkthrough` Inbox action, and for the first release of `:::plan`/`:::secret` as separate strings (both are in one commit each, as shown).

## `:::run` and `:::secret` in detail

**Release.** Both arrived together in v0.29.2, published 2026-11-22, https://github.com/backnotprop/plannotator/releases/tag/v0.29.2. The note's TL;DR first line: "New: Run an agent's command with one press". Pull request: #3675 "Inbox: run a command with one press, keep secrets on the computer" (https://github.com/backnotprop/plannotator/pull/3675), merged 2026-11-20 (merge commit 069e2c4c64 dated 2026-11-19 in the clone; the feature commit 35455af99a is 2026-11-18). The release note says "The release has 107 PRs". Searches for `:::run` and `:::secret` with `git log -S` return commit 35455af99a as the first commit for both; `:::action`, the Run-in-action-items follow-up, came later (guide text of 2026-12-08, owner quote in the guide).

**What the note says (v0.29.2, section "Run a command, keep a secret"):**
- An agent puts a command in a message as a run card. The card shows the command with Copy, where it will run (for example "On your Mac · in ~/projects/x") and one **Run** button.
- Run runs exactly that command on the computer that holds the thread, as the person, with the login shell's environment. Output streams into the card, with **Stop**, the exit code and the duration; the result goes to the agent at once as the person's reply. **Open in terminal** is always there. A command that waits for typing says so; a command with hidden or direction-changing characters cannot be run or copied, and the card says why.
- An agent can ask for a secret such as an API key. The secret box is a password field with **Save**. The value is kept in the macOS Keychain, the Secret Service on Linux, Windows DPAPI, or an owner-only file. "The agent only ever gets the secret's name. A run card in that project can use it as `$NAME`, and the output shows it as ••••."
- "Only you can press Run or Save: in your own window, on your phone or in a window on your linked machine. An agent's own tool or CLI call cannot."
- "Agents learn both blocks from the Inbox tool's text and `plannotator inbox --help`."

**What the repo guide adds** (`docs/agent-guides/inbox-run-and-secrets.md` in the clone, a maintainer document, not a release note; treat as source): `:::run` has a first non-empty line as the title, optional `Folder: <path>`, optional `Uses: NAME, OTHER` (saved secrets a program reads from its own environment), the why in other lines, and exactly one fenced code block (no fence, or two, and it is drawn as a plain callout). `:::secret` has the name on the first line (`^[A-Z][A-Z0-9_]{1,63}$`), optional `Where: <url or place>`, the why below. A long list of names a secret may not have (PATH, HOME, LD_*, GIT_*, and so on) is refused with `422 secret_name_refused`; hidden characters refused with `422 run_hidden_char`. The same file records that there is no switch and no confirmation: "one press".

**After v0.29.2:** v0.29.38 adds that agents and scripts cannot answer questions or approve plans by command; v0.29.42 note: commands in an action item return their results with the person's Done, Can't do it or Skip, not as thread messages.

## Pace

Releases per week, counted in 7-day windows back from 2026-12-21 12:00 UTC (week 1 is the newest): **15, 9, 12, 6, 4, 11, 10, 13** (newest to oldest). 80 releases in 8 weeks, mean 10 per week; 42 in the last four weeks (v0.29.3 of 2026-11-23 to v0.29.49). The whole history is 275 releases in about 51 weeks (5 per week), so the rate has doubled lately.

### Releases in the last four weeks whose notes change something a wrapper depends on

No note uses the word "breaking" in this window. The one note I found with a labelled "Behavior change" for the tool is older: v0.28.45 (2026-11-02) "**Behavior change:** the Inbox no longer has `wait_for_reply`. ... An older plugin that still calls it gets a clear error." In the window, deprecation appears once, for a setting not an agent action: v0.29.26 "Grid's switch ... sits in a new Deprecated group".

| Tag | Date | What changed |
|---|---|---|
| v0.29.3 | 2026-11-23 | `read_thread` counts questions and action items apart in its list rows and header; a `send_message` result lists each new question and action item as `<message id>/<key>`, the form `supersedes` and `done` take (changed result shape) |
| v0.29.4 | 2026-11-25 | `plannotator inbox capability` added; `resolve_message` gets `moved_to`; `supersedes`/`Replaces:` with a bare key works, one naming a closed question is skipped with a line in the result instead of refusing the whole message (changed refusal); scenario tables; Ship's log field |
| v0.29.7 | 2026-11-28 | `plannotator inbox --review` added |
| v0.29.8 | 2026-11-29 | Inbox switched off for a session: "the Inbox tool answers that it is off and not to retry" (new refusal text) |
| v0.29.9 | 2026-12-01 | `inbox_help` tool for MCP agents added; canvas action with `plannotator inbox capability canvas off` |
| v0.29.10 | 2026-12-01 | `PLANNOTATOR_INBOX=off`: `plannotator inbox mcp` "offers no tools"; numbered-choice parsing of `:::question` changed; a file sent again is one artifact; cloud agent routine changes wait for the person |
| v0.29.18 | 2026-12-04 | `review --guide <id>`; `--gate --json` adds `"closedBy":"tab"`; an unknown guide id stops with a line naming `plannotator guide list` |
| v0.29.19 | 2026-12-05 | checklist (`steps`) now offered to every agent; `inboxMcpCommand` config / `PLANNOTATOR_INBOX_MCP_COMMAND` sets the MCP command |
| v0.29.21 | 2026-12-06 | `rename_thread` tool added; a name already used in the project is refused |
| v0.29.28 | 2026-12-10 | `:::plan` and file approval; `read_thread` takes `id`; `supersedes` takes a bare question key; tool text asks agents to be succinct and keep the checklist current |
| v0.29.33 | 2026-12-15 | `add_rule` (add, change, remove a rule); coordinator commands `open`, `close`, `usage`; annotate's agent terminal removed ("This removes a feature some of you may use") |
| v0.29.34 | 2026-12-16 | agents told to take back a question they could have settled and to write a `Decided:` line; every `plannotator` command starts about five times faster |
| v0.29.36 | 2026-12-16 | an agent reading a thread also gets the local path of a picture shown in a message's text; Ship it button removed |
| v0.29.38 | 2026-12-17 | `plannotator inbox` gets `threads`, `projects rename`, `questions`, `plans`, `agents`, `subagents`, `rules`, `settings`, `phones`, `artifacts`, `initiatives`, `cards`, `pulls`, `machines`; `--json` gives data; "No command answers a question, approves a plan or reads words you have not sent"; resend of an already picked question is now refused and the agent is told who picked what |
| v0.29.42 | 2026-12-17 | `plannotator inbox approvals` and `approvals check`; action-item command results go to the agent with Done/Can't do it/Skip |
| v0.29.48 | 2026-12-20 | the same question in the same thread is not posted again (the agent is told where it is open or what was answered); the agent's own checklist: "500 steps instead of 40" (checklist limit); an agent can say why it took a question back |

That is **15 releases of 42 (36 percent)** with a contract-visible change in four weeks, about one every two days. Six more in the window changed only the window or settings and are not listed.

### Newest five agent-facing features

1. v0.29.48 (2026-12-20): duplicate-question refusal, reason for a taken-back question, 500-step checklist.
2. v0.29.42 (2026-12-17): `plannotator inbox approvals`, action-item command results.
3. v0.29.38 (2026-12-17): the script surface of the whole Inbox, hand off a thread.
4. v0.29.34 (2026-12-16): the `Decided:` line, settle-it-yourself nudge.
5. v0.29.33 (2026-12-15): `add_rule`.

## Search record

Tried and worked: `gh api` over all releases (bodies searched by pattern, the "Missed recent releases" table in each body excluded to avoid false firsts), `git log -S` with `git tag --contains` over a full clone. Tried and failed or weak: "Tidy" and "walkthrough" as `inbox` subcommands returned nothing; "swarm" and "Coordinator" `-S` hits were unrelated old text (v0.4.8, v0.27.0), so the notes were used. `:::question-multi` and `:::question-text` have no note of their own. Tag dates in the clone were not used; release dates come from the release list.
