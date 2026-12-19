#!/usr/bin/env python3
"""Freeze, for each val/test query, the earlier members of its duplicate cluster (the relevant set)."""

import argparse
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

SRC = Path("splits/pairs_v1")
RANK = {"native": 0, "label+comment": 1, "comment_only": 2}


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="pairs_v1_eval")
    a = ap.parse_args()
    out = Path("splits") / a.version
    if out.exists():
        sys.exit(f"{out} exists: frozen versions are never overwritten; use a new --version")
    members = {c["id"]: c["members"] for c in read(Path("data/pairs/clusters.jsonl"))}
    rows = {}
    for split in ("val", "test"):
        for e in read(SRC / f"{split}.jsonl"):
            key = (e["repo"], e["query"])
            if key not in rows:
                relevant = sorted(m for m in members[e["cluster"]] if m < e["query"])
                rows[key] = {"repo": e["repo"], "query": e["query"], "cluster": e["cluster"],
                             "split": split, "kind": e["kind"], "relevant": relevant}
            elif RANK[e["kind"]] < RANK[rows[key]["kind"]]:
                rows[key]["kind"] = e["kind"]
    ordered = [rows[k] for k in sorted(rows)]
    empty = [r for r in ordered if not r["relevant"]]
    if len(empty) > 10:
        sys.exit(f"{len(empty)} queries have no earlier cluster member; the inputs are inconsistent")
    for r in empty:
        print("excluded (no earlier member by issue number):", r["repo"], r["query"], r["cluster"])
    ordered = [r for r in ordered if r["relevant"]]
    out.mkdir(parents=True)
    text = "\n".join(json.dumps(r, sort_keys=True) for r in ordered) + "\n"
    (out / "relevance.jsonl").write_bytes(text.encode("utf-8"))
    manifest = {
        "version": a.version,
        "frozen_on": date.today().isoformat(),
        "source": "pairs_v1",
        "source_manifest_sha256": sha(SRC / "MANIFEST.json"),
        "inputs": {"data/pairs/clusters.jsonl": sha(Path("data/pairs/clusters.jsonl"))},
        "files": {"relevance.jsonl": sha(out / "relevance.jsonl")},
        "excluded_queries": [{"repo": r["repo"], "query": r["query"], "cluster": r["cluster"]} for r in empty],
        "counts": {s: sum(1 for r in ordered if r["split"] == s) for s in ("val", "test")},
    }
    (out / "MANIFEST.json").write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    sizes = [len(r["relevant"]) for r in ordered]
    print(f"frozen: {out}  queries {manifest['counts']}  relevant per query: mean {sum(sizes) / len(sizes):.2f}, max {max(sizes)}")


main()
