import sys
from pathlib import Path

import nbformat
import pandas as pd
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.eda import OUT, ROOT, divide, get_data, tables, wilson
from src.eda_charts import CHARTS, plots


@pytest.fixture(scope="module")
def snapshot():
    d = get_data()
    return d, tables(d)


def test_denominators():
    result = divide(pd.Series([8, 8, 8, 8]), pd.Series([2, 0, -1, None]))
    assert result.iloc[0] == 4
    assert result.iloc[1:].isna().all()


def test_exception_sets(snapshot):
    d, t = snapshot
    assert d.pattern_match.all()
    assert d.low_approval.sum() == 185
    assert d.high_rejection.sum() == 13
    assert t["low_approvals"].loan_term.value_counts().to_dict() == {2: 81, 4: 104}
    assert (t["low_approvals"].multiple == 3).sum() == 8
    assert t["high_rejections"].coverage.lt(1).all()
    assert (~d.covered).sum() == 24
    assert t["thresholds"].exceptions.idxmin() == 550


def test_preservation(snapshot):
    d, t = snapshot
    assert len(d) == 4269 and d.outlier.sum() == 91
    assert (d.residential_assets_value == -100000).sum() == 28
    assert d.loc[d.outlier, "negative_residential"].sum() == 0
    assert t["sensitivity"].requested.tolist() == [64604700000, 62152800000]


def test_inference(snapshot):
    d, t = snapshot
    contrasts = t["contrasts"]
    assert (contrasts.min_expected >= 5).all()
    assert (contrasts.lower < contrasts.gap_pp).all() and (
        contrasts.upper > contrasts.gap_pp
    ).all()
    assert contrasts.holm_log10_p.is_monotonic_increasing
    assert contrasts.loc["Score 550+", "cramers_v"] == pytest.approx(
        d.upper.astype(int).corr(d.approved)
    )
    assert wilson(2656, 4269).low == pytest.approx(0.607512, abs=1e-6)
    assert contrasts.loc["Graduate", "lower"] < 0 < contrasts.loc["Graduate", "upper"]


def test_visuals(snapshot):
    specs = list(plots(*snapshot))
    assert len(specs) == 31
    for name, _, frame, _, _ in specs:
        with Image.open(CHARTS / f"{name}.png") as image:
            assert image.width >= 1000
            image.verify()
        if name[:2] in {"02", "03", "04", "13", "14"}:
            assert frame.to_numpy().sum() == 4269
    html = list(CHARTS.glob("*.html"))
    assert len(html) == 6
    for file in html:
        body = file.read_text(encoding="utf8")
        assert "Plotly.newPlot(" in body and '<script src="https://' not in body


def test_saved_results(snapshot):
    _, t = snapshot
    for key, frame in t.items():
        saved = pd.read_csv(OUT / f"{key}.csv")
        assert len(saved) == len(frame)
        for col in frame.select_dtypes(include="number"):
            pd.testing.assert_series_equal(
                saved[col], frame[col].reset_index(drop=True), check_dtype=False
            )
    books = sorted((ROOT / "notebooks").glob("0[1-4]_*.ipynb"))
    assert len(books) == 4
    for book in books:
        nb = nbformat.read(book, as_version=4)
        nbformat.validate(nb)
        for cell in nb.cells:
            if cell.cell_type == "code":
                assert cell.execution_count and cell.outputs
                assert all(o.output_type != "error" for o in cell.outputs)
