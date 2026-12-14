"""Synthetic tests only. No database access or fitted classifier."""

import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.data_preparation import partition, preprocess
from src.feature_engineering import (
    ASSETS,
    FEATURE_SETS,
    LINEAGE,
    RULE_INPUTS,
    diagnostic,
    engineer,
    safe_ratio,
    target,
)


def sample():
    i = np.arange(100)
    return pd.DataFrame(
        {
            "income_annum": 100 + i,
            "loan_amount": 300 + i,
            "loan_term": 2,
            "cibil_score": 549,
            "no_of_dependents": i % 5,
            "self_employed": np.where(i % 2, "Yes", "No"),
            "education": "Graduate",
            "loan_status": np.where(i % 5 < 3, "Approved", "Rejected"),
            "residential_assets_value": -10,
            "commercial_assets_value": 100,
            "luxury_assets_value": 200,
            "bank_asset_value": 110,
            "loan_id": i + 1000,
            "outlier": False,
            "low_approval": True,
            "pattern_match": True,
        }
    ).set_index("loan_id", drop=False)


def test_signed_math():
    d = sample()
    original = d.copy()
    x = engineer(d)
    pd.testing.assert_frame_equal(d, original)
    row = x.iloc[0]
    assert row.total_assets == 400 and row.asset_surplus == 100
    assert row.loan_to_income == 3 and row.loan_to_assets == 0.75
    assert row.asset_coverage == pytest.approx(4 / 3)
    assert row.negative_residential == 1 and row.residential_share == -0.025
    np.testing.assert_allclose(x.filter(regex="_share$").sum(axis=1), 1)
    assert diagnostic(d).iloc[:2].tolist() == [1, 0]
    assert target(d.loan_status).iloc[:5].tolist() == [1, 1, 1, 0, 0]
    with pytest.raises(ValueError):
        target(pd.Series(["Unknown"]))


@pytest.mark.parametrize("bad", [0, -2, np.nan, np.inf])
def test_invalid_denominators(bad):
    assert pd.isna(safe_ratio(pd.Series([4]), pd.Series([bad])).iloc[0])
    d = sample().iloc[:1].copy()
    d["income_annum"] = bad
    d["loan_amount"] = bad
    d[list(ASSETS)] = 0.0
    d["bank_asset_value"] = bad
    x = engineer(d)
    assert (
        x[["loan_to_income", "loan_to_assets", "asset_coverage", "residential_share"]]
        .isna()
        .all()
        .all()
    )
    assert len(x) == 1


def test_partition_reproducible_and_disjoint():
    y = target(sample().loan_status)
    parts = partition(y)
    again = partition(y.sample(frac=1, random_state=17))
    assert [len(v) for v in parts.values()] == [70, 15, 15]
    for key, ids in parts.items():
        assert ids.equals(again[key])
        assert y.loc[ids].mean() == 0.6
    for a, b in combinations(parts.values(), 2):
        assert set(a).isdisjoint(b)
    assert set().union(*parts.values()) == set(y.index)
    with pytest.raises(ValueError):
        partition(pd.concat([y, y]))


def test_lineage():
    d = sample()
    x = engineer(d)
    changed = d.copy()
    for field in RULE_INPUTS:
        changed[field] = 0
    for name, columns in FEATURE_SETS.items():
        assert set(columns) <= set(LINEAGE)
        assert set(columns).isdisjoint(
            {
                "loan_id",
                "target",
                "education",
                "loan_status",
                "approved",
                "outlier",
                "pattern_match",
                "low_approval",
            }
        )
        if name == "without_rule_inputs":
            assert set(columns) == {"no_of_dependents", "self_employed"}
            assert all(LINEAGE[k].isdisjoint(RULE_INPUTS) for k in columns)
            pd.testing.assert_frame_equal(
                x[list(columns)], engineer(changed)[list(columns)]
            )
    assert all("cibil_score" not in LINEAGE[k] for k in FEATURE_SETS["without_score"])


@pytest.mark.parametrize("view", list(FEATURE_SETS))
def test_holdouts_cannot_change_fitted_state(view):
    d = sample()
    parts = partition(target(d.loan_status))
    original, frames = preprocess(engineer(d), parts, view)
    altered = d.copy()
    for split in ["validation", "test"]:
        altered.loc[parts[split], "income_annum"] = 10**9
        altered.loc[parts[split], "no_of_dependents"] = 10000
        altered.loc[parts[split], "self_employed"] = "unseen"
    prep, other = preprocess(engineer(altered), parts, view)
    a = original.named_steps["columns"].named_transformers_
    b = prep.named_steps["columns"].named_transformers_
    assert b["scaled"].n_samples_seen_ == 70
    np.testing.assert_array_equal(a["scaled"].mean_, b["scaled"].mean_)
    np.testing.assert_array_equal(a["scaled"].scale_, b["scaled"].scale_)
    pd.testing.assert_frame_equal(frames["train"], other["train"])
    assert not other["validation"].equals(frames["validation"])
    if "self_employed" in FEATURE_SETS[view]:
        assert b["category"].categories_[0].tolist() == ["No", "Yes"]
        assert other["test"].filter(like="self_employed").to_numpy().sum() == 0
