"""Prints the numbers of each run: numbers.py <output folder> ..."""
import json, os, sys

print("| Run | Minutes | Turns | Sub-agents | Commands refused | Output tokens | Input tokens | Of which cached | Price in dollars |")
print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
for folder in sys.argv[1:]:
    result, agents = {}, 0
    for line in open(folder + "/stream.jsonl"):
        row = json.loads(line)
        if row.get("type") == "result":
            result = row
        content = (row.get("message") or {}).get("content") if isinstance(row.get("message"), dict) else None
        if isinstance(content, list) and row.get("type") == "assistant":
            agents += sum(isinstance(b, dict) and b.get("type") == "tool_use" and b.get("name") in ("Agent", "Task") for b in content)
    total = {"in": 0, "out": 0, "cached": 0}
    for m in (result.get("modelUsage") or {}).values():
        total["in"] += m["inputTokens"] + m["cacheReadInputTokens"] + m["cacheCreationInputTokens"]
        total["cached"] += m["cacheReadInputTokens"]
        total["out"] += m["outputTokens"]
    minutes = int(open(folder + "/seconds").read()) / 60
    print(f"| {os.path.basename(folder)} | {minutes:.1f} | {result.get('num_turns')} | {agents} | {len(result.get('permission_denials') or [])} "
          f"| {total['out']:,} | {total['in']:,} | {total['cached'] / max(total['in'], 1):.0%} | {result.get('total_cost_usd', 0):.2f} |")
