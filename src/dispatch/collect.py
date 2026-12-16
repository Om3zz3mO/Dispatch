"""Pure helpers for the GitHub issue collector. This module never touches the network."""

import math
import re
from collections.abc import Mapping, Sequence
from datetime import date, datetime, timedelta
from typing import Any

MAX_BODY_CHARS = 20_000
MAX_COMMENT_CHARS = 1_500
CLASS_NAMES = {"bug": "bug", "feature": "feature", "question": "question", "docs": "documentation"}

_FORWARD = re.compile(
    r"\bdup(?:licate|e)?\b[^\n]{0,40}?"
    r"(?:(?<![\w.-])(?:#|gh-)(?P<num>\d+)"
    r"|github\.com/(?P<repo>[\w.-]+/[\w.-]+)/issues/(?P<url>\d+))",
    re.IGNORECASE,
)
_REVERSED = re.compile(
    r"(?<![\w.-])(?:#|gh-)(?P<num>\d+)[^\n]{0,30}?"
    r"\bclos\w*\s+(?:this\s+)?as\s+(?:a\s+)?dup(?:licate|e)?\b",
    re.IGNORECASE,
)
_FAVOR = re.compile(
    r"\bclos\w*\s+(?:this\s+)?(?:issue\s+)?in\s+favou?r\s+of\s+(?:the\s+)?(?:more\s+)?"
    r"(?:recent\s+|newer\s+|older\s+|earlier\s+)?(?:issue\s+)?"
    r"(?<![\w.-])(?:#|gh-)(?P<num>\d+)",
    re.IGNORECASE,
)
_NEGATED = re.compile(
    r"(?:not|n't|opened|filed|created|raised)\s+(?:be\s+)?(?:a\s+|an\s+|the\s+)?(?:new\s+)?$",
    re.IGNORECASE,
)
_QUESTION = re.compile(r"^[\s)\]`*_]*\?")


def find_duplicate_target(comments: Sequence[str], own_number: int, repo: str) -> int | None:
    """Issue number a comment says this one duplicates. The latest matching comment wins.

    Crude on purpose: it skips simple negations, other repositories and self references.
    "in favor of" counts only after "closing", to avoid opinions.
    """
    for text in reversed(comments):
        hits: list[tuple[int, int]] = []
        for pattern in (_FORWARD, _REVERSED, _FAVOR):
            for m in pattern.finditer(text):
                if _NEGATED.search(text[max(0, m.start() - 20) : m.start()]):
                    continue
                if _QUESTION.match(text[m.end() :]):
                    continue
                if pattern is _FORWARD and m.group("url") is not None:
                    if (m.group("repo") or "").lower() != repo.lower():
                        continue
                    number = int(m.group("url"))
                else:
                    number = int(m.group("num"))
                if number > 0 and number != own_number:
                    hits.append((m.start(), number))
        if hits:
            return min(hits)[1]
    return None


def native_duplicate_of(events: Sequence[Mapping[str, Any]]) -> int | None:
    """Target of GitHub's own 'closed as duplicate'. The latest close event wins."""
    for event in reversed(events):
        number = (event.get("duplicateOf") or {}).get("number")
        if isinstance(number, int):
            return number
    return None


def _nodes(node: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    block = node.get(key) or {}
    return [n for n in block.get("nodes") or [] if n]


def _trunc(text: object, limit: int) -> str:
    return text[:limit] if isinstance(text, str) else ""


def parse_issue(node: Mapping[str, Any], repo: str, source: str) -> dict[str, Any]:
    number = int(node["number"])
    bodies = [str(c.get("body") or "") for c in _nodes(node, "comments")]
    return {
        "repo": repo,
        "number": number,
        "created_at": node.get("createdAt"),
        "closed_at": node.get("closedAt"),
        "state_reason": node.get("stateReason"),
        "author_association": node.get("authorAssociation"),
        "title": _trunc(node.get("title"), 1_000),
        "body": _trunc(node.get("body"), MAX_BODY_CHARS),
        "labels": [n["name"] for n in _nodes(node, "labels") if "name" in n],
        "assignees": [n["login"] for n in _nodes(node, "assignees") if "login" in n],
        "comments": [b[:MAX_COMMENT_CHARS] for b in bodies],
        "duplicate_of_native": native_duplicate_of(_nodes(node, "timelineItems")),
        "duplicate_of_comment": find_duplicate_target(bodies, number, repo),
        "sources": [source],
    }


def allocate(counts: Sequence[int], cap: int) -> list[int]:
    """Share a budget across windows in proportion to their counts.

    Every non-empty window keeps at least one, so the total can exceed the cap by up to
    the number of windows.
    """
    total = sum(counts)
    if total <= cap:
        return list(counts)
    return [min(c, max(1, round(c * cap / total))) if c else 0 for c in counts]


def merge_record(old: Mapping[str, Any], new: Mapping[str, Any]) -> dict[str, Any]:
    merged = {**new, **old}
    merged["sources"] = sorted(set(old.get("sources", [])) | set(new.get("sources", [])))
    return merged


def duplicate_target(rec: Mapping[str, Any]) -> int | None:
    value = rec.get("duplicate_of_native") or rec.get("duplicate_of_comment")
    return int(value) if value else None


def pair_kind(rec: Mapping[str, Any], dup_labels: Sequence[str]) -> str:
    """native, label+comment, comment_only, label_only or none."""
    if rec.get("duplicate_of_native"):
        return "native"
    labelled = bool(set(rec.get("labels", [])) & set(dup_labels))
    if rec.get("duplicate_of_comment"):
        return "label+comment" if labelled else "comment_only"
    return "label_only" if labelled else "none"


def classify(labels: Sequence[str], class_map: Mapping[str, Sequence[str]]) -> str | None:
    """The class name if exactly one class matches, else None (none or several)."""
    hits = {c for c in CLASS_NAMES if set(class_map.get(c, [])) & set(labels)}
    return CLASS_NAMES[next(iter(hits))] if len(hits) == 1 else None


def month_windows(start: date, end: date) -> list[tuple[date, date]]:
    out: list[tuple[date, date]] = []
    y, m = start.year, start.month
    while (y, m) <= (end.year, end.month):
        nxt = date(y + (m == 12), m % 12 + 1, 1)
        out.append((date(y, m, 1), nxt - timedelta(days=1)))
        y, m = nxt.year, nxt.month
    return out


def year_windows(start: date, end: date) -> list[tuple[date, date]]:
    return [
        (max(date(y, 1, 1), start), min(date(y, 12, 31), end))
        for y in range(start.year, end.year + 1)
    ]


def per_window_quota(total: int, windows: int) -> int:
    """Issues to keep per window, at least 1 and at most one page (100)."""
    return max(1, min(100, math.ceil(total / max(windows, 1))))


def search_query(
    repo: str,
    window: tuple[date, date],
    *,
    labels: Sequence[str] = (),
    direction: str = "asc",
) -> str:
    q = f"repo:{repo} is:issue is:closed created:{window[0]}..{window[1]}"
    if labels:
        q += " label:" + ",".join(f'"{name}"' for name in labels)
    return f"{q} sort:created-{direction}"


def seconds_until(reset_at: str, now: datetime) -> float:
    reset = datetime.fromisoformat(reset_at.replace("Z", "+00:00"))
    return max(0.0, (reset - now).total_seconds())
