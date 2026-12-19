#!/usr/bin/env python3
"""Write the model input text of every frozen corpus issue, in corpus order, for embedding on Kaggle."""

import json
from pathlib import Path

from dispatch import retrieval as R

SRC = Path("splits/pairs_v1")
RAW = Path("data/raw/github")
OUT = Path("data/export")


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


corpus = read(SRC / "corpus.jsonl")
need = {(r["repo"], r["number"]) for r in corpus}
text = {}
for path in sorted(RAW.glob("*.jsonl")):
    for line in path.read_text(encoding="utf-8").splitlines():
        rec = json.loads(line)
        key = (rec["repo"], rec["number"])
        if key in need:
            text[key] = R.doc_text(rec["title"], rec["body"])
OUT.mkdir(parents=True, exist_ok=True)
with (OUT / "corpus_text.jsonl").open("w", encoding="utf-8", newline="\n") as f:
    for i, r in enumerate(corpus):
        row = {"i": i, "repo": r["repo"], "number": r["number"], "text": text[(r["repo"], r["number"])]}
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
size = (OUT / "corpus_text.jsonl").stat().st_size / 1e6
print(f"wrote {len(corpus)} issues to {OUT / 'corpus_text.jsonl'} ({size:.0f} MB)")
