#!/usr/bin/env python3
"""Dry run: what cleaning NLBSE'23 for task A would remove. Prints counts only, writes nothing."""

import csv
import hashlib
import re
import sys

csv.field_size_limit(sys.maxsize)

TRAIN = "data/raw/nlbse23/nlbse23-issue-classification-train.csv"
TEST = "data/raw/nlbse23/nlbse23-issue-classification-test.csv"
N24 = "data/external/nlbse24/issues_test.csv"
LABEL_LINE = re.compile(r"^[ \t]*labels\s*=\s*\[.*$", re.MULTILINE)
CLASSES = ["bug", "feature", "question", "documentation"]
BIT = {"bug": 1, "feature": 2, "question": 4, "documentation": 8, "enhancement": 2}


def scan(path, label_col):
    """Yield (label, digest of cleaned text, body had a labels block, body empty)."""
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            body = r["body"] or ""
            cleaned = LABEL_LINE.sub("", body)
            digest = hashlib.md5(((r["title"] or "") + "\x00" + cleaned).encode("utf-8", "replace")).digest()
            yield r[label_col].strip().lower(), digest, cleaned != body, not body.strip()


def tally(path, label_col):
    """digest -> (count << 4) | label mask, plus row-level counters."""
    d, rows, stripped, empty = {}, 0, 0, 0
    for label, digest, had_block, is_empty in scan(path, label_col):
        v = d.get(digest, 0)
        d[digest] = (((v >> 4) + 1) << 4) | (v & 15) | BIT[label]
        rows, stripped, empty = rows + 1, stripped + had_block, empty + is_empty
    return d, rows, stripped, empty


def popcount(x):
    return bin(x).count("1")


print("scanning NLBSE'23 test ...", flush=True)
test, test_rows, test_stripped, test_empty = tally(TEST, "labels")
print("scanning NLBSE'24 test ...", flush=True)
n24, n24_rows, _, _ = tally(N24, "label")
print("scanning NLBSE'23 train (the slow one) ...", flush=True)
train, train_rows, train_stripped, train_empty = tally(TRAIN, "labels")


def report(name, d, rows, stripped, empty):
    distinct = len(d)
    conflict_texts = sum(1 for v in d.values() if popcount(v & 15) > 1)
    conflict_rows = sum(v >> 4 for v in d.values() if popcount(v & 15) > 1)
    print(f"\n== {name}: {rows} rows")
    print(f"  distinct texts {distinct}; identical repeats {rows - distinct}")
    print(f"  texts with different labels: {conflict_texts} ({conflict_rows} rows)")
    print(f"  bodies with a pasted labels block (stripped): {stripped}; empty bodies: {empty}")


report("train", train, train_rows, train_stripped, train_empty)
report("test", test, test_rows, test_stripped, test_empty)

in_train_rows = sum(v >> 4 for h, v in test.items() if h in train)
in_train_texts = sum(1 for h in test if h in train)
print(f"\ntest rows whose cleaned text is also in train: {in_train_rows} ({in_train_texts} distinct texts), "
      f"{100 * in_train_rows / test_rows:.1f}% of test rows")
n24_in_train = sum(v >> 4 for h, v in n24.items() if h in train)
n24_in_test = sum(v >> 4 for h, v in n24.items() if h in test)
print(f"NLBSE'24 test rows (of {n24_rows}) with the same text in NLBSE'23 train: {n24_in_train}, in NLBSE'23 test: {n24_in_test}")

pool = {c: 0 for c in CLASSES}
gone_test = gone_n24 = conflict = 0
for h, v in train.items():
    if popcount(v & 15) > 1:
        conflict += 1
    elif h in test:
        gone_test += 1
    elif h in n24:
        gone_n24 += 1
    else:
        pool[CLASSES[(v & 15).bit_length() - 1]] += 1
print(f"\ntrain texts removed: conflicting labels {conflict}, text in NLBSE'23 test {gone_test}, text in NLBSE'24 test {gone_n24}")
total = sum(pool.values())
print(f"usable pool (distinct, single label, not in either test set): {total}")
for c in CLASSES:
    print(f"  {c:14} {pool[c]:8d}  {100 * pool[c] / total:5.1f}%")
clean_test = sum(1 for h, v in test.items() if h not in train and popcount(v & 15) == 1)
print(f"\nclean test (distinct, single label, text not in train): {clean_test} texts")
print(f"dict sizes: train {len(train)}, test {len(test)}")
