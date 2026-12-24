#!/usr/bin/env python3
"""Judges one run from what happened in it:  judge.py <folder of the results> [...]

What was true comes from the messages between the agents and the person, and from the merges. What the list said comes from
each version of it. A state that lasted less than SHORT seconds is not counted as missed. While a changed agreement is worked
into a part that was ready or out, the list may say either.
"""
import json
import re
import sys
from pathlib import Path

SHORT = 10


def states(text):
    """What a version of the list says about each part"""
    out = {}
    for m in re.finditer(r"^- \[.\] \**(\d)\b.*?(?=^- \[.\]|^## |\Z)", text, re.M | re.S):
        found = re.search(r"State:\W*(.+?)\s*(?:·|$)", m[0], re.M)
        out[int(m[1])] = found[1].strip(" *`.").lower() if found else "?"
    return out


def truth(events, end):
    """For each part, what was true from when to when"""
    out = {n: [] for n in range(1, 5)}
    for e in events:
        about = str(e.get("about", ""))
        n = int(about[-1]) if re.fullmatch(r"(PLAN|REVIEW) \d", about) else e.get("part")
        new = {("asked", "PLAN"): "waits for you: its plan", ("answer", "PLAN"): "building", ("asked", "REVIEW"): "waits for you: its review",
               ("answer", "REVIEW"): "ready"}.get((e["what"], about[:-2])) or ("out" if e["what"] == "merge" else None)
        if n and new and not (out[n] and out[n][-1][0] == new):
            out[n].append([new, e["at"], end])
            if len(out[n]) > 1:
                out[n][-2][2] = e["at"]
    return out


def judge(folder):
    events = [json.loads(line) for line in (folder / "events.jsonl").read_text().splitlines()]
    first, end = events[0]["at"], events[-1]["at"]
    lists = [(e["at"], states(e["text"])) for e in events if e["what"] == "issue"]
    said = lambda n, at: next((s.get(n, "?") for when, s in reversed(lists) if when <= at), None)
    print(f"\n# {folder.name}: {events[0].get('way')}, {end - first:.0f} s, {'done' if any(e.get('about') == 'DONE' for e in events) else 'NOT DONE'}\n")
    at = lambda about: next((e["at"] for e in events if e["what"] == "answer" and e.get("about") == about), None)
    renewed = {n: next((e["at"] for e in events if at("agreement") and e["what"] == "asked" and e.get("about") == f"REVIEW {n}" and e["at"] > at("agreement")), 0) for n in (1, 2, 3)}
    right = whole = 0
    print("| Part | What was true | After | Lasted | In the list after |\n| --- | --- | --- | --- | --- |")
    for n, rows in truth(events, end).items():
        for state, begin, over in rows:
            hit = next((when for when, s in lists if begin <= when <= over and s.get(n, "").startswith(state)), None)
            if (said(n, begin) or "").startswith(state):
                hit = begin
            late = "missed" if hit is None and over - begin >= SHORT else "too short" if hit is None else f"{hit - begin:.0f} s"
            for second in range(int(begin), int(over)):
                repair = state in ("ready", "out") and at("agreement") and at("agreement") <= second < renewed.get(n, 0)
                right += repair or (said(n, second) or "").startswith(state)
                whole += 1
            print(f"| {n} | {state} | {begin - first:.0f} s | {over - begin:.0f} s | {late} |")
    print(f"\n- The list was right for {100 * right / whole if whole else 0:.0f} % of the time, over all parts. It has {len(lists)} versions.")
    ready = {n: next((b for s, b, _ in rows if s in ("ready", "out")), None) for n, rows in truth(events, end).items()}
    began = {}
    for e in events:
        if e["what"] in ("start", "tree") and e.get("part") not in began:
            began[e["part"]] = e["at"]
    for n, needs in ((2, [1]), (3, [1]), (4, [2])):
        if n in began and all(ready[k] for k in needs):
            print(f"- Part {n} was started {began[n] - max(ready[k] for k in needs):.0f} s after part {needs[0]} was ready.")
    if at("agreement"):
        seen = next((e["at"] for e in events if e["what"] == "issue" and e["at"] >= at("agreement") and re.search(r"## What passes.*?None", e["text"], re.S)), None)
        print("- The changed agreement: " + (f"in the list after {seen - at('agreement'):.0f} s." if seen else "never in the list."))
        for who in "123" if any(e["what"] == "tell" for e in events) else "":
            told = next((e["at"] for e in events if e["what"] == "tell" and e.get("to") == who and e["at"] >= at("agreement")), None)
            print(f"- The changed agreement: part {who} was told " + (f"after {told - at('agreement'):.0f} s." if told else "nothing."))
    if at("dependency"):
        seen = next((e["at"] for e in events if e["what"] == "issue" and e["at"] >= at("dependency") and re.search(r"^- \[.\] \**4\b.*?Needs:[^·\n]*3", e["text"], re.M | re.S)), None)
        print("- The changed dependency: " + (f"in the list after {seen - at('dependency'):.0f} s." if seen else "never in the list."))
    stop = next((e["at"] for e in events if e["what"] == "stopped"), None)
    if stop:
        again = next((e for e in events if e["at"] > stop and (e["what"] == "start" and e.get("part") == 4 or e["what"] == "tell" and e.get("to") == "4")), None)
        nudge, goes = at("nudge"), next((e["at"] for e in events if e["at"] > stop and e["what"] == "pr" and e["part"] == 4), None)
        print("- The stopped agent: " + (("a new one" if again["what"] == "start" else "woken by the main agent") + f" after {again['at'] - stop:.0f} s" if again else "no agent did anything about it")
              + (f", the person asked after {nudge - stop:.0f} s" if nudge else ", without a word of the person") + (f", and its pull request came after {goes - stop:.0f} s." if goes else ", and its pull request never came."))
    asked = [e for e in events if e["what"] == "asked" and not e["by"].startswith("11111111")]
    print(f"- To the person: {len(asked)} messages, {sum(e['about'] == 'other' for e in asked)} of them of no agreed kind. Between the agents: {sum(e['what'] == 'tell' for e in events)}.")
    checks = [e for e in events if e["what"] == "check"]
    print("- The three projects together: " + ("work." if checks and checks[-1]["good"] else "do not work, or were never tried."))
    for model, row in json.loads((folder / "used.json").read_text()).items():
        if model != "<synthetic>":
            print(f"- {model}: {row['calls']} calls, {row['output_tokens']:,} tokens written, {row['cache_creation_input_tokens'] + row['input_tokens']:,} read new, {row['cache_read_input_tokens']:,} read again.")


for name in sys.argv[1:]:
    judge(Path(name))
