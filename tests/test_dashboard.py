"""Read-only Streamlit checks and fixed synthetic simulator fixtures."""

import sys
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard import data_service as ds
from dashboard.components import pct, search_table
from dashboard.filters import subset


def launch():
    app = AppTest.from_file(str(ROOT / "dashboard/app.py"), default_timeout=60).run()
    assert not app.exception
    return app


def goto(app, i):
    app.radio[0].set_value(app.radio[0].options[i]).run()
    assert not app.exception
    return app


def test_navigation():
    app = launch()
    assert len(app.radio[0].options) == 8
    for i, n in enumerate([2, 2, 2, 2, 1, 2, 1, 1]):
        goto(app, i)
        assert app.title[0].value == app.radio[0].value
        assert not app.error and len(app.get("plotly_chart")) == n
        if i < 5:
            assert app.get("download_button")[0].proto.url.endswith(".csv")


def test_controls():
    app = launch()
    app.multiselect[0].select("Rejected").run()
    assert any("1,613 of 4,269" in c.value for c in app.caption)
    goto(app, 2)
    assert any("1,613 of 4,269" in c.value for c in app.caption)
    goto(app, 5)
    assert not app.slider and any("640 applications" in c.value for c in app.caption)
    assert any("99.84%" in h.proto.body for h in app.get("html"))
    goto(app, 0)
    assert app.multiselect[0].value == ["Rejected"]
    app.slider[0].set_range(899, 900).run()
    assert app.warning
    app.button[0].click().run()
    assert any("4,269 of 4,269" in c.value for c in app.caption)
    app.button[1].click().run()
    assert len(app.get("plotly_chart")) == 2
    assert not app.exception


def test_combined_filters():
    d = ds.warehouse()
    state = {
        field: [d[field].iloc[0]]
        for field in [
            "loan_status",
            "education",
            "loan_term",
            "self_employed",
            "no_of_dependents",
        ]
    }
    state.update(
        {
            k: (d[k].iloc[0], d[k].iloc[0])
            for k in ["cibil_score", "loan_amount", "income_annum"]
        }
    )
    assert len(subset(d, state)) == 1
    with pytest.raises(ValueError):
        subset(d, {"loan_amount": (10, 1)})
    assert (
        len(d) == 4269
        and d.approved.sum() == 2656
        and d.loan_amount.sum() == 64604700000
    )
    assert pct(float("nan")) == "\u2014"


def test_pagination_and_search():
    app = launch()
    app.selectbox[0].select("Score").run()
    app.selectbox[1].select("Descending").run()
    first = app.dataframe[0].value
    assert len(first) == 10 and first.Score.max() == 900
    app.number_input[0].set_value(2).run()
    assert app.number_input[0].value == 2 and not first.equals(app.dataframe[0].value)
    old = app.get("download_button")[0].proto.url
    app.text_input[0].set_value("rejected").run()
    assert app.number_input[0].value == 1
    assert app.dataframe[0].value.Decision.eq("Rejected").all()
    assert old != app.get("download_button")[0].proto.url
    app.text_input[0].set_value("no match [").run()
    assert app.info and not app.get("download_button")
    assert search_table(
        pd.DataFrame({"a": ["hi[", "a"]}), "[", "a", False
    ).a.tolist() == ["hi["]


def test_frozen_views():
    app = goto(launch(), 5)
    app.segmented_control[0].set_value("Validation comparison").run()
    assert app.number_input[0].max == 3
    assert len(ds.validation()) == 24
    for metric in ["balanced_accuracy", "roc_auc", "brier"]:
        app.selectbox[0].set_value(metric).run()
        assert not app.error and app.get("plotly_chart")
    app.segmented_control[0].set_value("All test metrics").run()
    assert app.get("download_button")
    goto(app, 6)
    for option in app.selectbox[0].options:
        app.selectbox[0].select(option).run()
        assert not app.error and not app.exception and len(app.dataframe[0].value) > 0


def test_synthetic_presets():
    app = goto(launch(), 7)
    outcomes = set()
    for name in ds.EXAMPLES:
        app.selectbox[0].select(name).run()
        assert not app.error and not app.text_input and not app.number_input
        row, score = ds.simulate(name)
        assert row.income_annum > 0 and row.loan_amount > 0
        outcomes.add(score)
    assert outcomes == {0.0, 1.0}
    with pytest.raises(ValueError):
        ds.simulate("free text")


def test_failure_states():
    with patch.object(ds, "warehouse", side_effect=RuntimeError("credential sentinel")):
        app = launch()
        assert app.error and "credential sentinel" not in app.error[0].value
    with patch("dashboard.pages.models.sealed", side_effect=FileNotFoundError):
        app = goto(launch(), 5)
        assert app.error and not app.exception
    with patch.object(ds, "TREE_PIN", "wrong"), patch("joblib.load") as loader:
        with pytest.raises(ValueError):
            ds.simulate(next(iter(ds.EXAMPLES)))
        loader.assert_not_called()


def test_empty_warehouse():
    with patch.object(ds, "warehouse", return_value=pd.DataFrame()):
        app = launch()
        assert "No applications available" in app.warning[0].value
        assert not app.get("download_button") and not app.slider
        goto(app, 5)
        assert any("640 applications" in c.value for c in app.caption)
