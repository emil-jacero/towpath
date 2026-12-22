# Does our send command hold the form of a question?

Measured on 2026-12-21 with `form2.py` (transcripts of the idea-to-code projects on this computer, duplicates dropped) and a count over the run logs. One-pick question cards only.

| Cards | Count | Lack at least one part | No pros or no cons | No stakes | No why |
|---|---|---|---|---|---|
| Typed by the agent, 12-08 to 12-18, with the skill's rules in force | 497 | 334 (67%) | 305 | 212 | 76 |
| Built by the send command from an item | 49 | 14 (29%) | 4 | 14 | 0 |

The parts are the ones the inbox skill asks for: pros, cons, a recommendation, a why and the stakes.

**What the command refuses** (tried with incomplete items, print mode, scratch folder): no background, no answers to the four tests, a test answered yes without its part, a recommendation that names no choice. **What it lets through:** no pros, no cons, no recommendation, no why, no stakes.

**What it refused in practice:** one item was found refused, for repeating the first line of an open question. None was found refused for its form.

## Limits

- The two groups are different runs on different days, and the command is three days old. The difference is a sign and no proof of the cause.
- Some typed cards explained a choice after a dash in its label in place of pros and cons. They count as lacking those parts.
- Some typed cards were first printed by the older tool and pasted, and not every typed card belonged to a run.
