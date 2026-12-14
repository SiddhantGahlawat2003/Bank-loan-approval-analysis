"""Training-reference explanations of locked approval scores."""

import numpy as np
import pandas as pd
import shap

from .final_evaluation import CHARTS, ML, OUT, require


def explain(tree, background, z, p):
    masker = shap.maskers.Independent(background, max_samples=len(background))
    explainer = shap.TreeExplainer(
        tree,
        data=masker,
        feature_perturbation="interventional",
        model_output="probability",
    )
    require(len(explainer.data) == len(background), "Background was sampled")
    # Check against the immutable scores instead of asking the model to score again.
    explanation = explainer(z, check_additivity=False)[:, :, 1]
    total = explanation.values.sum(axis=1) + explanation.base_values
    np.testing.assert_allclose(total, p, rtol=0, atol=1e-6)
    return explanation


def render(model, x, y, z, p):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    background = pd.read_csv(ML / "train_X_engineered.csv")
    require(
        len(background) == 2988 and list(background) == list(z), "Background mismatch"
    )
    sv = explain(model[-1], background, z, p)
    names = list(z)
    values = pd.DataFrame(sv.values, columns=names)
    values.to_csv(OUT / "shap_contributions.csv", index=False)
    stats = pd.DataFrame(
        {
            "mean_absolute": values.abs().mean(),
            "mean_signed": values.mean(),
            "mean_if_predicted_approval": values[p >= 0.5].mean(),
            "mean_if_predicted_rejection": values[p < 0.5].mean(),
        }
    ).sort_values("mean_absolute", ascending=False)
    stats.to_csv(OUT / "shap_global.csv", index_label="feature")
    # Display original values for the one-to-one numeric transformations.
    display = z.copy()
    for field in z:
        if field in x:
            display[field] = x[field].astype(float)
    sv.data = display.to_numpy(dtype=float)

    def save(name):
        plt.gcf().savefig(CHARTS / f"{name}.png", bbox_inches="tight", dpi=155)
        plt.close("all")

    shap.plots.bar(sv, max_display=6, show=False)
    save("shap_bar")
    np.random.seed(42)
    shap.plots.beeswarm(sv, max_display=6, show=False, plot_size=(10, 5))
    save("shap_beeswarm")
    active = stats.index[stats.mean_absolute > 1e-10]
    _fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    stats.loc[
        active, ["mean_if_predicted_approval", "mean_if_predicted_rejection"]
    ].rename(
        columns={
            "mean_if_predicted_approval": "Predicted approval",
            "mean_if_predicted_rejection": "Predicted rejection",
        }
    ).iloc[::-1].plot.barh(ax=ax, color=["#08786c", "#c4542d"])
    ax.axvline(0, color="black", lw=0.7)
    ax.set(
        title="Mean SHAP contribution by predicted decision",
        xlabel="Change in approval probability",
    )
    save("shap_summary")
    examples = []
    pred = p >= 0.5
    for label, mask in [
        ("true_positive", pred & (y == 1)),
        ("true_negative", ~pred & (y == 0)),
        ("false_positive", pred & (y == 0)),
        ("false_negative", ~pred & (y == 1)),
    ]:
        if not mask.any():
            continue
        block = values[mask]
        i = (block - block.median()).abs().sum(axis=1).idxmin()
        shap.plots.waterfall(sv[i], max_display=6, show=False)
        save("waterfall_" + label)
        examples.append(
            {
                "case": label,
                "base": sv.base_values[i],
                "probability": p[i],
                **values.loc[i, active].to_dict(),
            }
        )
    pd.DataFrame(examples).to_csv(OUT / "shap_examples.csv", index=False)
    return float(np.max(abs(sv.values.sum(axis=1) + sv.base_values - p)))
