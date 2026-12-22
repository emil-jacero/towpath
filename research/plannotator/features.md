# Plannotator 0.29.49: catalogue of the surface (person and agent)

Side step of the `rewrite-tooling` run. Facts with sources, no design.

How to read the sources:

- `help/<file>:<line>` is shortened to `<file>:<line>` in the tables; the `help/` files are Plannotator's own help text and are not kept here; `plannotator inbox --help` and `plannotator <command> --help` of release 0.29.49 print them. Line numbers of `inbox.txt` are the line numbers of the saved file (692 lines).
- Abbreviations: `inbox.txt` = `plannotator inbox --help`; `q.txt` = `inbox-questions.txt` (= `inbox --help questions`, byte-identical to `inbox-questions-topic.txt`); `ba.txt` = `inbox-before-after.txt`; `plan.txt` = `inbox-plan-topic.txt`; `pr.txt` = `inbox-pulls.txt`; `card.txt`; `cmd-*.txt` = `<command> --help`; `probe-*.txt` = output of a read-only call I ran myself.
- Plugin sources: `PLUG` = `<home>/.claude/plugins/cache/plannotator/plannotator/0.28.32/` (the installed plugin; files `hooks/hooks.json`, `hooks/mod/*.ts`, `README.md`). `SK` = `<home>/.claude/skills/plannotator/SKILL.md` (and the sibling skill folders).
- Everything not marked `(inferred)` I read first-hand in the named file or ran myself. `(inferred)` means I concluded it from two sources and no sentence says it.
- Gates on this machine (first-hand, `probe-inbox_capability.txt`): board off, checklist on, decision_mode on, routines off, code_review on, chapter_diagrams on, float_drafts off, canvas on, swarm off; cloud agents on but no account linked. Hidden switches (`probe-settings-show.txt`, key `experimental`): decision_mode on, grid off, swarm off, thread_pane on, coordinator off, super off, assistant off, cloud_agents on.
- Environment of Claude Code here (`~/.claude/settings.json`, keys only of interest): `PLANNOTATOR_SHARE=disabled`, `PLANNOTATOR_AI=disabled`, `PLANNOTATOR_INBOX_TOOL=1`, `PLANNOTATOR_UPDATE_CHECK=0`, `PLANNOTATOR_AUTO_UPDATE=0`, `PLANNOTATOR_TELEMETRY=0`, `PLANNOTATOR_REMOTE=0`. So guide sharing and Ask AI are off here by environment.
- Version facts: binary `plannotator 0.29.49` (`version.txt`); installed Claude Code plugin 0.28.32 (user scope) and 0.28.30 (project scope `<home>`) (`installed_plugins.json`). The plugin lags the binary by one minor version.

---

## A. Table of every feature

Gate column: "none" = always there. "tool list" = whether this session's `plannotator_inbox` tool carries it (its action enum here: send_message, read_thread, search, resolve_message, submit_guide, get_guide_brief).

