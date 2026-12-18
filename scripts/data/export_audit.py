#!/usr/bin/env python3
"""Export the hand-check verdicts as ids only (no issue text) to evals/audits/."""

import json
from pathlib import Path

DIR = Path("data/review")
OUT = Path("evals/audits")


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


rows = []
for prefix, source in (("", "first_sample"), ("test_", "frozen_test_sample")):
    items = {r["id"]: r for r in read(DIR / f"{prefix}set.jsonl")}
    for v in read(DIR / f"{prefix}verdicts.jsonl"):
        r = items[v["id"]]
        rows.append({"source": source, "repo": r["repo"], "query": r["query"],
                     "original": r["original"], "kind": r["kind"], "verdict": v["verdict"]})
rows.sort(key=lambda r: (r["source"], r["repo"], r["query"], r["original"]))
OUT.mkdir(parents=True, exist_ok=True)
text = "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"
(OUT / "pairs_v1_audit.jsonl").write_bytes(text.encode("utf-8"))
print(len(rows), "verdicts exported")
