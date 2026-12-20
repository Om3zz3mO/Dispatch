#!/usr/bin/env python3
"""Paired comparison of two methods on the same queries, resampling whole clusters."""

import argparse
import collections
import json
from pathlib import Path

from dispatch import retrieval as R

REPORTS = Path("evals/reports")
ap = argparse.ArgumentParser()
ap.add_argument("--split", required=True, choices=["val", "test"])
ap.add_argument("--a", required=True)
ap.add_argument("--b", required=True)
ap.add_argument("--boot", type=int, default=2000)
a = ap.parse_args()

path = REPORTS / f"b_{a.split}_queries.jsonl"
rows = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]
by = collections.defaultdict(dict)
for r in rows:
    by[r["method"]][(r["repo"], r["query"])] = r
for name in (a.a, a.b):
    if name not in by:
        raise SystemExit(f"{name} not in {path}; methods there: {sorted(by)}")
keys = sorted(set(by[a.a]) & set(by[a.b]))
print(f"{a.split}: {a.a}  minus  {a.b}   ({len(keys)} common queries; positive = {a.a} is better)\n")
for metric in ("mrr", "hit", "recall"):
    d = [by[a.a][k][metric] - by[a.b][k][metric] for k in keys]
    repos = [k[0] for k in keys]
    clusters = [by[a.a][k]["cluster"] for k in keys]
    pm, plo, phi = R.cluster_bootstrap(d, clusters, a.boot, 0)
    mm, mlo, mhi = R.macro_bootstrap(d, repos, clusters, a.boot, 0)
    wins = sum(1 for x in d if x > 1e-12)
    losses = sum(1 for x in d if x < -1e-12)
    print(f"{metric:7} pooled {pm:+.3f} [{plo:+.3f}, {phi:+.3f}]   macro over repos {mm:+.3f} [{mlo:+.3f}, {mhi:+.3f}]"
          f"   queries better/worse/same: {wins}/{losses}/{len(d) - wins - losses}")
print("\nper repo (mrr difference, mean, n):")
for repo in sorted({k[0] for k in keys}):
    d = [by[a.a][k]["mrr"] - by[a.b][k]["mrr"] for k in keys if k[0] == repo]
    print(f"  {repo:26} {sum(d) / len(d):+.3f}  n={len(d)}")
