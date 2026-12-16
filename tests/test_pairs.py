from typing import Any

from dispatch import pairs as p


def rec(n: int, created: str, **kw: Any) -> dict[str, Any]:
    return {"repo": "o/r", "number": n, "created_at": created, "labels": [], **kw}


RECORDS = [
    rec(1, "2020-01-01T00:00:00Z"),
    rec(2, "2020-02-01T00:00:00Z", duplicate_of_comment=1, labels=["dup"]),
    rec(3, "2020-03-01T00:00:00Z", duplicate_of_native=2),
    rec(4, "2019-01-01T00:00:00Z", duplicate_of_comment=3),  # points forward in time
    rec(5, "2021-01-01T00:00:00Z", duplicate_of_comment=99),  # original has no text
    rec(6, "2021-02-01T00:00:00Z", duplicate_of_comment=6),  # self reference
    rec(7, "2021-03-01T00:00:00Z", labels=["dup"]),  # label without target
    rec(8, "2022-01-01T00:00:00Z", duplicate_of_comment=7),
]


def test_edges_are_oriented_by_time_and_incomplete_links_dropped() -> None:
    edges = p.build_edges(RECORDS, {"o/r": ["dup"]})
    got = [(e["query"], e["original"], e["kind"]) for e in edges]
    assert got == [
        (2, 1, "label+comment"),
        (3, 2, "native"),
        (3, 4, "comment_only"),
        (8, 7, "comment_only"),
    ]


def test_clusters_merge_chains() -> None:
    clusters = p.clusters(p.build_edges(RECORDS, {"o/r": ["dup"]}))
    assert [c["members"] for c in clusters] == [[1, 2, 3, 4], [7, 8]]
    assert clusters[0]["latest"] == "2020-03-01T00:00:00Z"
    assert clusters[0]["earliest"] == "2019-01-01T00:00:00Z"


def test_better_kind_wins_on_collision() -> None:
    records = [
        rec(1, "2020-01-01T00:00:00Z", duplicate_of_native=2),
        rec(2, "2020-02-01T00:00:00Z", duplicate_of_comment=1),
    ]
    edges = p.build_edges(records, {})
    assert len(edges) == 1 and edges[0]["kind"] == "native"


def test_split_boundaries() -> None:
    assert p.split_of("2024-12-31T23:59:59Z", "2025-01-01", "2025-07-01") == "train"
    assert p.split_of("2025-01-01T00:00:00Z", "2025-01-01", "2025-07-01") == "val"
    assert p.split_of("2025-07-01T00:00:00Z", "2025-01-01", "2025-07-01") == "test"
