#!/usr/bin/env python3
"""Check downloaded datasets against the hashes recorded in data/registry.yaml."""

import hashlib
import subprocess
from pathlib import Path

import yaml

REG = {
    x["id"]: x
    for x in yaml.safe_load(Path("data/registry.yaml").read_text(encoding="utf-8"))["sources"]
}
N23 = "data/raw/nlbse23/nlbse23-issue-classification-%s.csv"
FILES = [
    ("nlbse23", "sha256_train_csv", N23 % "train"),
    ("nlbse23", "sha256_test_csv", N23 % "test"),
    ("nlbse24", "sha256_train_csv", "data/external/nlbse24/issues_train.csv"),
    ("nlbse24", "sha256_test_csv", "data/external/nlbse24/issues_test.csv"),
    ("logchunks", "sha256_zip", "data/external/logchunks/LogChunks.zip"),
]
CI_REPAIR = "1ba2bff86f6379da309d5970a33fdf20d3675029606696cdbb0a7012cec4fe0d"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(label: str, want: str | None, path: str) -> None:
    p = Path(path)
    if not want:
        status = "no hash recorded"
    elif not p.exists():
        status = "MISSING"
    else:
        status = "ok" if sha256(p) == want else "MISMATCH"
    print(f"{status:18} {label}")


for source, field, name in FILES:
    check(f"{source} {field.removeprefix('sha256_')}", REG[source].get(field), name)
check("ci_repair test.jsonl", CI_REPAIR, "data/external/ci_repair/test.jsonl")
head = subprocess.run(
    ["git", "-C", "data/external/gitbugs/repo", "rev-parse", "HEAD"],
    capture_output=True, text=True, check=False,
).stdout.strip()
want = REG["gitbugs_vscode"].get("git_commit")
print(f"{'ok' if head and head == want else 'MISMATCH/MISSING':18} gitbugs commit")
