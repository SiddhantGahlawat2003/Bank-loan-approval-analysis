import sys
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy.exc import DBAPIError, IntegrityError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.db import DATABASE, get_engine
from src.etl import prepare
from src.extract import FIELDS, extract, parse
from src.load import FACT, load, read_tables
from src.transform import transform


def fixture():
    return dict(
        zip(
            FIELDS,
            (
                "8001",
                "1",
                " Graduate",
                " No",
                "100.05",
                "2.01",
                "4",
                "300",
                "-1.01",
                "0",
                "0",
                "1",
                " Approved",
            ),
            strict=True,
        )
    )


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("loan_id", "0"),
        ("loan_id", "1.5"),
        ("no_of_dependents", "-1"),
        ("cibil_score", "299"),
        ("cibil_score", "901"),
        ("education", ""),
        ("loan_status", "pending"),
        ("self_employed", "Maybe"),
        ("loan_term", "0"),
        ("income_annum", "NaN"),
        ("loan_amount", "0"),
        ("loan_amount", "1.555"),
        ("commercial_assets_value", "-1"),
        ("bank_asset_value", "1e4"),
        ("luxury_assets_value", ""),
    ],
)
def test_invalid(field, value):
    with pytest.raises(ValueError):
        transform([{**fixture(), field: value}])


def test_file_errors():
    bad = Mock(spec=Path)
    bad.read_bytes.return_value = b"bad"
    with pytest.raises(ValueError, match="SHA"):
        extract(bad)
    for payload in (
        b"wrong",
        b"\xff",
        ",".join(FIELDS).encode(),
        (",".join(FIELDS) + "\n1,2").encode(),
    ):
        with pytest.raises(ValueError):
            parse(payload)


def test_duplicate():
    with pytest.raises(ValueError, match="Duplicate"):
        transform([fixture(), fixture()])


def test_snapshot():
    rows, _ = prepare()
    assert len(rows) == 4269
    assert sum(r["residential_assets_value"] < 0 for r in rows) == 28


def test_qa():
    engine = get_engine(qa=True)
    rows = transform([fixture()])
    assert rows[0]["loan_amount"] == Decimal("2.01")
    with engine.connect() as c:
        before = read_tables(c)
        assert not any(before.values())
        with pytest.raises(DBAPIError) as err:
            c.exec_driver_sql(f"SELECT 1 FROM {DATABASE}.{FACT} LIMIT 0")
        assert err.value.orig.errno in (1044, 1142)
        c.rollback()
    # Closing an uncommitted connection rolls back even if the duplicate is accepted.
    with pytest.raises(IntegrityError) as duplicate, engine.connect() as c:
        assert c.exec_driver_sql(
            "SELECT DATABASE(), CURRENT_USER(), @@autocommit"
        ).one() == (DATABASE + "_qa", "bank_qa@localhost", 0)
        assert load(c, rows, qa=True)["inserted"][FACT] == 1
        assert load(c, rows, qa=True)["skipped"] == 1
        with pytest.raises(ValueError, match="Conflict"):
            load(c, [{**rows[0], "loan_amount": Decimal("9.99")}], qa=True)
        with pytest.raises(ValueError, match="Unsafe"):
            load(c, rows)
        c.exec_driver_sql("INSERT INTO dim_education VALUES (1,'duplicate')")
    assert duplicate.value.orig.errno == 1062
    with engine.connect() as c:
        assert read_tables(c) == before
