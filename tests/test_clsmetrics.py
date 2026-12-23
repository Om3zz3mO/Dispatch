import numpy as np
import pytest

from dispatch import clsmetrics as m


def test_confusion_and_f1_by_hand() -> None:
    truth = m.encode(["bug", "bug", "bug", "feature", "question", "documentation"])
    pred = m.encode(["bug", "bug", "feature", "feature", "bug", "documentation"])
    cm = m.confusion(truth, pred)
    assert cm[0, 0] == 2 and cm[0, 1] == 1 and cm[2, 0] == 1
    precision, recall, f1 = m.per_class(cm)
    assert precision[0] == pytest.approx(2 / 3) and recall[0] == pytest.approx(2 / 3)
    assert f1[1] == pytest.approx(2 / 3) and f1[2] == 0.0 and f1[3] == 1.0
    assert m.macro_f1(cm) == pytest.approx((2 / 3 + 2 / 3 + 0 + 1) / 4)
    three = m.macro_f1(cm, ("bug", "feature", "documentation"))
    assert three == pytest.approx((2 / 3 + 2 / 3 + 1) / 3)
    assert m.micro_f1(cm) == pytest.approx(4 / 6)


def test_prior_correction_moves_predictions_to_common_classes() -> None:
    proba = np.array([[0.30, 0.10, 0.35, 0.25]])
    balanced = [0.25] * 4
    natural = [0.526, 0.370, 0.060, 0.044]
    assert list(m.prior_corrected(proba, natural, balanced)) == [0]
    assert list(m.prior_corrected(proba, balanced, balanced)) == [2]


def test_bootstrap_is_paired_and_deterministic() -> None:
    rng = np.random.default_rng(1)
    truth = rng.integers(0, 4, 200)
    good = truth.copy()
    good[:20] = (good[:20] + 1) % 4
    bad = rng.integers(0, 4, 200)
    out = m.bootstrap(truth, [good, bad], m.macro_f1, n_boot=200, seed=3)
    assert len(out) == 3 and out == m.bootstrap(truth, [good, bad], m.macro_f1, n_boot=200, seed=3)
    (g, _, _), (b, _, _), (d, lo, hi) = out
    assert d == pytest.approx(g - b) and 0 < lo <= d <= hi
    assert len(m.bootstrap(truth, [good], m.micro_f1, n_boot=50)) == 1
