#!/usr/bin/env python3
"""Aggregate diagnostics for BM25 on one repo's validation queries. Prints counts only."""

import json
import statistics
import sys
from datetime import date
from pathlib import Path

import numpy as np

from dispatch import retrieval as R

repo = sys.argv[1]
SRC = Path("splits/pairs_v1")
REL = Path("splits/pairs_v1_eval/relevance.jsonl")
RAW = Path("data/raw/github") / (repo.replace("/", "__") + ".jsonl")


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


fit_before = json.loads((SRC / "MANIFEST.json").read_text(encoding="utf-8"))["params"]["val_start"]
docs = sorted((r for r in read(SRC / "corpus.jsonl") if r["repo"] == repo), key=lambda r: r["number"])
queries = [q for q in read(REL) if q["split"] == "val" and q["repo"] == repo]
text, blen = {}, {}
for rec in read(RAW):
    text[rec["number"]] = R.doc_text(rec["title"], rec["body"])
    blen[rec["number"]] = len(rec["body"] or "")
numbers = np.array([d["number"] for d in docs])
created = {d["number"]: d["created"] for d in docs}
tokens = [R.tokenize(text[d["number"]]) for d in docs]
index = R.Index([t for d, t in zip(docs, tokens, strict=True) if d["created"] < fit_before], tokens)
counts = index.counts(tokens)
w = index.bm25_docs(counts, [len(t) for t in tokens])
pos = {n: i for i, n in enumerate(numbers.tolist())}
scores = (counts[[pos[q["query"]] for q in queries]] @ w.T).toarray()
common = {t for t, i in index.vocab.items() if index.df[i] / index.n > 0.3}

rows = []
for i, q in enumerate(queries):
    ranked = R.rank_candidates(scores[i], numbers, q["query"]).tolist()
    rel = set(q["relevant"])
    best = next(r for r, n in enumerate(ranked, start=1) if n in rel)
    gap = (date.fromisoformat(created[q["query"]]) - date.fromisoformat(created[max(rel)])).days
    toks = tokens[pos[q["query"]]]
    rows.append({
        "best": best, "gap_days": gap, "qlen": blen[q["query"]],
        "rlen": statistics.median(blen[n] for n in rel),
        "common": sum(t in common for t in toks) / len(toks) if toks else 0.0,
    })

print(f"{repo}: {len(rows)} validation queries, {len(common)} terms occur in over 30% of fit documents")
buckets = [("1", 1, 1), ("2-5", 2, 5), ("6-20", 6, 20), ("21-100", 21, 100), ("101+", 101, 10**9)]
print("rank of the best relevant issue:", {name: sum(1 for r in rows if lo <= r["best"] <= hi) for name, lo, hi in buckets})
for label, sel in (("hit (rank<=5)", [r for r in rows if r["best"] <= 5]), ("miss (rank>5)", [r for r in rows if r["best"] > 5])):
    if sel:
        print(f"{label:14} n={len(sel):3}  median gap to nearest relevant: {statistics.median(r['gap_days'] for r in sel)} days"
              f" | query body chars {statistics.median(r['qlen'] for r in sel):.0f}"
              f" | relevant body chars {statistics.median(r['rlen'] for r in sel):.0f}"
              f" | share of query tokens that are very common {statistics.median(r['common'] for r in sel):.2f}")
