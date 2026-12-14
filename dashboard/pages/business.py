"""Five interactive warehouse views."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import (
    NAVY,
    ORANGE,
    TEAL,
    cards,
    compact,
    decisions,
    panel,
    pct,
    plot,
    profile,
    rate_chart,
    table,
)
from src.eda import ASSETS, wilson
from src.extract import FIELDS

LABELS = {
    "education": "Education",
    "self_employed": "Self-employed",
    "loan_term": "Term",
    "no_of_dependents": "Dependents",
}


def overview(d):
    cards(
        ("Applications", f"{len(d):,}"),
        ("Approval rate", pct(d.approved.mean())),
        ("Total requested", compact(d.loan_amount.sum())),
        ("Median request", compact(d.loan_amount.median())),
    )
    left, right = st.columns([0.9, 1.4])
    with left, panel("mix", "Recorded decisions"):
        plot(decisions(d), "mix")
        st.caption(
            f"{int(d.approved.sum()):,} approved · {int((d.approved == 0).sum()):,} rejected"
        )
    with right, panel("terms", "Approval rate by term"):
        rate_chart(d, "loan_term", "rates")
        st.caption("Term labels use the original numeric values.")
    with st.expander("Explore applications and download filtered rows"):
        table(
            d[
                [
                    "loan_status",
                    "cibil_score",
                    "income_annum",
                    "loan_amount",
                    "loan_term",
                    "education",
                    "self_employed",
                    "no_of_dependents",
                    *ASSETS,
                ]
            ].rename(
                columns={
                    **LABELS,
                    "loan_status": "Decision",
                    "cibil_score": "Score",
                    "income_annum": "Income",
                    "loan_amount": "Requested",
                }
            ),
            "applications",
            "Application records",
        )


def approvals(d):
    yes = d.approved.eq(1)
    cards(
        ("Approved", f"{yes.sum():,}"),
        ("Rejected", f"{(~yes).sum():,}"),
        ("Approved requests", compact(d.loc[yes, "loan_amount"].sum())),
        ("Rejected requests", compact(d.loc[~yes, "loan_amount"].sum())),
    )
    key = st.selectbox("Compare by", list(LABELS.values()))
    field = next(k for k, v in LABELS.items() if v == key)
    left, right = st.columns(2)
    with left, panel("segments", "Applications by decision"):
        f = go.Figure()
        for label, color in [("Approved", TEAL), ("Rejected", ORANGE)]:
            group = d[d.loan_status == label].groupby(field).size()
            f.add_bar(
                x=group.index.astype(str).tolist(),
                y=group.tolist(),
                name=label,
                marker_color=color,
            )
        f.update_layout(barmode="stack")
        f.update_xaxes(
            type="category",
            categoryorder="array",
            categoryarray=[str(a) for a in sorted(d[field].unique())],
        )
        plot(f, "decisions")
    with right, panel("group", "Share approved"):
        rate_chart(d, field, "share")
    t = profile(d, field)
    t["Rejected"] = t.Applications - t.Approved
    t["Rate"] = (t.Rate * 100).round(2)
    table(
        t.rename(
            columns={field: key, "Rate": "Approved %", "Median": "Median request"}
        ),
        "groups",
        "Group totals",
    )


def credit(d):
    low = d.cibil_score.lt(550)
    cards(
        ("Median score", f"{d.cibil_score.median():,.1f}"),
        ("Below 550", f"{low.sum():,}"),
        ("Approvals below 550", f"{d.low_approval.sum():,}"),
        ("Rejections at 550+", f"{d.high_rejection.sum():,}"),
    )
    left, right = st.columns(2)
    with left, panel("distribution", "Scores by decision"):
        fig = go.Figure()
        for label, color in [("Approved", TEAL), ("Rejected", ORANGE)]:
            s = d.loc[d.loan_status == label, "cibil_score"]
            if len(s):
                fig.add_histogram(
                    x=s.tolist(),
                    xbins={"start": 300, "end": 925, "size": 25},
                    name=label,
                    marker_color=color,
                )
        fig.update_layout(barmode="stack")
        fig.add_vline(x=550, line_dash="dot", line_color=NAVY)
        plot(fig, "histogram")
    with right, panel("boundary", "Approval rate near 550"):
        local = d[d.cibil_score.between(530, 569)].copy()
        if local.empty:
            st.info("No scores between 530 and 569 in this selection.")
        else:
            local["band"] = local.cibil_score // 5 * 5
            rate_chart(local, "band", "boundary")
            st.caption("Five-point bands labeled by their lower endpoint.")
    st.caption(
        "550 is a retrospectively observed boundary. The unusually sharp change suggests possible rule-generated labels."
    )
    table(
        profile(d, "cibil_score").rename(
            columns={"cibil_score": "Score", "Rate": "Approval fraction"}
        ),
        "scores",
        "Score detail",
    )


def financial(d):
    cards(
        ("Median income", compact(d.income_annum.median())),
        ("Median asset sum", compact(d.assets.median())),
        ("Request / income", multiple(d.multiple.median())),
        ("Assets / request", multiple(d.coverage.median())),
    )
    left, right = st.columns(2)
    with left, panel("income", "Income and requested amount"):
        t = d.groupby("income_annum").loan_amount.quantile([0.25, 0.5, 0.75]).unstack()
        f = go.Figure()
        for q, label, color in [
            (0.25, "P25", "#829ab0"),
            (0.5, "Median", TEAL),
            (0.75, "P75", NAVY),
        ]:
            f.add_scatter(
                x=t.index.tolist(),
                y=t[q].tolist(),
                mode="lines+markers" if len(t) < 6 else "lines",
                name=label,
                line_color=color,
            )
        f.update_xaxes(title="Annual income")
        f.update_yaxes(title="Requested")
        plot(f, "amounts", 275)
    with right, panel("assets", "Mean recorded assets"):
        f = go.Figure(
            go.Bar(
                x=d[ASSETS].mean().tolist(),
                y=["Residential", "Commercial", "Luxury", "Bank"],
                orientation="h",
                marker_color=TEAL,
            )
        )
        plot(f, "asset_types", 275)
    st.caption(
        "Ratios are medians of valid records. Signed residential values are retained. Asset sums do not establish collateral eligibility."
    )
    table(
        d[
            [
                "loan_status",
                "income_annum",
                "loan_amount",
                "assets",
                "multiple",
                "coverage",
            ]
        ]
        .round(4)
        .rename(
            columns={
                "loan_status": "Status",
                "income_annum": "Income",
                "loan_amount": "Requested",
                "assets": "Assets",
                "multiple": "Request / income",
                "coverage": "Assets / request",
            }
        ),
        "financial",
        "Financial records",
    )


def multiple(v):
    return "—" if pd.isna(v) else f"{v:.2f}×"


def quality(d):
    lo, hi = wilson(d.approved.sum(), len(d))
    cards(
        ("IQR outliers", f"{d.outlier.sum():,}"),
        ("Negative residential", f"{d.negative_residential.sum():,}"),
        ("Duplicate IDs", str(d.loan_id.duplicated().sum())),
        (
            "Null source cells",
            str(d[list(FIELDS)].isna().sum().sum()),
        ),
    )
    left, right = st.columns(2)
    with left, panel("corr", "Numeric associations"):
        cols = [
            "income_annum",
            "loan_amount",
            "assets",
            "loan_term",
            "cibil_score",
            "approved",
        ]
        labels = ["Income", "Request", "Assets", "Term", "Score", "Approval"]
        corr = d[cols].corr(method="spearman")
        if len(d) < 3 or corr.isna().all().all():
            st.info("Insufficient variation for a correlation matrix.")
        else:
            fig = go.Figure(
                go.Heatmap(
                    x=labels,
                    y=labels,
                    z=corr.values.tolist(),
                    zmin=-1,
                    zmax=1,
                    colorscale=[ORANGE, "#f7fafc", TEAL],
                    showscale=False,
                    hovertemplate="%{x} / %{y}: %{z:.3f}<extra></extra>",
                )
            )
            plot(fig, "correlation", 285)
        st.caption("Spearman correlations. Blank cells indicate constant values.")
    with right, panel("sensitivity", "Outlier sensitivity"):
        rows = []
        for label, g in [("Selection", d), ("Without outliers", d[~d.outlier])]:
            rows.append(
                [label, len(g), pct(g.approved.mean()), compact(g.loan_amount.mean())]
            )
        st.dataframe(
            pd.DataFrame(rows, columns=["Group", "N", "Approval", "Avg. request"]),
            hide_index=True,
        )
        st.markdown(f"**Approval rate · {pct(d.approved.mean())}**")
        st.caption(
            f"95% Wilson interval · {pct(lo)} to {pct(hi)}. Assumes independent applications. Filtering and unknown sampling limit inference."
        )
        st.caption(
            "Flags use the original sample's 1.5 × IQR fences. No records are removed from the warehouse."
        )
    table(
        d[["income_annum", "loan_amount", "assets", "cibil_score", "loan_term"]]
        .describe()
        .round(2)
        .rename_axis("Measure")
        .reset_index(),
        "summary",
        "Descriptive statistics",
    )
