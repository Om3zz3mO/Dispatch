#!/usr/bin/env python3
"""Blind hand-check of class labels. Usage: label_sheet.py make [PER_CLASS] | export [--force] | import | score"""

import collections
import json
import os
import random
import sys
from pathlib import Path

CLASSES = ["bug", "feature", "question", "documentation"]
CLEAN = Path("data/clean/task_a")
DIR = Path("data/review")
PREFIX = os.environ.get("REVIEW_PREFIX", "")
SET = DIR / f"{PREFIX}labels_set.jsonl"
VERDICTS = DIR / f"{PREFIX}labels_verdicts.jsonl"
XLSX = DIR / f"{PREFIX}labels_review.xlsx"
CHOICES = CLASSES + ["unclear"]


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def flat(text, n):
    return " ".join((text or "").split())[:n]


def make(per_class, source="train"):
    rng = random.Random(23)
    pool = collections.defaultdict(list)
    if source == "collected":
        for r in read(CLEAN / "collected.jsonl"):
            if r["fresh"]:
                r["key"] = f"{r['repo']}#{r['number']}"
                pool[r["label"]].append(("collected", r))
    else:
        for name in ("train", "val"):
            for r in read(CLEAN / f"{name}.jsonl"):
                pool[r["label"]].append((name, r))
    rows = []
    for c in CLASSES:
        for name, r in rng.sample(pool[c], per_class):
            rows.append({"key": r["key"], "from": name, "label": c,
                         "title": flat(r["title"], 200), "text": flat(r["body"], 900)})
    rng.shuffle(rows)
    for i, r in enumerate(rows):
        r["id"] = i
    DIR.mkdir(parents=True, exist_ok=True)
    SET.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    print(f"wrote {len(rows)} issues to {SET}")


def export(force):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    if XLSX.exists() and not force:
        sys.exit(f"{XLSX} already exists; it may hold your answers. Use import, or export --force to overwrite.")
    wb = Workbook()
    ws = wb.active
    ws.title = "issues"
    cols = [("id", 6), ("title", 45), ("text", 95), ("your class", 14), ("note", 30)]
    ws.append([c for c, _ in cols])
    for i, (_, width) in enumerate(cols, start=1):
        cell = ws.cell(row=1, column=i)
        ws.column_dimensions[cell.column_letter].width = width
        cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="DDDDDD")
    for r in read(SET):
        ws.append([r["id"], r["title"], r["text"], None, None])
    for row in ws.iter_rows(min_row=2):
        ws.row_dimensions[row[0].row].height = 95
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    check = DataValidation(type="list", formula1='"' + ",".join(CHOICES) + '"', allow_blank=True,
                           showErrorMessage=True, error="Pick one of the listed classes")
    ws.add_data_validation(check)
    check.add(f"D2:D{ws.max_row}")
    ws.freeze_panes = "A2"
    legend = wb.create_sheet("legend")
    for line in [
        "Pick the class you would give each issue, WITHOUT knowing the original label.",
        "bug = something that should work does not (errors, crashes, wrong results)",
        "feature = a request for new or changed behaviour",
        "question = asking how to do or understand something, or for help",
        "documentation = about the docs themselves (typos, missing or unclear documentation)",
        "unclear = could reasonably be two classes, or the text is too short to tell",
    ]:
        legend.append([line])
    legend.column_dimensions["A"].width = 100
    wb.save(XLSX)
    print(f"wrote {XLSX} with {ws.max_row - 1} issues")


def import_():
    from openpyxl import load_workbook

    ws = load_workbook(XLSX, data_only=True)["issues"]
    out, blank, bad = {}, 0, []
    for row in ws.iter_rows(min_row=2, values_only=True):
        v = str(row[3]).strip().lower() if row[3] is not None else ""
        if not v:
            blank += 1
        elif v in CHOICES:
            out[int(row[0])] = {"id": int(row[0]), "mine": v, "note": row[4] or ""}
        else:
            bad.append((row[0], row[3]))
    VERDICTS.write_text("\n".join(json.dumps(out[k]) for k in sorted(out)) + "\n", encoding="utf-8")
    print(f"imported {len(out)} answers, {blank} blank, {len(bad)} invalid {bad[:5]}")


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 1.0
    p, d = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return centre - half, centre + half


def score():
    rows = {r["id"]: r for r in read(SET)}
    mine = {v["id"]: v["mine"] for v in read(VERDICTS)}
    conf = collections.defaultdict(collections.Counter)
    for i, m in mine.items():
        conf[rows[i]["label"]][m] += 1
    print(f"{'given label':15}" + "".join(f"{c:>15}" for c in CHOICES) + f"{'agree':>8}{'interval':>14}")
    tot_a = tot_n = 0
    for c in CLASSES:
        cnt = conf[c]
        n = sum(cnt[x] for x in CLASSES)  # answers other than unclear
        lo, hi = wilson(cnt[c], n)
        tot_a, tot_n = tot_a + cnt[c], tot_n + n
        print(f"{c:15}" + "".join(f"{cnt[x]:>15}" for x in CHOICES)
              + f"{(cnt[c] / n if n else 0):>8.0%}{f'{lo:.0%}-{hi:.0%}':>14}")
    lo, hi = wilson(tot_a, tot_n)
    unclear = sum(conf[c]["unclear"] for c in CLASSES)
    print(f"{'ALL':15}" + " " * 60 + f"{tot_a / tot_n:>8.0%}{f'{lo:.0%}-{hi:.0%}':>14}   ({unclear} unclear left out)")
    print("rows = the label in the data; columns = your answer; agreement = same class among non-unclear answers")


{"make": lambda: make(int(sys.argv[2]) if len(sys.argv) > 2 else 50, sys.argv[3] if len(sys.argv) > 3 else "train"),
 "export": lambda: export("--force" in sys.argv), "import": import_, "score": score}[sys.argv[1]]()
