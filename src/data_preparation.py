"""Deterministic partitions and train-only transforms. No classifier fitting."""

import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from .eda import BASELINE, ROOT, get_data, require, validate
from .extract import FIELDS
from .feature_engineering import FEATURE_SETS, LINEAGE, diagnostic, engineer, target

SEED = 42
ML = ROOT / "data/processed/ml"


def partition(y, seed=SEED):
    """Key sorting makes the split invariant to input row ordering."""
    if y.index.has_duplicates or y.index.hasnans or set(y.unique()) != {0, 1}:
        raise ValueError("Expected unique application keys and binary labels")
    y = y.sort_index()
    holdout = round(0.30 * len(y))
    train, rest = train_test_split(
        y.index, test_size=holdout, random_state=seed, stratify=y
    )
    validation, test = train_test_split(
        rest, test_size=holdout // 2, random_state=seed + 1, stratify=y.loc[rest]
    )
    parts = {"train": train, "validation": validation, "test": test}
    keys = [k for ids in parts.values() for k in ids]
    require(len(keys) == len(y) and set(keys) == set(y.index), "Partition integrity")
    return parts


def pipeline(columns):
    cat = [c for c in columns if c == "self_employed"]
    numeric = [c for c in columns if c not in cat and not c.startswith("negative_")]
    binary = [c for c in columns if c.startswith("negative_")]
    transformer = ColumnTransformer(
        [
            ("scaled", StandardScaler(), numeric),
            (
                "category",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                cat,
            ),
            ("flag", "passthrough", binary),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
    return Pipeline([("columns", transformer)]).set_output(transform="pandas")


def preprocess(x, parts, view):
    columns = FEATURE_SETS[view]
    # Drop the audit index before any sklearn call.
    inputs = {
        s: x.loc[ids, list(columns)].reset_index(drop=True) for s, ids in parts.items()
    }
    prep = pipeline(columns)
    prep.fit(inputs["train"])
    return prep, {s: prep.transform(frame) for s, frame in inputs.items()}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare_ml():
    data = get_data().set_index("loan_id", verify_integrity=True)
    source = data[[k for k in FIELDS if k != "loan_id"]]
    y = target(source.loan_status)
    parts = partition(y)
    x = engineer(source)
    require(
        x.negative_residential.eq(data.negative_residential).all(), "Sign flag mismatch"
    )
    require(x.notna().all().all(), "Missing value requires explicit review")
    require(
        len(data) == 4269
        and data.outlier.sum() == 91
        and x.negative_residential.sum() == 28,
        "Snapshot changed",
    )
    benchmark = diagnostic(source)
    summary = {}
    manifest = []
    ML.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=ML) as tmp:
        folder = Path(tmp)
        source.to_csv(folder / "source_audit.csv")
        x.to_csv(folder / "features_audit.csv")
        for split, ids in parts.items():
            labels = y.loc[ids]
            require(abs(labels.mean() - y.mean()) < 0.005, "Class proportion drift")
            audit = data.loc[
                ids, ["education", "self_employed", "negative_residential", "outlier"]
            ].copy()
            audit["split"] = split
            audit["position"] = np.arange(len(ids))
            manifest.append(audit)
            audit.to_csv(folder / f"{split}_manifest.csv")
            labels.to_csv(folder / f"{split}_y.csv", index=False)
            summary[split] = {
                "rows": len(ids),
                "approved": int(labels.sum()),
                "rejected": int((labels == 0).sum()),
                "approval_pct": round(100 * labels.mean(), 4),
                "negative": int(audit.negative_residential.sum()),
                "outliers": int(audit.outlier.sum()),
                "diagnostic_agreements": int(labels.eq(benchmark.loc[ids]).sum()),
            }
        pd.concat(manifest).to_csv(folder / "split_manifest.csv")
        for view, columns in FEATURE_SETS.items():
            prep, frames = preprocess(x, parts, view)
            joblib.dump(prep, folder / f"{view}.joblib", compress=3)
            fitted = prep.named_steps["columns"].named_transformers_["scaled"]
            require(
                fitted.n_samples_seen_ == len(parts["train"]), "Scaler sample mismatch"
            )
            np.testing.assert_allclose(
                fitted.mean_,
                x.loc[parts["train"], fitted.feature_names_in_].mean().to_numpy(),
            )
            for split, frame in frames.items():
                require(
                    np.isfinite(frame.to_numpy(dtype=float)).all(),
                    "Undefined transformed value",
                )
                path = folder / f"{split}_X_{view}.csv"
                frame.to_csv(path, index=False)
                pd.testing.assert_frame_equal(
                    pd.read_csv(path), frame, check_dtype=False, check_exact=False
                )
            print(
                view,
                len(columns),
                "inputs,",
                frames["train"].shape[1],
                "output columns",
            )
        info = {
            "seed": SEED,
            "warehouse": BASELINE,
            "sklearn": sklearn.__version__,
            "sets": FEATURE_SETS,
            "lineage": {k: sorted(v) for k, v in LINEAGE.items()},
            "summary": summary,
            "sha256": {p.name: digest(p) for p in sorted(folder.iterdir())},
        }
        (folder / "metadata.json").write_text(
            json.dumps(info, indent=2), encoding="utf8"
        )
        require(validate()["fingerprint"] == BASELINE, "Post-run drift")
        for path in folder.iterdir():
            path.replace(ML / path.name)
    return summary
