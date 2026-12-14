"""Row-local features with explicit raw-source dependencies."""

import numpy as np

from .transform import MONEY

ASSETS = MONEY[2:]
NAMES = ("residential", "commercial", "luxury", "bank")
FINANCIAL = (*MONEY, "cibil_score", "loan_term")
CONTEXT = ("no_of_dependents", "self_employed")
RULE_INPUTS = frozenset(FINANCIAL)
LINEAGE = {key: frozenset([key]) for key in (*FINANCIAL, *CONTEXT)}
LINEAGE["total_assets"] = frozenset(ASSETS)
LINEAGE["loan_to_income"] = frozenset(("loan_amount", "income_annum"))
for name in ("loan_to_assets", "asset_coverage", "asset_surplus"):
    LINEAGE[name] = frozenset((*ASSETS, "loan_amount"))
for component, field in zip(NAMES, ASSETS, strict=True):
    LINEAGE[component + "_share"] = frozenset(ASSETS)
    LINEAGE["negative_" + component] = frozenset([field])

# The other three sign indicators are retained for audit only.
PRIMARY = tuple(
    k for k in LINEAGE if not k.startswith("negative_") or k == "negative_residential"
)


def without(sources):
    return tuple(k for k in PRIMARY if LINEAGE[k].isdisjoint(sources))


FEATURE_SETS = {
    "original_financial": FINANCIAL,
    "engineered": PRIMARY,
    "without_score": without({"cibil_score"}),
    "without_rule_inputs": without(RULE_INPUTS),
}


def target(status):
    encoded = status.map({"Approved": 1, "Rejected": 0})
    if encoded.isna().any():
        raise ValueError("Unknown or missing decision")
    return encoded.astype("int8").rename("target")


def safe_ratio(numerator, denominator):
    ok = denominator.gt(0) & np.isfinite(denominator) & np.isfinite(numerator)
    return numerator.div(denominator.where(ok)).replace([np.inf, -np.inf], np.nan)


def engineer(source):
    # Select only application attributes, even when given a joined audit frame.
    x = source.loc[:, [*FINANCIAL, *CONTEXT]].copy()
    total = x[list(ASSETS)].sum(axis=1, min_count=len(ASSETS))
    x["total_assets"] = total
    x["loan_to_income"] = safe_ratio(x.loan_amount, x.income_annum)
    x["loan_to_assets"] = safe_ratio(x.loan_amount, total)
    x["asset_coverage"] = safe_ratio(total, x.loan_amount)
    x["asset_surplus"] = total - x.loan_amount
    for key, field in zip(NAMES, ASSETS, strict=True):
        x[key + "_share"] = safe_ratio(x[field], total)
        x["negative_" + key] = x[field].lt(0).astype("Int8").where(x[field].notna())
    return x


def diagnostic(source):
    """Retrospective agreement check only. Never concatenated to feature frames."""
    total = source[list(ASSETS)].sum(axis=1, min_count=len(ASSETS))
    short = source.loan_term.isin([2, 4])
    triple = source.loan_amount.ge(3 * source.income_annum)
    return (
        total.ge(source.loan_amount) & (source.cibil_score.ge(550) | (short & triple))
    ).astype("int8")
