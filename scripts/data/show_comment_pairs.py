"""Show which comment produced each comment-only duplicate target, evenly spaced."""

import json
import sys
from pathlib import Path

from dispatch import collect as C

repo, count = sys.argv[1], int(sys.argv[2])
dup_labels = set(json.loads(Path("scripts/data/label_map.json").read_text())[repo]["dup"])
path = Path(f"data/raw/github/{repo.replace('/', '__')}.jsonl")
rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
cands = [
    r
    for r in rows
    if r["duplicate_of_comment"] and not r["duplicate_of_native"] and not set(r["labels"]) & dup_labels
]
print(f"{repo}: {len(cands)} comment-only targets")
for r in cands[:: max(1, len(cands) // count)][:count]:
    for text in reversed(r["comments"]):
        if C.find_duplicate_target([text], r["number"], r["repo"]):
            print(f"{r['number']} -> {r['duplicate_of_comment']} | {text[:170]!r}")
            break