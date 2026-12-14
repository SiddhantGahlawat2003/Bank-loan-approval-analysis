"""Cross-check the live read-only workbook against the Step 5 snapshot."""

import csv
import json
import sys
from bisect import bisect_right
from collections import Counter
from decimal import Decimal
from math import ceil
from pathlib import Path

import pytest
from sqlalchemy.exc import DBAPIError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.analytics import EXPORT, controls, queries
from src.db import DATABASE, get_engine
from src.etl import AUDIT, prepare


@pytest.fixture(scope="module")
def source():
    return prepare()[0]


@pytest.fixture(scope="module")
def results():
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        assert (
            c.exec_driver_sql("SELECT CURRENT_USER()").scalar()
            == "bank_reader@localhost"
        )
        return {
            i: [dict(row) for row in c.exec_driver_sql(sql).mappings()]
            for i, (_, sql) in queries().items()
        }


def test_exports(results, source):
    controls(results, source)
    plans = json.loads((EXPORT / "explain.json").read_text())
    assert len(plans) == len(results) == 50
    for i, rows in results.items():
        key = f"Q{i:02}"
        plan = plans[key]["plan"]
        assert plan.get("query_plan") or plan.get("query_block")
        with (EXPORT / f"{key}.csv").open(newline="") as file:
            assert list(csv.DictReader(file)) == [
                {k: "" if v is None else str(v) for k, v in row.items()} for row in rows
            ]


@pytest.mark.parametrize(
    "num",
    [6, 7, 8, 9, 11, 13, 16, 17, 18, 19, 20, 21, 23, 24, 30, 32, 33, 34, 39, 41, 50],
)
def test_partitions(results, num):
    for field, n in (("applications", 4269), ("approved", 2656), ("rejected", 1613)):
        assert sum(row[field] for row in results[num]) == n


@pytest.mark.parametrize(
    ("num", "field", "limits"),
    [
        (16, "income_annum", [2500000, 5000000, 7500000]),
        (17, "loan_amount", [10000000, 20000000, 30000000]),
        (18, "cibil_score", [500, 550, 600, 700, 800]),
    ],
)
def test_bands(source, results, num, field, limits):
    counts = Counter(bisect_right(limits, r[field]) for r in source)
    assert [r["applications"] for r in results[num]] == [
        counts[i] for i in range(len(limits) + 1)
    ]


def test_ranks_and_percentiles(source, results):
    values = sorted(r["loan_amount"] for r in source)
    for p in [10, 25, 50, 75, 90, 95]:
        assert results[36][0][f"p{p}"] == values[ceil(len(values) * p / 100) - 1]
    amounts = Counter()
    for r in source:
        amounts[r["loan_term"]] += r["loan_amount"]
    ranks = sorted(set(amounts.values()), reverse=True)
    for row in results[39]:
        assert row["amount_rank"] == ranks.index(amounts[row["loan_term"]]) + 1
    assert results[41][0]["requested"] == sum(values[-427:])


def test_threshold(source, results):
    for row in results[44]:
        assert row["exceptions"] == sum(
            (r["cibil_score"] >= row["boundary"]) != (r["loan_status"] == "Approved")
            for r in source
        )
    assert [r["boundary"] for r in results[44] if r["exception_rank"] == 1] == [550]
    high = [
        r for r in source if r["cibil_score"] >= 550 and r["loan_status"] == "Rejected"
    ]
    assert len(high) == sum(r["assets_below_request"] for r in results[28]) == 13
    assert all(
        sum(v for k, v in r.items() if k.endswith("_value")) < r["loan_amount"]
        for r in high
    )


def test_sensitivity_and_ratios(source, results):
    with AUDIT.open() as file:
        ids = {int(row["loan_id"]) for row in csv.DictReader(file)}
    kept = [r for r in source if r["loan_id"] not in ids]
    assert len(ids) == 91
    assert results[47][1]["requested"] == sum(r["loan_amount"] for r in kept)
    assert results[47][1]["approved"] == sum(
        r["loan_status"] == "Approved" for r in kept
    )
    for i, row in enumerate(results[20]):
        values = [
            r["loan_amount"] / r["income_annum"]
            for r in source
            if bisect_right([2, 3], r["loan_amount"] / r["income_annum"]) == i
        ]
        assert abs(row["mean_multiple"] - sum(values) / len(values)) < Decimal(
            "0.000001"
        )


@pytest.mark.parametrize("denom", ["NULL", "0", "-1"])
def test_undefined_denominator(denom):
    fixture = f"(SELECT {denom} AS income_annum, 1 AS loan_amount, 'Approved' AS loan_status) AS fixture"
    sql = queries()[20][1].replace(
        "fact_loan_application JOIN dim_loan_status USING (loan_status_id)", fixture
    )
    with get_engine().connect() as c:
        row = c.exec_driver_sql(sql).mappings().one()
        assert row["segment"] == "undefined" and row["mean_multiple"] is None


def test_reader_isolation():
    with get_engine().connect() as c:
        assert c.exec_driver_sql("SELECT DATABASE()").scalar() == DATABASE
        with pytest.raises(DBAPIError) as error:
            c.exec_driver_sql(
                "SELECT 1 FROM bank_loan_analytics_qa.fact_loan_application LIMIT 0"
            )
        assert error.value.orig.errno in (1044, 1142)
