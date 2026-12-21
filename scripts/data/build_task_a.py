#!/usr/bin/env python3
"""Build the task A datasets from NLBSE'23, NLBSE'24 and our collected issues.

Without --write it only prints the plan. With --write it writes text files under
data/clean/task_a/ (private, gitignored) and key lists under splits/task_a_v1/ (committed).
"""

import argparse
import collections
import csv
import hashlib
import json
import random
import re
import sys
from datetime import date
from pathlib import Path

from dispatch import collect as C

csv.field_size_limit(sys.maxsize)

TRAIN = "data/raw/nlbse23/nlbse23-issue-classification-train.csv"
TEST = "data/raw/nlbse23/nlbse23-issue-classification-test.csv"
N24 = "data/external/nlbse24/issues_test.csv"
RAW = Path("data/raw/github")
MAP = json.loads(Path("scripts/data/label_map.json").read_text(encoding="utf-8"))
OUT = Path("data/clean/task_a")
CLASSES = ["bug", "feature", "question", "documentation"]
BIT = {"bug": 1, "feature": 2, "question": 4, "documentation": 8, "enhancement": 2}
LABEL_LINE = re.compile(r"^[ \t]*labels\s*=\s*\[.*$", re.MULTILINE)
MAX_TEXT = 4000
A_REPOS = ["apache/airflow", "denoland/deno", "kubernetes/kubernetes", "microsoft/vscode",
           "nodejs/node", "numpy/numpy", "pandas-dev/pandas", "scikit-learn/scikit-learn"]
UNSEEN = {"numpy/numpy", "apache/airflow"}  # no verbatim matches in NLBSE'23: treated as unseen repos
FRESH_FROM = "2023-01-01"


def digest(title, body):
    cleaned = LABEL_LINE.sub("", body or "")
    return hashlib.md5(((title or "") + "\x00" + cleaned).encode("utf-8", "replace")).digest(), cleaned


def rows(path, label_col):
    with open(path, newline="", encoding="utf-8") as f:
        for idx, r in enumerate(csv.DictReader(f)):
            d, cleaned = digest(r["title"], r["body"])
            yield idx, r, r[label_col].strip().lower(), d, cleaned


