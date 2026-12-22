"""Copies the start of a stored Claude Code session, so that another folder can go on from it.

    cut-session.py <session.jsonl> <rows to keep> <state folder>

It prints the id of the copy. Only rows of the conversation are kept.
"""
import json, os, re, sys, uuid

source, keep, state = sys.argv[1], int(sys.argv[2]), os.path.realpath(sys.argv[3])
new = str(uuid.uuid4())
folder = os.path.expanduser("~/.claude/projects/" + re.sub(r"[^A-Za-z0-9]", "-", state))
os.makedirs(folder, exist_ok=True)
with open(source) as rows, open(f"{folder}/{new}.jsonl", "x") as out:
    for i, line in enumerate(rows):
        if i >= keep:
            break
        row = json.loads(line)
        if row.get("type") in ("user", "assistant", "attachment", "system"):
            row["sessionId"] = new
            out.write(json.dumps(row) + "\n")
print(new)
