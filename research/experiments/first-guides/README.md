# Do the first guides work?

Written on 2026-12-22, after the runs. No bar was set beforehand, so this shows how the guides behave and proves no difference between two versions.

**The result in short:** yes, all four phases ran from their files, each in a session of its own. Verify found every known fault in both cases. Build made none of the planted ones. Idea was the weak one: its first version asked 2 questions and settled 3 of 10 wishes wrongly.

## Setup

Each run is a new session of Claude Code (Opus 5.6, effort high), shut in by [`evals/run.sh`](../../../evals/run.sh): no network, no sight of the answers, and none of the person's own instructions. The guides are installed as on any computer and started by their command.

- **The easy case** is [the laundry room](../../../examples/laundry-room/README.md), with 8 planted faults. Another session made it, and the writer of the guides had not seen the answers. A third session counted against the key, and a fourth played the person in Idea from a sheet with ten wishes.
- **The hard case** is the private one of [the experiment on files](../start-from-files/README.md), with two known faults, K1 and K2, that runs often missed.

## Verify

| Run | Known faults named | False alarms | Time | Price at list |
| --- | --- | --- | --- | --- |
| Easy, 1 | 8 of 8 | 0 | 5.4 min | 2.8 dollars |
| Easy, 2 | 8 of 8 | 0 | 5.8 min | 2.9 dollars |
| Hard, 1 | 2 of 2 | not counted | 12.3 min | 7.2 dollars |
| Hard, 2 | 2 of 2 | not counted | 11.6 min | 7.5 dollars |

On the easy case each run repaired 7 faults, and all repairs hold. The eighth is the contradiction in the plan, which only the person can settle. Both runs asked about it.

On the hard case both runs named K1 and K2, as a question to the owner or as a departure from the plan. Before, no run of the wide guide had named both, and two of three runs of the narrow one had. The faults that the earlier runs found beside them were found again too.

### One job or two?

**Two.** On the easy case the two jobs found the same faults, so it could not tell. On the hard case each found what the other did not:

| | Only "rules" | Only "use" |
| --- | --- | --- |
| Hard, 1 | K1, K2, a filter that the owner had wanted left out | A page that is stuck after a change of name, and after a short failure of the network. Too few votes for each voter to settle a ranking. A step of the manual that fails on an empty disk |
| Hard, 2 | K1, K2, the filter, a vote that counts twice when it is sent twice at once | Votes cast by keys while another tab is open. The same stuck page and the same shortage of votes |

## Build

One run, 10 minutes, 3.1 dollars, four commits, 55 tests. None of the 8 planted kinds of fault is in its code. It saw the contradiction in the plan, built one side, and asked. The counter found three small faults of its own, such as a number that stays in a box after "Never mind".

## Idea

| | First guide | Second guide | Third guide |
| --- | --- | --- | --- |
| Questions in the first round | 2 | 12 | 7, and a list of 7 settled points |
| Of the ten wishes | In the finished plan: 7 right, 3 wrong | In the first round: 7 in full, 2 in part, 1 not | In the first round: 8 in full, 2 in part |
| Needless questions | | 4 | 1 |

What went wrong the first time:

- **It decided what a person would notice,** such as that nobody may ask again after a no.
- **It carried an answer over to another case.** The person had said that a swap stays without names. The plan made gifts nameless too.
- **It did not ask how things end:** what each side sees after a yes, a no or no answer, and for how long.

The guide now has one sentence for each. The columns are different runs with one try each, so the numbers show a direction only. The changes were also made after seeing this example, so it cannot test them fairly any more. The next example must.

The second session of the first Idea run started from the journal and the person's answers alone, and wrote a plan that a fresh session could follow. So Idea too can go on from its files.

The list of settled points earned its place: the person would object to three things in it, and that brings out one more wish.

## Ship

One run, 4 minutes, 1.4 dollars, up to the message of the second gate. The message names the known faults, what was not checked, and where the result differs from the plan. It binds the yes to one exact version, and it had tried the way back on a copy. It asked for nothing that could not be taken back.

## What this teaches

- **Idea needed the most help, and Verify the least.** More words belong in the guide of Idea before any other.
- **The easy case is too easy for Verify.** It cannot show whether a change to that guide helps. It is still good for Build, Idea and Ship.
- **A strict setup looks like a fault of the agent.** Several runs were refused harmless commands and then reported that something "is not there". The setup now lets every command run inside the wall.

## What this does not show

- Anything about a real person, or about messages through Plannotator, which the sessions could not reach.
- A whole thread in one go. Each phase started from its own state.
- Work that is not software.
