#!/usr/bin/env python3
"""Hand-check duplicate pairs. Usage: review_pairs.py make [N_PER_KIND] | run | score"""

import collections
import json
import os
import random
import sys
from pathlib import Path

from dispatch import collect as C

RAW = Path("data/raw/github")
EDGES = Path("data/pairs/edges.jsonl")
DIR = Path("data/review")
PREFIX = os.environ.get("REVIEW_PREFIX", "")
SET, VERDICTS = DIR / f"{PREFIX}set.jsonl", DIR / f"{PREFIX}verdicts.jsonl"
KINDS = ["native", "label+comment", "comment_only"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def flat(text, n):
    return " ".join((text or "").split())[:n]


def make(per_kind):
    edges = read(EDGES)
    rng = random.Random(11)
    chosen = []
    for kind in KINDS:
        by_repo = collections.defaultdict(list)
        for e in edges:
            if e["kind"] == kind:
                by_repo[e["repo"]].append(e)
        for v in by_repo.values():
            rng.shuffle(v)
        picked, repos = [], sorted(by_repo)
        while len(picked) < per_kind and any(by_repo[r] for r in repos):
            for r in repos:
                if by_repo[r] and len(picked) < per_kind:
                    picked.append(by_repo[r].pop())
        chosen += picked
    need = {(e["repo"], n) for e in chosen for n in (e["query"], e["original"], e["pointed_by"])}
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
            p = recs[(e["repo"], e["pointed_by"])]
            evidence = next(
                (flat(t, 220) for t in reversed(p["comments"])
                 if C.find_duplicate_target([t], p["number"], p["repo"])), "")
        rows.append({"id": i, "kind": e["kind"], "repo": e["repo"], "query": e["query"],
                     "original": e["original"], "query_title": q["title"], "original_title": o["title"],
                     "query_body": flat(q["body"], 350), "original_body": flat(o["body"], 350),
                     "evidence": evidence})
    DIR.mkdir(parents=True, exist_ok=True)
    SET.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} pairs to {SET}: {dict(collections.Counter(r['kind'] for r in rows))}")


def run():
    rows = read(SET)
    done = {v["id"] for v in read(VERDICTS)} if VERDICTS.exists() else set()
    todo = [r for r in rows if r["id"] not in done]
    print(f"{len(done)} done, {len(todo)} to go.  y = same problem, n = different, "
          "r = related but not a duplicate, u = unsure, q = quit (progress is saved)")
    for r in todo:
        print("\n" + "=" * 100)
        print(f"[{r['id'] + 1}/{len(rows)}] {r['repo']}  later #{r['query']}  vs  earlier #{r['original']}")
        print("LATER   :", r["query_title"], "\n          ", r["query_body"])
        print("EARLIER :", r["original_title"], "\n          ", r["original_body"])
        print("EVIDENCE:", r["evidence"])
        while True:
            v = input("same problem? [y/n/r/u/q] ").strip().lower()
            if v in {"y", "n", "r", "u", "q"}:
                break
        if v == "q":
            return
        with VERDICTS.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"id": r["id"], "verdict": v}) + "\n")


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return centre - half, centre + half


def score():
    rows = {r["id"]: r for r in read(SET)}
    counts = collections.defaultdict(collections.Counter)
    for v in read(VERDICTS):
        counts[rows[v["id"]]["kind"]][v["verdict"]] += 1
        counts["ALL"][v["verdict"]] += 1
    print(f"{'kind':16}{'y':>4}{'n':>4}{'r':>4}{'u':>4}{'precision':>12}{'95% interval':>18}")
    for kind in KINDS + ["ALL"]:
        c = counts[kind]
        judged = c["y"] + c["n"] + c["r"]
        lo, hi = wilson(c["y"], judged)
        prec = f"{c['y'] / judged:.0%}" if judged else "-"
        print(f"{kind:16}{c['y']:>4}{c['n']:>4}{c['r']:>4}{c['u']:>4}{prec:>12}{f'{lo:.0%}-{hi:.0%}':>18}")
    print("precision = y / (y + n + r); unsure answers are left out")


{"make": lambda: make(int(sys.argv[2]) if len(sys.argv) > 2 else 40), "run": run, "score": score}[sys.argv[1]]()