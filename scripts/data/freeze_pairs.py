#!/usr/bin/env python3
"""Freeze the duplicate-pair splits into splits/<version>/ with a hashed manifest."""

import argparse
import collections
import hashlib
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

from dispatch import pairs as P

RAW = Path("data/raw/github")
PAIRS = Path("data/pairs")
SPLITS = ["train", "val", "test"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, rows):
    text = "\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n"
    path.write_bytes(text.encode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="pairs_v1")
    ap.add_argument("--val-start", default="2024-07-01")
    ap.add_argument("--test-start", default="2025-04-01")
    ap.add_argument("--cap", type=int, default=5)
    ap.add_argument("--max-cluster", type=int, default=20)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    out = Path("splits") / a.version
    if out.exists():
        sys.exit(f"{out} exists: frozen versions are never overwritten; use a new --version")
    edges, clusters = read(PAIRS / "edges.jsonl"), read(PAIRS / "clusters.jsonl")
    kept, stats = P.select_edges(
        edges, clusters, val_start=a.val_start, test_start=a.test_start,
        cap=a.cap, max_cluster=a.max_cluster, seed=a.seed,
    )
    repos = sorted({e["repo"] for e in edges})
    print(f"edges {stats['edges']}: umbrella {stats['umbrella']}, window {stats['window']}, "
          f"cap {stats['cap']}, kept {stats['kept']}")
    print(f"\n{'repo':28}" + "".join(f"{s:>14}" for s in SPLITS) + "    (edges/clusters)")
    for repo in repos:
        cells = []
        for s in SPLITS:
            rows = [e for e in kept if e["repo"] == repo and e["split"] == s]
            cells.append(f"{len(rows)}/{len({e['cluster'] for e in rows})}")
        print(f"{repo:28}" + "".join(f"{c:>14}" for c in cells))
    cells = []
    for s in SPLITS:
        rows = [e for e in kept if e["split"] == s]
        cells.append(f"{len(rows)}/{len({e['cluster'] for e in rows})}")
    print(f"{'TOTAL':28}" + "".join(f"{c:>14}" for c in cells))
    for s in SPLITS:
        print(s, "kinds:", dict(collections.Counter(e["kind"] for e in kept if e["split"] == s)))
    if a.dry_run:
        print("\ndry run: nothing written")
        return

    out.mkdir(parents=True)
    files = {}
    for s in SPLITS:
        rows = [{k: e[k] for k in ("repo", "query", "original", "cluster", "kind")}
                for e in kept if e["split"] == s]
        dump(out / f"{s}.jsonl", rows)
        files[f"{s}.jsonl"] = sha(out / f"{s}.jsonl")
    umbrella = [{"cluster": c["id"], "repo": c["repo"], "size": len(c["members"]), "latest": c["latest"][:10]}
                for c in clusters if len(c["members"]) >= a.max_cluster]
    dump(out / "umbrella_clusters.jsonl", umbrella)
    files["umbrella_clusters.jsonl"] = sha(out / "umbrella_clusters.jsonl")
    corpus = []
    for path in sorted(RAW.glob("*.jsonl")):
        with path.open(encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["repo"] in repos:
                    corpus.append({"repo": r["repo"], "number": r["number"], "created": r["created_at"][:10]})
    corpus.sort(key=lambda r: (r["repo"], r["number"]))
    dump(out / "corpus.jsonl", corpus)
    files["corpus.jsonl"] = sha(out / "corpus.jsonl")
    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    manifest = {
        "version": a.version,
        "frozen_on": date.today().isoformat(),
        "git_commit": commit,
        "params": {"val_start": a.val_start, "test_start": a.test_start, "cap": a.cap,
                   "max_cluster": a.max_cluster, "seed": a.seed},
        "stats": stats,
        "counts": {s: sum(1 for e in kept if e["split"] == s) for s in SPLITS},
        "files": files,
        "inputs": {
            "data/pairs/edges.jsonl": sha(PAIRS / "edges.jsonl"),
            "data/pairs/clusters.jsonl": sha(PAIRS / "clusters.jsonl"),
            **{f"data/raw/github/{p.name}": sha(p) for p in sorted(RAW.glob("*.jsonl"))},
        },
    }
    (out / "MANIFEST.json").write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(f"\nfrozen: {out} ({len(corpus)} corpus issues)")


main()
