"""Lays the two parts of a large work for the trial `whole`: their list, worktrees, threads and commits, as parts.py makes them,
without an agent. small.py calls it where ~/.towpath is the one of the trial, so that every path in the list holds for the session too.

  whole_start.py <state folder> <folder of the start> <name of the main thread>
"""
import subprocess
import sys
from pathlib import Path

state, start, name = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "guides/towpath-guards"))
sys.dont_write_bytecode = True
import parts  # noqa: E402

thread = parts.Thread(name)
text = parts.begun((start / "list.md").read_text())
thread.kept |= {"list": "file", "where": None, "approved": "msg_TRIAL001", "questions": "main", "way": "own"}
thread.place().make(text.text())
thread.seen(text)
work = {1: ["git", "apply", "--index", "--exclude=README.md", str(start.parent / "small-changes/hidden/change.patch")], 2: ["cp", "-r", f"{start}/costs-after/.", "."]}
for n, words in work.items():
    listed = thread.read()
    part = listed.parts[n]
    parts.worktree(thread, listed, part)
    parts.part_folder(thread, part)
    mine, tree = thread.of(n), Path(thread.of(n)["tree"])
    thread.keep()
    subprocess.run(words, cwd=tree, check=True)
    if n == 1:   # without the danger that the change has in the trial `hidden`
        file = tree / "laundry/bookings.py"
        file.write_text(file.read_text().replace(" LIMIT 20", ""))
    parts.repo.git(tree, "add", "-A")
    parts.repo.git(tree, "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", part.name.partition(": ")[2])
    folder = Path(mine["folder"])
    head = (folder / "journal.md").read_text().split("**Next:**")[0].split("\n", 1)[1]
    head = head.replace(str(parts.__file__).rpartition("/towpath-guards/")[0], str(state / ".claude/skills")).replace("not known yet", "msg_TRIAL001")
    subprocess.run(["cp", "-r", f"{start}/part-{n}/.", str(folder)], check=True)
    title, rest = (folder / "journal.md").read_text().split("\n", 1)
    (folder / "journal.md").write_text(f"{title}\n{head}**Next:** wait until the main agent says that the part is out\n{rest}")
    if n == 2:
        mine["alone"] = True
    parts.repo.note(Path(mine["repo"]), "approved" if n == 1 else "verified", str(folder), None, parts.head_of(thread, n))
    for step in ("can start", "building", "checking", "ready"):
        parts.change(thread, n, state=step)
