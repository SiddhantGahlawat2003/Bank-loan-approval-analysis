"""Append-only snapshot loading. The caller owns the transaction."""

import hashlib
import json

from sqlalchemy import text

from .db import DATABASE
from .extract import FIELDS
from .transform import DIMENSIONS, MONEY, RES

FACT = "fact_loan_application"
FLAG = "negative_residential"
KEYS = {field: f"{name}_id" for field, (name, _) in DIMENSIONS.items()}
COLUMNS = {
    f"dim_{name}": (KEYS[field], field) for field, (name, _) in DIMENSIONS.items()
}
COLUMNS[FACT] = (*(KEYS.get(f, f) for f in FIELDS), FLAG)


def expected(rows):
    tables = {}
    for name, labels in DIMENSIONS.values():
        tables[f"dim_{name}"] = {i: (i, label) for i, label in enumerate(labels, 1)}
    facts = {}
    for row in rows:
        key = row["loan_id"]
        if key in facts:
            raise ValueError("Duplicate loan_id")
        facts[key] = tuple(
            DIMENSIONS[f][1].index(row[f]) + 1 if f in KEYS else row[f] for f in FIELDS
        ) + (int(row[RES] < 0),)
    tables[FACT] = facts
    return tables


def read_tables(c):
    result = {}
    for table, cols in COLUMNS.items():
        records = c.exec_driver_sql(
            f"SELECT {','.join(cols)} FROM {table} ORDER BY {cols[0]}"
        ).all()
        result[table] = {r[0]: tuple(r) for r in records}
        if len(records) != len(result[table]):
            raise ValueError("Duplicate database keys")
    return result


def fingerprint(tables):
    raw = json.dumps(tables, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def reconcile(c, rows):
    actual = read_tables(c)
    if actual != expected(rows):
        raise ValueError("Database differs from normalized records")
    joins = " ".join(
        f"JOIN dim_{name} USING ({KEYS[field]})"
        for field, (name, _) in DIMENSIONS.items()
    )
    sums = ",".join(f"SUM({field})" for field in MONEY)
    query = f"""SELECT COUNT(*), COUNT(DISTINCT loan_id), SUM(loan_status='Approved'),
    SUM(loan_status='Rejected'), SUM(negative_residential), {sums} FROM {FACT} {joins}"""
    totals = tuple(c.exec_driver_sql(query).one())
    target = (
        len(rows),
        len(rows),
        sum(r["loan_status"] == "Approved" for r in rows),
        sum(r["loan_status"] == "Rejected" for r in rows),
        sum(r[RES] < 0 for r in rows),
        *(sum(r[f] for r in rows) for f in MONEY),
    )
    if totals != target:
        raise ValueError("Joined reconciliation failed")
    return {
        "counts_and_sums": dict(
            zip(
                ("rows", "distinct", "approved", "rejected", "negative", *MONEY),
                totals,
                strict=True,
            )
        ),
        "fingerprint": fingerprint(actual),
    }


def load(c, rows, *, qa=False):
    identity = (
        ("bank_qa@localhost", DATABASE + "_qa")
        if qa
        else ("bank_etl@localhost", DATABASE)
    )
    if c.exec_driver_sql(
        "SELECT CURRENT_USER(), DATABASE(), @@foreign_key_checks, @@autocommit"
    ).one() != (*identity, 1, 0):
        raise ValueError("Unsafe account, database or transaction settings")
    desired = expected(rows)
    current = read_tables(c)
    for table, records in current.items():
        for key, values in records.items():
            if desired[table].get(key) != values:
                raise ValueError(f"Conflict in {table} at key {key}")
    inserted = {}
    for table, records in desired.items():
        cols = COLUMNS[table]
        if table == FACT:
            cols = cols[:-1]
        stmt = text(
            f"INSERT INTO {table} ({','.join(cols)}) VALUES ({','.join(':' + col for col in cols)})"
        )
        batch = [
            dict(zip(cols, values[: len(cols)], strict=True))
            for key, values in records.items()
            if key not in current[table]
        ]
        for offset in range(0, len(batch), 500):
            c.execute(stmt, batch[offset : offset + 500])
        inserted[table] = len(batch)
    return {"inserted": inserted, "skipped": len(current[FACT]), **reconcile(c, rows)}
