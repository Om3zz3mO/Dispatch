"""Recompute comment-derived duplicate targets from the stored comments."""

import json
from pathlib import Path

from dispatch import collect as C

for path in sorted(Path("data/raw/github").glob("*.jsonl")):
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    before = after = 0
    for r in rows:
        new = C.find_duplicate_target(r.get("comments", []), r["number"], r["repo"])
        before += bool(r.get("duplicate_of_comment"))
        after += bool(new)
        r["duplicate_of_comment"] = new
    tmp = path.with_suffix(".tmp")
    tmp.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    tmp.replace(path)
    print(f"{path.name}: comment targets {before} -> {after}")