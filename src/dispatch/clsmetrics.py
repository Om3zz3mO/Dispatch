"""Single-label classification metrics and bootstrap intervals (numpy only)."""

from collections.abc import Callable, Sequence
from typing import Any

import numpy as np

CLASSES = ("bug", "feature", "question", "documentation")


def encode(labels: Sequence[str]) -> Any:
    index = {c: i for i, c in enumerate(CLASSES)}
    return np.array([index[x] for x in labels], dtype=np.int64)


def confusion(truth: Any, pred: Any) -> Any:
    """Rows are true classes, columns are predicted classes."""
    k = len(CLASSES)
    return np.bincount(truth * k + pred, minlength=k * k).reshape(k, k)


def per_class(cm: Any) -> tuple[Any, Any, Any]:
    """Precision, recall and F1 per class; 0 where the denominator is 0."""
    tp = np.diag(cm).astype(float)
    predicted, actual = cm.sum(axis=0), cm.sum(axis=1)
    precision = np.divide(tp, predicted, out=np.zeros_like(tp), where=predicted > 0)
    recall = np.divide(tp, actual, out=np.zeros_like(tp), where=actual > 0)
    f1 = np.divide(2 * tp, predicted + actual, out=np.zeros_like(tp), where=predicted + actual > 0)
    return precision, recall, f1


def macro_f1(cm: Any, classes: Sequence[str] = CLASSES) -> float:
    f1 = per_class(cm)[2]
    return float(np.mean([f1[CLASSES.index(c)] for c in classes]))


def micro_f1(cm: Any) -> float:
    """For single-label classification this equals accuracy."""
    return float(np.trace(cm) / cm.sum())


def prior_corrected(proba: Any, natural: Sequence[float], train: Sequence[float]) -> Any:
    """Predictions after moving probabilities from the training class mix to the natural one."""
    weight = np.asarray(natural, dtype=float) / np.asarray(train, dtype=float)
    return np.argmax(proba * weight, axis=1)


def bootstrap(
    truth: Any,
    preds: Sequence[Any],
    stat: Callable[[Any], float],
    n_boot: int = 1000,
    seed: int = 0,
) -> list[tuple[float, float, float]]:
    """Point value and 95% interval for each prediction set, resampling the same rows for all.

    With two prediction sets, a final extra entry holds the paired difference (first - second).
    """
    rng = np.random.default_rng(seed)
    n = len(truth)
    samples = rng.integers(0, n, size=(n_boot, n))
    values = np.array([[stat(confusion(truth[i], p[i])) for i in samples] for p in preds])
    points = [stat(confusion(truth, p)) for p in preds]
    if len(preds) == 2:
        points.append(points[0] - points[1])
        values = np.vstack([values, values[0] - values[1]])
    return [
        (float(pt), float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
        for pt, v in zip(points, values, strict=True)
    ]
