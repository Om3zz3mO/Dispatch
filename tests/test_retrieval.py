import numpy as np
import pytest

from dispatch import retrieval as r

DOCS = [
    "app crashes when saving a large file to disk",
    "crash on save with big files",
    "dark mode colours look wrong in the settings page",
    "add support for exporting charts as png",
    "saving file crashes the app",
]


def test_tokenize() -> None:
    assert r.tokenize("Crash in v1.2: a File_Save!") == ["crash", "in", "v1", "file", "save"]
    assert r.doc_text("T", "b" * 5000).count("b") == r.MAX_BODY_CHARS


def build() -> tuple[r.Index, list[list[str]]]:
    toks = [r.tokenize(d) for d in DOCS]
    return r.Index(toks), toks


def test_tfidf_prefers_the_related_document() -> None:
    index, toks = build()
    x = index.tfidf(index.counts(toks))
    scores = (x @ x[0].T).toarray().ravel()
    assert scores[0] == pytest.approx(1.0)
    assert int(np.argsort(-scores)[1]) == 4  # shares most words
    assert scores[1] == 0.0  # crash/save/files never match crashes/saving/file: no stemming
    assert scores[2] < scores[4]


def test_bm25_matches_rank_bm25() -> None:
    bm25 = pytest.importorskip("rank_bm25")
    index, toks = build()
    lengths = [len(t) for t in toks]
    w = index.bm25_docs(index.counts(toks), lengths)
    query = r.tokenize("saving a big file crashes the app app")
    ours = (index.counts([query]) @ w.T).toarray().ravel()
    ref = bm25.BM25Okapi(toks).get_scores(query)
    assert np.allclose(ours, ref)


def test_ranking_only_uses_older_issues_and_breaks_ties_by_recency() -> None:
    numbers = np.array([10, 20, 30, 40, 50])
    scores = np.array([0.0, 0.5, 0.5, 0.9, 0.9])
    assert list(r.rank_candidates(scores, numbers, 40)) == [30, 20, 10]
    assert list(r.rank_candidates(scores, numbers, 100)) == [50, 40, 30, 20, 10]


def test_metrics() -> None:
    m = r.query_metrics([9, 8, 7, 6, 5, 4, 3], {7, 3, 99}, k=5)
    assert m["hit"] == 1.0
    assert m["recall"] == pytest.approx(1 / 3)
    assert m["precision"] == pytest.approx(1 / 5)
    assert m["mrr"] == pytest.approx(1 / 3)
    assert r.query_metrics([1, 2], {5}, k=5)["mrr"] == 0.0


def test_cluster_bootstrap() -> None:
    values = [1.0, 1.0, 0.0, 0.0, 1.0, 0.0]
    clusters = ["a", "a", "b", "b", "c", "d"]
    mean, lo, hi = r.cluster_bootstrap(values, clusters, n_boot=200, seed=1)
    assert mean == pytest.approx(0.5) and lo <= mean <= hi
    assert r.cluster_bootstrap(values, clusters, n_boot=200, seed=1) == (mean, lo, hi)
    assert np.isnan(r.cluster_bootstrap([], [])[0])


def test_terms_unseen_in_the_fit_set_still_match() -> None:
    fit = [r.tokenize(d) for d in DOCS]
    later = [
        r.tokenize("exporting charts crashes with zyxwv error"),
        r.tokenize("zyxwv error again"),
    ]
    index = r.Index(fit, later)
    assert "zyxwv" in index.vocab and index.df[index.vocab["zyxwv"]] == 0
    x = index.tfidf(index.counts(later))
    assert (x @ x[0].T).toarray()[1, 0] > 0.3  # the new term links the two later documents


def test_rrf_prefers_items_ranked_high_by_both() -> None:
    a = np.array([5, 3, 9, 1])  # best first
    b = np.array([3, 5, 1, 9])
    base, total = r.rrf_scores([a, b])
    assert list(base) == [1, 3, 5, 9]
    best = base[np.lexsort((-base, -total))]
    assert set(best[:2]) == {3, 5}
    only_a = r.rrf_scores([a])[1]
    assert only_a[list(base).index(5)] > only_a[list(base).index(9)]


def test_macro_bootstrap_weights_repos_equally() -> None:
    values = [1.0] * 10 + [0.0] * 2
    repos = ["big"] * 10 + ["small"] * 2
    clusters = [f"b{i}" for i in range(10)] + ["s0", "s1"]
    mean, lo, hi = r.macro_bootstrap(values, repos, clusters, n_boot=300, seed=2)
    assert mean == pytest.approx(0.5) and lo <= mean <= hi
    assert r.macro_bootstrap(values, repos, clusters, n_boot=300, seed=2) == (mean, lo, hi)