def popcount(x):
    return bin(x).count("1")


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dump(path, items):
    text = "\n".join(json.dumps(r, sort_keys=True) for r in items) + "\n"
    Path(path).write_bytes(text.encode("utf-8"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-class", type=int, default=10000)
    ap.add_argument("--val", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--version", default="task_a_v1")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    splits = Path("splits") / a.version
    if a.write and splits.exists():
        sys.exit(f"{splits} exists: frozen versions are never overwritten; use a new --version")

    print("reading NLBSE'23 test and NLBSE'24 test ...", flush=True)
    test_val = {}
    for _, _, label, d, _ in rows(TEST, "labels"):
        v = test_val.get(d, 0)
        test_val[d] = (((v >> 4) + 1) << 4) | (v & 15) | BIT[label]
    n24_digests = {d for _, _, _, d, _ in rows(N24, "label")}

    print("reading NLBSE'23 train (slow) ...", flush=True)
    val, first = {}, {}
    for idx, _, label, d, _ in rows(TRAIN, "labels"):
        v = val.get(d, 0)
        val[d] = (((v >> 4) + 1) << 4) | (v & 15) | BIT[label]
        first.setdefault(d, idx)

    print("reading collected issues ...", flush=True)
    collected, dropped_overlap = [], 0
    for path in sorted(RAW.glob("*.jsonl")):
        with open(path, encoding="utf-8") as f:
            for line in f:
                r = json.loads(line)
                if r["repo"] not in A_REPOS:
                    continue
                cls = C.classify(r["labels"], MAP[r["repo"]])
                if cls is None:
                    continue
                d, _ = digest(r["title"], r["body"])
                fresh = r["created_at"][:10] >= FRESH_FROM
                unseen = r["repo"] in UNSEEN
                if not (fresh or unseen):
                    continue
                if d in val or d in test_val:
                    dropped_overlap += 1
                    continue
                collected.append({"repo": r["repo"], "number": r["number"], "created": r["created_at"][:10],
                                  "label": cls, "fresh": fresh, "unseen": unseen, "digest": d,
                                  "title": (r["title"] or "")[:1000], "body": (r["body"] or "")[:MAX_TEXT]})
    excluded = set(test_val) | n24_digests | {c["digest"] for c in collected}

    pool = {c: [] for c in CLASSES}
    for d, v in val.items():
        if popcount(v & 15) == 1 and d not in excluded:
            pool[CLASSES[(v & 15).bit_length() - 1]].append(first[d])
    for c in CLASSES:
        pool[c].sort()
    rng = random.Random(a.seed)
    union = sorted(i for c in CLASSES for i in pool[c])
    val_idx = set(rng.sample(union, a.val))
    train_idx = set()
    for c in CLASSES:
        train_idx.update(rng.sample([i for i in pool[c] if i not in val_idx], a.per_class))
    print("\nusable pool:", {c: len(pool[c]) for c in CLASSES})
    print("train:", len(train_idx), "| validation:", len(val_idx),
          {c: sum(1 for i in pool[c] if i in val_idx) for c in CLASSES})
    print(f"collected: {len(collected)} issues kept, {dropped_overlap} dropped because their text is in NLBSE'23")
    for name, sel in (("fresh (2023+)", [c for c in collected if c["fresh"]]),
                      ("unseen repos (numpy, airflow)", [c for c in collected if c["unseen"]])):
        print(f"  {name}: {len(sel)}  by class {dict(sorted(collections.Counter(c['label'] for c in sel).items()))}")
        print("    by repo", dict(sorted(collections.Counter(c["repo"] for c in sel).items())))
    if not a.write:
        print("\nplan only; nothing written (use --write)")
        return

    OUT.mkdir(parents=True, exist_ok=True)
    splits.mkdir(parents=True)
    selected = train_idx | val_idx
    train_rows, val_rows = [], []
    for idx, r, label, d, cleaned in rows(TRAIN, "labels"):
        if idx in selected:
            item = {"key": f"{r['id']}-{d.hex()[:12]}", "id": r["id"], "label": label,
                    "title": (r["title"] or "")[:1000], "body": cleaned[:MAX_TEXT]}
            (val_rows if idx in val_idx else train_rows).append(item)
    train_rows.sort(key=lambda x: x["key"])
    val_rows.sort(key=lambda x: x["key"])

    test_rows, seen = [], set()
    for idx, r, label, d, cleaned in rows(TEST, "labels"):
        tv = test_val[d]
        test_rows.append({"key": f"{r['id']}-{d.hex()[:12]}-r{idx}", "label": label,
                          "title": (r["title"] or "")[:1000], "body": cleaned[:MAX_TEXT],
                          "in_train": d in val, "repeat": d in seen, "conflict": popcount(tv & 15) > 1})
        seen.add(d)
    n24_rows = []
    for idx, r, label, d, cleaned in rows(N24, "label"):
        n24_rows.append({"key": f"{r['repo']}-{r['created_at'][:10]}-{d.hex()[:12]}-r{idx}",
                         "repo": r["repo"], "label": "feature" if label == "enhancement" else label,
                         "title": (r["title"] or "")[:1000], "body": cleaned[:MAX_TEXT], "in_nlbse23_train": d in val})
    coll = [{k: v for k, v in c.items() if k != "digest"} for c in collected]
    coll.sort(key=lambda c: (c["repo"], c["number"]))

    dump(OUT / "train.jsonl", train_rows)
    dump(OUT / "val.jsonl", val_rows)
    dump(OUT / "test_official.jsonl", test_rows)
    dump(OUT / "nlbse24_test.jsonl", n24_rows)
    dump(OUT / "collected.jsonl", coll)

    key_files = {
        "train_keys.jsonl": [{"key": x["key"], "label": x["label"]} for x in train_rows],
        "val_keys.jsonl": [{"key": x["key"], "label": x["label"]} for x in val_rows],
        "test_official_keys.jsonl": [{k: x[k] for k in ("key", "label", "in_train", "repeat", "conflict")} for x in test_rows],
        "nlbse24_test_keys.jsonl": [{k: x[k] for k in ("key", "repo", "label", "in_nlbse23_train")} for x in n24_rows],
        "collected_keys.jsonl": [{k: x[k] for k in ("repo", "number", "created", "label", "fresh", "unseen")} for x in coll],
    }
    files = {}
    for name, items in key_files.items():
        dump(splits / name, items)
        files[name] = sha_file(splits / name)
    clean_test = sum(1 for x in test_rows if not (x["in_train"] or x["repeat"] or x["conflict"]))
    manifest = {
        "version": a.version, "frozen_on": date.today().isoformat(),
        "params": {"per_class": a.per_class, "val": a.val, "seed": a.seed, "fresh_from": FRESH_FROM,
                   "unseen_repos": sorted(UNSEEN), "text_clip_chars": MAX_TEXT},
        "counts": {"train": len(train_rows), "val": len(val_rows), "test_official": len(test_rows),
                   "test_clean": clean_test, "nlbse24_test": len(n24_rows), "collected": len(coll)},
        "files": files,
        "inputs": {p: sha_file(Path(p)) for p in (TRAIN, TEST, N24, "scripts/data/label_map.json")}
                  | {f"data/raw/github/{p.name}": sha_file(p) for p in sorted(RAW.glob("*.jsonl"))},
    }
    (splits / "MANIFEST.json").write_bytes((json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("\nwritten:", manifest["counts"])


main()
