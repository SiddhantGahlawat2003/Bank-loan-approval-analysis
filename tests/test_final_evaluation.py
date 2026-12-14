"""Synthetic fixtures only. No reserved data, real model or database access."""

import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.fairness_analysis import compare, interval, rates
from src.final_evaluation import bootstrap, pinned, score_once
from src.model_evaluation import metrics


class Stub:
    classes_ = np.array([0, 1])
    calls = 0

    def predict_proba(self, x):
        self.calls += 1
        return np.column_stack([1 - x, x])


def test_single_score():
    model = Stub()
    p = np.array([0.2, 0.5, 0.9])
    y = np.array([0, 1, 1])
    with TemporaryDirectory() as name:
        path = Path(name)
        for _ in range(2):
            np.testing.assert_array_equal(score_once(path, model, p, y), p)
        assert model.calls == 1
        (path / "scores.csv").write_text("invalid")
        with pytest.raises(ValueError):
            score_once(path, model, p, y)
        assert model.calls == 1
        with pytest.raises(ValueError):
            pinned(path / "scores.csv", "wrong")


def test_bootstrap_perfect():
    y = np.array([0, 0, 1, 1])
    ci = bootstrap(y, y.astype(float), 100)
    assert ci.loc["accuracy"].tolist() == [1, 1]
    assert ci.loc["brier"].tolist() == [0, 0]
    assert interval(4, 4)[0] < 1


def test_bootstrap_reproducible():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.0, 1.0, 0.0, 1.0])
    a = bootstrap(y, p, 100)
    assert a.equals(bootstrap(y, p, 100))
    assert a.loc["accuracy", "lower"] < 0.5 < a.loc["accuracy", "upper"]
    assert metrics(y, p)["balanced_accuracy"] == 0.5


def test_sparse():
    row = rates(np.ones(4), np.ones(4))
    assert np.isnan(row["specificity"]) and np.isnan(row["balanced_accuracy"])
    assert not compare(row, row)
    assert row["flag"] == "small group"


def test_parity():
    y = np.tile([0, 1], 50)
    a = rates(y, y)
    b = rates(y, np.ones(100))
    result = {r["metric"]: r for r in compare(a, b)}
    assert result["selection"]["gap_pp"] == -50
    assert result["fpr"]["gap_pp"] == -100
    assert result["recall"]["low_pp"] < 0 < result["recall"]["high_pp"]


def test_synthetic_shap():
    import pandas as pd
    from sklearn.tree import DecisionTreeClassifier

    from src.shap_explainability import explain

    x = pd.DataFrame({"a": [0.0, 1.0, 2.0, 3.0], "b": [2.0, 1.0, 2.0, 1.0]})
    y = np.array([0, 0, 1, 1])
    tree = DecisionTreeClassifier(random_state=42).fit(x, y)
    sv = explain(tree, x, x, y.astype(float))
    assert sv.values.shape == (4, 2)
    np.testing.assert_allclose(sv.base_values + sv.values.sum(axis=1), y, atol=1e-6)


def test_zero_denominator_flags():
    y = np.tile([0, 1], 50)
    r = rates(y, np.zeros_like(y))
    assert np.isnan(r["precision"])
    assert not r["precision_stable"]
    assert r["balanced_accuracy"] == 0.5
    assert "precision" not in {g["metric"] for g in compare(r, r)}
