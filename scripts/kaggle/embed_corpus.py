#!/usr/bin/env python3
"""Embed the corpus text with a sentence-transformers model. Runs on Kaggle (GPU)."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("--text", required=True, help="corpus_text.jsonl from export_corpus_text.py")
ap.add_argument("--corpus", required=True, help="splits/pairs_v1/corpus.jsonl (to hash and align)")
ap.add_argument("--out", required=True)
ap.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
ap.add_argument("--max-seq", type=int, default=256)
ap.add_argument("--batch", type=int, default=128)
a = ap.parse_args()

import sentence_transformers  # noqa: E402
import torch  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

with open(a.text, encoding="utf-8") as f:  # iterate lines: splitlines() also splits on U+2028 and U+0085
    rows = [json.loads(line) for line in f if line.strip()]
for idx, r in enumerate(rows):
    assert r["i"] == idx, f"row {idx} is out of order"
texts = [r["text"] for r in rows]
device = "cuda" if torch.cuda.is_available() else "cpu"
print("device:", device, "| rows:", len(rows))
model = SentenceTransformer(a.model, device=device)
model.max_seq_length = a.max_seq
emb = model.encode(texts, batch_size=a.batch, normalize_embeddings=True, show_progress_bar=True, convert_to_numpy=True)
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
np.save(out / "embeddings.npy", emb.astype(np.float16))
try:
    from huggingface_hub import HfApi

    hub_sha = HfApi().model_info(a.model).sha
except Exception:  # offline or rate limited: leave it out rather than fail the run
    hub_sha = None
meta = {
    "model": a.model,
    "revision": getattr(model[0].auto_model.config, "_commit_hash", None),
    "hub_sha_at_run": hub_sha,
    "max_seq_length": a.max_seq,
    "rows": len(rows),
    "dim": int(emb.shape[1]),
    "dtype": "float16",
    "normalized": True,
    "corpus_sha256": hashlib.sha256(Path(a.corpus).read_bytes()).hexdigest(),
    "device": device,
    "sentence_transformers": sentence_transformers.__version__,
    "torch": torch.__version__,
    "created": datetime.now(timezone.utc).isoformat(),
}
(out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print(meta)
