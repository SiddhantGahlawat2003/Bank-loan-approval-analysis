"""Single-use holdout scoring and reproducible reporting from locked predictions."""

import json
from importlib.metadata import version

import numpy as np
import pandas as pd
from sklearn.metrics import classification_report, precision_recall_curve, roc_curve
from sklearn.tree import DecisionTreeClassifier

from .data_preparation import ML, digest
from .db import ROOT
from .feature_engineering import FEATURE_SETS, engineer, target
from .model_evaluation import calibration, metrics, probabilities, rank
from .model_training import MODELS, PINS, RESULTS, integrity, require, verified_pipeline

NAME = "engineered__tree__0"
MODEL_SHA = "8f25dee60053a5936125c2c519eeb2ed922d5bafc1f563b28f0915c171ef7ee2"
META_SHA = "398da18bcfd3628da1e7dda06cc56ae77c9f3cd9c9e80a89a793e3cd0c354205"
DATA_SHA = "3a18e8e80e8baae8e96618d4dfcc7266b6b7ae1a8dcf5be9a42341d066da16d7"
TEST_SHA = "2ecaab0d3800f092b30a7ff55af7a80eb4455afbbcae3b77310ac5aa7cbc57fa"
OUT = RESULTS / "final"
CHARTS = ROOT / "assets/charts/model_evaluation"
COLS = list(FEATURE_SETS["engineered"])
SEED = 2026


def pinned(path, sha):
    require(digest(path) == sha, f"Integrity mismatch: {path.name}")


def locked():
    manifest = MODELS / "manifest.json"
    meta = ML / "metadata.json"
    pinned(manifest, META_SHA)
    pinned(meta, DATA_SHA)
    m = json.loads(manifest.read_text())
    data = json.loads(meta.read_text())
    require(
        m["winner"] == NAME and m["threshold"] == 0.5 and m["pins"] == PINS,
        "Selection drift",
    )
    require(all(version(k) == v for k, v in m["versions"].items()), "Environment drift")
    for name, spec in m["models"].items():
        pinned(MODELS / (name + ".joblib"), spec["sha256"])
    for folder, items in [(ML, data["sha256"]), (RESULTS, m["results"])]:
        for name, sha in items.items():
            pinned(folder / name, sha)
    pinned(ML / "test_manifest.csv", TEST_SHA)
    winner = rank(pd.read_csv(RESULTS / "ranking.csv")).iloc[0]
    require(
        winner.candidate == NAME
        and winner.option == 0
        and winner["view"] == "engineered",
        "Rank mismatch",
    )
    path = MODELS / (NAME + ".joblib")
    model = verified_pipeline(path, MODEL_SHA)
    spec = m["models"][NAME]
    tree = model[-1]
    require(
        type(tree) is DecisionTreeClassifier
        and tree.get_params()
        == spec["parameters"]
        == DecisionTreeClassifier(random_state=42).get_params(),
        "Tree mismatch",
    )
    require(
        (tree.get_depth(), tree.get_n_leaves(), tree.tree_.n_node_samples[0])
        == (4, 6, 2988),
        "Tree shape",
    )
    require(
        model[0][0].named_transformers_["scaled"].n_samples_seen_ == 2988,
        "Scaler mismatch",
    )
    require(
        list(model.feature_names_in_) == spec["inputs"] == COLS
        and list(model[0].get_feature_names_out()) == spec["transformed"],
        "Feature mismatch",
    )
    require(list(model.classes_) == [0, 1], "Class order")
    integrity()
    return model, winner


def inputs(model):
    manifest = pd.read_csv(ML / "test_manifest.csv")
    require(
        manifest.position.tolist() == list(range(640))
        and manifest.split.eq("test").all(),
        "Holdout order",
    )
    ids = list(manifest.loan_id)
    for s in PINS:
        ids.extend(pd.read_csv(ML / f"{s}_manifest.csv").loan_id)
    require(len(ids) == len(set(ids)) == 4269, "Partition overlap")
    raw = (
        pd.read_csv(ML / "source_audit.csv", index_col="loan_id")
        .loc[manifest.loan_id]
        .reset_index(drop=True)
    )
    y = pd.read_csv(ML / "test_y.csv").target.to_numpy()
    require(
        np.array_equal(target(raw.loan_status), y)
        and np.bincount(y).tolist() == [242, 398],
        "Holdout labels",
    )
    x = engineer(raw)[COLS]
    require(
        raw.education.equals(manifest.education)
        and raw.self_employed.equals(manifest.self_employed)
        and x.negative_residential.eq(manifest.negative_residential).all(),
        "Subgroup alignment",
    )
    z = model[0].transform(x)
    pd.testing.assert_frame_equal(
        z,
        pd.read_csv(ML / "test_X_engineered.csv"),
        check_dtype=False,
        check_exact=False,
        rtol=1e-12,
        atol=1e-12,
    )
    return x, y, z, manifest


