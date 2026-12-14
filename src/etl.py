"""Run and independently validate the pinned application snapshot."""

import csv
import io
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from .db import ROOT, get_engine
from .extract import FIELDS, extract
from .load import load, reconcile
from .transform import check_snapshot, outliers, transform

CLEAN = ROOT / "data/processed/loan_approval_cleaned.csv"
AUDIT = CLEAN.with_name("loan_approval_outliers.csv")


def encode(rows, fields):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def prepare():
    rows = transform(extract())
    check_snapshot(rows)
    hits = outliers(rows)
    if len({h["loan_id"] for h in hits}) != 91:
        raise ValueError("Outlier population changed")
    return rows, {CLEAN: encode(rows, FIELDS), AUDIT: encode(hits, tuple(hits[0]))}


def run():
    rows, outputs = prepare()
    staged = {}
    try:
        for path, data in outputs.items():
            with NamedTemporaryFile(dir=path.parent, delete=False) as file:
                staged[path] = Path(file.name)
                file.write(data)
        with get_engine(etl=True).begin() as c:
            result = load(c, rows)
        for path, tmp in staged.items():
            tmp.replace(path)
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
    return result


def validate():
    rows, outputs = prepare()
    for path, data in outputs.items():
        if path.read_bytes() != data:
            raise ValueError(f"Output mismatch: {path.name}")
    with get_engine().connect() as c:
        return reconcile(c, rows)


def report(result):
    print(json.dumps(result, default=str, indent=2))