| Feature | Audience | Kind | How it is reached | Gate | Source |
|---|---|---|---|---|---|
| send_message: post a markdown message (fields body, subject, thread, reply_to, supersedes, reason, done, answered_in_reply, attachments, approval, pulls, priority, key, archive, idempotency_key, steps) | agent writes, person reads | Messaging | tool action `send_message`; `inbox call send_message`; MCP | Inbox must be turned on by the person; tool list: yes | inbox.txt:101-127 |
| Thread routing: reply_to wins, else thread name (newest open thread of that name), else new thread; resolved thread name starts a new thread | agent | Messaging | `reply_to`, `thread` fields | none | inbox.txt:205-213 |
| Name a thread the person started (first name sticks, taken names refused) | agent | Messaging | `thread` on a reply_to into it; read_thread shows `name_this_thread: true` | none | inbox.txt:108, 213 |
| Withdraw or replace your own open questions: supersedes (`<msg>/<key>` or `<msg>`) with `reason` | agent | Messaging | send_message `supersedes`, `reason`; or `Replaces:` line | none | inbox.txt:109, 281 |
| answered_in_reply: record an answer the person gave in words | agent | Messaging | send_message `answered_in_reply` | none | inbox.txt:111 |
| idempotency_key: a rerun cannot post twice | agent | Messaging | send_message `idempotency_key`; `inbox call` | none | inbox.txt:116, 542 |
| priority: put a thread in the person's Priority | agent (person owns it) | Messaging | send_message `priority` | none | inbox.txt:115 |
| read_thread: one thread as a window (header with open questions, newest 6 in full, 30 one-liners), or list your threads; expand, before, after, format full, asked_by anyone, include_resolved | agent | Messaging | tool action `read_thread` | none; tool list: yes | inbox.txt:129-140 |
| search: words search, exact phrases in quotes, all_projects, limit up to 50 | agent | Messaging | tool action `search` | none; tool list: yes | inbox.txt:142-147 |
| resolve_message: archive a thread, or archive it with `moved_to` after moving its questions; `resolved:false` reopens | agent | Messaging | tool action `resolve_message` | none; tool list: yes | inbox.txt:149-154 |
| snooze_thread (only when the person asks; up to 366 days; null ends it) | agent | Messaging | `inbox call snooze_thread`; MCP tool; `inbox threads snooze` | none; tool list: NO | inbox.txt:156-161 |
| rename_thread (name 1-120 chars, subject) | agent | Messaging | `inbox call rename_thread`; MCP; `inbox threads rename` | none; tool list: NO | inbox.txt:163-167 |
| Reply wake: the person's reply arrives as a new turn "Plannotator Inbox: <title> (<reply id>)" once idle; Send now arrives at the next step mid-turn | both | Messaging | automatic in Claude Code, Pi, OpenCode 2, DSH, Cline, OpenClaw, Hermes, Amp, Codex 0.149+, Qwen 0.24+, T3, Antigravity | host support; not in `claude -p`, `codex exec`, `qwen -p`, OpenCode 1 | inbox.txt:217-225 |
| The person starts a new thread with your session | person | Messaging | Inbox window; arrives as a wake with a second line saying so; attached files as `Attached: <name> (<path>)` | none | inbox.txt:218 |
| Tag an agent with `@` in a reply (added, handed, handed away) | person | Messaging | window reply; wake says which; read_thread shows `tagged_you` | none | inbox.txt:138, 226-227 |
| Emoji reaction on your latest message (arrives ~10 s later, `ack`) | person | Messaging | window | none | inbox.txt:137, 233 |
| Re-ask button: asks the agent to send the open questions and action items again in one message | person | Messaging | window; wake text; agent answers with `Replaces:` per block and `supersedes` | none | inbox.txt:234 |
| Set aside: person marks a thread read without answering; agent gets "Set aside for now; don't wait on these:" | person | Messaging | window | none | inbox.txt:235 |
| Skip a question ("Skipped") or "Skip them" ("Skipped by the person") | person | Messaging | card / reply box | none | inbox.txt:231 |
| Reply format: person's words, then "Answers to your questions", then "Feedback on your message", then annotations on files, then `Attached:` | both | Messaging | arrives in the reply | none | inbox.txt:228-229 |
| Ghost thread: a side thread among the thread's agents; person may read it, is not notified | agent | Messaging | `plannotator inbox ghost --thread <id> [--to "<name>"] "<text>"` | none (not in the main guide's noun list) | probe-inbox_ghost_--help.txt:1-12; inbox.txt:617 |
| `Decided: <what you chose and how to undo>` lines; the Inbox keeps them and lists them | agent writes, person looks up | Messaging | a line in the body; `plannotator inbox decided list` | none | inbox.txt:271; q.txt:7; probe-run-decided_list.txt |
| Link a thread or a message in the body: `[name](#thread=msg_...)`, `[your message](#thread=<id>&msg=<id>)`, a bare thread url on a line draws a card | agent | Messaging | markdown in body | none | inbox.txt:124, 271 |
| Issue and PR refs: bare `#123` links to the session's repo; other repos need `owner/repo#123` or a URL | agent | Messaging | markdown in body | none | inbox.txt:123 |
| Threads CLI: list (states stopped, holding, waiting, tagged, new, sent, quiet, snoozed, archived; filters project, tag, text, swarm, computer), show, rename, archive, unarchive, read, unread, pin, unpin, snooze, unsnooze, priority, tag, untag, remove-agent, delete, combine, combine-stop, combine-undo, tidy, delete-archived | both (agent only when asked) | Messaging | `plannotator inbox threads ...` | none; `--swarm` filter relates to swarm | inbox-threads.txt:1-80; inbox.txt:9 |
| Combine and Tidy: ask a running agent to merge or tidy picked threads | person, via agent | Messaging | window; `threads combine`, `threads tidy` | none | inbox-threads.txt:51-62 |
| Messages move: `inbox messages move` | agent (unknown) | Messaging | listed in the noun list only; no page of its own (copy of inbox.txt) | not settled | inbox.txt:10; probe-inbox_messages_move_--help.txt |
| Later: `inbox later list/reply/new/at/edit/send-now/cancel [--at <time>] [--words <text>]` (scheduled sends; meaning not explained anywhere I read) | not settled | Messaging | CLI usage line only | not settled | inbox.txt:562 |
| Projects CLI: list, show, rename, archive, unarchive, read, combine, separate, delete, picture, tag, untag | both (agent only when asked) | Messaging | `plannotator inbox projects ...` | none | inbox.txt:496-514; inbox-projects.txt:1-52 |
| Tags CLI: list, rename, delete, restore | person (agent when asked) | Messaging | `plannotator inbox tags ...` | none | inbox-tags.txt:1-26 |
| `:::question` (pick one), `:::question-multi` (any number), `:::question-text` (free text; a block with no choices too) | both | Question forms | block in `body` | none | inbox.txt:256 |
| Question first line, context lines, choices `- [ ] label`, `- [ ] label — why`, "Other", note, skip always offered; about 8 per round | both | Question forms | block syntax | none | inbox.txt:257-264 |
| `Recommended: <label>` (on multi: `A, B and C`); never first, never "(Recommended)" in a label | agent | Question forms | line | none | inbox.txt:263, 271 |
| `- [x]` settled choice (comes back only if changed) | agent | Question forms | choice marker | none | inbox.txt:265, 267 |
| Answer format: `### Q2. <question> (line N)`, `Answer: <choice>` marked `(your recommendation)`, `Other: ...`, `Skipped`, `Note:` | both | Question forms | in the reply | none | inbox.txt:267 |
| `Stopped: <why>` (thread goes to "Stopped on you"); negative values `no/none/n/a/-` mean no stop | agent | Question forms | line in `:::question` or `:::action` | Inbox-only | inbox.txt:279; q.txt:11 |
| `Holds up: <name>; <name>` (list "Holding up work") | agent | Question forms | line | Inbox-only | inbox.txt:280; q.txt:12 |
| `Replaces: <msg id>/<key>[@n]` (old card reads "Replaced") | agent | Question forms | line | Inbox-only | inbox.txt:281 |
| `Stakes: <one sentence>` (give with Stopped/Holds up) | agent | Question forms | line | Inbox-only | inbox.txt:318 |
| `Shows: ![alt](path) why` or `Shows: [name](file) why` | agent | Question forms | line | Inbox-only | inbox.txt:319 |
| `Why: <one line>` under the recommendation | agent | Question forms | line | Inbox-only | inbox.txt:320 |
| `Reversible: no — <why>` | agent | Question forms | line | Inbox-only | inbox.txt:321 |
| `Goal: <...>` and `Assumes: <a>; <b>` (at most three; only on a decision that stops, holds up or cannot be undone) | agent | Question forms | lines | Inbox-only | inbox.txt:322 |
| `Details: <what it holds>` (card folds a long list; goes last before the choices) | agent | Question forms | line | Inbox-only | inbox.txt:323 |
| Picture choices: `- [ ] A · Label — ![alt](path) consequence`; the label comes back | agent | Question forms | choice syntax | Inbox-only | inbox.txt:118, 268, 324; q.txt:49-55 |
| `Where:` / `Before:` / `After:` change display (marks removed words red, added green; `Before: none`; `After: none`; several places by repeating; `> ` lines for blocks; GIF clips; `![alt](path)` values) | agent | Question forms | lines | Inbox-only; an Inbox without this shows plain text | inbox.txt:119, 340-364; ba.txt:5-14, 15-213 |
| Versions: each choice carries its own `After:` (and `Where:`/`Before:`) | agent | Question forms | indented lines under a choice | Inbox-only | ba.txt:123-157 |
| Pick-any with a before/after picture pair per choice | agent | Question forms | `:::question-multi` + `Before:`/`After:` | Inbox-only | ba.txt:159-174 |
| `Source: path:line` beside a `Shows:` picture ("See it" opens picture and Source; otherwise plain line) | agent | Question forms | line | Inbox-only | ba.txt:191-206; inbox.txt:351 |
| `Pros:` / `Cons:` (items split on `;`, shown as a Trade-offs table) | agent | Question forms | indented under a `- [ ]` choice | Inbox-only | inbox.txt:370 |
| `Prototype: <page>` per choice (attached HTML, https URL, or `http://localhost:PORT` that must answer) or one at block indent; "Try prototype" button; comments come back under the option's name | agent | Question forms | line | Inbox-only; localhost page must run or the send is refused | inbox.txt:371-372, 374-392 |
| Scenario table after `Why:` (row per situation, column per choice headed with its label, cells `<verdict> — <detail>`) | agent | Question forms | markdown table in the block | Inbox-only | q.txt:65 |
| Drawn fenced blocks in `body`: `mermaid` and `dot` as diagrams, `html` as a live sandboxed page (transparent background, theme variables, max 480 px then Show more), `svg` as an image | agent | Question forms | fenced block in body | none | inbox.txt:122; q.txt:91 |
| `:::action` action item (first line the order; why; fenced command blocks with copy buttons; `Where:` (URL becomes Open button), `Run:`, `Stopped:`, `Holds up:`, `Watching:`, `Replaces:`); person marks Done, Can't do it (with reason) or Skip | both | Asks that make the person act | block in `body`; result carries `actions` keys (`a-...`) | Inbox-only | inbox.txt:394-410, 236 |
| `done` field: mark your own action item as seen done (`<msg>/<key>`) | agent | Asks that make the person act | send_message `done`; `inbox questions done` | none | inbox.txt:110; inbox-questions via probe-inbox_questions_list_--help.txt:18-20 |
| `:::run` command card: Run button runs the command on the person's computer in the project folder (or `Folder:`), with their login shell environment; you get exit code and last lines of output; `Uses: NAME` passes saved secrets | both | Asks that make the person act | block in `body` | Inbox-only; POSIX shell; Windows Git Bash or PowerShell | inbox.txt:416-418, 421-440 |
| `:::secret` card: person saves a named secret on their computer (Keychain); agent gets the name, never the value | both | Asks that make the person act | block in `body`, before the `:::run` that uses it | Inbox-only; name not PATH, HOME, NODE_OPTIONS, LD_*, GIT_* | inbox.txt:419 |
| `approval`: Approve / Send Feedback on one attached file; verdict comes back as a reply ("I approved spec.md." / "I reviewed spec.md and I am asking for changes") | both | Asks that make the person act | send_message `approval` (a file in `attachments`) | only when the person asked | inbox.txt:113, 444-452 |
| `:::plan` card: Start (steps become the thread's checklist), switch a decision to a rejected choice, or send back with comments; fields Goal, Not doing, Decision blocks (max 7), numbered steps (<80 chars), `### phase`, `Needs you:`, `Full plan:` | both | Asks that make the person act | block in `body`; `inbox --help plan` | Inbox-only; steps become a checklist so checklist on | inbox.txt:412-414; plan.txt:1-5 |
| Plans CLI: list and show plans with state open, started, sent_back, superseded and the verdict (read-only; only the person starts or sends back) | agent | Asks that make the person act | `plannotator inbox plans list\|show` | none | inbox-plans.txt:1-17 |
| Questions CLI: list, show, ask (prompt + choices + `--recommend --why --context --shows --multi` or `--body`), replace, withdraw, done; read any, change only your own; no command answers | agent | Asks that make the person act | `plannotator inbox questions ...` | none | probe-inbox_questions_list_--help.txt:1-41; inbox.txt:11 |
| Plan review on ExitPlanMode: browser UI opens when you exit plan mode; approve or request changes; revised plan updates the same tab; Plan Diff on resubmission | both | Reviews | hook `PermissionRequest` matcher `ExitPlanMode` (command `plannotator`, timeout 345600 s); mod makes it non-blocking | mod on by default (`claudeCodeMod`); skip: `PLANNOTATOR_CLAUDE_MOD=0` | PLUG/hooks/hooks.json; PLUG/README.md:79-100; SK:24 |
| Annotate a file, URL, folder, several files as one review, a running local app (live-app mode), diagram sources (`.mmd`, `.dot`) | both | Reviews | `plannotator annotate <target>`; tool action `annotate`; `/plannotator-annotate` | none (tool needs loading via tool search) | cmd-annotate.txt:1-25; SK:85-100 |
| Annotate gate: `--gate` adds Approve; `--json` decision record; `--hook` for PostToolUse/Stop hooks; `--require-approval` exit 1 unless approved; `--result-file` atomic publish | both | Reviews | flags; tool `gate: true` | none | cmd-annotate.txt:18-25; SK:102-122 |
| Annotate last message (`annotate-last` / `last`; `--stdin`) | both | Reviews | CLI; tool action `last`; `/plannotator-last` | none | cmd-annotate-last.txt:1-17; SK:124-133 |
| Copilot last message (`copilot-last`) | agent (Copilot CLI) | Reviews | CLI, called by the Copilot plugin | host Copilot CLI | cmd-copilot-last.txt:1-11 |
| Code review of local changes or a PR/MR URL (GitHub, GitLab, Bitbucket Cloud, Forgejo/Gitea): `--base`, `--diff-type` (since-base, local-vs-remote, uncommitted, staged, unstaged, last-commit, branch, merge-base, all), `--patch-file`, `--local/--no-local`, `--guide <id>`, `--gate`, `--json`, `--no-git-remote-check`, `--gitbutler`, `--title` | both | Reviews | CLI; tool action `review` (options.base, gate); `/plannotator-review` | `code_review` capability governs the Inbox's Pull requests page (on here) | cmd-review.txt:1-61; SK:52-73 |
| `--tailscale` / `--cloudflare-access` on review, annotate, last: open the session on another device | person | Reviews | flags; tool `tailscale: true` | only when asked; `inboxTailscale` config | cmd-review.txt:28-31; SK:72 |
| Review tool control: list open reviews, close one or all (`pn-` ids); feedback comes back as a message naming the id | agent | Reviews | tool `plannotator` actions `list`, `close` | none | `mcp__plannotator__plannotator` schema in this session; SK:12-18 |
| "Ask this session": reviewer's questions in a review are answered by the Claude session as turns | both | Reviews | pull-bridge in the mod; Ask AI in the review UI | mod on; `PLANNOTATOR_AI=disabled` here (so off) | PLUG/README.md:86; PLUG/hooks/mod/register.ts:1-60 header; SK:250 |
| Guided review: `get_guide_brief` then `submit_guide` (guide + exact patch, or snapshot); `review: true` asks for a verdict beside the full diff, line comments, Approve or Send feedback; refused `invalid_guide` when guide and patch disagree | both | Reviews | tool actions `get_guide_brief`, `submit_guide` | tool list: yes; code diffs only | inbox.txt:183-193 |
| Walkthrough: `walkthrough: true` sends a walkthrough of code as it is now (no patch; `diffs` entries name `file` and `lines`); no verdict | both | Reviews | `submit_guide` | none | inbox.txt:193 |
| Guides saved per repo: `plannotator guide list`, `import` (then `review --guide <id>` or tool `options.guide`) | both | Reviews | CLI | none | cmd-guide.txt:1-17; SK:151-169 |
| Archive: read-only browser over saved plan decisions | person | Reviews | `plannotator archive` | none | cmd-archive.txt:1-5 |
| Sessions: list live Plannotator sessions, reopen N, clean stale, `--json` | both | Reviews | `plannotator sessions` | none | cmd-sessions.txt:1-9 |
| Pull requests page: overview (views all, mine, review, others, docket), show, files (`--patch`), risk order (high/medium/low), branches, branch-diff; Approve, merge, close, Ship are the person's | both (agent reads) | Reviews | `plannotator inbox pulls overview\|show\|files\|risk\|branches\|branch-diff` | code_review on here | pr.txt:12-35 |
| Export a thread's decisions as a file, or onto its PR (updated in place on rerun) | both | Reviews | `plannotator inbox export-decisions --thread <id> [--format md\|html] [--out] [--pr]` | none | inbox.txt:564, 620-622; SK:196 |
| Chapter diagrams in code review (what it does is not explained in the help; name only) | person | Reviews | capability name only | `chapter_diagrams` on (inferred meaning from name) | inbox.txt:529; probe-inbox_capability.txt |
| Canvas capability (name only; settings line says "Routines, Canvas, System and the other capabilities") | person | Reviews | capability name only | `canvas` on | inbox.txt:529; probe-settings-show.txt (capabilities) |
| Checklist: the person's checklist for a thread, whole list per call, status todo/doing/done/waiting/dropped, at most 12 steps, 80 chars per step and note; a reply wakes you with "Your checklist here: 3 of 6 done" | both | Progress and tracking | `steps` field of send_message; `inbox call steps`; `plannotator inbox steps <thread> --json '<list>'`; MCP tool `steps` | `checklist` on here | inbox.txt:195-203; inbox-cmd-steps.txt:1-12 |
| `pulls` on send_message and `thread_pulls` action: a thread's PRs with live state; `ship: {kind step\|stuck\|merged, text, sha?}` writes the ship log; in a "Ship it" thread `merged` archives the thread | agent | Progress and tracking | send_message `pulls`; `inbox call thread_pulls`; `inbox pulls list/add/remove` | thread_pulls: tool list NO | inbox.txt:114, 175-181; pr.txt:1-11 |
| Board cards: `plannotator card create/move/say/link/ship/drop/list/initiative_delete`; columns backlog, todo, in_progress, in_review, done, dropped; `--ref` issue/PR; `--initiative` | both | Progress and tracking | CLI; `inbox call card`; card action when the tool offers it | `board` capability; off here (exit 1 `board_off`) | card.txt:1-24; probe-run-cards_list.txt |
| Cards read and edit: `inbox cards list\|show\|edit` | agent | Progress and tracking | CLI | board on (off here) | inbox-cards.txt:1-23 |
| Initiatives (group cards): `inbox initiatives list\|create\|rename\|restore` | both | Progress and tracking | CLI; no page of its own | board on (off here: `board_off`) | inbox.txt:17; probe-run-initiatives_list.txt |
| Decision mode: person answers questions one at a time | person | Progress and tracking | Settings → Capabilities | `decision_mode` on | probe-settings-show.txt (decision-mode) |
| Float drafts: a reply being written floats over the thread | person | Progress and tracking | Settings → Capabilities | `float_drafts` off | probe-settings-show.txt (floating-drafts) |
| Decide list, Stopped on you, Holding up work, Priority, Pinned sections | person | Progress and tracking | window | none | inbox.txt:279-280, 115; inbox-threads.txt:4 |
| Agents sidebar: list, show, stop, resume, start (`--project --agent --model --effort --in --name` or `--thread`), message, choices, rename, face (icon), delete; states waiting, working, idle, ended | both (agent only for what the page allows) | Agent control | `plannotator inbox agents ...` | `start-agents` setting on here; `full-permissions` off | inbox-agents.txt:1-54; probe-settings-show.txt |
| Subagents panel: list, stop, message a Claude Code subagent | agent | Agent control | `plannotator inbox subagents ...` | experimental switch ("each command says when it is off") | inbox-subagents.txt:1-23 |
| Routines: saved prompt an agent runs on a schedule (`create --name --prompt --cron/--at`, list, get, update, on, off, run, delete); runs land in the routine's own thread; created off unless via `/create-routine` | both | Agent control | `plannotator routine ...`; MCP "routine tool" and `routine` action when on; `inbox routines list\|stop\|restore` | `routines` capability; off here (exit 1 `routines_off`) | probe-routine_--help.txt:1-41; inbox.txt:18, 670 |
| Swarm: threads that have a swarm (`threads list --swarm`) | person | Agent control | capability + list filter | `swarm` off | inbox.txt:529; inbox-threads.txt:3-4 |
| Cloud agents: list, test, move, move-cancel, bring-back | person | Agent control | `plannotator inbox cloud-agents ...`; Settings → Cloud agents | cloud_agents on; no account linked ("No cloud agent is paired") | inbox.txt:25; probe-run-cloud-agents_list.txt; probe-inbox_capability.txt |
| Machines / computers: list, outbox; linked machines show each other's threads | person | Agent control | `inbox machines\|computers`; `inbox link --offer\|<code>\|--list`, `inbox unlink` | experimental `coordinator` switch; off here (exit 1 `coordinator_off`) | inbox.txt:26-27, 626-644; inbox-machines.txt:1 |
| Phones: list paired phones (pairing and removing are the person's) | person | Agent control | `inbox phones list` | experimental switch ("list says where it is off") | inbox-phones.txt:1-12 |
| `inbox off \| on [--session <host>:<id>]`: turn the Inbox off or on for this agent session | both | Agent control | CLI | Codex, Qwen Code, T3 Code | inbox.txt:554, 607-608 |
| Permission hook and waiting hook of Claude Code sessions the Inbox started (settings file runs them; never run by hand) | agent host | Agent control | `plannotator inbox permission-hook`, `waiting-hook` | sessions started from the Inbox | inbox.txt:649-653 |
| Start an agent from the Inbox's New message; it runs with the person's own permission setting | person | Agent control | window; `inbox agents start` | `start-agents` on; `full-permissions` off | inbox-agents.txt:15-16, 39-40; probe-settings-show.txt |
| add_rule: save one short rule (under ~120 chars) in the person's rules for every agent; `replaces` rewords or, with empty `rule`, removes; `for: everyone\|coordinators` | agent | Person's rules and settings | `inbox call add_rule`; MCP; `inbox rules add\|change\|remove` | tool list: NO | inbox.txt:169-173 |
| Rules CLI: list (numbered, `--for`), add, change, restore (old words of a removed rule), remove; rules apply to everyone, coordinators, or one agent kind | agent (when the person asks) | Person's rules and settings | `plannotator inbox rules ...` | none | inbox-rules.txt:1-30 |
| Settings CLI: list, show, set; 35 settings here; agent may change theme, text-size, font, diff-style, thread-panes, message-rail, straight-in; all else person-only (`person_only`) | both | Person's rules and settings | `plannotator inbox settings list\|show\|set` | per setting | inbox-settings.txt:1-27; probe-inbox_settings_list.txt |
| Rows: 18 list-look options and a `look` preset (compact/comfortable/roomy, grey-line, agent-icons, letter-badges, repo-logo, ...); `rows set`, `rows undo` | both (agent when asked) | Person's rules and settings | `plannotator inbox rows [set\|undo]` | none | inbox.txt:516-518; inbox-cmd-rows.txt:1-10; probe-inbox_rows.txt |
| Capabilities: list, turn on or off board, checklist, decision_mode, routines, code_review, chapter_diagrams, float_drafts, canvas, swarm; only when the person asks; posts one line in the thread | both | Person's rules and settings | `plannotator inbox capability [<cap> on\|off] [--thread <id>]` | none | inbox.txt:520-530; inbox-cmd-capability.txt:1-11 |
| Themes: add a VS Code theme, base16 scheme or a Plannotator theme JSON; use per light/dark half; list; remove | person (agent when asked) | Person's rules and settings | `plannotator theme add\|use\|list\|remove` | none | cmd-theme.txt:1-89 |
| Notes in agent instructions: Inbox note written to `~/.claude/rules/plannotator-inbox.md` (Claude Code), `~/.codex/AGENTS.md`, `~/.gemini/GEMINI.md`, `~/.pi/agent/AGENTS.md`; Qwen and Cursor only with the person's yes via `inbox --notes <ids>`; never overwrites an edited note | person | Person's rules and settings | automatic; `plannotator inbox --notes`; removed by Settings or `plannotator uninstall` | none | inbox.txt:484-494, 645-648 |
| Inbox tool switch per host: `inboxTool` in config.json (true/false/per host) or `PLANNOTATOR_INBOX_TOOL=1\|0` (env wins); on by default in Claude Code and Oh My Pi, off in Pi, OpenCode, DSH, Cline, OpenClaw, Hermes, Amp | person | Person's rules and settings | config / env / Settings → Agents | decided at host start; here env `=1` | inbox.txt:482; probe-settings-show.txt (inbox-tool) |
| Inbox reminder line at session start (`inboxReminder` false or per host turns it off); after compaction a SessionStart `compact` hook reprints it | person, agent | Person's rules and settings | automatic | `inboxReminder` | inbox.txt:482; PLUG/hooks/hooks.json |
| Writing style, prompts (Inbox reminder and plan/review/annotate prompts), notifications, sound, voice, accounts, linear key: person-only | person | Person's rules and settings | window Settings | person-only | inbox-settings.txt:15-17; probe-inbox_settings_list.txt |
| `inbox call <action> [<json>\|-]`: one action from a shell, JSON out | agent | Scripting and connection | `plannotator inbox call [--session <id>] <action>` | none | inbox.txt:532-543; inbox-call.txt:1-20 |
| Stdio MCP server `plannotator inbox mcp` (starts a stopped Inbox; `--t3` lists tools only in T3 threads); first-hand tool list here: send_message, read_thread, search, resolve_message, snooze_thread, rename_thread, add_rule, thread_pulls, get_guide_brief, submit_guide, steps, inbox_help | agent | Scripting and connection | MCP stdio | capabilities decide the list (no `card`, no routine tool here) | inbox.txt:66-70, 592-595; probe-mcp-tools-list.jsonl |
| `inbox_help` MCP tool: prints the guide or one topic (before-after, plan, questions) | agent | Scripting and connection | MCP tool only (not in `inbox call` list, not in Claude tool enum) | none | probe-mcp-tools-list.jsonl (inbox_help) |
| Streamable HTTP MCP at `http://127.0.0.1:<port>/mcp` (fallback; port changes; a request with `Origin` is refused; pass `project_path` and `agent_session` yourself) | agent | Scripting and connection | HTTP | none | inbox.txt:68, 70 |
| Session identity: the tool fills `project_path`, `agent_session`, `agent_host`, `agent_name`; shell calls take the session the shell names (Claude Code, Pi, Codex, Qwen Code, DSH); `--session`; errors `session_ambiguous`, `session_mismatch` | agent | Scripting and connection | automatic; `--session` | none | inbox.txt:70, 543 |
| Connection per host: install lines for ~30 hosts (Claude Code, Claude app, Codex, Cursor, VS Code, Windsurf/Devin, Gemini CLI, Antigravity, Qwen, Goose, Amp, Cline, Pi, OpenCode, DSH, OpenClaw, Hermes, Zed, Kiro, Grok Build, Muse, JetBrains, other) | person, agent | Scripting and connection | per-host commands | per host | inbox.txt:78-95, 454-480 |
| `inbox connection --host <h> [--plugin-version] [--no-wake]`: JSON-lines protocol (ready, call, open, state, words, delivered, failed, close; events deliver, switch, notify) for plugins in other languages | plugin author | Scripting and connection | stdin/stdout | hosts pi, opencode, dsh, cline, openclaw, hermes, amp | inbox-cmd-connection.txt:1-40; inbox.txt:623-625 |
| Start, open, status, stop, restart the Inbox: `inbox`, `--background`, `--no-open`, `--open [<thread>]`, `--no-connect`, `--tailscale`, `status [--json]` (exit 0/1/2), `stop`, `restart` | person (agent only `--open` and `status`) | Scripting and connection | CLI; `/plannotator-inbox` | none | inbox.txt:545-608, 675 |
| Reach the Inbox over Tailscale (`--tailscale`, setting, `inboxTailscale`) or Cloudflare Access (`cloudflare-access setup\|teardown\|status`) | person | Scripting and connection | CLI/config | person's choice; agents never add it | inbox.txt:555, 583-591, 655-657, 673 |
| T3 Code: `t3 login\|logout --url`; replies arrive in T3 threads; diagnostics `t3 annotate\|review\|last\|list\|close\|status\|stop` | person | Scripting and connection | CLI | T3 Code | cmd-t3.txt:1-48; inbox.txt:90 |
| `/plannotator-inbox` slash command: runs `plannotator inbox --open` and prints the address (a skill and a mod command) | person | Scripting and connection | slash command | mod or skill | PLUG/hooks/mod/launch.ts:457-460; PLUG/hooks/mod/register.ts:1-60; ~/.claude/skills/plannotator-inbox/SKILL.md |
| Attachments: any regular file (Markdown, text, config, Mermaid, Graphviz, HTML open in viewers; images show below; videos play; code opens with line comments; PDFs download); folders and `.env` refused (one refused file refuses the send); each result attachment has a `kind` | both | Files and artifacts | send_message `attachments` | none | inbox.txt:112 |
| Video comments at a moment: `At 1:42 (102.4 s of 7:41)` plus the path of the paused frame | person writes, agent reads | Files and artifacts | comment on an attached video | none | inbox.txt:112 |
| Comments on images and code lines come back in the reply | both | Files and artifacts | window | none | inbox.txt:112 |
| Images in body: png, jpeg, gif, webp, svg, avif, bmp, ico up to 10 MB and 50 MP; not shown: dotenv names, hidden folders of home or `/`, web images; result lists `images_not_shown`, `media_not_shown`, `attached_images_not_in_body` | agent | Files and artifacts | `![alt](path)` / `<img src>` in body | none | inbox.txt:118, 121, 126 |
| Sound and video written like pictures play in place | agent | Files and artifacts | `![alt](file.mp4)` in body | none | inbox.txt:118 |
| `key`: the files of this thread the person should see first (whole list each time); `archive`: earlier working files leave the person's view | agent | Files and artifacts | send_message `key`, `archive` (described in the tool schema; the help line only names the arguments) | none | inbox.txt:103; `mcp__plannotator__plannotator_inbox` schema |
| Re-sending a file from the same path replaces the older one; the Inbox keeps the version sent and shows the file as it is now ("Changed since ... sent it") | both | Files and artifacts | send again | none | tool schema `key`; ba.txt:93-97 (example) |
| Files CLI: list, read (`--sent`), save (`--to <folder>`), attach | agent | Files and artifacts | `plannotator inbox files ...` | none | inbox-files.txt:1-28 |
| Artifacts CLI: list, pin, unpin, key, archive, unarchive, trash, restore (903 artifacts listed here); no page of its own | person, agent | Files and artifacts | `plannotator inbox artifacts ...` | none | inbox.txt:22; probe-inbox_artifacts_list_--help.txt (copy of inbox.txt); the list call was run first-hand |
| Storage: `inbox storage show` (size per project); person deletes threads or projects in Settings → Storage; `uninstall` keeps data, `--purge` deletes | person | Files and artifacts | `plannotator inbox storage show`; `plannotator uninstall` | none | inbox.txt:23, 677-683 |
| `plannotator data-dir` prints the data folder (plans, history, drafts, config.json, hooks/) | both | Files and artifacts | CLI | none | plannotator.txt:25; SK:235 |
| `plannotator diagram new <name\|path.diagram.json>` and `diagram render <in> -o <out.svg>` (editable structured diagram; open with annotate) | both | Other tools | CLI; skill `diagram` | none | cmd-diagram.txt:1-6; ~/.claude/skills/diagram/SKILL.md |
| `setup-goal <interview\|facts> <bundle.json\|->`: goal-setup interview or facts-acceptance UI for /goal workflows | both | Other tools | CLI; skill `plannotator-setup-goal` | none | cmd-setup-goal.txt:1-8; SK:234 |
| Guide export (portable HTML) and share (end-to-end encrypted link; `--public`, `--ttl`; `unshare --token`) | person | Other tools | `plannotator guide export\|share\|unshare` | share refused when `PLANNOTATOR_SHARE=disabled`: so share is OFF here | cmd-guide.txt:11-44; SK:151-169 |
| `feedback --stdin`: send feedback to the maintainers (only with the person's yes; message, category, contact, version, OS name only) | person approves, agent runs | Other tools | CLI | none | cmd-feedback.txt:1-36 |
| `improve-context`: PreToolUse hook on `EnterPlanMode`; emits additionalContext (PFM reminder and/or compound improvement) or nothing | agent host | Other tools | hook; not run by hand | enabled only when its options are on | cmd-improve-context.txt:1-7; PLUG/hooks/hooks.json |
| `update [--check\|--candidate [<tag>]\|--release\|--restore [<backup>]]` | person | Other tools | CLI (not run here) | `PLANNOTATOR_UPDATE_CHECK=0` here | cmd-update.txt:1-34 |
| `uninstall [--purge] [--yes] [--dry-run]` | person | Other tools | CLI (not run here) | none | plannotator.txt:36; SK:239 |
| Skill `plannotator-compound`: analyse the plan archive for denial patterns and write an HTML dashboard | person | Other tools | slash `/plannotator-compound` (`disable-model-invocation`) | none | ~/.claude/skills/plannotator-compound/SKILL.md:1-10 |
| Skill `plannotator-visual-explainer`: self-contained HTML visualisations with Plannotator theming | person | Other tools | slash `/plannotator-visual-explainer` | none | ~/.claude/skills/plannotator-visual-explainer/SKILL.md:1-12 |
| Claude Code plugin slash commands: `/plannotator-review`, `/plannotator-annotate`, `/plannotator-last` (skills; the mod answers them itself and registers a name only where no skill holds it) and `/plannotator-inbox` | person | Other tools | slash commands | mod 2.1.287+ | PLUG/README.md:135-143; PLUG/hooks/mod/launch.ts:432-460 |
| `plannotator` agent tool (actions annotate, review, last, list, close; fields gate, options.base, options.markdown, tailscale, session, target) | agent | Other tools | tool `mcp__plannotator__plannotator` | `agentTool` / `PLANNOTATOR_AGENT_TOOL`; on here | tool schema in this session; PLUG/hooks/mod/register.ts:37-44 |
| Shell take-over: a main-loop Bash call of `plannotator annotate\|review\|last` is answered by the tool path instead of running | agent host | Other tools | automatic | mod on | PLUG/hooks/mod/register.ts:44-50 |
| Config keys (names only, `~/.plannotator/config.json`): updateCheck, autoUpdate, share, jina, reviewAnalysis.semanticDiff, reviewAnalysis.callFlow, diffOptions.* (diffStyle, overflow, diffIndicators, showLineNumbers, showDiffBackground, lineBgIntensity, lineDiffType, expandUnchanged), theme.dark/mode/light, inboxRows*, inboxBoard, inboxCapabilityFlips (board, steps, grid, scheduled_threads, code_review, bro, thread_pane, float_drafts), inboxSteps, inboxNotifications.*, favicon, inboxTailscale, experimental.grid/threadPane/coordinator, inboxSidebar.top/bottom/hidden, inboxTextSize, displayOptions.showGrid, inboxScheduledThreads, inboxCodeReview, inboxBro, inboxAgentStatus, usageMetrics, inboxFloatDrafts, inboxShowArchived.*, inboxSound.*, prompts.inbox.rules, inboxWritingStyle, inboxLaunch.enabled, inboxListStart | person | Person's rules and settings | edit file or window Settings | per key | `~/.plannotator/config.json` (keys only, read first-hand) |

Notes on rows I could not settle: `inbox later ...`, `inbox messages move`, chapter_diagrams, canvas, grid, scheduled_threads, bro, super, assistant are named but no help page I read says what they do.

---

## B. Asks that make the person act

All five are Inbox-only blocks. Rule shared by all: "In a viewer that does not know these blocks, each still reads as its title, its why and its command in a code block." (inbox.txt:440).

### `:::action` (inbox.txt:394-410)

- When: "only for a true blocker: something the person must go and do outside this conversation before you can go on, that you cannot do yourself (approve a deploy, sign in, touch a security key, click something in another app, merge a pull request you cannot merge)." (inbox.txt:396)
- Syntax: "the first line is what to do, as an order; then why, in a line or two, then any commands. Each command the person must run goes in the why in its own fenced code block, one block per command in the order to run them, so each gets a copy button." Optional lines: `Where: <url or place>` (a URL becomes an Open button), `Stopped:`, `Holds up:`, `Watching: <what you watch>` (inbox.txt:396). The full list of recognised lines: "every other line that is not `Where:`, `Run:`, `Stopped:`, `Holds up:`, `Watching:` or `Replaces:` is the why" (inbox.txt:410). Example at inbox.txt:399-408.
- What the person sees: a card; "counts like an open question in the person's list (`Stopped:` puts the thread under 'Stopped on you')"; key starts with `a-` (inbox.txt:410). They mark it Done, Can't do it (with a reason) or Skip (inbox.txt:397).
- What comes back: with their next reply, first line "Did 1 action item." / "Skipped 1 action item." (or joined: "Answered 1 question, did 1 action item."), then a section `## Action items you asked for` with `### A1. <what to do>` and `Done, 3:12 PM.` or `Skipped by the person, 3:12 PM.` (plus `Note: ...`) or `Can't do it: <their reason>`; one you marked done yourself reads `You saw it done, 3:14 PM.`; a last `Still open: ...` line (inbox.txt:236). Until they send, read_thread says it is in their reply draft (inbox.txt:236).
- Limits: "Never use it for a decision or a question, for anything you can do yourself, or as a checklist or a status update: one block per real blocker, and most messages need none." (inbox.txt:397; also 51). Skipped means do not ask again unless they bring it up (inbox.txt:236, 397).
- Agent side: send result returns `actions` (key and what to do) (inbox.txt:126). `done` on a later send, or `plannotator inbox questions done <id> [<note>]`, marks one you saw done: "Never mark done what you did not see happen." (inbox.txt:110; probe-inbox_questions_list_--help.txt:18-20). `Replaces:` re-asks one (inbox.txt:234).

### `:::run` (inbox.txt:418, 421-440)

- Syntax: "First line: what it does, short. Then one line of why. Optional `Folder: <path>` (relative to the project; default the project folder). Optional `Uses: NAME, OTHER`: saved secrets the program reads from its environment itself. Then the command in one fenced code block, exactly as it should run, in POSIX shell syntax (on Windows it runs in Git Bash when Git for Windows is there, else in PowerShell): one command or a short script per block, one block per command."
- Person sees: a card "in the window and on the person's phone" with a Run button (inbox.txt:418, 440).
- Runs: "on their computer in that folder with their login shell's environment" (inbox.txt:418).
- Comes back: "you get the exit code and the last lines of output in a reply"; the reply "starts with 'Command you asked the person to run'" (inbox.txt:418, 440).
- Limits: "What it starts in the background (`&`, `nohup`) is stopped when it ends, so a run cannot leave a server going (on Windows, a background process can outlive it). A command that asks for typing (a password, a sign-in, y/n) cannot be answered there: give it as a plain fenced code block for their own terminal, and a `:::run` that checks it worked if you need to know. Use a plain fenced code block too for a command you only show or can run yourself." (inbox.txt:418)

### `:::secret` (inbox.txt:419, 433-437)

- Syntax: "first line its name, env-var style (PAYMENTS_TEST_KEY; not a name programs read to start, like PATH, HOME, NODE_OPTIONS, LD_* or GIT_*, which the person cannot save); then why, in one line; optional `Where: <url or place>` for where to find it. Put it before the `:::run` that uses it, in the same message or an earlier one; a run card that uses a name not saved yet shows the field too."
- Person sees: a field on the card; "The card itself tells the person where it is stored" (inbox.txt:419); the help names "the Keychain or its like".
- Comes back: "a reply naming it, never the value" (inbox.txt:419, 440: "after a save, it names the secret only").
- Safety: "When a command needs a secret ..., never ask for it in chat, in a :::question or in a file." "A `:::run` gets a saved secret only when it names it: `$PAYMENTS_TEST_KEY` in the command, or `Uses: PAYMENTS_TEST_KEY` for a program that reads it itself; no other run gets it. Never print a secret, write it to a file, or put it in a command's text." (inbox.txt:419)

### `approval` (inbox.txt:113, 444-452)

- Syntax: send_message field `approval` naming one file that is in `attachments` ("A path not in `attachments` is added to it; a refused path refuses the send"); example JSON at inbox.txt:448-450.
- When: "Only when the person asked to approve a file before you go on ... Never add it on your own." (inbox.txt:113, 446)
- Person sees: "Approve and Send Feedback on it" (inbox.txt:113). "The thread waits on the person like an open question." (inbox.txt:452)
- Comes back: a reply reading "I approved spec.md." or "I reviewed spec.md and I am asking for changes", with their comments (inbox.txt:452).
- Limits: "After a change, send the new version with `approval` again: an earlier approval does not cover it. One file per message." (inbox.txt:452). The help for sign-off of a document or diff before going on also points to plan review, `plannotator annotate --gate`, `plannotator review` (inbox.txt:52).

### `:::plan` (inbox.txt:412-414; plan.txt:1-5)

- Syntax: first line the plan in one sentence; optional `Goal: <what done looks like>` and `Not doing: <what you leave out>`; `Decision: <topic>` blocks (a recap of key decisions already made; indented `- [x] <what you decided> — <note>`, `- [ ] <a choice you turned down> — <trade-off>`, `Why:`, `Cost:`; "only the critical ones, never open questions, at most 7"); `1. <step>` lines, title under 80 characters (they become checklist lines), indented detail lines (markdown, fenced mermaid or html), indented `Needs you: <what>`; unindented `### <phase>` lines to group; `Full plan: <attached file name>`; close with `:::`.
- Person sees: a plan card. "The person presses Start (its steps become this thread's checklist), may switch a decision to a choice you turned down, or sends it back with comments." (inbox.txt:414)
- Comes back: the verdict. The Plans CLI shows states `open, started, sent_back, superseded` and "the person's verdict" (inbox-plans.txt:4, 13). The exact reply wording is NOT in the help I read: not settled.
- Limits: "Only the person starts a plan or sends it back: no command does." (inbox-plans.txt:11)

---

## C. Three ways an agent reaches the Inbox

Ways: (1) tool = `plannotator_inbox` as this Claude Code session has it; (2) call = `plannotator inbox call <action>`; (3) noun = noun commands. MCP stdio is shown as a fourth column because it was the first-hand ground truth for what the Inbox offers (`probe-mcp-tools-list.jsonl`).

| Action | (1) tool in this session | (2) `inbox call` | (3) noun commands | MCP stdio here |
|---|---|---|---|---|
| send_message | yes (enum) | yes (inbox.txt:540) | pieces only: `questions ask/replace/withdraw/done`, `agents message/start`, `subagents message`, `threads combine/tidy` (asks an agent), `ghost` | yes |
| read_thread | yes | yes | `threads show/list`, `questions list/show`, `plans show` (no full equivalent of the window and cursor) | yes |
| search | yes | yes | `threads list --text` (similar, inferred) | yes |
| resolve_message | yes | yes | `threads archive/unarchive` (no `moved_to`) | yes |
| snooze_thread | NO (not in enum) | yes | `threads snooze/unsnooze` | yes |
| rename_thread | NO | yes | `threads rename` | yes |
| add_rule | NO | yes | `rules add/change/remove/restore/list` | yes |
| thread_pulls (incl. `ship`) | NO; only `pulls` field on send_message | yes | `pulls list/add/remove` (no `ship`) | yes |
| submit_guide | yes | yes | none (CLI `guide import` is a different thing) | yes |
| get_guide_brief | yes | yes | none | yes |
| steps | NO action; `steps` field on send_message | listed in inbox.txt:540, NOT listed in inbox-call.txt:5 | `plannotator inbox steps <thread> --json` | yes (own tool) |
| card | NO (Board off) | yes (returns `board_off` while off; inbox.txt:540, inbox-call.txt:9-10) | `plannotator card ...`, `inbox cards list/show/edit` | not listed (Board off) |
| routine | no | not in the `inbox call` list | `plannotator routine ...`; MCP "routine tool" when on (probe-routine_--help.txt:22-23) | not listed (routines off) |
| wait_for_reply | not in enum; the tool description says "do not call wait_for_reply" | no | no | not listed |
| inbox_help | no | no | `plannotator inbox --help [topic]` | yes (own tool) |

Only in the noun commands (no tool, no `call`): projects, tags, plans (read), agents, subagents, files, artifacts, cards edit, initiatives, routines list/stop/restore, rules list/restore, settings, rows, capability, decided, storage, cloud-agents, machines, phones, pulls overview/show/files/risk/branches/branch-diff, `questions list/show`, `later`, `link`, `unlink`, `export-decisions`, `ghost`, `icon set`, `--notes`, `status/stop/restart`.

Only in one tool way: `inbox_help` (MCP only); `wait_for_reply` (named in the plugin's action list and text, not in the help or the live MCP list).

What decides the list of a session's tool (sources):

- The host decides once at start; the tool is registered only if the person turned the Inbox on for this machine by then, Claude Code included; "So the tool appears in sessions started after that, never in one already running." (inbox.txt:482)
- The per-host switch: on by default in Claude Code and Oh My Pi, off by default in Pi, OpenCode, DSH, Cline, OpenClaw, Hermes, Amp; `PLANNOTATOR_INBOX_TOOL=1|0` everywhere, config `inboxTool`; "the environment variable wins" (inbox.txt:482; here `inbox-tool` setting shows all hosts true and env true: probe-settings-show.txt).
- Capabilities: "Turned on, an action it serves reaches agents in their next session (a session's tools are listed once, at its start); from a shell it works now" (inbox.txt:530). First-hand: with board off and routines off the MCP list has no `card` and no routine tool; with checklist on it has `steps` (probe-mcp-tools-list.jsonl). The causal link is stated for capabilities in inbox.txt:530 and is inferred for each single tool.
- The plugin keeps its own allow-list: "The Inbox MCP tools the agent tool may carry, in the order it lists them. Only those the running Inbox offers become actions" (PLUG/hooks/mod/inbox-contract.ts:12-27): send_message, read_thread, search, wait_for_reply, resolve_message, submit_guide, get_guide_brief, card. This explains why snooze_thread, rename_thread, add_rule, thread_pulls and steps are not actions of this session's tool although the Inbox offers them (inferred: the installed plugin is 0.28.32, the binary 0.29.49). The list the plugin ships for a first session before the Inbox ever ran is generated (PLUG/hooks/mod/inbox-default-tools.ts:1-6).
- The tool is deferred: "may need loading through tool search first" (inbox.txt:66).
- Fields `project_path`, `agent_session`, `agent_host`, `agent_name` are filled; only `project_path` may be set (inbox.txt:70; PLUG/hooks/mod/inbox-contract.ts:30-45).

---

## D. What the contract promises

Refusals and errors:

- "A refusal comes back as an error whose text starts with a code, `<code>: <message>`." (inbox.txt:99)
- Named codes in the guide: `validation_error` (subject with line break or leaked tool-call text; a message id in `thread`; bad `moved_to`; steps over limits) (inbox.txt:106, 107, 154, 200); `invalid_supersedes` (inbox.txt:109, 281); `invalid_done` (inbox.txt:110); `invalid_guide` (inbox.txt:191); `thread_name_taken`, `invalid_thread_name` inside `naming_refused` (inbox.txt:108, 167); `thread_resolved` (inbox.txt:154); `machine_needs_update` (inbox.txt:161); `session_ambiguous`, `session_mismatch` (inbox.txt:543); `board_off` (card.txt:23); `routines_off`, `routine_not_approved` (probe-routine_--help.txt:21, 38); `coordinator_off` (inbox-machines.txt:1); `person_only` (inbox-settings.txt:17); `thread_not_found` (probe-run-subagents_list_x.txt). The list is not claimed to be complete.
- A send with one refused file is refused whole: "one refused file refuses the whole send" (inbox.txt:112); an unknown id in `supersedes` or `done` "refuses the whole send" (inbox.txt:109-110).
- Result fields: send_message returns `message_id`, `thread_id`, `new_thread`, `cursor`, `url`, `actions`, `attached_images_not_in_body`; `superseded`, `done`, `named_thread`, `images_not_shown`, `media_not_shown` (inbox.txt:108-110, 121, 126). "treat a kind you do not know as `file`" (inbox.txt:112).

Exit codes:

- `inbox call`: "stdout is the result as one JSON value ... On failure stdout is empty, stderr says `<code>: <message>`, and the exit code is 1 (refused, or no Inbox) or 2 (bad usage: an unknown action, bad JSON). Test the exit code before you use the output." (inbox.txt:541; inbox-call.txt:18-20)
- Noun pages: "Exit 0 done, 1 refused or no Inbox, 2 bad usage; on failure stdout is empty and stderr says '<code>: <message>'." (inbox-agents.txt:54, inbox-cards.txt:23, inbox-files.txt:28, inbox-phones.txt:12, inbox-plans.txt:17, inbox-projects.txt:52, pr.txt:45, inbox-rules.txt:30, inbox-settings.txt:27, inbox-tags.txt:26, inbox-threads.txt:80, inbox-subagents.txt:23, probe-inbox_questions_list_--help.txt:41)
- `inbox status`: "Exit 0 running, 1 not running, 2 not answering." (inbox.txt:597). `inbox stop`: "Exit 0 when none runs afterwards." (inbox.txt:602). `inbox capability`, `inbox steps`: exit 0/1/2 (inbox-cmd-capability.txt:11, inbox-cmd-steps.txt:12). `routine`: exit 0/1/2 (probe-routine_--help.txt:41). `theme`: 0 done, 1 refused, 2 bad usage (cmd-theme.txt:89). `feedback`: 0 sent, 1 not sent, 2 usage (cmd-feedback.txt:36). `update`: 0, 1, 2, 130 (cmd-update.txt:34). `guide`: 0, 1, 2 (cmd-guide.txt:44). Strict annotate: 0 approved, 1 not approved, 2 gate failed, 128+n signal (SK:113-120). Without strict flags "startup failures exit 1 and the exit code carries no decision" (SK:122).
- Observed first-hand: `plannotator inbox cards list` with Board off exits 1 with `board_off: ...` on the output; `plannotator initiative --help` exits 1 "Unknown command".

Idempotency:

- `idempotency_key`: "Sending again with the same key returns the first message instead of posting twice; the same key with another body, thread, `reply_to`, `supersedes`, `done` or `answered_in_reply` is refused." (inbox.txt:116)
- "Pass an `idempotency_key` on each `send_message` and `card` create ... Only those two take one; moving a card again changes nothing." (inbox.txt:542)
- `--key <any string>` makes a rerun send once on `agents start/message`, `subagents message`, `questions ask/replace/withdraw` (inbox-agents.txt:42, inbox-subagents.txt:15, probe-inbox_questions_list_--help.txt:29). `questions ask|replace|withdraw|done` and agent stop/start "have no undo" (same files).
- Tools that change state print their undo: "Each change prints the command that undoes it." (inbox.txt:507; inbox-projects.txt:44; inbox-rules.txt:23; inbox-settings.txt:19). Json shape of a change: `{ "ok": true, ..., "undo": "<command>"|null, "by": ... }`, or `{ "waiting_for": "<computer>", ... }`, "one that changes nothing, `"changed": false`", an error `{ "error": { code, message } }` (inbox-projects.txt:46-47 and the same lines of the other noun pages).

`--json` shapes (stated per page):

- agents: `{ agents, total, counts, next }`, agent object fields (inbox-agents.txt:44-49); cards: `{ cards, total }` (inbox-cards.txt:16); files (inbox-files.txt:20-21); projects (inbox-projects.txt:45); plans (inbox-plans.txt:12-13); pulls (pr.txt:36-38); questions (probe-inbox_questions_list_--help.txt:30-34); rules (inbox-rules.txt:24); settings (inbox-settings.txt:20-21); subagents (inbox-subagents.txt:16-18); tags (inbox-tags.txt:19); threads (inbox-threads.txt:73); phones (inbox-phones.txt:8); `review --json`: `{ "decision": "approved"|"annotated"|"dismissed", "message": string }`, "Identify the outcome by decision, not message text" (cmd-review.txt:46-51); `guide share --json`: `{ id, url, deleteToken, expiresAt? }` (cmd-guide.txt:38); `read_thread` structured keys (inbox.txt:139); `inbox status --json` (inbox.txt:598); `sessions --json` (cmd-sessions.txt:9). Times: "in text, this computer's own clock with the day and zone; in --json, UTC." (inbox-agents.txt:51 and others).

Stability and versions:

- No sentence in the help promises a stable API, a deprecation policy or a version number for the block syntax. The nearest are: "an Inbox without this shows them as text" (ba.txt:13); "treat a kind you do not know as `file`" (inbox.txt:112); "An older binary simply has no such action" (PLUG/hooks/mod/inbox-contract.ts:13-16); "One too old answers `machine_needs_update`" (inbox.txt:161); "Won't go until Plannotator on <computer> is updated (it has <version>); run this again then" (inbox-agents.txt:52-53 and the same line on the other pages); "Unknown inbox option: --open means their Plannotator is older" (~/.claude/skills/plannotator-inbox/SKILL.md); Claude Code "needs Claude Code 2.1.287 or later" (inbox.txt:82); the printed help changes with the version and the capabilities (the card section is "shown while the Board is on", card.txt:24, inbox-cards.txt line 1 of the page).
- Blocks and lines that older viewers ignore: "each still reads as its title, its why and its command in a code block" (inbox.txt:440); Before/After "never change the question's key, and an Inbox without this shows them as text" (ba.txt:13); decision lines "each is read once, is never context, and does not change the question's key" (inbox.txt:316); `Replaces:` "is never read as the question, wherever it sits in the block" (inbox.txt:281).
- Key stability: a question's key is `q-<hash>` (example `q-4f7db09f`); `ref` is `<id>@<revision>`, the name for withdrawing a question after the person picked it (probe-inbox_questions_list_--help.txt:31-33).
- Data and sessions: "A connection takes effect in the next session, never in the one already running." (inbox.txt:95); capability changes reach agents in the next session (inbox.txt:530); the Inbox "binds 127.0.0.1" and tools answer only on this computer (inbox.txt:34, 673); the HTTP port "can change when the Inbox restarts" (inbox.txt:68); "After a restart, connected sessions reconnect by themselves within seconds, and replies wait in the Inbox meanwhile." (inbox.txt:675); the person's rules, settings and any hidden switch "are the person's" and `set` refuses them (inbox-settings.txt:15-17).
- Reply wake: Codex, Qwen, T3 and Antigravity "get a wake once"; otherwise "a thread the person wrote in for you reads `unread`" (inbox.txt:224).
- Limits stated: steps at most 12, 80 chars (inbox.txt:200); prompt cut at 300 characters in read_thread header, bodies over 16.0 KB cut (inbox.txt:134-135); search at most 50 (inbox.txt:146); attachments text over 16 MB offered as download (inbox.txt:112); images 10 MB and 50 MP (inbox.txt:121); thread name 1-120 chars (inbox.txt:167, 210); feedback message at most 4000 chars (cmd-feedback.txt:30); `html` block shows 480 px then Show more (inbox.txt:122); a skill body or tool description under 2,048 chars is a plugin limit (PLUG/hooks/mod/inbox-contract.ts:144-147).

---

## E. Likely unknown to a plugin author

Each: one line, source.

1. `:::run` and `:::secret`: the person runs a command on their own computer with one click and the agent gets exit code and output back; secrets never pass through the agent (inbox.txt:418-419).
2. `Stopped:` / `Holds up:` lines put a thread into the person's "Stopped on you" and "Holding up work" lists (inbox.txt:279-280).
3. `Replaces:` and `supersedes` withdraw your own earlier questions so cards close; a question the person already picked is refused unless named `@<n>` (inbox.txt:109, 281).
4. `Decided:` lines are kept and listed by the Inbox (`inbox decided list`) (inbox.txt:271; probe-run-decided_list.txt).
5. Picture choices in a question (`- [ ] A · Label — ![alt](path) text`): the person clicks a picture, the label comes back (inbox.txt:324).
6. Before/After cards with red/green word marks, several places, per-choice versions, GIF clips (ba.txt:5-14, 123-157, 176-189).
7. `Prototype:` per choice (attached HTML, https, or a running localhost app), with "Try prototype" and per-option comments; the send is refused if the localhost app does not answer (inbox.txt:371).
8. `Pros:` / `Cons:` trade-off table and a scenario table after `Why:` (inbox.txt:370; q.txt:65).
9. `Goal:`, `Assumes:`, `Reversible: no`, `Stakes:`, `Details:` lines on a question (inbox.txt:318-323).
10. Fenced `html` block draws a live sandboxed page in the message; `mermaid` and `dot` draw diagrams; `svg` an image (inbox.txt:122).
11. Video attachments with comments at a moment of the video, returned with time and the path of the paused frame (inbox.txt:112).
12. `:::plan` card with a Start button that turns steps into the thread's checklist, plus `Decision:` recaps (inbox.txt:414).
13. `approval` on an attached file gives Approve and Send Feedback for that file (inbox.txt:113, 444-452).
14. Thread checklist (`steps`) the person sees, and a wake line "Your checklist here: 3 of 6 done" (inbox.txt:195-203).
15. `pulls` / `thread_pulls` with a `ship` log and "Ship it" threads; PR state shown on the row (inbox.txt:114, 175-181).
16. `moved_to` on resolve_message to gather questions from several threads into one (inbox.txt:154).
17. The person can @-tag agents, hand a thread to another session, Re-ask, set aside, react with an emoji; each arrives as its own kind of wake text (inbox.txt:226-235).
18. The person can start a new thread with your session from the window (inbox.txt:218).
19. `answered_in_reply` records an answer given in words so the card shows the person's words (inbox.txt:111).
20. `plannotator inbox call` runs every action from a script, one JSON out, with exit codes; `--session` rules for a Tidy (inbox.txt:532-543).
21. Noun commands that act on the person's window: rows, settings (agent-changeable subset), capability switches, themes, tags, project icons, thread combine and tidy (inbox.txt:516-530; inbox-settings.txt:13-17).
22. Agents sidebar: an agent can start, stop, message other agents through the Inbox; `ghost` side thread between agents of a thread (inbox-agents.txt:1-21; probe-inbox_ghost_--help.txt).
23. `inbox export-decisions --pr` writes a thread's decisions on its pull request and updates in place (inbox.txt:564, 620-622).
24. The Pull requests page has a risk order and a docket view; agents may read it (`pulls risk`, `overview --view docket`) (pr.txt:12-23).
25. Routines: scheduled agent runs that report in their own thread; created off unless started with `/create-routine` (probe-routine_--help.txt:11-27).
26. The help changes with capabilities: the card section is hidden while the Board is off, so a saved copy of the help is incomplete (card.txt:24, inbox-cards.txt:1).
27. Seven nouns listed in the guide print no page of their own (artifacts, cloud-agents, decided, initiatives, messages, routines, storage): `--help` prints the whole guide again; only `list`/`show` calls reveal them (help/*.txt of exactly 97,368 bytes; probe-inbox_artifacts_list_--help.txt).
28. `inbox_help` exists as an MCP tool, not as an action of the Claude tool (probe-mcp-tools-list.jsonl).
29. Plugin allow-list of tool actions lags the Inbox: this session's tool lacks snooze, rename, add_rule, thread_pulls, steps although MCP has them (PLUG/hooks/mod/inbox-contract.ts:18-27; probe-mcp-tools-list.jsonl) (inferred cause).
30. Guided review `walkthrough: true` (code as it is, no diff, no verdict) next to `review: true` (verdict) (inbox.txt:192-193).
31. Hidden switches exist beyond the nine capabilities: grid, thread_pane, coordinator, super, assistant, cloud_agents, scheduled_threads, bro (probe-settings-show.txt experimental; config key names).
32. Hooks the plugin installs: ExitPlanMode permission request (plan review), EnterPlanMode `improve-context`, SessionStart `compact` reprints the Inbox reminder (PLUG/hooks/hooks.json).
33. Mod hooks on Claude Code engine events: session.start, prompt.context, session.end, command.run, tool.call, classic.PermissionRequest, prompt.submit, turn.start, turn.step, turn.complete (PLUG/hooks/mod/register.ts:500-740; their detail is inferred from comments).
34. A Bash call of `plannotator annotate|review|last` is answered by the tool path instead of running (shell take-over) (PLUG/hooks/mod/register.ts:44-50).
35. `plannotator annotate --require-approval --result-file` gives scripts an exit-code approval gate (cmd-annotate.txt:21-25; SK:104-122).
36. Strict reading of `review --json`: classify by `decision`, never by `message` text (cmd-review.txt:46-51).
37. `PLANNOTATOR_SHARE=disabled` and `PLANNOTATOR_AI=disabled` are set in this person's Claude settings: guide sharing and Ask AI are off for them (`~/.claude/settings.json`; cmd-guide.txt:41-42; SK:250-251).
38. The installed plugin (0.28.32) is one minor behind the binary (0.29.49) (`installed_plugins.json`; version.txt).
39. `plannotator inbox --help` is 97 KB; the noun pages and three topic pages are the short way in (`inbox --help questions|plan|before-after`) (inbox.txt:685-691).
40. Names only, meaning unread: `later`, `messages move`, chapter_diagrams, canvas, float_drafts effects beyond one line.

---

## F. Contradictions and gaps found in the help

1. `inbox call` actions: `inbox.txt:540` lists `steps` (twelve actions); `inbox-call.txt:5` omits `steps` (eleven). First-hand run of `inbox call` was not made (it can post).
2. `inbox.txt:11` lists `questions list|show|ask|replace|withdraw|done`, but `plannotator inbox questions --help` prints the card-lines page (`q.txt`), not the verb page; the verb page appears only with `inbox questions list --help` (`probe-inbox_questions_list_--help.txt`).
3. `inbox.txt:22-26` lists artifacts, decided, cloud-agents, initiatives, routines, storage, messages with their verbs "each with its own page", but those `--help` calls return the whole 97 KB guide; no page exists (byte-identical copies).
4. `inbox.txt:396` names the optional lines of `:::action` as Where, Stopped, Holds up, Watching; `inbox.txt:410` also names `Run:` and `Replaces:`; the `Run:` line is never explained (the tool schema mentions `Run: <command>`), while 396 says commands go in fenced blocks.
5. `inbox.txt:50-51` and `:::action` rules say not to use a checklist; no contradiction, but `inbox.txt:56` and the user note "keep the checklist current" refer to `steps`, a different thing from an action list.
6. `inbox.txt:529` names nine "capabilities" switchable in Settings → Capabilities; `inbox settings show experimental` shows a different list of hidden switches (decision_mode, grid, swarm, thread_pane, coordinator, super, assistant, cloud_agents); `swarm` and `decision_mode` appear in both; `inbox settings list` marks `checklist`, `board`, `code-review`, `floating-drafts`, `decision-mode` as capability keys but `routines`, `canvas`, `chapter_diagrams`, `swarm` only under `capabilities: not set`.
7. The Claude tool description in this session tells the agent "do not call wait_for_reply", an action that is neither in its enum, nor in the help, nor in the live MCP list.
8. `inbox.txt:540` lists `card` as an `inbox call` action while `inbox.txt` as printed has no card section (hidden while Board is off, `card.txt:24`).
9. `inbox.txt:99` says "no tool answers a question, approves or sends anything for the person", while `inbox agents start|message`, `subagents message` and `ghost` let an agent write to other agents and `threads combine/tidy` ask agents on the person's behalf (the help adds: "The note it gets says you asked, not the person", inbox-threads.txt:52).

---

## G. Sources not read or not complete

- No own help page: `inbox artifacts`, `cloud-agents`, `decided`, `initiatives`, `routines`, `storage`, `messages`, `status`, `mcp` (all byte-identical copies of `inbox.txt`, skipped as told); `inbox machines --help` printed only `coordinator_off`.
- Hidden by gates in the printed help: the card section of `inbox --help` (Board off), the routine tool text (routines off); the help text for swarm, canvas, chapter_diagrams, float_drafts, decision_mode is not printed anywhere I could reach.
- Not run (state-changing or posting): `inbox call ...`, `card ...`, `routine ...` (only `--help`), `inbox --open`, `update`, `uninstall`, `guide share`. So exit codes and JSON shapes are as documented, not observed, except the ones noted as first-hand.
- Plugin source read: `hooks/hooks.json`, `README.md`, header and handler list of `hooks/mod/register.ts`, `launch.ts` command table, `inbox-contract.ts` action list, `inbox-default-tools.ts` head; the other ~12,000 lines of `hooks/mod/*.ts` (controller, turns, bridge, delivery, tool) were not read; their behaviour is not described here beyond the file headers. No `commands/` or `skills/` folder exists inside the plugin cache; the slash commands are skills installed by the install script into `~/.claude/skills` (PLUG/README.md:137).
- Only the first 12 lines of the skills `diagram`, `plannotator-compound`, `plannotator-setup-goal` and `plannotator-visual-explainer` were read.
