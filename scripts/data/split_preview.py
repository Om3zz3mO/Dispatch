#!/usr/bin/env python3
"""Preview split sizes under the window rule and a per-cluster cap. Writes nothing."""

import argparse
import collections
import json
import random
from pathlib import Path

from dispatch import pairs as P

ap = argparse.ArgumentParser()
ap.add_argument("--val-start", default="2025-01-01")
ap.add_argument("--test-start", default="2025-07-01")
ap.add_argument("--cap", type=int, default=5)
a = ap.parse_args()


def read(name):
    path = Path("data/pairs") / name
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


edges, clusters = read("edges.jsonl"), read("clusters.jsonl")
cluster_of = {}
for c in clusters:
    c["split"] = P.split_of(c["latest"], a.val_start, a.test_start)
    for m in c["members"]:
        cluster_of[(c["repo"], m)] = c
start = {"train": "0000-00-00", "val": a.val_start, "test": a.test_start}
by_cluster = collections.defaultdict(list)
out_window = 0
for e in edges:
    c = cluster_of[(e["repo"], e["query"])]
    if e["query_created"][:10] < start[c["split"]]:
        out_window += 1
    else:
        by_cluster[c["id"]].append((c["split"], e))
rng = random.Random(5)
kept, over_cap = [], 0
for items in by_cluster.values():
    rng.shuffle(items)
    kept += items[: a.cap]
    over_cap += max(0, len(items) - a.cap)

splits = ["train", "val", "test"]
repos = sorted({e["repo"] for e in edges})
print(f"edges {len(edges)}: dropped by window rule {out_window}, by cap {over_cap}, kept {len(kept)}")
print(f"val from {a.val_start}, test from {a.test_start}, cap {a.cap} per cluster\n")
print(f"{'repo':28}" + "".join(f"{s:>10}" for s in splits))
for repo in repos:
    cells = [sum(1 for s, e in kept if s == sp and e["repo"] == repo) for sp in splits]
    print(f"{repo:28}" + "".join(f"{x:>10}" for x in cells))
tot = {sp: sum(1 for s, _ in kept if s == sp) for sp in splits}
print(f"{'TOTAL':28}" + "".join(f"{tot[sp]:>10}" for sp in splits))
test = collections.Counter(e["repo"] for s, e in kept if s == "test")
top = test.most_common(2)
if top:
    print("\ntop 2 repos in test:", top, f"= {sum(n for _, n in top) / max(1, sum(test.values())):.0%}")
print("kinds kept:", dict(collections.Counter(e["kind"] for _, e in kept)))
