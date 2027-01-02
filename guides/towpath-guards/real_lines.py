#!/usr/bin/env python3
"""Writes a document of a review from its draft, with the real lines of a version in place of the marks.

  real_lines.py <draft> <document> <folder> <base> <version>
  real_lines.py <draft> <document> <name>=<folder> <base> <version> [<name>=<folder> <base> <version> ...]

A mark stands in a line of its own:
  {{path:10-20}}           these lines, as they are in the version
  {{path:10-20 changed}}   the same, with the lines that they replaced above them
  {{path:10-20 removed}}   lines of the base that are gone, with their numbers there
With several repos, each path begins with the name of its repo. The base is where the work left the main branch.

Who reads the document approves what goes out. So no code in it is typed: a block of code in the draft is refused, and a mark
that does not fit too, and then nothing is written. The last line names the version. message.py sends no document of another
version, and none that was changed after this program wrote it.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import repo  # noqa: E402
from repo import Stop  # noqa: E402

MARK = re.compile(r"\{\{(.+):(\d+)(?:-(\d+))?(?: (changed|removed))?\}\}")
FORM = "{{path:10-20}}, {{path:10-20 changed}} or {{path:10-20 removed}}"
VERSION = "The code is that of version "
MOST = 5
KINDS = {"Risks": "# Risks:", "How it works": "# How it works:"}
KEPT = ".real-lines.json"   # beside the documents: what this program wrote last, and from which marks


class Repo:
    def __init__(self, folder, base, version):
        self.folder = folder
        if not Path(folder).is_dir():
            raise Stop(f"there is no folder {folder}")
        self.version, base = self.commit(version), self.commit(base)
        # What others brought onto the main branch meanwhile is no change of this work.
        self.base = repo.run(["git", "merge-base", base, self.version], folder, good=(0, 1))[1] or base

    def commit(self, name):
        code, found = repo.run(["git", "rev-parse", "--quiet", "--verify", "--end-of-options", name + "^{commit}"], self.folder, good=(0, 1, 128))
        if code or not repo.is_here(self.folder, found):
            raise Stop(f"{name} is no commit in {self.folder}")
        return found

    def git(self, *words):
        """What git says, letter by letter: repo.run takes away the ends"""
        done = subprocess.run(["git", "--literal-pathspecs", *words], cwd=self.folder, capture_output=True, stdin=subprocess.DEVNULL, timeout=60, env=os.environ | {"GIT_NO_REPLACE_OBJECTS": "1"})
        return done.stdout if done.returncode == 0 else None

    def lines(self, commit, path):
        text = self.git("cat-file", "blob", f"{commit}:{path}")
        if text is None:
            return None
        try:
            rows = text.decode().split("\n")
        except UnicodeDecodeError:
            raise Stop(f"{path} is no text, so it has no lines") from None
        return rows[:-1] if rows[-1] == "" else rows

    def hunks(self, path):
        """What changed in a file: the first line and the number of lines, before and now"""
        said = self.git("-c", "core.quotePath=false", "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "--no-indent-heuristic", "--diff-algorithm=myers", "--inter-hunk-context=0", "-U0", self.base, self.version, "--", path)
        if said is None:
            raise Stop(f"git does not say what changed in {path}")
        return [tuple(int(n) if n else 1 for n in found) for found in re.findall(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", said.decode(errors="replace"), re.M)]


def cut(rows, first, last, mark, where):
    if rows is None:
        raise Stop(f"{mark}: there is no such file in {where}")
    if not 1 <= first <= last <= len(rows):
        raise Stop(f"{mark}: there are no such lines. In {where} the file has the lines 1 to {len(rows)}")
    return rows[first - 1:last]


def block(rows, path, info):
    """The lines as a block of code. An indent that all of them have is taken away"""
    marked = info == "diff"
    bare = [row[1:] if marked else row for row in rows]
    full = [row for row in bare if row.strip()]
    spaces = [re.match(r"[ \t]*", row)[0] for row in full] or [""]
    common = next((min(spaces)[:n] for n in range(len(min(spaces)), 0, -1) if max(spaces).startswith(min(spaces)[:n])), "")   # what the first and the last in order share, all share
    bare = [row[len(common):] if row.startswith(common) else row for row in bare]
    fence = "`" * max([5, *(len(run) + 1 for run in re.findall(r"`{3,}", "\n".join(rows)))])
    return "\n".join([fence + info, *((rows[i][:1] if marked else "") + row for i, row in enumerate(bare)), fence])


def shown(mark, repos):
    """What takes the place of a mark"""
    found = MARK.fullmatch(mark)
    if not found:
        raise Stop(f"{mark}: this mark is not understood. Write {FORM}, in a line of its own")
    path, first, last, how = found[1], int(found[2]), int(found[3] or found[2]), found[4]
    name, _, inside = path.partition("/")
    if None not in repos and name not in repos:
        raise Stop(f"{mark}: the path has to begin with the name of a repo, one of {', '.join(repos)}")
    at, inside = (repos[None], path) if None in repos else (repos[name], inside)
    which = f"line {first}" if first == last else f"lines {first} to {last}"
    suffix = re.sub(r"\W", "", Path(path).suffix)
    now, before = at.lines(at.version, inside), at.lines(at.base, inside)
    if how == "removed":
        rows = cut(before, first, last, mark, "the version before")
        gone = {n for old, count, _, _ in at.hunks(inside) for n in range(old, old + count)}
        if left := [n for n in range(first, last + 1) if n not in gone and rows[n - first].strip()]:
            raise Stop(f"{mark}: nothing was removed at line {left[0]}, it is still there. The numbers are those of the version before")
        return f"`{path}`, {which} before, now removed\n\n" + block(["-" + row for row in rows], path, "diff")
    rows = cut(now, first, last, mark, "this version")
    if not how:
        return f"`{path}`, {which}\n\n" + block(rows, path, suffix)
    out, n, hunks = [], first, at.hunks(inside)
    # Where lines only went away, git names the line above the gap.
    touched = [h for h in hunks if (h[2] <= last and h[2] + h[3] > first if h[3] else first <= h[2] < last)]
    if not touched:
        raise Stop(f"{mark}: nothing changed in these lines. Write it without `changed`, or take other lines")
    while n <= last:
        if here := next((h for h in touched if h[3] and h[2] <= n < h[2] + h[3]), None):
            out += ["-" + row for row in before[here[0] - 1:here[0] - 1 + here[1]]] if here[1] else []
            end = min(last, here[2] + here[3] - 1)
            out += ["+" + row for row in now[n - 1:end]]
            n = end + 1
            continue
        out.append(" " + now[n - 1])
        if gap := next((h for h in touched if not h[3] and h[2] == n), None):
            out += ["-" + row for row in before[gap[0] - 1:gap[0] - 1 + gap[1]]]
        n += 1
    return f"`{path}`, {which}, and what stood there before\n\n" + block(out, path, "diff")


def pieces(draft):
    """The draft line by line: [the line, whether it lies in a block of code: "begins" in its first line]"""
    fence = None
    for row in draft.split("\n"):
        opens = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", row)
        if fence:
            yield row, True
            if opens and opens[1].startswith(fence) and not opens[2].strip():
                fence = None
        elif opens and not ("`" in opens[1] and "`" in opens[2]):
            fence = opens[1]
            yield row, "begins"
        else:
            yield row, False


def map_of(text):
    found = re.search(r"^```mermaid\n(.*?)^```", text, re.S | re.M)
    return found and found[1].strip()


LABEL = re.compile(r'(?<=[\[({>/])"([^"\n]*)"(?=[\])}/])')   # the words of a box
MARKED = r"(?:<b>)?\s*\[?\s*(CRITICAL|CHANGED|NEW)\s*\]?\s*(?:</b>)?"
LINE = r"\s*(?:<br\s*/?>\s*)+"


def in_a_box(words, pattern):
    """The words of a box, with its mark put where the pattern says"""
    found = re.fullmatch(rf"{MARKED}{LINE}(.*)", words) or re.fullmatch(rf"(.*?)(?:{LINE}|\s+){MARKED}", words)
    if not found:
        return words
    mark, rest = found.groups() if found[1] in ("CRITICAL", "CHANGED", "NEW") else found.groups()[::-1]
    return pattern.format(mark=mark, rest=rest.strip())


def marks_on_top(text):
    """In the map the mark of a box stands above its words in bold, as a heading does. Below them it is read as the end of the sentence"""
    at = re.search(r"^```mermaid\n.*?^```", text, re.S | re.M)
    return text if not at else text[:at.start()] + LABEL.sub(lambda m: '"' + in_a_box(m[1], "<b>{mark}</b><br/>{rest}") + '"', at[0]) + text[at.end():]


TYPED = r"[ \t>*+\-\d.]*(`{3,}|~{3,})|.*<(pre|code)\b"   # a block in a quote or in a list, and one of HTML


def look(draft):
    """Raises Stop when the draft is no whole document: each danger has its proof and its lines, and there are five at most"""
    kind = next((kind for kind, title in KINDS.items() if draft.lstrip().startswith(title)), None)
    if not kind:
        raise Stop(f"the first line has to begin with `{'` or `'.join(KINDS.values())}`")
    if not map_of(draft):
        raise Stop("the map is missing: a block that begins with ```mermaid")
    if not re.search(r"CRITICAL|CHANGED|NEW", map_of(draft)):
        raise Stop("no box of the map has a mark. Begin the words of each box that has changed with its mark, as in `[\"<b>NEW</b><br/>A flat asks\"]`. The others are `<b>CHANGED</b>` and `<b>CRITICAL</b>`")
    if re.match(r"(flowchart|graph)[ \t]+(LR|RL|BT)\b", map_of(draft)):
        raise Stop("the map goes sideways, and nobody can read that on a phone. Begin it with `flowchart TD`")
    if (chapter := re.search(r"^## ", draft, re.M)) and chapter.start() < draft.index("```mermaid"):
        raise Stop("the map stands below the first heading. Put it above, where the document begins")
    if kind != "Risks":
        return
    dangers = []
    for row, code in pieces(draft):
        if not code and re.match(r"## ", row):
            dangers.append([row[3:].strip(), []])
        elif dangers and not code:
            dangers[-1][1].append(row)
    if not dangers:
        raise Stop("no danger stands there. Each one begins with a heading such as `## 1. Both flats have the same time`. With no danger there is no Risks document")
    if len(dangers) > MOST:
        raise Stop(f"{len(dangers)} dangers stand there, and {MOST} are the most. Leave out the least serious")
    for name, rows in dangers:
        own = "\n".join(row for row in rows if "{{" not in row)
        proof = re.search(r"\*\*Proof:\*\*[ \t]*\n?[ \t]*(\S[^\n]*)", own, re.I)
        if not (proof and not re.fullmatch(r"\W*(no|nothing|n/a|missing)?\W*|\W*none\b.*", proof[1], re.I) or re.search(r"(?:^|[^\w\s,]\W*)No test\b", own, re.M)):
            raise Stop(f"the danger \"{name}\" has no proof. Write `**Proof:**` with the test that would fail, or `No test` and how you tried it")
        if not any(row.strip().startswith("{{") for row in rows):
            raise Stop(f"the danger \"{name}\" shows no code. Write {FORM} below its proof")


def no_typed_code(draft):
    above, maps = "", 0
    for row, code in pieces(draft):
        maps += code == "begins" and bool(re.fullmatch(r"```mermaid[ \t]*", row))
        if "{{" not in row and (code == "begins" and not (maps == 1 and row.startswith("```mermaid")) or not code and (re.match(TYPED, row, re.I) or not above and re.match(r" {4}|\t", row))):
            raise Stop(f"{row.strip()}: a block of code begins here, and no code is typed. Take it away, and write {FORM} where it stood. A line of text begins at the left edge, and the map is the only other block")
        above = "" if code or re.match(r" {0,3}(#{1,6}\s|\{\{|([-*_] *){3,}$)", row) else row.strip()   # below a heading, a block or a line across, an indent begins code too


def write(draft, repos):
    draft = marks_on_top(draft)
    no_typed_code(draft)   # first, because a block in a list can hide what stands below it
    look(draft)
    out = []
    for row, code in pieces(draft):
        if "{{" not in row and "}}" not in row:
            out.append(row)
        elif code:
            raise Stop(f"{row.strip()}: this stands in a block of code. Take the lines with ``` around it away, the program makes them")
        elif not (row.strip().startswith("{{") and row.strip().endswith("}}")):
            raise Stop(f"{row.strip()}: a mark stands in a line of its own, as {FORM}")
        else:
            out.append(shown(row.strip(), repos))
    versions = " and ".join(f"`{at.version[:12]}`" + (f" of {name}" if name else "") for name, at in repos.items())
    return "\n".join(out).rstrip("\n") + f"\n\n{VERSION}{versions}.\n"


def same_map(document, text):
    """The two documents of a change show one map, so that the person learns it once"""
    kind = document.name.partition(" - ")[0]
    other = next((f for name in KINDS if name != kind for f in sorted(document.parent.glob(f"{name} - *.md")) if not f.name.endswith(".draft.md")), None)
    if other and (there := other.read_text()).splitlines()[-1:] == text.splitlines()[-1:] and map_of(marks_on_top(there)) != map_of(text):
        raise Stop(f"its map is not the one of {other.name}. Copy the map from one draft into the other, letter by letter, and run this for both. When you changed the map in both, delete {other.name} first")


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def kept(folder):
    try:
        return json.loads((folder / KEPT).read_text())
    except (OSError, ValueError):
        return {}


def as_written(document):
    """Whether the document is still as this program wrote it"""
    return kept(document.parent).get(document.name, {}).get("sha") == sha(document.read_bytes().decode(errors="replace"))


def content(document):
    """What a person reads in it: without the version, and without the numbers of the lines, which move"""
    text = document.read_text().rstrip().rpartition("\n")[0]
    text = LABEL.sub(lambda m: f'"{in_a_box(m[1], "{rest}<br/>{mark}")}"', text)   # where the mark stood first. What was seen then is no other document now
    return sha(re.sub(r"(?m)^(`[^`\n]+`, lines? )[\d to]+", r"\1", text))


def was_seen(document):
    """Whether the person got it with this content already"""
    return kept(document.parent).get(document.name, {}).get("seen") == content(document)


def note_seen(documents):
    """Writes down that these went to the person"""
    for folder in {d.parent for d in documents}:
        there = kept(folder)
        for document in documents:
            if document.parent == folder and document.name in there:
                there[document.name]["seen"] = content(document)
        if there:
            repo.replace(folder / KEPT, json.dumps(there, indent=1, ensure_ascii=False) + "\n")


def marks_of(draft):
    return [row.strip() for row, code in pieces(draft) if not code and MARK.fullmatch(row.strip())]


def moved(before, draft, repos):
    """A mark that stood in the last round has the same numbers, and other lines may stand there by now. Then the sentence above it speaks
    of something else. Where the old lines stand elsewhere, their new numbers are said, and nothing is written"""
    notes, places = [], {(path, int(first), int(last or first)) for path, first, last, _ in (MARK.fullmatch(m).groups() for m in marks_of(draft))}
    for mark in dict.fromkeys(m for m in marks_of(draft) if m in before.get("marks", [])):
        path, first, last, how = MARK.fullmatch(mark).groups()
        name, _, inside = path.partition("/")
        at, inside = (repos[None], path) if None in repos else (repos.get(name), inside)
        old = before.get("versions", {}).get(name if None not in repos else "")
        if how == "removed" or not at or not old or old == at.version or not repo.is_here(at.folder, old):
            continue
        first, last = int(first), int(last or first)
        was, now = (at.lines(old, inside) or [])[first - 1:last], at.lines(at.version, inside) or []
        if not any(row.strip() for row in was) or now[first - 1:last] == was:
            continue
        there = [i + 1 for i in range(len(now) - len(was) + 1) if now[i:i + len(was)] == was]
        if len(there) == 1 and (path, there[0], there[0] + len(was) - 1) in places:
            continue   # the numbers are corrected already, and what stood above now has the old ones of this
        if len(there) == 1:
            raise Stop(f"{mark}: these lines stand at {there[0]}-{there[0] + len(was) - 1} now, because others came above them. Correct the numbers in the draft")
        notes.append(f"{mark} shows other code than in the last round. Read whether your sentences above it are still true, and whether the numbers are right")
    return notes


def main(words):
    if len(words) < 5 or (len(words) - 2) % 3:
        sys.exit(__doc__)
    draft, document, *rest = words
    groups = [rest[i:i + 3] for i in range(0, len(rest), 3)]
    repos = {}
    for folder, base, version in groups:
        name = None
        if len(groups) > 1 or "=" in folder and not Path(folder).is_dir():
            name, is_there, folder = folder.partition("=")
            if not is_there or not name or "/" in name:
                raise Stop("with several repos, each one is given as <name>=<folder> <base> <version>")
        if name in repos:
            raise Stop(f"{name} stands there twice")
        repos[name] = Repo(folder, base, version)
    try:
        text = Path(draft).read_bytes().decode()
    except (OSError, UnicodeDecodeError) as e:
        raise Stop(f"{draft} cannot be read: {e}") from e
    draft, document = text, Path(document)
    own = next((kind for kind, title in KINDS.items() if draft.lstrip().startswith(title)), None)
    if own and (named := document.name.partition(" - ")[0]) in KINDS and named != own:
        raise Stop(f"the draft begins with \"{KINDS[own]}\", and the document would be named \"{named}\"")
    text = write(draft, repos)
    same_map(document, text)
    there = kept(document.parent)
    notes = moved(there.get(document.name, {}), draft, repos)
    repo.replace(document, text)
    there[document.name] = {"seen": there.get(document.name, {}).get("seen"), "sha": sha(text), "marks": marks_of(draft), "versions": {name or "": at.version for name, at in repos.items()}}
    repo.replace(document.parent / KEPT, json.dumps(there, indent=1, ensure_ascii=False) + "\n")
    print("\n".join([f"Written: {document}", *notes]))


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Stop as e:
        sys.exit(f"Nothing was written. {e}")
    except (OSError, subprocess.TimeoutExpired) as e:
        sys.exit(f"Nothing was written. {e}")
