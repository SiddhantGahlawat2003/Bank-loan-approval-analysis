"""Execute the curated MySQL workbook in a read-only snapshot."""

import csv
import json
import re
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from .db import DATABASE, ROOT, get_engine
from .etl import prepare, validate
from .load import reconcile
from .transform import MONEY

EXPORT = ROOT / "data/exports/sql_analysis"
FILES = (
    "03_basic_analysis.sql",
    "04_intermediate_analysis.sql",
    "05_advanced_analysis.sql",
)
BASELINE = "dd33e516f13953e4dbfdb1da8014f88c6a1547a9f5edbd9bcdeb656bb9e7cf32"


def queries():
    entries = {}
    for file, size in zip(FILES, (15, 20, 15), strict=True):
        sql = (ROOT / "sql" / file).read_text(encoding="utf-8")
        parts = re.findall(r"^-- Q([0-9]{2}) ([^\n]+)\n([^;]+);", sql, re.MULTILINE)
        if len(parts) != size or sql.count(";") != size:
            raise ValueError(f"Invalid query count in {file}")
        for num, title, statement in parts:
            if int(num) != len(entries) + 1 or not statement.startswith(
                ("SELECT ", "WITH ")
            ):
                raise ValueError(f"Unexpected statement Q{num}")
            entries[int(num)] = (title, statement)
    return entries


def controls(results, rows):
    overview = results[1][0]
    expected = {
        "applications": 4269,
        "unique_ids": 4269,
        "approved": 2656,
        "rejected": 1613,
        "approval_pct": Decimal("62.22"),
        "requested": 64604700000,
    }
    for label in ("Approved", "Rejected"):
        expected[label.lower() + "_requested"] = sum(
            r["loan_amount"] for r in rows if r["loan_status"] == label
        )
    if overview != expected:
        raise ValueError("KPI mismatch")
    if list(results[2][0].values()) != [*(sum(r[k] for r in rows) for k in MONEY), 28]:
        raise ValueError("Financial control mismatch")
    if [r["applications"] for r in results[47]] != [4269, 4178]:
        raise ValueError("Sensitivity population mismatch")


def run():
    before = validate()
    if before["fingerprint"] != BASELINE:
        raise ValueError("Unexpected Step 5 fingerprint")
    rows, _ = prepare()
    results = {}
    plans = {}
    workbook = queries()
    with get_engine().connect() as c:
        q = c.exec_driver_sql
        q("START TRANSACTION READ ONLY")
        if q("SELECT CURRENT_USER(), DATABASE()").one() != (
            "bank_reader@localhost",
            DATABASE,
        ):
            raise ValueError("Reader identity required")
        for number, (title, sql) in workbook.items():
            plan = q("EXPLAIN FORMAT=JSON " + sql).scalar_one()
            plans[f"Q{number:02}"] = {"title": title, "plan": json.loads(plan)}
            results[number] = [dict(row) for row in q(sql).mappings()]
            if not results[number]:
                raise ValueError(f"Empty result Q{number}")
        controls(results, rows)
        if before != reconcile(c, rows):
            raise ValueError("Snapshot drift")
    if before != validate():
        raise ValueError("Post-run drift")
    EXPORT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=EXPORT) as tmp:
        folder = Path(tmp)
        for number, records in results.items():
            with (folder / f"Q{number:02}.csv").open(
                "w", encoding="utf-8", newline=""
            ) as stream:
                writer = csv.DictWriter(stream, fieldnames=records[0].keys())
                writer.writeheader()
                writer.writerows(records)
        (folder / "explain.json").write_text(
            json.dumps(plans, indent=2), encoding="utf-8"
        )
        for path in folder.iterdir():
            path.replace(EXPORT / path.name)
    print(
        f"{len(results)} queries, {len(plans)} plans, {sum(map(len, results.values()))} result rows"
    )
    print("Before and after:", BASELINE)
