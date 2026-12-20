"""Lexical retrieval baselines (TF-IDF cosine, BM25) and ranking metrics (numpy, scipy)."""

import re
from collections import Counter
from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy import sparse

MAX_BODY_CHARS = 2000
_TOKEN = re.compile(r"[a-z0-9]+")


def doc_text(title: str, body: str) -> str:
    return f"{title}\n{(body or '')[:MAX_BODY_CHARS]}"


def tokenize(text: str) -> list[str]:
    return [t for t in _TOKEN.findall(text.lower()) if len(t) > 1]


class Index:
    """Term statistics fitted on one set of documents and applied to any documents."""

    def __init__(
        self, fit_docs: Sequence[Sequence[str]], extra_docs: Sequence[Sequence[str]] = ()
    ) -> None:
        """Document frequencies come from fit_docs only; extra_docs only add vocabulary.

        A term that never occurs in fit_docs gets document frequency 0, so it is treated as
        rare and still matches, which is what a live system would do with a new word.
        """
        df: Counter[str] = Counter()
        for tokens in fit_docs:
            df.update(set(tokens))
        terms = set(df)
        for tokens in extra_docs:
            terms.update(tokens)
        ordered = sorted(terms)
        self.vocab = {t: i for i, t in enumerate(ordered)}
        self.n = len(fit_docs)
        self.df = np.array([df.get(t, 0) for t in ordered], dtype=np.float64)
        total = sum(len(d) for d in fit_docs)
        self.avgdl = total / self.n if self.n else 1.0

    def counts(self, docs: Sequence[Sequence[str]]) -> Any:
        indptr: list[int] = [0]
        indices: list[int] = []
        data: list[float] = []
        for tokens in docs:
            c = Counter(self.vocab[t] for t in tokens if t in self.vocab)
            indices.extend(c.keys())
            data.extend(c.values())
            indptr.append(len(indices))
        shape = (len(docs), len(self.vocab))
        return sparse.csr_matrix((data, indices, indptr), shape=shape, dtype=np.float64)

    def tfidf(self, counts: Any) -> Any:
        """Sublinear tf, smoothed idf, rows scaled to unit length (cosine similarity)."""
        idf = np.log((1 + self.n) / (1 + self.df)) + 1.0
        m = counts.tocsr(copy=True)
        m.data = 1.0 + np.log(m.data)
        m = sparse.csr_matrix(m.multiply(idf))
        norms = np.sqrt(np.asarray(m.multiply(m).sum(axis=1)).ravel())
        norms[norms == 0] = 1.0
        return sparse.csr_matrix(sparse.diags(1.0 / norms) @ m)

    def bm25_docs(
        self,
        counts: Any,
        lengths: Sequence[int],
        k1: float = 1.5,
        b: float = 0.75,
        epsilon: float = 0.25,
    ) -> Any:
        """Okapi BM25 weights per (document, term), as in the rank_bm25 package."""
        idf = np.log((self.n - self.df + 0.5) / (self.df + 0.5))
        idf = np.where(idf < 0, epsilon * float(idf.mean()), idf)
        coo = counts.tocoo()
        dl = np.asarray(lengths, dtype=np.float64)[coo.row]
        tf = coo.data
        weight = idf[coo.col] * tf * (k1 + 1) / (tf + k1 * (1 - b + b * dl / self.avgdl))
        return sparse.csr_matrix((weight, (coo.row, coo.col)), shape=counts.shape)


def rank_candidates(scores: Any, numbers: Any, query_number: int) -> Any:
    """Candidate issue numbers, best first. Only older issues; ties go to the more recent."""
    ok = numbers < query_number
    cand, sc = numbers[ok], scores[ok]
    return cand[np.lexsort((-cand, -sc))]


def query_metrics(ranked: Sequence[int], relevant: set[int], k: int = 5) -> dict[str, float]:
    hits = sum(1 for n in ranked[:k] if n in relevant)
    rr = 0.0
    for i, n in enumerate(ranked, start=1):
        if n in relevant:
            rr = 1.0 / i
            break
    return {
        "recall": hits / len(relevant),
        "precision": hits / k,
        "hit": float(hits > 0),
        "mrr": rr,
    }


def cluster_bootstrap(
    values: Sequence[float], clusters: Sequence[str], n_boot: int = 1000, seed: int = 0
) -> tuple[float, float, float]:
    """Mean with a 95% interval from resampling whole clusters, not single queries."""
    if not values:
        return float("nan"), float("nan"), float("nan")
    names = sorted(set(clusters))
    pos = {c: i for i, c in enumerate(names)}
    sums, cnts = np.zeros(len(names)), np.zeros(len(names))
    for v, c in zip(values, clusters, strict=True):
        sums[pos[c]] += v
        cnts[pos[c]] += 1
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(names), size=(n_boot, len(names)))
    means = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    return (
        float(sums.sum() / cnts.sum()),
        float(np.percentile(means, 2.5)),
        float(np.percentile(means, 97.5)),
    )


def rrf_scores(rankings: Sequence[Any], k: int = 60) -> tuple[Any, Any]:
    """Reciprocal rank fusion of rankings over the same candidates.

    Each ranking lists issue numbers best first. Returns the numbers in ascending order and
    their fused scores.
    """
    base = np.sort(np.asarray(rankings[0]))
    total = np.zeros(len(base))
    for ranked in rankings:
        total += 1.0 / (k + np.argsort(np.asarray(ranked)) + 1)
    return base, total


def macro_bootstrap(
    values: Sequence[float],
    repos: Sequence[str],
    clusters: Sequence[str],
    n_boot: int = 1000,
    seed: int = 0,
) -> tuple[float, float, float]:
    """Mean over repos of the per-repo mean, with clusters resampled inside each repo."""
    rng = np.random.default_rng(seed)
    points: list[float] = []
    boots: list[Any] = []
    for repo in sorted(set(repos)):
        v = [x for x, r in zip(values, repos, strict=True) if r == repo]
        c = [x for x, r in zip(clusters, repos, strict=True) if r == repo]
        names = sorted(set(c))
        pos = {n: i for i, n in enumerate(names)}
        sums, cnts = np.zeros(len(names)), np.zeros(len(names))
        for x, key in zip(v, c, strict=True):
            sums[pos[key]] += x
            cnts[pos[key]] += 1
        idx = rng.integers(0, len(names), size=(n_boot, len(names)))
        points.append(float(sums.sum() / cnts.sum()))
        boots.append(sums[idx].sum(axis=1) / cnts[idx].sum(axis=1))
    means = np.mean(boots, axis=0)
    return (
        float(np.mean(points)),
        float(np.percentile(means, 2.5)),
        float(np.percentile(means, 97.5)),
    )
