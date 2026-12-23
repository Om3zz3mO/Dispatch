#!/usr/bin/env python3
"""Task A baselines: TF-IDF + logistic regression and MiniLM embeddings + logistic regression.

Runs on Kaggle. Writes validation predictions and probabilities only; test sets are not touched.
"""

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from dispatch.clsmetrics import CLASSES  # noqa: E402

C_GRID = [0.3, 1.0, 3.0, 10.0]
MAX_BODY = 2000  # same model input as task B: title + first 2,000 characters of the body

ap = argparse.ArgumentParser()
ap.add_argument("--data", required=True, help="folder with train.jsonl and val.jsonl")
ap.add_argument("--out", required=True)
ap.add_argument("--model", default="sentence-transformers/all-MiniLM-L6-v2")
a = ap.parse_args()

import sklearn  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import f1_score  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def text(r):
    return f"{r['title']}\n{(r['body'] or '')[:MAX_BODY]}"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


data = Path(a.data)
train, val = read(data / "train.jsonl"), read(data / "val.jsonl")
y_train = [r["label"] for r in train]
y_val = [r["label"] for r in val]
train_text, val_text = [text(r) for r in train], [text(r) for r in val]
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
print(f"train {len(train)}  val {len(val)}", flush=True)


def fit_and_save(name, x_train, x_val):
    scores, best = {}, None
    for c in C_GRID:
        clf = LogisticRegression(C=c, max_iter=3000).fit(x_train, y_train)
        score = f1_score(y_val, clf.predict(x_val), average="macro")
        scores[str(c)] = score
        print(f"{name}  C={c}  val macro-F1 {score:.4f}", flush=True)
        if best is None or score > best[0]:
            best = (score, c, clf)
    _, c, clf = best
    proba = clf.predict_proba(x_val)
    order = [list(clf.classes_).index(k) for k in CLASSES]
    pred = clf.predict(x_val)
    with open(out / f"{name}_val.jsonl", "w", encoding="utf-8") as f:
        for r, p, row in zip(val, pred, proba[:, order]):
            f.write(json.dumps({"key": r["key"], "pred": str(p), "proba": [round(float(v), 6) for v in row]}) + "\n")
    return {"chosen_C": c, "val_macro_f1_by_C": scores}


results = {}
vec = TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
x_train = vec.fit_transform(train_text)
results["tfidf_lr"] = fit_and_save("tfidf_lr", x_train, vec.transform(val_text))
results["tfidf_lr"]["features"] = x_train.shape[1]

import sentence_transformers  # noqa: E402
import torch  # noqa: E402
from sentence_transformers import SentenceTransformer  # noqa: E402

device = "cuda" if torch.cuda.is_available() else "cpu"
print("device:", device, flush=True)
model = SentenceTransformer(a.model, device=device)
model.max_seq_length = 256
encode = lambda t: model.encode(t, batch_size=128, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=True)
results["minilm_lr"] = fit_and_save("minilm_lr", encode(train_text), encode(val_text))

try:
    from huggingface_hub import HfApi

    hub_sha = HfApi().model_info(a.model).sha
except Exception:  # offline or rate limited
    hub_sha = None

meta = {
    "classes": list(CLASSES),
    "models": results,
    "encoder": a.model,
    "hub_sha_at_run": hub_sha,
    "text": f"title + first {MAX_BODY} characters of body",
    "inputs": {"train.jsonl": sha(data / "train.jsonl"), "val.jsonl": sha(data / "val.jsonl")},
    "versions": {"sklearn": sklearn.__version__, "sentence_transformers": sentence_transformers.__version__,
                 "torch": torch.__version__},
    "device": device,
    "created": datetime.now(timezone.utc).isoformat(),
}
(out / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
print("done:", out)
