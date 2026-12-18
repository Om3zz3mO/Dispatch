#!/usr/bin/env python3
"""Export the review set to Excel and import the verdicts back.

Usage: review_xlsx.py export [--force] | import
"""

import collections
import json
import os
import sys
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

DIR = Path("data/review")
PREFIX = os.environ.get("REVIEW_PREFIX", "")
SET = DIR / f"{PREFIX}set.jsonl"
VERDICTS = DIR / f"{PREFIX}verdicts.jsonl"
XLSX = DIR / f"{PREFIX}review.xlsx"
VALID = {"y", "n", "r", "u"}
COLUMNS = [
    ("id", 6), ("repo", 22), ("later #", 9), ("earlier #", 9), ("later link", 8), ("earlier link", 8),
    ("later title", 38), ("earlier title", 38), ("later text", 60), ("earlier text", 60),
    ("evidence", 45), ("verdict", 9), ("note", 30),
]
VERDICT_COL = [c for c, _ in COLUMNS].index("verdict") + 1


def read(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def export(force):
    if XLSX.exists() and not force:
        sys.exit(f"{XLSX} already exists; it may hold your verdicts. Use import, or export --force to overwrite.")
    wb = Workbook()
    ws = wb.active
    ws.title = "pairs"
    ws.append([name for name, _ in COLUMNS])
    for i, (_, width) in enumerate(COLUMNS, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = width
        ws.cell(row=1, column=i).font = Font(bold=True)
        ws.cell(row=1, column=i).fill = PatternFill("solid", fgColor="DDDDDD")
    for r in read(SET):
        url = f"https://github.com/{r['repo']}/issues/"
        ws.append([
            r["id"], r["repo"], r["query"], r["original"],
            f'=HYPERLINK("{url}{r["query"]}","open")', f'=HYPERLINK("{url}{r["original"]}","open")',
            r["query_title"], r["original_title"], r["query_body"], r["original_body"], r["evidence"], None, None,
        ])
    for row in ws.iter_rows(min_row=2):
        ws.row_dimensions[row[0].row].height = 115
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    check = DataValidation(type="list", formula1='"y,n,r,u"', allow_blank=True, showErrorMessage=True,
                           errorTitle="verdict", error="Use y, n, r or u")
    ws.add_data_validation(check)
    letter = ws.cell(row=1, column=VERDICT_COL).column_letter
    check.add(f"{letter}2:{letter}{ws.max_row}")
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    legend = wb.create_sheet("legend")
    for line in [
        "verdict: y = same underlying problem (one fix would close both)",
        "         n = different problems",
        "         r = related but separate (same area, different request or symptom)",
        "         u = cannot tell from the excerpts (open the links first)",
        "'later' is the newer report, 'earlier' the older one; evidence shows why the pair was proposed.",
        "Fill only the verdict (and optionally note) column. Save as xlsx.",
    ]:
        legend.append([line])
    legend.column_dimensions["A"].width = 100
    wb.save(XLSX)
    print(f"wrote {XLSX} with {ws.max_row - 1} pairs")


def import_():
    ws = load_workbook(XLSX, data_only=True)["pairs"]
    header = [c.value for c in ws[1]]
    idx = {name: header.index(name) for name in ("id", "verdict", "note")}
    old = {v["id"]: v for v in read(VERDICTS)} if VERDICTS.exists() else {}
    blank, bad, found = 0, [], {}
    for row in ws.iter_rows(min_row=2, values_only=True):
        raw = row[idx["verdict"]]
        v = str(raw).strip().lower() if raw is not None else ""
        if not v:
            blank += 1
        elif v in VALID:
            found[int(row[idx["id"]])] = {"id": int(row[idx["id"]]), "verdict": v, "note": row[idx["note"]] or ""}
        else:
            bad.append((row[idx["id"]], raw))
    merged = {**old, **found}
    VERDICTS.write_text("\n".join(json.dumps(v) for _, v in sorted(merged.items())) + "\n", encoding="utf-8")
    print(f"imported {len(found)} verdicts ({len(merged)} in total), {blank} still blank, {len(bad)} invalid {bad[:5]}")
    print("counts:", dict(collections.Counter(v["verdict"] for v in merged.values())))


{"export": lambda: export("--force" in sys.argv), "import": import_}[sys.argv[1]]()