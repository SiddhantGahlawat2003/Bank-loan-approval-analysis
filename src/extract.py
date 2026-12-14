"""Strict extraction for the verified Step 2 snapshot."""

import csv
import hashlib
import io

from .db import ROOT

RAW = ROOT / "data/raw/loan_approval_dataset.csv"
SHA256 = "4b5cd093d178378f4cfa8c107adb6e599b88be9d8a3b51f3b99c0d5914154e54"
FIELDS = (
    "loan_id",
    "no_of_dependents",
    "education",
    "self_employed",
    "income_annum",
    "loan_amount",
    "loan_term",
    "cibil_score",
    "residential_assets_value",
    "commercial_assets_value",
    "luxury_assets_value",
    "bank_asset_value",
    "loan_status",
)


def parse(data):
    reader = csv.reader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
    if tuple(x.strip() for x in next(reader, [])) != FIELDS:
        raise ValueError("Unexpected columns or order")
    rows = []
    for line, values in enumerate(reader, 2):
        if len(values) != len(FIELDS):
            raise ValueError(f"Wrong column count on line {line}")
        rows.append(dict(zip(FIELDS, values, strict=True)))
    if len(rows) != 4269:
        raise ValueError("Unexpected row count")
    return rows


def extract(path=RAW):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("Source SHA-256 mismatch")
    return parse(data)
