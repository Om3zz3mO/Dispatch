#!/usr/bin/env python3
"""Build duplicate edges and clusters from data/raw/github and print a summary."""

import argparse
import collections
import json
from pathlib import Path

from dispatch import pairs as P

RAW = Path("data/raw/github")
OUT = Path("data/pairs")
KINDS = ["native", "label+comment", "comment_only"]
SPLITS = ["train", "val", "test"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exclude", nargs="*", default=["scikit-learn/scikit-learn"])
    ap.add_argument("--val-start", default="2025-01-01")
    ap.add_argument("--test-start", default="2025-07-01")
    a = ap.parse_args()
    label_map = json.loads(Path("scripts/data/label_map.json").read_text(encoding="utf-8"))
    dup_labels = {repo: v["dup"] for repo, v in label_map.items()}
    records = [r for p in sorted(RAW.glob("*.jsonl")) for r in read(p) if r["repo"] not in a.exclude]
    edges = P.build_edges(records, dup_labels)
    cl = P.clusters(edges)
    for c in cl:
        c["split"] = P.split_of(c["latest"], a.val_start, a.test_start)
    node_split = {(c["repo"], m): c["split"] for c in cl for m in c["members"]}
    for e in edges:
        e["split"] = node_split[(e["repo"], e["query"])]
    OUT.mkdir(parents=True, exist_ok=True)
    write(OUT / "edges.jsonl", edges)
    write(OUT / "clusters.jsonl", cl)

    repos = sorted({e["repo"] for e in edges})
    nclusters = collections.Counter(c["repo"] for c in cl)
    print(f"{len(records)} records, excluded: {a.exclude}\n")
    print(f"{'repo':28}" + "".join(f"{k:>15}" for k in KINDS) + f"{'edges':>8}{'clusters':>10}")
    for repo in repos:
        row = [sum(1 for e in edges if e["repo"] == repo and e["kind"] == k) for k in KINDS]
        print(f"{repo:28}" + "".join(f"{x:>15}" for x in row) + f"{sum(row):>8}{nclusters[repo]:>10}")
    tot = [sum(1 for e in edges if e["kind"] == k) for k in KINDS]
    print(f"{'TOTAL':28}" + "".join(f"{x:>15}" for x in tot) + f"{sum(tot):>8}{len(cl):>10}")

    print(f"\nEdges/clusters by split (val from {a.val_start}, test from {a.test_start})")
    print(f"{'repo':28}" + "".join(f"{s:>14}" for s in SPLITS))
    for repo in repos:
        cells = []
        for s in SPLITS:
            ne = sum(1 for e in edges if e["repo"] == repo and e["split"] == s)
            nc = sum(1 for c in cl if c["repo"] == repo and c["split"] == s)
            cells.append(f"{ne}/{nc}")
        print(f"{repo:28}" + "".join(f"{x:>14}" for x in cells))
    cells = [f"{sum(1 for e in edges if e['split'] == s)}/{sum(1 for c in cl if c['split'] == s)}" for s in SPLITS]
    print(f"{'TOTAL':28}" + "".join(f"{x:>14}" for x in cells))

    test_by_repo = collections.Counter(e["repo"] for e in edges if e["split"] == "test")
    top = test_by_repo.most_common(2)
    if top:
        share = sum(n for _, n in top) / max(1, sum(test_by_repo.values()))
        print(f"\ntest edges from the top 2 repos {[r for r, _ in top]}: {share:.0%}")

    def bucket(n):
        return str(n) if n < 5 else "5-9" if n < 10 else "10-19" if n < 20 else "20+"

    print("\ncluster sizes:", dict(sorted(collections.Counter(bucket(len(c['members'])) for c in cl).items())))
    big = sorted(cl, key=lambda c: -len(c["members"]))[:5]
    print("largest clusters:", [(c["id"], len(c["members"])) for c in big])


main()