#!/usr/bin/env python3
"""Check that committed key files contain only ids, labels, dates and flags (no free text, no secrets)."""

import json
import re
import sys
from pathlib import Path

LABELS = {"bug", "feature", "question", "documentation", "unclear"}
KEY = re.compile(
    r"^(?:\d+-[0-9a-f]{12}(?:-r\d+)?"
    r"|[\w.-]+/[\w.-]+-\d{4}-\d{2}-\d{2}-[0-9a-f]{12}-r\d+"
    r"|[\w.-]+/[\w.-]+#\d+)$"
)
REPO = re.compile(r"^[\w.-]+/[\w.-]+$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STRING_FIELDS = {
    "key": lambda v: bool(KEY.match(v)),
    "item": lambda v: bool(KEY.match(v)),
    "label": lambda v: v in LABELS,
    "mine": lambda v: v in LABELS,
    "from": lambda v: v in {"train", "val", "collected"},
    "repo": lambda v: bool(REPO.match(v)),
    "created": lambda v: bool(DATE.match(v)),
}

files = sorted(Path("splits/task_a_v1").glob("*.jsonl")) + sorted(Path("evals/audits").glob("task_a_v1*.jsonl"))
problems = rows = 0
for path in files:
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        rows += 1
        for field, value in json.loads(line).items():
            if isinstance(value, (bool, int)):
                continue
            check = STRING_FIELDS.get(field)
            if check is None or not isinstance(value, str) or not check(value):
                problems += 1
                if problems <= 10:
                    print(f"{path}:{n}: unexpected field or value: {field}")
print(f"{len(files)} files, {rows} rows checked, {problems} unexpected values")
sys.exit(1 if problems else 0)
