"""Positive label is historical approval. No fitted probability calibration."""

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    auc,
    average_precision_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
)

ORDER = ["macro_f1", "balanced_accuracy", "roc_auc", "brier", "ece"]


def rank(frame):
    return frame.sort_values(
        [*ORDER, "candidate"],
        ascending=[False, False, False, True, True, True],
        kind="stable",
    )


def probabilities(model, x):
    if list(model.classes_) != [0, 1]:
        raise ValueError("Unexpected classes")
    p = model.predict_proba(x).astype(float)
    if (
        not np.isfinite(p).all()
        or (p < 0).any()
        or (p > 1).any()
        or not np.allclose(p.sum(axis=1), 1)
    ):
        raise ValueError("Invalid class probabilities")
    return p[:, 1]


def calibration(y, p):
    return (
        pd.DataFrame(
            {
                "bin": np.minimum((p * 10).astype(int), 9),
                "mean_p": p,
                "observed": np.asarray(y),
            }
        )
        .groupby("bin")
        .agg(
            mean_p=("mean_p", "mean"),
            observed=("observed", "mean"),
            n=("observed", "size"),
        )
    )


def metrics(y, p):
    pred = (p >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    precision, recall, _ = precision_recall_curve(y, p)
    bins = calibration(y, p)
    return {
        "accuracy": accuracy_score(y, pred),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred),
        "specificity": tn / (tn + fp),
        "f1": f1_score(y, pred),
        "macro_f1": f1_score(y, pred, average="macro"),
        "balanced_accuracy": balanced_accuracy_score(y, pred),
        "roc_auc": roc_auc_score(y, p),
        "average_precision": average_precision_score(y, p),
        "pr_auc": auc(recall, precision),
        "brier": brier_score_loss(y, p),
        "log_loss": log_loss(y, p),
        "ece": np.average(abs(bins.mean_p - bins.observed), weights=bins.n),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }


def charts(results, charts_dir):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image
    from sklearn.metrics import roc_curve

    ranking = pd.read_csv(results / "ranking.csv")
    probs = pd.read_csv(results / "probabilities.csv", float_precision="round_trip")
    y = probs.target
    views = ["original_financial", "engineered", "without_score", "without_rule_inputs"]
    titles = [
        "Original financial",
        "Engineered",
        "Without score",
        "Without suspected rule inputs",
    ]
    families = ["dummy", "logistic", "tree", "forest", "gradient", "xgboost"]
    labels = ["Dummy", "Logistic", "Tree", "Forest", "Gradient", "XGBoost"]
    colors = ["#687685", "#a44d00", "#006c7a", "#773da3", "#b13756", "#1965ae"]

    def save(fig, name):
        path = charts_dir / (name + ".png")
        fig.savefig(path, dpi=145, bbox_inches="tight")
        plt.close(fig)
        with Image.open(path) as im:
            im.verify()

    def entry(view, family):
        return ranking.loc[
            (ranking.view_name == view) & (ranking.family == family)
        ].iloc[0]

    ranking = ranking.rename(columns={"view": "view_name"})
    for kind, title, xlabel, ylabel in [
        ("roc", "ROC curves", "False positive rate", "True positive rate"),
        ("pr", "Precision and recall", "Recall", "Precision"),
        (
            "calibration",
            "Reliability by probability bin",
            "Mean predicted probability",
            "Observed approval share",
        ),
    ]:
        fig, axes = plt.subplots(2, 2, figsize=(12, 9))
        fig.suptitle(title + "  |  Validation", fontsize=17)
        for view, subtitle, ax in zip(views, titles, axes.flat, strict=True):
            if kind == "pr":
                ax.axhline(y.mean(), ls=":", color="gray")
            else:
                ax.plot([0, 1], [0, 1], ":", color="gray")
            for family, label, color in zip(families, labels, colors, strict=True):
                p = probs[entry(view, family).candidate].values
                if kind == "roc":
                    a, b, _ = roc_curve(y, p)
                elif kind == "pr":
                    b, a, _ = precision_recall_curve(y, p)
                else:
                    bins = calibration(y, p)
                    a, b = bins.mean_p, bins.observed
                ax.plot(
                    a,
                    b,
                    label=label,
                    color=color,
                    marker="o" if kind == "calibration" else None,
                    ms=4,
                    alpha=0.8,
                )
            ax.set(
                title=subtitle,
                xlim=(-0.02, 1.02),
                ylim=(-0.02, 1.02),
                xlabel=xlabel,
                ylabel=ylabel,
            )
            ax.grid(alpha=0.16)
        fig.legend(
            *axes[0, 0].get_legend_handles_labels(),
            loc="lower center",
            ncol=6,
            frameon=False,
        )
        fig.tight_layout(rect=(0, 0.05, 1, 0.96))
        save(fig, kind)
    fig, axes = plt.subplots(4, 6, figsize=(15, 10), layout="constrained")
    fig.suptitle(
        "Validation counts   |   Rows actual, columns predicted   |   R rejected, A approved",
        fontsize=15,
    )
    for i, view in enumerate(views):
        for j, family in enumerate(families):
            row = entry(view, family)
            ax = axes[i, j]
            matrix = np.array([[row.tn, row.fp], [row.fn, row.tp]])
            ax.imshow(matrix, cmap="Blues", vmin=0, vmax=400)
            for (r, c), val in np.ndenumerate(matrix):
                ax.text(
                    c,
                    r,
                    str(val),
                    ha="center",
                    va="center",
                    color="white" if val > 210 else "#102739",
                )
            ax.set_xticks([0, 1], ["R", "A"])
            ax.set_yticks([0, 1], ["R", "A"])
            if i == 0:
                ax.set_title(labels[j])
            if j == 0:
                ax.set_ylabel(titles[i].replace("suspected rule inputs", "rule inputs"))
    save(fig, "confusion")
    fig, ax = plt.subplots(figsize=(11, 5), layout="constrained")
    grid = (
        ranking.pivot(index="view_name", columns="family", values="macro_f1")
        .loc[views, families]
        .values
    )
    ax.imshow(grid, cmap="YlGnBu", vmin=0.35, vmax=1, aspect="auto")
    for (r, c), value in np.ndenumerate(grid):
        ax.text(
            c,
            r,
            f"{value:.4f}",
            color="white" if value > 0.75 else "black",
            ha="center",
            va="center",
        )
    ax.set_xticks(range(6), labels)
    ax.set_yticks(range(4), titles)
    ax.set_title("Validation macro F1 by training-selected configuration", pad=15)
    save(fig, "features")
    frame = pd.read_csv(results / "learning.csv")
    fig, ax = plt.subplots(figsize=(9, 5), layout="constrained")
    for key, color in [("train", colors[1]), ("cv", colors[2])]:
        ax.errorbar(
            frame.n,
            frame[key],
            yerr=frame[key + "_sd"],
            label=key.upper(),
            color=color,
            marker="o",
            capsize=5,
        )
    ax.set(
        title=ranking.iloc[0].candidate + "  |  Mean and one fold SD",
        xlabel="Training applications per fold",
        ylabel="Macro F1",
    )
    ax.legend()
    ax.grid(alpha=0.2)
    save(fig, "learning")
