"""Read-only exploratory analysis of the pinned warehouse snapshot."""

from math import log, sqrt

import numpy as np
import pandas as pd
from scipy.special import log_ndtr
from scipy.stats import binomtest, chi2_contingency

from .analytics import BASELINE, EXPORT
from .db import DATABASE, ROOT, get_engine
from .etl import AUDIT, CLEAN, validate
from .extract import FIELDS
from .transform import MONEY

OUT = ROOT / "data/exports/eda"
ASSETS = list(MONEY[2:])
LABEL = "approved"
NUM = [
    "income_annum",
    "loan_amount",
    "cibil_score",
    "loan_term",
    "no_of_dependents",
    *ASSETS,
    LABEL,
]


def divide(a, b):
    return a.div(b.where(b.gt(0))).replace([np.inf, -np.inf], np.nan)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def get_data():
    require(validate()["fingerprint"] == BASELINE, "Warehouse drift")
    with get_engine().connect() as c:
        q = c.exec_driver_sql
        q("START TRANSACTION READ ONLY")
        require(
            q("SELECT CURRENT_USER(),DATABASE()").one()
            == ("bank_reader@localhost", DATABASE),
            "Reader required",
        )
        result = q(f"""SELECT {",".join(FIELDS)},negative_residential FROM fact_loan_application
            JOIN dim_education USING (education_id)
            JOIN dim_employment USING (employment_id)
            JOIN dim_loan_status USING (loan_status_id) ORDER BY loan_id""")
        d = pd.DataFrame(result.all(), columns=result.keys())
    raw = pd.read_csv(CLEAN).sort_values("loan_id").reset_index(drop=True)
    for name in MONEY:
        require(
            all(a == int(b) for a, b in zip(d[name], raw[name], strict=True)),
            "Decimal mismatch",
        )
        d[name] = d[name].astype("int64")
    pd.testing.assert_frame_equal(
        d[list(FIELDS)], raw, check_dtype=False, check_exact=True
    )
    require(
        len(d) == 4269 and d.loan_id.is_unique and not d.isna().any().any(),
        "Invalid application keys or missing values",
    )
    d[LABEL] = d.loan_status.eq("Approved").astype(int)
    d["assets"] = d[ASSETS].sum(axis=1)
    d["coverage"] = divide(d.assets, d.loan_amount)
    d["multiple"] = divide(d.loan_amount, d.income_annum)
    d["short"] = d.loan_term.isin([2, 4])
    d["upper"] = d.cibil_score.ge(550)
    d["low_approval"] = ~d.upper & d.approved.eq(1)
    d["high_rejection"] = d.upper & d.approved.eq(0)
    require(
        d.negative_residential.eq(d.residential_assets_value.lt(0)).all(),
        "Flag mismatch",
    )
    x = d[NUM[:-1]]
    a, b = x.quantile(0.25), x.quantile(0.75)
    d["outlier"] = ((x < a - 1.5 * (b - a)) | (x > b + 1.5 * (b - a))).any(axis=1)
    require(
        set(d.loc[d.outlier, "loan_id"]) == set(pd.read_csv(AUDIT).loan_id),
        "Outlier mismatch",
    )
    d["covered"] = d.assets.ge(d.loan_amount)
    d["triple"] = d.loan_amount.ge(3 * d.income_annum)
    d["pattern_match"] = d.approved.eq(d.covered & (d.upper | (d.short & d.triple)))
    reconcile_sql(d)
    return d


def sensitivity(d):
    return pd.DataFrame(
        [
            {
                "population": k,
                "applications": len(g),
                "approved": g.approved.sum(),
                "rejected": len(g) - g.approved.sum(),
                "approval_pct": 100 * g.approved.mean(),
                "requested": g.loan_amount.sum(),
                "mean_request": g.loan_amount.mean(),
                "mean_income": g.income_annum.mean(),
                "mean_assets": g.assets.mean(),
                "mean_score": g.cibil_score.mean(),
                "low_approved": g.low_approval.sum(),
                "high_rejected": g.high_rejection.sum(),
                "negative": g.negative_residential.sum(),
                "median_multiple": g.multiple.median(),
                "median_coverage": g.coverage.median(),
                "score_r": g.cibil_score.corr(g.approved),
            }
            for k, g in [("all", d), ("excluding outliers", d[~d.outlier])]
        ]
    ).set_index("population")


