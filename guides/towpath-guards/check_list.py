#!/usr/bin/env python3
"""The list for the first check of Verify: a line for each sentence of the plan and the journal, so that none is ticked off unseen.

  check_list.py <thread folder>

The first call writes reports/check-list.md. Each later call says which lines are not filled in, or how. It changes nothing that
was filled in, and ends with 0 only when nothing is missing.
"""
import os
import re
import sys
from pathlib import Path

LINES = ("where", "tried", "came out", "holds")
HOLDS = ("yes", "no rule", "not seen", "no")   # in this order: `no` begins two of the others
HOW = """# What became of each sentence

Each sentence of `plan.md` and `journal.md` has four lines. Fill in all of them, in this file:

- **where**: the place in the work, as `path/file.py:12`, or `nowhere` and what you searched for
- **tried**: what you ran or followed to see it
- **came out**: what really happened
- **holds**: `yes`, `no`, `not seen`, or `no rule` when the sentence asks for nothing. Then the other three can stay empty

`check_list.py <thread folder>` says what is missing.
"""
CELL = "\0\0"   # between two cells of a table, where a sentence ends without a dot
TITLE, MIDST, NUMBER = r"Mr|Mrs|Ms|Dr|St", r"e\.g|i\.e|etc|cf|ca|vs|approx|bzw|z\.B|d\.h|t\.ex|bl\.a", r"no|nr|p"
SHORT = rf"\b(?:(?:{TITLE})\.(?=\s)|(?i:{MIDST})\.(?=\s+[^A-ZÀ-Þ])|(?i:{NUMBER})\.(?=\s+\d))"   # a dot that ends no sentence


def sentences(text):
    """The sentences of a text in one line, without cutting a number, a path, a short form or what stands in code"""
    if CELL in text:
        return [s for cell in text.split(CELL) for s in sentences(cell)]
    text = " ".join(text.split())
    kept = []
    hide = lambda m: kept.append(m[0]) or f"\0{len(kept) - 1}\0"
    text = re.sub(r"`[^`]*`", hide, text)
    text = re.sub(SHORT, hide, text)
    parts = re.sub(r"""([.!?]["”'’)*]*)\s+""", r"\1\n", text).split("\n")
    show = lambda part: re.sub(r"\0(\d+)\0", lambda m: kept[int(m[1])], part)
    return [s for part in parts if re.search(r"\w", s := show(part).strip())]


def parts_of(text):
    """[(heading, the headings above it, its lines)], without what stands in blocks of code and comments"""
    text = re.sub(r"(?ms)^( *)(`{3,}|~{3,}).*?^ *\2[`~]*[ \t]*$", "", text)
    text = re.sub(r"(?s)<!--.*?-->", "", text)
    found, above = [("", [], [])], []
    for line in text.splitlines():
        if head := re.match(r"(#+)\s+(.*?)\s*#*$", line):
            above = [(n, name) for n, name in above if n < len(head[1])]
            found.append((head[2], [name for _, name in above], []))
            above.append((len(head[1]), head[2]))
        else:
            found[-1][2].append(line)
    return found


def items(lines):
    """[(mark, text)] for each point of a list, with the lines that go on below it. The mark is a number or a dash"""
    out, inside = [], False
    for line in lines:
        if point := re.match(r"(\s*)(\d+)[.)]\s+(.*)|(\s*)([-*+])\s+(.*)", line):
            out.append([point[2] or "-", point[3] or point[6] or ""])
            inside = True
        elif inside and line.strip() and not line.lstrip().startswith("|") and (line[:1] in " \t" or not blank):
            out[-1][1] += " " + line.strip()
        elif line.strip():
            inside = False
        blank = not line.strip()
    return [(mark, text) for mark, text in out]


def rows(lines):
    """The cells of each row of the tables, without their heads"""
    table = [[cell.strip().replace("\\|", "|") for cell in re.split(r"(?<!\\)\|", line.strip().strip("|"))] for line in lines if line.lstrip().startswith("|")]
    lines_below = [i for i, row in enumerate(table) if all(re.fullmatch(r":?-+:?", cell) for cell in row)]
    heads = {i for at in lines_below for i in (at, at - 1)}
    return [row for i, row in enumerate(table) if i not in heads]


