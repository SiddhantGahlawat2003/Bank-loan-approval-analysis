"""Private graphics built from grouped observations only."""

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotly.graph_objects as go
from matplotlib.ticker import StrMethodFormatter

from .eda import ASSETS, ROOT, summary

CHARTS = ROOT / "assets/charts/eda"
INK = "#142d45"
COLORS = ["#007a76", "#cc542f", "#385f9d", "#8b5a93"]


def grouped(d, x, edges):
    bins = pd.cut(x, edges, right=False)
    return pd.crosstab(bins, d.loan_status).reindex(
        columns=["Approved", "Rejected"], fill_value=0
    )


def plots(d, t):
    def bars(name, title, values, y="Applications", kind="bar"):
        frame = values.to_frame() if isinstance(values, pd.Series) else values.copy()
        frame.index = frame.index.astype(str)
        return (name, title, frame, y, kind)

    def rate(field):
        return summary(d, field).approval_pct.rename("Approval")

    def matrix(index, column):
        return (
            d.pivot_table(
                index=index, columns=column, values="approved", aggfunc="mean"
            )
            * 100
        )

    scores = np.arange(300, 926, 25)
    yield bars("01_status", "Recorded decisions", d.loan_status.value_counts())
    yield bars(
        "02_scores", "Score distribution by decision", grouped(d, d.cibil_score, scores)
    )
    yield bars(
        "03_income",
        "Annual income by decision",
        grouped(d, d.income_annum / 1e6, np.arange(11)),
    )
    yield bars(
        "04_requests",
        "Requested amounts by decision",
        grouped(d, d.loan_amount / 1e6, np.arange(0, 41, 4)),
    )
    yield bars(
        "05_term", "Approval by recorded term", rate("loan_term"), "Approval (%)"
    )
    yield bars(
        "06_education", "Education by decision", pd.crosstab(d.education, d.loan_status)
    )
    yield bars(
        "07_employment",
        "Self-employment by decision",
        pd.crosstab(d.self_employed, d.loan_status),
    )
    yield bars(
        "08_dependents",
        "Approval by number of dependents",
        rate("no_of_dependents"),
        "Approval (%)",
    )
    yield bars(
        "09_intersection",
        "Approval by education and self-employment",
        matrix("education", "self_employed"),
        "Approval (%)",
    )
    assets = d.groupby("loan_status")[ASSETS].mean().T / 1e6
    assets.index = ["Residential", "Commercial", "Luxury", "Bank"]
    yield bars(
        "10_assets",
        "Mean recorded assets by component",
        assets,
        "Stored units (millions)",
    )
    yield bars(
        "11_zeros",
        "Zero valuations by asset type",
        pd.Series((d[ASSETS] == 0).sum().values, index=assets.index),
    )
    yield bars(
        "12_negative",
        "Residential asset flags by decision",
        pd.crosstab(
            d.negative_residential.map({1: "Negative", 0: "Nonnegative"}), d.loan_status
        ),
    )
    yield bars(
        "13_multiple",
        "Requested amount / annual income",
        grouped(d, d.multiple, np.arange(1, 4.51, 0.25)),
    )
    yield bars(
        "14_coverage",
        "Recorded asset sum / requested amount",
        grouped(d, d.coverage, [0, 1, 1.5, 2, 2.5, 3, 3.5, 4, 5, np.inf]),
    )
    yield bars(
        "15_income_request",
        "Median request across annual income bands",
        d.groupby(
            [pd.cut(d.income_annum / 1e6, np.arange(11), right=False), d.loan_status],
            observed=True,
        )
        .loan_amount.median()
        .unstack()
        / 1e6,
        "Stored units (millions)",
        "line",
    )
    yield bars(
        "16_amounts",
        "Total amount requested by decision",
        d.groupby("loan_status").loan_amount.sum() / 1e9,
        "Stored units (billions)",
    )
    yield bars(
        "17_outliers",
        "Mean values with and without outliers",
        t["sensitivity"][["mean_request", "mean_assets", "mean_income"]]
        .rename(
            columns={
                "mean_request": "Request",
                "mean_assets": "Asset sum",
                "mean_income": "Income",
            }
        )
        .T
        / 1e6,
        "Stored units (millions)",
    )
    yield bars(
        "18_curve",
        "Approval across 25-point score bands",
        rate(pd.cut(d.cibil_score, scores, right=False)),
        "Approval (%)",
        "line",
    )
    local = d[d.cibil_score.between(530, 569)]
    yield bars(
        "19_boundary",
        "Approval near 550 by five-point band start",
        summary(local, local.cibil_score // 5 * 5).approval_pct,
        "Approval (%)",
    )
    yield bars(
        "20_sweep",
        "Decisions inconsistent with a score split",
        t["thresholds"],
        "Exceptions",
        "line",
    )
    label = d.upper.map({True: "550+", False: "Below 550"})
    yield bars(
        "21_terms",
        "Approval by term and score group",
        matrix("loan_term", label),
        "Approval (%)",
    )
    yield bars(
        "22_low",
        "Approvals below 550 by term",
        d[d.low_approval].loan_term.value_counts().sort_index(),
    )
    yield bars(
        "23_high",
        "Rejections at 550+ by asset coverage",
        pd.cut(
            d.loc[d.high_rejection, "coverage"], [0.8, 0.85, 0.9, 0.95, 1], right=False
        )
        .value_counts()
        .sort_index(),
    )
    yield bars(
        "24_triple",
        "Below 550 at terms 2 or 4 by request / income",
        pd.crosstab(
            pd.cut(
                d.loc[d.short & ~d.upper, "multiple"],
                [0, 2, 2.5, 3, 3.5, 4.1],
                right=False,
            ),
            d.loan_status,
        ),
    )
    yield bars(
        "25_coverage_score",
        "Approval by score and asset coverage",
        matrix(label, d.covered.map({True: "At least 1", False: "Under 1"})),
        "Approval (%)",
    )
    yield bars(
        "26_grad",
        "Approval by education within score groups",
        matrix(label, "education"),
        "Approval (%)",
    )
    yield bars(
        "27_self",
        "Approval by employment within score groups",
        matrix(label, "self_employed"),
        "Approval (%)",
    )
    labels = [
        "Income",
        "Request",
        "Score",
        "Term",
        "Dependents",
        "Residential",
        "Commercial",
        "Luxury",
        "Bank",
        "Approval",
    ]
    for name, key in [("28_linear", "pearson"), ("29_rank", "spearman")]:
        yield bars(
            name,
            key.title() + " correlations",
            t[key].set_axis(labels).set_axis(labels, axis=1),
            "Correlation",
            "heat",
        )
    yield bars(
        "30_effect",
        "Strength of association with approval",
        t["contrasts"].cramers_v,
        "Cramer's V",
    )
    yield bars(
        "31_interval",
        "Approval gaps with pointwise 95% intervals",
        t["contrasts"][["gap_pp", "lower", "upper"]],
        "Percentage points",
        "interval",
    )


def render(spec):
    name, title, frame, y, kind = spec
    CHARTS.mkdir(parents=True, exist_ok=True)
    path = CHARTS / f"{name}.png"
    fig, ax = plt.subplots(
        figsize=(10, 6.4 if kind == "heat" else 5.4), layout="constrained"
    )
    ax.set_title(title, loc="left", fontsize=16, color=INK, fontweight="bold", pad=18)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, colors=INK, labelsize=9, pad=6)
    if kind == "heat":
        ax.imshow(frame, cmap="RdBu", vmin=-1, vmax=1, aspect="auto")
        ax.set_yticks(range(len(frame)), frame.index)
        for (i, j), v in np.ndenumerate(frame.values):
            ax.text(
                j,
                i,
                f"{v:.2f}",
                ha="center",
                va="center",
                fontsize=8,
                color="white" if abs(v) > 0.57 else INK,
            )
    else:
        ax.set_ylabel(y, color=INK)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e2eaf0")
        ax.yaxis.set_major_formatter(
            StrMethodFormatter("{x:,.2f}" if y == "Cramer's V" else "{x:,.0f}")
        )
        x = np.arange(len(frame))
        if kind == "interval":
            ax.errorbar(
                x,
                frame.gap_pp,
                yerr=[frame.gap_pp - frame.lower, frame.upper - frame.gap_pp],
                fmt="o",
                capsize=6,
                color=COLORS[0],
            )
            ax.axhline(0, color=INK, lw=1)
        else:
            for i, col in enumerate(frame):
                width = 0.78 / len(frame.columns)
                style = {"label": str(col), "color": COLORS[i]}
                if kind == "line":
                    ax.plot(x, frame[col], marker="o", **style)
                else:
                    rects = ax.bar(
                        x + width * (i - (len(frame.columns) - 1) / 2),
                        frame[col],
                        width=width,
                        **style,
                    )
                    if frame.size <= 14:
                        ax.bar_label(
                            rects,
                            fmt="%.0f" if y == "Applications" else "%.2f",
                            padding=3,
                            fontsize=9,
                        )
            if len(frame.columns) > 1:
                ax.legend(
                    loc="upper center",
                    bbox_to_anchor=(0.5, -(0.30 if len(frame) > 6 else 0.12)),
                    ncol=3,
                    frameon=False,
                )
            if y == "Approval (%)":
                ax.set_ylim(0, 110)
            elif kind == "bar":
                ax.set_ylim(0, ax.get_ylim()[1] * 1.09)
    rotate = len(frame) > 6 and any(len(str(s)) > 4 for s in frame.index)
    ax.set_xticks(
        range(len(frame)),
        frame.index,
        rotation=45 if rotate else 0,
        ha="right" if rotate else "center",
    )
    if name[:2] in {"03", "04", "15"}:
        ax.set_xlabel("Band in millions of stored units")
    fig.savefig(path, dpi=135)
    plt.close(fig)
    if name[:2] in {"05", "15", "19", "20", "21", "28"}:
        interactive = go.Figure()
        if kind == "heat":
            interactive.add_heatmap(
                z=frame.values.tolist(),
                x=list(frame.columns),
                y=list(frame.index),
                zmin=-1,
                zmax=1,
                colorscale="RdBu",
            )
        else:
            for i, col in enumerate(frame):
                args = {
                    "x": list(frame.index),
                    "y": frame[col].tolist(),
                    "name": str(col),
                    "marker_color": COLORS[i],
                }
                if kind == "line":
                    interactive.add_scatter(**args, mode="markers+lines")
                else:
                    interactive.add_bar(**args)
            interactive.update_yaxes(title=y)
        interactive.update_layout(
            title=title, template="plotly_white", xaxis_type="category"
        )
        if name.startswith("15"):
            interactive.update_xaxes(title="Annual income in millions of stored units")
        interactive.write_html(
            path.with_suffix(".html"), include_plotlyjs=True, auto_open=False
        )
    return path
