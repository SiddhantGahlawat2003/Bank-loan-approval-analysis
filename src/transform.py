"""Lossless normalization and snapshot checks."""

import re
from collections import Counter
from decimal import Decimal
from statistics import quantiles

from .extract import FIELDS

MONEY = (FIELDS[4], FIELDS[5], *FIELDS[8:12])
RES = "residential_assets_value"
DIMENSIONS = {
    "education": ("education", ("Graduate", "Not Graduate")),
    "self_employed": ("employment", ("No", "Yes")),
    "loan_status": ("loan_status", ("Approved", "Rejected")),
}
LIMITS = {
    "loan_id": (1, 2**64 - 1),
    "no_of_dependents": (0, 65535),
    "loan_term": (1, 2**32 - 1),
    "cibil_score": (300, 900),
}


def transform(rows):
    result = []
    seen = set()
    for line, row in enumerate(rows, 2):
        clean = {}
        for field in FIELDS:
            value = row[field]
            if field in DIMENSIONS:
                value = value.strip()
                valid = value in DIMENSIONS[field][1]
            elif field in MONEY:
                valid = bool(re.fullmatch(r"-?[0-9]{1,18}(?:\.[0-9]{1,2})?", value))
                if valid:
                    value = Decimal(value)
                    valid = (field == RES or value >= 0) and (
                        field != "loan_amount" or value > 0
                    )
            else:
                low, high = LIMITS[field]
                valid = (
                    bool(re.fullmatch(r"[0-9]{1,20}", value))
                    and low <= int(value) <= high
                )
                if valid:
                    value = int(value)
            if not valid:
                raise ValueError(f"Invalid {field} on line {line}")
            clean[field] = value
        if clean["loan_id"] in seen:
            raise ValueError("Duplicate loan_id")
        seen.add(clean["loan_id"])
        result.append(clean)
    return result


def check_snapshot(rows):
    if len(rows) != 4269 or {r["loan_id"] for r in rows} != set(range(1, 4270)):
        raise ValueError("Unexpected application IDs")
    if Counter(r["loan_status"] for r in rows) != {"Approved": 2656, "Rejected": 1613}:
        raise ValueError("Status counts changed")
    if (
        sum(r["loan_amount"] for r in rows) != 64604700000
        or sum(r[RES] < 0 for r in rows) != 28
    ):
        raise ValueError("Amount or negative count changed")


def outliers(rows):
    """One audit entry per flagged field. Quartiles match Step 2."""
    hits = []
    for field in (*LIMITS, *MONEY):
        q1, _, q3 = quantiles([Decimal(r[field]) for r in rows], method="inclusive")
        width = Decimal("1.5") * (q3 - q1)
        for row in rows:
            value = row[field]
            if not q1 - width <= value <= q3 + width:
                hits.append(
                    {
                        "loan_id": row["loan_id"],
                        "field": field,
                        "value": value,
                        "lower": q1 - width,
                        "upper": q3 + width,
                        "negative_residential": int(row[RES] < 0),
                    }
                )
    return hits
