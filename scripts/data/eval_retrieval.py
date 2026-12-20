#!/usr/bin/env python3
"""Evaluate lexical retrieval baselines on the frozen val or test queries (task B)."""

import argparse
import collections
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from dispatch import retrieval as R

RAW = Path("data/raw/github")
SRC = Path("splits/pairs_v1")
REL = Path("splits/pairs_v1_eval/relevance.jsonl")
REPORTS = Path("evals/reports")
METRICS = ["recall", "precision", "hit", "mrr"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt(rows, boot, seed):
    cells = []
    for m in METRICS:
        mean, lo, hi = R.cluster_bootstrap([r[m] for r in rows], [r["cluster"] for r in rows], boot, seed)
        cells.append(f"{mean:.3f} [{lo:.3f}-{hi:.3f}]")
    return cells


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True, choices=["val", "test"])
    ap.add_argument("--methods", default="recency,tfidf,bm25")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--hybrid", action="append", default=[], help="reciprocal rank fusion, e.g. bm25+dense:minilm_l6")
    ap.add_argument("--embeddings", action="append", default=[], help="folder with embeddings.npy and meta.json; repeatable")
    a = ap.parse_args()
    methods = [m for m in a.methods.split(",") if m]
    dense = {}
    corpus_hash = sha(SRC / "corpus.jsonl")
    for folder in a.embeddings:
        d = Path(folder)
        meta = json.loads((d / "meta.json").read_text(encoding="utf-8"))
        if meta["corpus_sha256"] != corpus_hash:
            sys.exit(f"{d}: embeddings were made for a different corpus file")
        vec = np.load(d / "embeddings.npy").astype(np.float32)
        vec /= np.linalg.norm(vec, axis=1, keepdims=True).clip(1e-9)
        dense[f"dense:{d.name}"] = {"vec": vec, "meta": meta, "sha256": sha(d / "embeddings.npy")}
        methods.append(f"dense:{d.name}")
    report = REPORTS / f"b_{a.split}.json"
    if a.split == "test" and report.exists() and not a.force:
        sys.exit(f"{report} exists: the test split is evaluated once. --force overrides and is recorded.")
    params = json.loads((SRC / "MANIFEST.json").read_text(encoding="utf-8"))["params"]
    fit_before = params["val_start"]
    for spec in a.hybrid:
        for part in spec.split("+"):
            if part not in methods:
                sys.exit(f"--hybrid {spec}: {part} is not one of the methods {methods}")
        methods.append(f"hybrid({spec})")
    corpus = read(SRC / "corpus.jsonl")
    queries = [r for r in read(REL) if r["split"] == a.split]
    need = {(r["repo"], r["number"]) for r in corpus}
    row_of = {(r["repo"], r["number"]): i for i, r in enumerate(corpus)}
    for name, item in dense.items():
        if item["vec"].shape[0] != len(corpus):
            sys.exit(f"{name}: {item['vec'].shape[0]} vectors for {len(corpus)} corpus issues")
    text = {}
    for path in sorted(RAW.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            rec = json.loads(line)
            key = (rec["repo"], rec["number"])
            if key in need:
                text[key] = R.doc_text(rec["title"], rec["body"])
    print(f"{a.split}: {len(queries)} queries, corpus {len(corpus)}, text found for {len(text)}")
    by_repo = collections.defaultdict(list)
    for row in corpus:
        by_repo[row["repo"]].append(row)

    results, missing = [], 0
    for repo in sorted({q["repo"] for q in queries}):
        docs = sorted(by_repo[repo], key=lambda r: r["number"])
        numbers = np.array([d["number"] for d in docs])
        tokens = [R.tokenize(text[(repo, d["number"])]) for d in docs]
        index = R.Index([t for d, t in zip(docs, tokens, strict=True) if d["created"] < fit_before], tokens)
        counts, lengths = index.counts(tokens), [len(t) for t in tokens]
        pos = {n: i for i, n in enumerate(numbers.tolist())}
        qs = [q for q in queries if q["repo"] == repo]
        rows = [pos[q["query"]] for q in qs]
        scores = {}
        if "recency" in methods:
            scores["recency"] = np.tile(numbers.astype(float), (len(qs), 1))
        if "tfidf" in methods:
            x = index.tfidf(counts)
            scores["tfidf"] = (x[rows] @ x.T).toarray()
        if "bm25" in methods:
            w = index.bm25_docs(counts, lengths)
            scores["bm25"] = (counts[rows] @ w.T).toarray()
        for name, item in dense.items():
            e = item["vec"][[row_of[(repo, d["number"])] for d in docs]]
            scores[name] = e[rows] @ e.T
        for q in qs:
            missing += len(set(q["relevant"]) - set(pos))
        for m, s in scores.items():
            for i, q in enumerate(qs):
                ranked = R.rank_candidates(s[i], numbers, q["query"]).tolist()
                met = R.query_metrics(ranked, set(q["relevant"]), a.k)
                results.append({"method": m, "repo": repo, "query": q["query"], "cluster": q["cluster"],
                                "kind": q["kind"], **met})
        for spec in a.hybrid:
            for i, q in enumerate(qs):
                lists = [R.rank_candidates(scores[part][i], numbers, q["query"]) for part in spec.split("+")]
                base, total = R.rrf_scores(lists)
                ranked = base[np.lexsort((-base, -total))].tolist()
                met = R.query_metrics(ranked, set(q["relevant"]), a.k)
                results.append({"method": f"hybrid({spec})", "repo": repo, "query": q["query"],
                                "cluster": q["cluster"], "kind": q["kind"], **met})
        print(f"  {repo}: {len(qs)} queries, {len(docs)} candidate issues, idf fitted on {index.n}", flush=True)
    if missing:
        print(f"WARNING: {missing} relevant issues are not in the corpus")

    head = f"{'':26}{'n':>5}" + "".join(f"{m + '@' + str(a.k) if m != 'mrr' else 'mrr':>26}" for m in METRICS)
    summary = {}
    for m in methods:
        mrows = [r for r in results if r["method"] == m]
        print(f"\n=== {m} ({a.split}); mean [95% interval, clusters resampled]")
        print(head)
        pooled = fmt(mrows, a.boot, 0)
        print(f"{'pooled queries':26}{len(mrows):>5}" + "".join(f"{c:>26}" for c in pooled))
        repos = sorted({r["repo"] for r in mrows})
        macro = []
        for x in METRICS:
            mean, lo, hi = R.macro_bootstrap(
                [r[x] for r in mrows], [r["repo"] for r in mrows], [r["cluster"] for r in mrows], a.boot, 0)
            macro.append(f"{mean:.3f} [{lo:.3f}-{hi:.3f}]")
        print(f"{'macro over repos':26}{len(repos):>5}" + "".join(f"{v:>26}" for v in macro))
        summary[m] = {"pooled": pooled, "macro": macro, "by_repo": {}, "by_kind": {}}
        for repo in repos:
            sub = [r for r in mrows if r["repo"] == repo]
            summary[m]["by_repo"][repo] = {"n": len(sub), "cells": fmt(sub, a.boot, 0)}
            print(f"{repo:26}{len(sub):>5}" + "".join(f"{c:>26}" for c in summary[m]["by_repo"][repo]["cells"]))
        for kind in ("native", "label+comment", "comment_only"):
            sub = [r for r in mrows if r["kind"] == kind]
            if sub:
                summary[m]["by_kind"][kind] = {"n": len(sub), "cells": fmt(sub, a.boot, 0)}
                print(f"{'kind: ' + kind:26}{len(sub):>5}" + "".join(f"{c:>26}" for c in summary[m]["by_kind"][kind]["cells"]))

    try:
        commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        commit = None
    REPORTS.mkdir(parents=True, exist_ok=True)
    per_query = "\n".join(json.dumps(r, sort_keys=True) for r in results) + "\n"
    (REPORTS / f"b_{a.split}_queries.jsonl").write_bytes(per_query.encode("utf-8"))
    out = {"split": a.split, "k": a.k, "methods": methods, "git_commit": commit, "forced": bool(a.force),
           "idf_fitted_before": fit_before, "text": f"title + first {R.MAX_BODY_CHARS} chars of body",
           "inputs": {"pairs_v1_manifest": sha(SRC / "MANIFEST.json"), "relevance": sha(REL)},
           "queries": len(queries), "summary": summary,
           "embeddings": {n: {"meta": i["meta"], "sha256": i["sha256"]} for n, i in dense.items()}}
    report.write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"\nwrote {report}")


main()
