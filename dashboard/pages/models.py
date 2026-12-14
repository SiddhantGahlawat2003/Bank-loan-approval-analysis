"""Frozen evaluation views and a separate preset-only simulator."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components import NAVY, TEAL, cards, compact, panel, pct, plot, table
from dashboard.data_service import EXAMPLES, sealed, simulate, validation

VIEWS = {
    "original_financial": "Original",
    "engineered": "Engineered",
    "without_score": "No score",
    "without_rule_inputs": "No rule inputs",
}
FAMILIES = {
    "dummy": "Dummy",
    "logistic": "Logistic regression",
    "tree": "Decision tree",
    "forest": "Random forest",
    "gradient": "Gradient boosting",
    "xgboost": "XGBoost",
}


def performance():
    metrics = sealed("final_test_metrics.csv").set_index("metric")
    m = metrics.test
    cards(
        ("Test accuracy", pct(m.accuracy)),
        ("Macro F1", f"{m.macro_f1:.4f}"),
        ("ROC-AUC", f"{m.roc_auc:.4f}"),
        ("Brier score", f"{m.brier:.5f}"),
    )
    st.caption(
        "Engineered decision tree · Fixed threshold 0.5 · One rejection was classified as approval with maximum confidence."
    )
    section = st.segmented_control(
        "Evaluation",
        ["Test diagnostics", "Validation comparison", "All test metrics"],
        default="Test diagnostics",
        required=True,
        label_visibility="collapsed",
    )
    if section == "Test diagnostics":
        left, right = st.columns(2)
        with left, panel("cm", "Confusion matrix"):
            labels = ["Rejected", "Approved"]
            cells = (
                m[["tn", "fp", "fn", "tp"]]
                .astype(int)
                .to_numpy()
                .reshape(2, 2)
                .tolist()
            )
            fig = go.Figure(
                go.Heatmap(
                    z=cells,
                    x=labels,
                    y=labels,
                    colorscale=["#e5eff5", "#006961"],
                    texttemplate="%{z}",
                    showscale=False,
                    hovertemplate="Actual %{y}<br>Predicted %{x}: %{z}<extra></extra>",
                )
            )
            fig.update_yaxes(autorange="reversed", title="Recorded")
            fig.update_xaxes(title="Predicted")
            plot(fig, "confusion")
        with right, panel("cal", "Calibration"):
            t = sealed("final/calibration.csv")
            fig = go.Figure(
                go.Scatter(
                    x=[0, 1],
                    y=[0, 1],
                    mode="lines",
                    line={"color": "#8398ac", "dash": "dot"},
                    showlegend=False,
                )
            )
            fig.add_scatter(
                x=t.mean_p.tolist(),
                y=t.observed.tolist(),
                customdata=t.n.tolist(),
                mode="markers",
                marker={"size": 13, "color": TEAL},
                showlegend=False,
                hovertemplate="Mean score %{x}<br>Observed %{y:.3%}<br>n = %{customdata}<extra></extra>",
            )
            fig.update_xaxes(range=[-0.06, 1.06], title="Tree score")
            fig.update_yaxes(
                range=[-0.06, 1.06], title="Approval share", tickformat=".0%"
            )
            plot(fig, "reliability")
        st.caption(
            "The only observed score levels were 0 and 1. Among 399 scores of 1, 398 were recorded approvals. There is no evidence for intermediate probabilities."
        )
    elif section == "Validation comparison":
        t = validation().rename(columns={"view": "Feature set", "family": "Classifier"})
        t["Feature set"] = t["Feature set"].map(VIEWS)
        t["Classifier"] = t.Classifier.map(FAMILIES)
        st.caption(
            "Validation only · 641 applications · Each cell represents the variant selected within training folds."
        )
        metric = st.selectbox(
            "Metric",
            ["macro_f1", "balanced_accuracy", "roc_auc", "brier"],
            format_func=lambda v: v.replace("_", " ").title(),
        )
        matrix = t.pivot(index="Classifier", columns="Feature set", values=metric).loc[
            list(FAMILIES.values()), list(VIEWS.values())
        ]
        with panel("compare", "Six classifiers · four feature sets"):
            fig = go.Figure(
                go.Heatmap(
                    x=matrix.columns.tolist(),
                    y=matrix.index.tolist(),
                    z=matrix.values.tolist(),
                    colorscale=["#e7f2f3", TEAL],
                    reversescale=metric == "brier",
                    showscale=False,
                    texttemplate="%{z:.3f}",
                    textfont={"size": 11},
                    hovertemplate="%{y} · %{x}<br>%{z:.5f}<extra></extra>",
                )
            )
            fig.update_yaxes(
                tickmode="array",
                tickvals=list(FAMILIES.values()),
                ticktext=["Dummy", "Logistic", "Tree", "Forest", "Gradient", "XGBoost"],
            )
            fig.update_xaxes(
                tickmode="array",
                tickvals=list(VIEWS.values()),
                ticktext=["Original", "Engineered", "No score", "No rule inputs"],
                tickangle=-40,
            )
            plot(fig, "comparison", 325)
            st.caption("Higher scores are better except for Brier loss.")
        table(
            t[
                [
                    "Classifier",
                    "Feature set",
                    "macro_f1",
                    "balanced_accuracy",
                    "roc_auc",
                    "brier",
                    "cv_macro",
                    "cv_sd",
                ]
            ],
            "validation",
            "Validation results",
        )
    else:
        table(
            metrics.reset_index(),
            "test_metrics",
            "Final test estimates and bootstrap limits",
        )
        st.caption(
            "5,000 stratified resamples. Gaps equal test minus validation. Repeated resampling cannot create missing error types."
        )


def explain():
    left, right = st.columns([1.15, 1])
    with left, panel("importance", "Mean absolute SHAP contribution"):
        t = (
            sealed("final/shap_global.csv")
            .query("mean_absolute > 0")
            .sort_values("mean_absolute")
        )
        names = t.feature.map(
            {
                "cibil_score": "Score",
                "loan_term": "Term",
                "loan_to_income": "Loan / income",
                "loan_to_assets": "Loan / assets",
                "asset_surplus": "Asset surplus",
            }
        )
        fig = go.Figure(
            go.Bar(
                y=names.tolist(),
                x=t.mean_absolute.tolist(),
                orientation="h",
                marker_color=TEAL,
                hovertemplate="%{y}: %{x:.6f}<extra></extra>",
            )
        )
        plot(fig, "shap", 220)
        st.caption(
            "Approval probability units · 2,988 training rows as background. Correlated inputs can share attribution. These effects are not causal."
        )
    with right, panel("fair", "Selection gaps"):
        t = sealed("final/parity.csv")
        for row in t[t.metric == "selection"].itertuples():
            st.markdown(f"**{row.contrast} · {row.gap_pp:+.2f} pp**")
            st.caption(f"95% interval {row.low_pp:+.2f} to {row.high_pp:+.2f} points")
        st.caption(
            "Yes and No denote self-employment. Selection means predicted approval. Neither interval establishes fairness or discrimination."
        )
    field = st.selectbox(
        "Subgroup",
        [
            "Education",
            "Self-employment",
            "Score band",
            "Dependents",
            "Negative residential assets",
        ],
    )
    col = {
        "Education": "education",
        "Self-employment": "self_employed",
        "Score band": "score",
        "Dependents": "dependents",
        "Negative residential assets": "negative_residential",
    }[field]
    s = sealed("final/subgroups.csv")
    t = s[s.attribute == col].drop(columns="attribute")
    st.caption(
        "Rates are fractions. Review flags for support under 30 or denominators under 20. Missing rates are undefined. This is not a comprehensive protected-class or legal fairness audit."
    )
    first = [
        "group",
        "support",
        "flag",
        "selection",
        "precision",
        "recall",
        "fpr",
        "specificity",
        "balanced_accuracy",
    ]
    table(
        t[first + [k for k in t if k not in first]],
        "subgroups",
        "Rates and confidence limits",
    )


def simulator():
    st.info(
        "Synthetic examples only. No personal information is accepted. This exercise cannot establish creditworthiness, repayment likelihood or an approval guarantee."
    )
    key = st.selectbox("Fictional example", list(EXAMPLES))
    frame, p = simulate(key)
    cards(
        ("Synthetic score", int(frame.cibil_score)),
        ("Term", int(frame.loan_term)),
        ("Income", compact(frame.income_annum)),
        ("Requested", compact(frame.loan_amount)),
    )
    left, right = st.columns(2)
    with left, panel("inputs", "Synthetic asset composition"):
        fig = go.Figure(
            go.Bar(
                y=["Residential", "Commercial", "Luxury", "Bank"],
                x=list(EXAMPLES[key][4:8]),
                orientation="h",
                marker_color=NAVY,
            )
        )
        plot(fig, "synthetic", 210)
    with right, panel("result", "Historical label simulation"):
        st.subheader("Approved label" if p >= 0.5 else "Rejected label", anchor=False)
        st.write(f"Tree score {p:.1f} · Fixed cutoff 0.5")
        st.caption(
            f"Request / income {frame.loan_to_income:.2f}× · Asset coverage {frame.asset_coverage:.2f}×"
        )
        st.caption(
            "The tree returned a score of 1 for a recorded rejection during final evaluation. Extreme scores can be wrong. Never use this simulation for lending."
        )
    with st.expander("Inspect fictional inputs"):
        st.dataframe(
            pd.DataFrame({"Input": frame.index, "Value": frame.astype(str).values}),
            hide_index=True,
        )
