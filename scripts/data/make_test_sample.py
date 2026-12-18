#!/usr/bin/env python3
"""Draw a stratified review sample from the frozen test split into data/review/test_set.jsonl."""

import collections
import json
import random
from pathlib import Path

from dispatch import collect as C

RAW = Path("data/raw/github")
DIR = Path("data/review")
FROZEN = Path("splits/pairs_v1/test.jsonl")
EDGES = Path("data/pairs/edges.jsonl")
LOOSE = {"apache/airflow", "home-assistant/core", "pytorch/pytorch"}


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def flat(text, n):
    return " ".join((text or "").split())[:n]


def rotate(pool, n, rng):
    by_repo = collections.defaultdict(list)
    for e in pool:
        by_repo[e["repo"]].append(e)
    for v in by_repo.values():
        rng.shuffle(v)
    picked, repos = [], sorted(by_repo)
    while len(picked) < n and any(by_repo[r] for r in repos):
        for r in repos:
            if by_repo[r] and len(picked) < n:
                picked.append(by_repo[r].pop())
    return picked


rng = random.Random(17)
seen = {(r["repo"], r["query"], r["original"]) for r in read(DIR / "set.jsonl")}
pointer = {(e["repo"], e["query"], e["original"]): e["pointed_by"] for e in read(EDGES)}
pool = [e for e in read(FROZEN) if (e["repo"], e["query"], e["original"]) not in seen]
print(f"frozen test pairs: {len(read(FROZEN))}, not reviewed before: {len(pool)}")
strata = [
    ("native, airflow/HA/pytorch", [e for e in pool if e["kind"] == "native" and e["repo"] in LOOSE], 24),
    ("native, other repos", [e for e in pool if e["kind"] == "native" and e["repo"] not in LOOSE], 16),
    ("label+comment", [e for e in pool if e["kind"] == "label+comment"], 10),
    ("comment_only", [e for e in pool if e["kind"] == "comment_only"], 10),
]
chosen = []
for name, items, n in strata:
    got = rotate(items, n, rng)
    print(f"{name}: wanted {n}, pool {len(items)}, drawn {len(got)}")
    chosen += [{**e, "group": name} for e in got]

need = set()
for e in chosen:
    for n in (e["query"], e["original"], pointer[(e["repo"], e["query"], e["original"])]):
        need.add((e["repo"], n))
recs = {}
for path in sorted(RAW.glob("*.jsonl")):
    for r in read(path):
        if (r["repo"], r["number"]) in need:
            recs[(r["repo"], r["number"])] = r
rng.shuffle(chosen)
rows = []
for i, e in enumerate(chosen):
    q, o = recs[(e["repo"], e["query"])], recs[(e["repo"], e["original"])]
    if e["kind"] == "native":
        evidence = "GitHub close event: closed as duplicate"
    else:
        p = recs[(e["repo"], pointer[(e["repo"], e["query"], e["original"])])]
        evidence = next(
            (flat(t, 220) for t in reversed(p["comments"])
             if C.find_duplicate_target([t], p["number"], p["repo"])), "")
    rows.append({"id": i, "kind": e["kind"], "group": e["group"], "repo": e["repo"],
                 "query": e["query"], "original": e["original"],
                 "query_title": q["title"], "original_title": o["title"],
                 "query_body": flat(q["body"], 350), "original_body": flat(o["body"], 350),
                 "evidence": evidence})
out = DIR / "test_set.jsonl"
out.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
print(f"wrote {len(rows)} pairs to {out}")
