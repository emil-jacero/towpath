# Anthropic's advice compared with my proposal

Written on 2026-12-21. I read the article you sent and eleven pages around it in full, and the parts that matter here of six more, among them the rules behind Anthropic's two audit commands. The links are at the end. I then checked their points against your own runs.

## The short answer

**Anthropic and your runs point the same way.** Most of what they call harmful is what cost you the most: checking again and again, review at every step, fixed steps, and fixed roles for sub-agents.

**Six of their points change my proposal.** The biggest: a rule that must never be broken should not be text at all. It should be something the computer enforces.

**Two of their experiences warn against choices made here:** starting over, and letting the agent write the question cards. I checked both. Neither has to change, but starting over needs a safety net.

## Where we agree

| What Anthropic found | What your runs show |
|---|---|
| Telling the agent to double-check raised cost 23% with no gain | One build slice has 19 steps and 9 checks; 4 of the steps change the product |
| A reviewer on every step raised cost 89% with no gain. They moved to one check of the finished work | 7 or 8 readers in each full round. The first round found 4 of 5 real behaviour faults |
| Forcing the agent to delegate raised cost 55%, and the work was often done twice | A one-row table change: 22 sub-agents, 11 commits |
| Fixed steps are worse than a goal, a reason and a clear "done". They cut over 80% of Claude Code's own instructions with no measurable loss | About 800 KB of skill text; my target was a 70% cut |
| Narrow tools become a ceiling. General ones (files, git, a database) work better | Twelve scripts only to write, read and send records |
| Later review rounds should look only at what changed, and small remarks need a cap. One of their changes went through more than fifty rounds | 63 of 103 later findings came from the fixes themselves |
| Let the agent report what is broken in its task or tools | The journal entry "Surprises" that I proposed |

One of their points is not your problem: shouting. They warn against MUST and NEVER in capitals. Your skills hold one such word.

## Six points that change my proposal

1. **Enforce the hard rules.** Anthropic's test is one question: *if the agent gets this wrong once, can you take it back?* If yes, leave it to the agent. If no, make it a blocked command or a check. Your plugin has eight automatic hooks today. All of them record things or carry notes over; none blocks anything. "Protect uncommitted work" is only a sentence that an agent can miss.

2. **Protect a few tests, not all.** I wanted to drop the test lock. Anthropic keeps one, but a small one: a handful of tests that describe "done" from the outside, which *you* read before the code is written. The agent cannot change those. All other tests are free. That is better than my version.

3. **Run the thing.** Their most important check is not reading but using the changed program like a person would. Your verify mostly reads: of 181 findings, 5 were about behaviour. Each project should have a short guide on how to start it and try a change.

4. **Give each rule its reason.** An agent that knows why can tell when a rule does not apply. Of 435 lines in your skills with "never", "always", "must" or "only", about 75 give a reason on the same line.

5. **Use the effort setting, not more text.** How hard the agent thinks is a setting. Your skills almost never mention it. Anthropic's advice: when work looks shallow, raise the effort before you add a rule.

6. **A brake on new rules.** Anthropic adds a rule only after the same problem shows up in at least two changes, and it removes rules regularly. Your plugin's settings file alone had 8 versions in 7 days. Without a brake, a new plugin will grow back to the old size.

**For your improvement system:** Anthropic first tried to learn from review comments, and that failed, because comments are opinions. What worked was outcomes: what had to be undone, what broke, what needed a second fix. So the record should also say what happened *after* the merge.

## Two warnings

### Starting over

An Anthropic engineer did this with a comparable tool, one that builds whole apps. In their words: "I cut the harness back radically and tried a few creative new ideas, but I wasn't able to replicate the performance of the original. It also became difficult to tell which pieces of the harness design were actually load-bearing." They went back and removed one part at a time.

There are good examples too. Anthropic replaced a special platform with plain git and a database for a very large proof, and used a third of the output tokens. But that run also had a newer model and a head start, so it proves less than it seems.

**My view: your choice still holds, with a safety net.**

- The old plugin stays installed until the new one has done real work.
- We replay a few finished changes with both, from the same starting point. The five real behaviour faults that verify once caught are a ready answer key: does the new, thin check catch them too?
- The new plugin starts almost empty. A rule gets in when a run shows that it is needed.

### Question cards written by the agent

Anthropic tried it: the agent wrote questions in a fixed text format, and a program read them. It worked "but not reliably", with extra sentences and dropped choices. That was with older models.

I checked yours. Your Inbox holds 1,894 cards, typed by an agent or built by a script, and Plannotator understood every one. (A card that it refused at sending would not show up in this count.) What goes wrong is different: agents leave out parts such as the reason or the drawbacks. That was 67% of the cards they typed, against 29% from the script. A short form guide is the right answer to that. **Your choice stands.**

## What Claude Code already does

A new plugin should not build these again.

| Job | Already in Claude Code | Limit |
|---|---|---|
| Look for bugs in a change | `/code-review` | Does not know your plan or your decisions |
| Block a dangerous command | Permission rules and hooks | A rule matches the text of a command, so another spelling can slip through |
| Keep going until something is true | `/goal` | You type it yourself |
| Watch a pull request and fix what fails | `/ship`, `/steward` | You type them yourself. In a public repo they do not commit your open changes |
| Keep notes between sessions | Automatic memory | One project's notes; this project already has 66, many about the old plugin |
| One session that starts others | Projects | Beta, with a waiting list |

## How far to trust the numbers

The percentages come from a small made-up test: 44 support tickets, with one planted mistake at a time. Anthropic itself calls the average "illustrative". It is not coding work, and they are talking about their own product. I trust the *direction*, because your runs show the same thing without them. I would not promise you 23% or 89%.

Their newest model also checks its own work more than the one before it. That makes extra checking rules more costly, not less.

## Sources

- [Unhobbling agent harnesses](https://claude.dev/blog/unhobbling-agent-harnesses/) (the article you sent)
- [The new rules of context engineering](https://claude.dev/blog/the-new-rules-of-context-engineering-for-claude-5-generation-models/)
- [Rethinking Claude Code best practices](https://claude.dev/blog/rethinking-claude-code-best-practices/)
- [How the Claude Code team thinks about verification](https://claude.dev/blog/how-the-claude-code-team-thinks-about-verification/)
- [How code review kept up](https://claude.dev/blog/our-prs-doubled-every-45-days/)
- [Seeing like an agent](https://claude.dev/blog/seeing-like-an-agent/) (the question cards)
- [Harness design for long-running apps](https://www.anthropic.com/engineering/harness-design-long-running-apps) (the failed radical cut)
- [Safely scaling multi-agent teams](https://claude.dev/blog/safely-scaling-multi-agent-teams-with-fable-5-2/) (the large proof)
- [When to fold sub-agents into the main loop](https://claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop)
- [Getting the most out of Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/)
- Prompting guides for [Opus 5](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5) and [Fable 5.2](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-fable-5-2)
- The audit rules: [prompt-audit](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/prompt-audit.md) and [harness-audit](https://github.com/anthropics/skills/blob/main/skills/claude-api/shared/harness-audit.md)
