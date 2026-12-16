"""Pure helpers: collected issues -> duplicate edges, clusters and time splits."""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from dispatch.collect import duplicate_target, pair_kind

Node = tuple[str, int]
KIND_RANK = {"native": 0, "label+comment": 1, "comment_only": 2}


def orient(a: Node, a_created: str, b: Node, b_created: str) -> tuple[Node, Node]:
    """Return (query, original): the later-created issue is the duplicate report."""
    return (a, b) if (a_created, a[1]) >= (b_created, b[1]) else (b, a)


def build_edges(
    records: Iterable[Mapping[str, Any]], dup_labels: Mapping[str, Sequence[str]]
) -> list[dict[str, Any]]:
    """One edge per duplicate link whose two ends both have text, oriented by time."""
    by_node = {(r["repo"], int(r["number"])): r for r in records}
    edges: dict[tuple[Node, Node], dict[str, Any]] = {}
    for node, rec in by_node.items():
        target = duplicate_target(rec)
        if target is None:
            continue
        other = (node[0], target)
        if other == node or other not in by_node:
            continue
        kind = pair_kind(rec, dup_labels.get(node[0], []))
        if kind not in KIND_RANK:
            continue
        query, original = orient(node, rec["created_at"], other, by_node[other]["created_at"])
        edge = {
            "repo": node[0],
            "query": query[1],
            "original": original[1],
            "kind": kind,
            "pointed_by": node[1],
            "query_created": by_node[query]["created_at"],
            "original_created": by_node[original]["created_at"],
        }
        key = (query, original)
        if key not in edges or KIND_RANK[kind] < KIND_RANK[edges[key]["kind"]]:
            edges[key] = edge
    return sorted(edges.values(), key=lambda e: (e["repo"], e["query"], e["original"]))


def clusters(edges: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Connected components of the duplicate graph, with the earliest and latest creation time."""
    parent: dict[Node, Node] = {}
    created: dict[Node, str] = {}

    def find(x: Node) -> Node:
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for e in edges:
        q, o = (e["repo"], e["query"]), (e["repo"], e["original"])
        created[q], created[o] = e["query_created"], e["original_created"]
        parent[find(q)] = find(o)
    groups: dict[Node, list[Node]] = defaultdict(list)
    for node in parent:
        groups[find(node)].append(node)
    out = []
    for members in groups.values():
        members.sort()
        out.append(
            {
                "id": f"{members[0][0]}#{members[0][1]}",
                "repo": members[0][0],
                "members": [m[1] for m in members],
                "latest": max(created[m] for m in members),
                "earliest": min(created[m] for m in members),
            }
        )
    return sorted(out, key=lambda c: c["id"])


def split_of(created: str, val_start: str, test_start: str) -> str:
    """Time split by the latest report of a cluster. Dates are YYYY-MM-DD."""
    day = created[:10]
    if day < val_start:
        return "train"
    return "val" if day < test_start else "test"
