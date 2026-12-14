"""Step 9 checks run on synthetic observations only."""

import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.feature_engineering import FEATURE_SETS, LINEAGE, RULE_INPUTS
from src.model_evaluation import metrics, probabilities, rank
from src.model_training import OPTIONS, allowed, build, fit_fold, folds, load_split


def synthetic():
    rng = np.random.default_rng(33)
    x = pd.DataFrame(
        rng.normal(size=(120, 8)), columns=list(FEATURE_SETS["original_financial"])
    )
    y = pd.Series((x.loan_amount + x.loan_term > 0.1).astype(int))
    return x, y


@pytest.mark.parametrize("family", list(OPTIONS))
def test_reproducible_roundtrip(family):
    from io import BytesIO

    x, y = synthetic()
    with threadpool_limits(limits=1):
        first = build("original_financial", family).fit(x, y)
        p = probabilities(first, x)
        second = build("original_financial", family).fit(x, y)
        np.testing.assert_array_equal(p, probabilities(second, x))
        stream = BytesIO()
        joblib.dump(first, stream)
        stream.seek(0)
        np.testing.assert_array_equal(p, probabilities(joblib.load(stream), x))
    assert ((0 <= p) & (p <= 1)).all()


def test_boundaries_and_metrics():
    values = metrics([0, 0, 1, 1], np.array([0.1, 0.7, 0.5, 0.9]))
    assert [values[k] for k in ["tn", "fp", "fn", "tp"]] == [1, 1, 0, 2]
    assert values["macro_f1"] == pytest.approx((0.8 + 2 / 3) / 2)
    assert values["balanced_accuracy"] == values["roc_auc"] == 0.75
    assert values["specificity"] == 0.5
    assert values["brier"] == pytest.approx(0.19)
    assert values["average_precision"] == pytest.approx(5 / 6)
    assert values["pr_auc"] != values["average_precision"]
    assert values["log_loss"] == pytest.approx(-np.log([0.9, 0.3, 0.5, 0.9]).mean())


def test_preprocessing_isolation():
    x, y = synthetic()
    seen = []
    for train, hold in folds(y):
        seen.extend(hold)
        altered = x.copy()
        altered.iloc[hold] = 100000
        model = build("original_financial", "tree")
        fit_fold(model, altered, y, train, hold)
        scaler = model[0][0].named_transformers_["scaled"]
        np.testing.assert_allclose(scaler.mean_, x.iloc[train].mean())
        np.testing.assert_allclose(scaler.var_, x.iloc[train].var(ddof=0))
    assert sorted(seen) == list(range(len(y)))


@pytest.mark.parametrize(
    "invalid", ["test", "test_manifest", "../test", "all", "split", "source_audit"]
)
def test_forbidden_inputs(invalid, monkeypatch):
    def fail(*args, **kwargs):
        pytest.fail("No I/O allowed")

    monkeypatch.setattr(pd, "read_csv", fail)
    monkeypatch.setattr(Path, "read_bytes", fail)
    with pytest.raises(ValueError):
        load_split(invalid)
    assert allowed("train").name == "train_manifest.csv"


def test_feature_safety():
    for name, fields in FEATURE_SETS.items():
        assert set(fields) <= set(LINEAGE)
        assert set(fields).isdisjoint(
            {
                "approved",
                "target",
                "loan_id",
                "position",
                "education",
                "pattern_match",
                "loan_status",
                "diagnostic",
                "outlier",
            }
        )
        if name == "without_rule_inputs":
            assert all(LINEAGE[f].isdisjoint(RULE_INPUTS) for f in fields)
        if name == "without_score":
            assert all("cibil_score" not in LINEAGE[f] for f in fields)


def test_tie_break():
    t = pd.DataFrame(
        {
            "candidate": ["a", "b", "c"],
            "macro_f1": [0.8, 0.8, 0.7],
            "balanced_accuracy": [0.8] * 3,
            "roc_auc": [0.9] * 3,
            "brier": [0.2, 0.1, 0.05],
            "ece": [0.1] * 3,
        }
    )
    assert rank(t).candidate.tolist() == ["b", "a", "c"]