def of_the_plan(text):
    """[(name, what stands above it, its text)]"""
    out, counts = [], {}

    def add(kind, heading, text, name=None):
        counts[kind] = counts.get(kind, 0) + (name is None)
        out.append((name or f"{kind}{counts[kind]}", f"plan.md, {heading}", text))

    for heading, above, lines in parts_of(text):
        whole = " / ".join([*above, heading]).lower()
        if re.search(r"\bpieces\b|\bthe way back\b", whole):
            continue
        for mark, said in items(lines):
            own = re.match(r"\*\*([A-Za-z]{1,4}-?\d+[a-z]?)[.:]?\*\*[.:]?\s*(.*)", said, re.S)
            if own:
                add(None, heading, own[2], own[1])
            elif mark != "-" and "must hold" in heading.lower():
                add(None, heading, said, f"P{mark}")   # as the person and the reports call it
            elif mark != "-":
                add("U" if re.search(r"(?mi)^#+.*must hold", text) else "P", heading, said)
            elif "left out" in heading.lower():
                add("O", heading, said)
            elif re.search(r"\bprove[dn]?\b|\bproofs?\b|\bthe whole\b", heading.lower()):
                add("W", heading, said)
        if heading.lower().startswith("decisions"):
            for row in rows(lines):
                add("D", heading, CELL.join(cell for cell in row if cell))
    return out


def of_the_journal(text):
    """The same for its entries, in both forms. What stands above is the question"""
    text = re.sub(r"(?ms)^( *)(`{3,}|~{3,}).*?^ *\2[`~]*[ \t]*$", "", text)
    out = []
    for entry in re.split(r"(?m)^(?=#{1,6}\s|\*\*\d+\.\s|\*\*Answer to \d+\b)", text):
        if re.search(r"\bReplaced by\b", entry):
            continue
        if head := re.match(r"#+\s+(\d+)\.\s+(.*)", entry):
            said = re.search(r"(?ms)^\*\*(?:Answer|Decided)[^*\n]*\*\*:?\s*(.*?)(?=\n\s*\n|\Z)", entry)
            if said:
                out.append((f"J{head[1]}", f"journal.md: {head[2].strip()}", said[1]))
        elif head := re.match(r"(?s)\*\*Answer to (\d+)[^*]*\*\*:?\s*(.*?)(?=\n\s*\n|\Z)", entry):   # it came later than its question
            out.append((f"J{head[1]}", f"journal.md, the answer to {head[1]}", head[2]))
        elif head := re.match(r"(?s)\*\*(\d+)\.\s+(Asked|Decided)[^:*]*:\s*(.*?)\*\*\s*(.*?)(?=\n\s*\n|\Z)", entry):
            question, rest = " ".join(head[3].split()), head[4]
            out.append((f"J{head[1]}", f"journal.md: {question}", rest) if head[2] == "Asked" else (f"J{head[1]}", "journal.md, decided", f"{question} {rest}"))
    return out


def wanted(thread):
    """[(name of the point, what stands above, [(name, sentence)])]. A name that comes twice gets a letter"""
    out, used = [], set()
    plan = of_the_plan((thread / "plan.md").read_text()) if (thread / "plan.md").exists() else []
    if not plan:
        sys.exit(f"Nothing was found in {thread / 'plan.md'}. It looks for numbered points, such as `1. …`, for bullets with a name, such as `- **R1.** …`, for bullets below \"Left out\", and for tables below \"Decisions\". Nothing was written")
    journal = of_the_journal((thread / "journal.md").read_text()) if (thread / "journal.md").exists() else []
    for name, above, text in [*plan, *journal]:
        own, letters = name, iter("bcdefghijklmnopqrstuvwxyz")
        while own in used:
            own = name + next(letters, f"-{len(used)}")
        used.add(own)
        if cut := sentences(text):
            out.append((own, above, [(f"{own}.{i + 1}", s) for i, s in enumerate(cut)]))
    return out


def block(name, sentence):
    return f"**{name}** {sentence}\n" + "".join(f"- {name} {line}:\n" for line in LINES)


def read(text):
    """{sentence: [(name, {line: what was filled in})]} of a list. What goes on below a line belongs to it"""
    found = {}
    for part in re.split(r"(?m)^(?=\*\*[\w-]+\.\d+\*\* )", text)[1:]:
        name, sentence = re.match(r"\*\*([\w-]+\.\d+)\*\* (.*)", part).groups()
        part = re.split(r"(?m)^#", part)[0]
        filled = {line: " ".join(m[1].split()) if (m := re.search(rf"(?ms)^- {re.escape(name)} {line}:(.*?)(?=^- {re.escape(name)} |\Z)", part)) else "" for line in LINES}
        found.setdefault(sentence.strip(), []).append((name, filled))
    return found


