#!/usr/bin/env python3
"""Score task A validation predictions against the frozen labels, with intervals."""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from dispatch import clsmetrics as M

SPLITS = Path("splits/task_a_v1")
REPORT = Path("evals/reports/a_val.json")
# NLBSE'23 training distribution as published by the competition (bug, feature, question, documentation)
NATURAL = [0.526, 0.370, 0.060, 0.044]
BALANCED = [0.25] * 4
NO_QUESTION = ("bug", "feature", "documentation")


def read(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def fmt(t):
    return f"{t[0]:.3f} [{t[1]:.3f}-{t[2]:.3f}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preds", default="data/predictions/task_a", help="folder from the Kaggle run")
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    folder = Path(a.preds)
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    labels = {r["key"]: r["label"] for r in read(SPLITS / "val_keys.jsonl")}
    keys = sorted(labels)
    truth = M.encode([labels[k] for k in keys])

    preds = {}
    for name in meta["models"]:
        rows = {r["key"]: r for r in read(folder / f"{name}_val.jsonl")}
        if set(rows) != set(labels):
            raise SystemExit(f"{name}: predictions do not cover exactly the frozen validation keys")
        preds[name] = M.encode([rows[k]["pred"] for k in keys])
        proba = np.array([rows[k]["proba"] for k in keys])
        preds[f"{name} (prior-corrected)"] = M.prior_corrected(proba, NATURAL, BALANCED)

    stats = {
        "macro-F1": M.macro_f1,
        "macro-F1 without question": lambda cm: M.macro_f1(cm, NO_QUESTION),
        "micro-F1": M.micro_f1,
    }
    report = {"split": "val", "n": len(keys), "predictions_meta": meta, "models": {}, "paired": {},
              "labels_file_sha256": hashlib.sha256((SPLITS / "val_keys.jsonl").read_bytes()).hexdigest()}
    for name, pred in preds.items():
        cm = M.confusion(truth, pred)
        precision, recall, f1 = M.per_class(cm)
        entry = {k: fmt(M.bootstrap(truth, [pred], fn, a.boot)[0]) for k, fn in stats.items()}
        entry["per_class"] = {c: {"precision": round(float(precision[i]), 3), "recall": round(float(recall[i]), 3),
                                  "f1": round(float(f1[i]), 3)} for i, c in enumerate(M.CLASSES)}
        entry["confusion"] = cm.tolist()
        report["models"][name] = entry
        print(f"\n== {name}")
        for k in stats:
            print(f"  {k:28} {entry[k]}")
        print("  per class (P / R / F1):")
        for c, v in entry["per_class"].items():
            print(f"    {c:15} {v['precision']:.3f} / {v['recall']:.3f} / {v['f1']:.3f}")

    names = list(meta["models"])
    if len(names) == 2:
        x, y = names
        print(f"\npaired difference, {x} minus {y}")
        for k, fn in stats.items():
            diff = M.bootstrap(truth, [preds[x], preds[y]], fn, a.boot)[2]
            report["paired"][f"{x} - {y}: {k}"] = fmt(diff)
            print(f"  {k:28} {diff[0]:+.3f} [{diff[1]:+.3f}, {diff[2]:+.3f}]")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_bytes((json.dumps(report, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print(f"\nwrote {REPORT}")


main()