def score_once(folder, model, x, y):
    """An exclusive marker prevents retries or concurrent inference after a failure."""
    folder.mkdir(parents=True, exist_ok=True)
    lock = folder / "score.lock"
    path = folder / "scores.csv"
    receipt = folder / "receipt.json"
    binding = {"model": MODEL_SHA, "test": TEST_SHA, "threshold": 0.5}
    if folder.resolve() == OUT.resolve():
        require(
            lock.exists() and receipt.exists(),
            "Final evaluation sealed. No repeat scoring.",
        )
        pinned(
            receipt, "108a7284fb21803138dd2b2c886b96c64e6ffaa51ec998345c8d4f4da0dd43fc"
        )
    if lock.exists():
        require(
            receipt.exists() and json.loads(lock.read_text()) == binding,
            "Incomplete or incompatible score lock",
        )
        record = json.loads(receipt.read_text())
        require(record["binding"] == binding, "Score binding mismatch")
        pinned(path, record["sha256"])
        saved = pd.read_csv(path)
        require(np.array_equal(y, saved.actual), "Cached label mismatch")
        return saved.probability.to_numpy()
    require(not path.exists() and not receipt.exists(), "Unexpected prior evaluation")
    with lock.open("x") as f:
        json.dump(binding, f)
    p = probabilities(model, x)
    pd.DataFrame({"actual": y, "probability": p}).to_csv(path, index=False, mode="x")
    with receipt.open("x") as f:
        json.dump({"binding": binding, "sha256": digest(path)}, f, indent=2)
    return p


def bootstrap(y, p, n=5000, seed=SEED):
    # Each repeated (label, probability) pair contributes identically to all metrics.
    # Multinomial counts within labels are equivalent to sampling rows with replacement.
    rng = np.random.default_rng(seed)
    blocks = []
    for label in (0, 1):
        values, counts = np.unique(p[y == label], return_counts=True)
        blocks.append(
            (values, rng.multinomial(counts.sum(), counts / counts.sum(), size=n))
        )
    sampled = np.hstack([block[1] for block in blocks])
    unique, idx = np.unique(sampled, axis=0, return_inverse=True)
    labels = np.repeat([0, 1], [len(v) for v, _ in blocks])
    values = np.concatenate([v for v, _ in blocks])
    scores = pd.DataFrame(
        [metrics(np.repeat(labels, row), np.repeat(values, row)) for row in unique]
    )
    return (
        scores.iloc[idx].quantile([0.025, 0.975]).T.set_axis(["lower", "upper"], axis=1)
    )


def evaluate(y, p, winner):
    scores = pd.Series(metrics(y, p))
    df = bootstrap(y, p)
    df["test"] = scores
    df["validation"] = winner[df.index].astype(float)
    df["test_minus_validation"] = df.test - df.validation
    df.to_csv(RESULTS / "final_test_metrics.csv", index_label="metric")
    pred = (p >= 0.5).astype(int)
    report = classification_report(
        y,
        pred,
        labels=[0, 1],
        target_names=["Rejected", "Approved"],
        output_dict=True,
        zero_division=0,
    )
    report["accuracy"] = {"accuracy": report["accuracy"], "support": len(y)}
    pd.DataFrame(report).T.to_csv(OUT / "classification_report.csv")
    bins = calibration(y, p)
    bins.to_csv(OUT / "calibration.csv")
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    CHARTS.mkdir(parents=True, exist_ok=True)
    for kind, title in [
        ("confusion", "Recorded and predicted decisions"),
        ("roc", "Receiver operating characteristic"),
        ("pr", "Precision and recall"),
        ("calibration", "Reliability of approval probabilities"),
    ]:
        fig, ax = plt.subplots(figsize=(7, 5), layout="constrained")
        if kind == "confusion":
            arr = scores[["tn", "fp", "fn", "tp"]].to_numpy().reshape(2, 2).astype(int)
            ax.imshow(arr, cmap="Blues", vmin=0)
            for (i, j), value in np.ndenumerate(arr):
                ax.text(
                    j,
                    i,
                    str(value),
                    ha="center",
                    va="center",
                    fontsize=19,
                    color="white" if value > 200 else "#17334b",
                )
            ax.set_xticks([0, 1], ["Rejected", "Approved"])
            ax.set_yticks([0, 1], ["Rejected", "Approved"])
            ax.set(xlabel="Predicted", ylabel="Recorded")
        else:
            if kind == "pr":
                b, a, _ = precision_recall_curve(y, p)
                ax.axhline(y.mean(), ls=":", color="gray")
                ax.set(xlabel="Recall", ylabel="Precision")
            else:
                ax.plot([0, 1], [0, 1], ls=":", color="gray")
                if kind == "roc":
                    a, b, _ = roc_curve(y, p)
                    ax.set(xlabel="False positive rate", ylabel="True positive rate")
                else:
                    a, b = bins.mean_p, bins.observed
                    ax.set(
                        xlabel="Mean predicted probability",
                        ylabel="Observed approval share",
                    )
            ax.plot(
                a,
                b,
                marker="o",
                linewidth=2.5,
                color="#00766c",
                ls="none" if kind == "calibration" else "-",
            )
            ax.set(xlim=(-0.04, 1.04), ylim=(-0.04, 1.04))
        ax.set_title(title, pad=12)
        fig.savefig(CHARTS / f"{kind}.png", dpi=150)
        plt.close(fig)
    return df