def project_of(thread):
    """The folder of the project, when the journal names one that is here"""
    journal = (thread / "journal.md").read_text() if (thread / "journal.md").exists() else ""
    named = re.search(r"\*\*Project:\*\*\s*`?([^·`\n]+?)`?\s*(?:·|$)", journal, re.M)
    at = Path(named[1].strip()).expanduser() if named else None
    return at if at and at.is_absolute() and at.is_dir() else None


def folders_of(project):
    """The folder of the project, and its worktrees: the work can be checked out in one of them"""
    return [project, *(Path(at.read_text().strip()).parent for at in sorted(project.glob(".git/worktrees/*/gitdir")))]


def wrong_place(where, project):
    """What is wrong with a place, or nothing"""
    if where.lower().lstrip("`*").startswith("nowhere"):
        return None
    places = re.findall(r"([^\s`,;()]+?):(\d+)", where)
    if not places:
        return "`where` names no line. Write it as `path/file.py:12`, or begin with `nowhere`"
    for path, line in places if project else []:
        there = [at for folder in folders_of(project) if (at := folder / path).is_file()]
        if not there:
            return f"there is no file {path} in {project}"
        count = max(len(at.read_bytes().splitlines()) for at in there)
        if not 1 <= int(line) <= count:
            return f"{path} has {count} lines, and no line {line}"
    return None


def says(filled):
    word = filled["holds"].strip("`*_ ").lower()
    return next((h for h in HOLDS if re.match(rf"{h}\b", word)), None)


def faults(filled, project):
    holds = says(filled)
    if holds == "no rule":
        return []
    empty = [line for line in LINES if not filled[line]]
    out = [f"{', '.join(f'`{line}`' for line in empty)} {'is' if len(empty) == 1 else 'are'} empty"] if empty else []
    if filled["holds"] and not holds:
        out.append(f"`holds` is {filled['holds'][:40]!r}. It takes `yes`, `no`, `not seen` or `no rule`")
    if filled["where"] and (why := wrong_place(filled["where"], project)):
        out.append(why)
    return out


def main(words):
    if len(words) != 1 or words[0].startswith("-"):
        sys.exit(__doc__.strip())
    thread = Path(words[0]).expanduser().resolve()
    if not thread.is_dir():
        sys.exit(f"There is no folder {thread}. Give the folder of the thread, with its whole path")
    points, file = wanted(thread), thread / "reports/check-list.md"
    count = sum(len(s) for _, _, s in points)
    if not file.exists():
        file.parent.mkdir(exist_ok=True)
        write(file, HOW + "".join(f"\n## {name} · {above}\n\n" + "\n".join(block(*s) for s in cut) for name, above, cut in points))
        print(f"{file}\n{count} sentences of {len(points)} points, each with four lines to fill in.")
        return
    text = file.read_text()
    there = read(text)
    names = {name for found in there.values() for name, _ in found}
    here, missing, added = [], [], []
    for point, above, cut in points:
        for name, sentence in cut:
            left = there.get(sentence.strip(), [])
            if left:
                here.append((sentence, *left.pop(0)))
                continue
            number = 1
            while f"{point}.{number}" in names:
                number += 1
            names.add(own := f"{point}.{number}")
            added.append(f"\n## {point} · {above}\n\n{block(own, sentence)}")
            missing.append(f"{own}: new since the list was made. All four lines are empty: {sentence[:100]}")
    if added:
        write(file, text.rstrip("\n") + "\n" + "".join(added))
    project = project_of(thread)
    for _, name, filled in here:
        missing += [f"{name}: {why}" for why in faults(filled, project)]
    if missing:
        print("\n".join(missing))
        sys.exit(f"\n{len(missing)} {'line is' if len(missing) == 1 else 'things are'} missing or wrong in {file}")
    how = [says(filled) for _, _, filled in here]
    print(f"All {len(here)} sentences are filled in: {how.count('yes')} hold, {how.count('no')} do not, {how.count('not seen')} were not seen, {how.count('no rule')} ask for nothing.")
    for sentence, name, filled in here:
        if says(filled) in ("no", "not seen"):
            print(f"\n**{name}** {sentence}\n" + "\n".join(f"- {line}: {filled[line]}" for line in LINES))


def write(path, text):
    new = path.with_name(f".{path.name}.{os.getpid()}")
    new.write_text(text)
    new.replace(path)


if __name__ == "__main__":
    main(sys.argv[1:])
