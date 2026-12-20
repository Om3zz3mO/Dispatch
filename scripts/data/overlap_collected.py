#!/usr/bin/env python3
"""How many of our collected issues also appear in NLBSE'23 (train or test)? Prints counts only."""

import collections
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

csv.field_size_limit(sys.maxsize)

TRAIN = "data/raw/nlbse23/nlbse23-issue-classification-train.csv"
TEST = "data/raw/nlbse23/nlbse23-issue-classification-test.csv"
RAW = Path("data/raw/github")
LABEL_LINE = re.compile(r"^[ \t]*labels\s*=\s*\[.*$", re.MULTILINE)
MAX_BODY = 20_000  # the collector truncated bodies here, so longer ones cannot match


def digest(title, body):
    cleaned = LABEL_LINE.sub("", body or "")
    return hashlib.md5(((title or "") + "\x00" + cleaned).encode("utf-8", "replace")).digest()


nl = {}
for path, flag in ((TRAIN, 1), (TEST, 2)):
    print("reading", path, flush=True)
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            d = digest(r["title"], r["body"])
            nl[d] = nl.get(d, 0) | flag
print(f"NLBSE'23 distinct texts: {len(nl)}\n")

by_year = collections.defaultdict(lambda: [0, 0])
print(f"{'repo':28}{'issues':>8}{'in NLBSE23':>12}{'share':>8}   created 2023 or later: issues / matched")
tot = [0, 0, 0, 0]
for path in sorted(RAW.glob("*.jsonl")):
    n = hit = late = late_hit = 0
    repo = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            repo = r["repo"]
            if len(r["body"] or "") >= MAX_BODY:
                continue
            matched = digest(r["title"], r["body"]) in nl
            year = r["created_at"][:4]
            n, hit = n + 1, hit + matched
            by_year[year][0] += 1
            by_year[year][1] += matched
            if year >= "2023":
                late, late_hit = late + 1, late_hit + matched
    tot = [tot[0] + n, tot[1] + hit, tot[2] + late, tot[3] + late_hit]
    print(f"{repo:28}{n:8d}{hit:12d}{100 * hit / max(n, 1):7.1f}%   {late} / {late_hit}")
print(f"{'TOTAL':28}{tot[0]:8d}{tot[1]:12d}{100 * tot[1] / max(tot[0], 1):7.1f}%   {tot[2]} / {tot[3]}")
print("\nmatches by creation year (issues, matched):")
print("  " + "  ".join(f"{y}: {v[0]}/{v[1]}" for y, v in sorted(by_year.items())))