def reconcile_sql(d):
    base = pd.read_csv(EXPORT / "Q01.csv").iloc[0]
    for k, group in d.groupby("loan_status"):
        require(
            group.loan_amount.sum() == base[k.lower() + "_requested"],
            "Decision amount mismatch",
        )
    require(d.loan_id.nunique() == base.unique_ids, "SQL ID count")
    for file, calc in [("Q01", sensitivity(d).iloc[:1]), ("Q47", sensitivity(d))]:
        sql = pd.read_csv(EXPORT / (file + ".csv"))
        for column in sql.columns.intersection(calc.columns):
            np.testing.assert_allclose(
                calc[column],
                sql[column],
                rtol=0,
                atol={"approval_pct": 0.005, "mean_score": 0.00005}.get(
                    column, 0.000001
                ),
            )
    require(
        d.loc[d.low_approval, "short"].all()
        and d.loc[d.high_rejection, "coverage"].lt(1).all(),
        "Exception pattern changed",
    )


def summary(d, keys):
    g = d.groupby(keys, observed=True)
    t = g.agg(
        n=("loan_id", "size"),
        approved=("approved", "sum"),
        requested=("loan_amount", "sum"),
        mean_score=("cibil_score", "mean"),
        median_multiple=("multiple", "median"),
    )
    t["approval_pct"] = 100 * divide(t.approved, t.n)
    return t


def wilson(k, n):
    return binomtest(int(k), int(n)).proportion_ci(method="wilson")


def inference(d):
    records = []
    for label, mask in {
        "Score 550+": d.upper,
        "Term 2 or 4": d.short,
        "Graduate": d.education.eq("Graduate"),
        "Self-employed": d.self_employed.eq("Yes"),
    }.items():
        groups = [d.loc[m, LABEL] for m in [mask, ~mask]]
        cells = [[int(g.sum()), int(len(g) - g.sum())] for g in groups]
        stat, _, df, expected = chi2_contingency(cells, correction=False)
        require(expected.min() >= 5 and df == 1, "Unsupported Pearson approximation")
        p, q = [g.mean() for g in groups]
        (a, b), (c, e) = [wilson(g.sum(), len(g)) for g in groups]
        diff = p - q
        records.append(
            {
                "contrast": label,
                "n1": len(groups[0]),
                "n0": len(groups[1]),
                "pct1": 100 * p,
                "pct0": 100 * q,
                "gap_pp": 100 * diff,
                "lower": 100 * (diff - np.hypot(p - a, e - q)),
                "upper": 100 * (diff + np.hypot(b - p, q - c)),
                "chi2": stat,
                "min_expected": expected.min(),
                "cramers_v": sqrt(stat / len(d)),
                "log10_p": (log(2) + log_ndtr(-sqrt(stat))) / log(10),
            }
        )
    t = pd.DataFrame(records).set_index("contrast").sort_values("log10_p")
    t["holm_log10_p"] = (
        (t.log10_p + np.log10(np.arange(len(t), 0, -1))).cummax().clip(upper=0)
    )
    return t


def tables(d):
    low = d[d.low_approval]
    high = d[d.high_rejection]
    cut = pd.DataFrame(
        [
            {
                "boundary": v,
                "exceptions": int((d.cibil_score.ge(v) != d.approved.eq(1)).sum()),
            }
            for v in range(540, 561)
        ]
    ).set_index("boundary")
    sql = pd.read_csv(EXPORT / "Q44.csv").set_index("boundary")
    require(cut.exceptions.equals(sql.exceptions), "SQL boundary mismatch")
    return {
        "pattern_audit": summary(
            d, ["upper", "short", "triple", "covered", "pattern_match"]
        ),
        "overall_interval": pd.DataFrame(
            [wilson(d.approved.sum(), len(d))], columns=["lower", "upper"]
        ),
        "profile": d[NUM[:-1] + ["coverage", "multiple", "assets"]]
        .describe(percentiles=[0.1, 0.25, 0.5, 0.75, 0.9])
        .T,
        "sensitivity": sensitivity(d),
        "contrasts": inference(d),
        "thresholds": cut,
        "pearson": d[NUM].corr(),
        "spearman": d[NUM].corr(method="spearman"),
        "low_approvals": low,
        "high_rejections": high,
        "term_score": summary(d, ["upper", "loan_term"]),
        "low_score_detail": summary(
            d.loc[~d.upper].assign(over_three=d.loan_amount.gt(3 * d.income_annum)),
            ["short", "over_three"],
        ),
        "coverage_score": summary(
            d.assign(covered=d.assets.ge(d.loan_amount)), ["upper", "covered"]
        ),
        "education_score": summary(d, ["upper", "education"]),
        "employment_score": summary(d, ["upper", "self_employed"]),
        "decisions": summary(d, "loan_status"),
        "asset_flags": summary(d, ["negative_residential", "outlier"]),
        "financial": d.groupby("loan_status")[
            [
                "income_annum",
                "loan_amount",
                "assets",
                "coverage",
                "multiple",
                "cibil_score",
            ]
        ].median(),
        "term": summary(d, "loan_term"),
    }
