"""Exploratory selection and error diagnostics, with denominator checks."""

import numpy as np
import pandas as pd
from scipy.stats import binomtest


def interval(k, n, level=0.95):
    if not n:
        return np.nan, np.nan
    return tuple(
        binomtest(int(k), int(n)).proportion_ci(confidence_level=level, method="wilson")
    )


def rates(y, pred):
    n = len(y)
    pos = int(y.sum())
    neg = n - pos
    selected = int(pred.sum())
    tp = int(((y == 1) & (pred == 1)).sum())
    fp = selected - tp
    row = {
        "support": n,
        "positive": pos,
        "negative": neg,
        "selected": selected,
        "fp": fp,
        "fn": pos - tp,
    }
    for key, k, den in [
        ("selection", selected, n),
        ("precision", tp, selected),
        ("recall", tp, pos),
        ("fpr", fp, neg),
        ("specificity", neg - fp, neg),
    ]:
        row[key] = k / den if den else np.nan
        row[key + "_low"], row[key + "_high"] = interval(k, den)
        row[key + "_stable"] = n >= 30 and den >= 20
    row["balanced_accuracy"] = (row["recall"] + row["specificity"]) / 2
    row["balanced_accuracy_stable"] = n >= 30 and min(pos, neg) >= 20
    row["balanced_accuracy_low"], row["balanced_accuracy_high"] = (
        np.array(interval(tp, pos, 0.975)) + interval(neg - fp, neg, 0.975)
    ) / 2
    row["flag"] = (
        "small group"
        if n < 30
        else "sparse denominator"
        if min(pos, neg, selected) < 20
        else "adequate counts"
    )
    return row


def compare(a, b):
    gaps = []
    for field in ["selection", "precision", "recall", "fpr", "specificity"]:
        if not (a[field + "_stable"] and b[field + "_stable"]):
            continue
        delta = a[field] - b[field]
        lo = delta - np.hypot(
            a[field] - a[field + "_low"], b[field + "_high"] - b[field]
        )
        hi = delta + np.hypot(
            a[field + "_high"] - a[field], b[field] - b[field + "_low"]
        )
        gaps.append(
            {
                "metric": field,
                "gap_pp": delta * 100,
                "low_pp": lo * 100,
                "high_pp": hi * 100,
            }
        )
    return gaps


def groups(x, manifest, y, p):
    pred = (p >= 0.5).astype(int)
    fields = {
        "education": manifest.education,
        "self_employed": manifest.self_employed,
        "score": pd.cut(
            x.cibil_score, [300, 500, 550, 600, 700, 800, 901], right=False
        ),
        "dependents": x.no_of_dependents,
        "negative_residential": manifest.negative_residential,
    }
    records = []
    gaps = []
    for name, series in fields.items():
        by_group = {}
        for value in sorted(series.unique()):
            mask = (series == value).to_numpy(dtype=bool)
            r = rates(y[mask], pred[mask])
            records.append({"attribute": name, "group": str(value), **r})
            by_group[value] = r
        if name in {"education", "self_employed"}:
            a, b = (
                ("Graduate", "Not Graduate") if name == "education" else ("Yes", "No")
            )
            if a in by_group and b in by_group:
                gaps.extend(
                    {"attribute": name, "contrast": f"{a} minus {b}", **row}
                    for row in compare(by_group[a], by_group[b])
                )
    return pd.DataFrame(records), pd.DataFrame(gaps)
