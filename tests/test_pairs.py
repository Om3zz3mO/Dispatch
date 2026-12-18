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


def edge(q: int, o: int, qc: str, oc: str) -> dict[str, Any]:
    return {
        "repo": "o/r",
        "query": q,
        "original": o,
        "kind": "native",
        "pointed_by": q,
        "query_created": qc,
        "original_created": oc,
    }


def select(edges: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], dict[str, int]]:
    return p.select_edges(
        edges,
        p.clusters(edges),
        val_start="2024-07-01",
        test_start="2025-04-01",
        cap=5,
        max_cluster=20,
        seed=5,
    )


def test_select_edges_window_umbrella_and_cap() -> None:
    old = "2020-01-01T00:00:00Z"
    edges = [
        edge(2, 1, old, old),  # old edge inside a test cluster: dropped by the window rule
        edge(3, 2, "2025-08-01T00:00:00Z", old),
        edge(11, 10, "2020-06-01T00:00:00Z", "2020-05-01T00:00:00Z"),
    ]
    star = [
        edge(100 + i, 99, f"2026-01-{i + 1:02d}T00:00:00Z", "2025-12-01T00:00:00Z")
        for i in range(8)
    ]
    umbrella = [
        edge(200 + i, 199, f"2026-02-{i + 1:02d}T00:00:00Z", "2025-12-01T00:00:00Z")
        for i in range(25)
    ]
    edges += star + umbrella
    kept, stats = select(edges)
    assert stats == {"edges": 36, "umbrella": 25, "window": 1, "cap": 3, "kept": 7}
    by: dict[str, list[tuple[str, int]]] = {}
    for e in kept:
        by.setdefault(e["cluster"], []).append((e["split"], e["query"]))
    assert by["o/r#1"] == [("test", 3)]
    assert by["o/r#10"] == [("train", 11)]
    assert len(by["o/r#99"]) == 5 and all(s == "test" for s, _ in by["o/r#99"])
    again, _ = select(list(reversed(edges)))
    assert again == kept  # deterministic whatever the input order
