"""Fail if the agent instruction files drift apart."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAX_LINES = 200


def problems() -> list[str]:
    errors: list[str] = []
    agents = ROOT / "AGENTS.md"
    if not agents.exists():
        return ["AGENTS.md is missing"]
    n = len(agents.read_text(encoding="utf-8").splitlines())
    if n > MAX_LINES:
        errors.append(f"AGENTS.md has {n} lines (limit {MAX_LINES})")

    claude = ROOT / "CLAUDE.md"
    lines = claude.read_text(encoding="utf-8").splitlines() if claude.exists() else []
    if not any(line.strip() == "@AGENTS.md" for line in lines):
        errors.append("CLAUDE.md must contain a line '@AGENTS.md'")

    gemini = ROOT / ".gemini" / "settings.json"
    try:
        names = json.loads(gemini.read_text(encoding="utf-8"))["context"]["fileName"]
    except (OSError, KeyError, ValueError) as exc:
        errors.append(f".gemini/settings.json unreadable or missing context.fileName: {exc}")
    else:
        if "AGENTS.md" not in names:
            errors.append(".gemini/settings.json context.fileName must include AGENTS.md")
    return errors


def main() -> int:
    errors = problems()
    for e in errors:
        print("agent-files:", e)
    if not errors:
        print("agent-files: ok")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
