"""Training and validation only. No partition generation or full-data extraction."""

import hashlib
import json
import os
import platform
from importlib.metadata import version
from io import BytesIO
from time import perf_counter

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.tree import DecisionTreeClassifier
from sqlalchemy import bindparam, text
from threadpoolctl import threadpool_limits
from xgboost import XGBClassifier

from .analytics import BASELINE
from .data_preparation import ML, SEED, digest, pipeline
from .db import DATABASE, ROOT, get_engine
from .extract import RAW, SHA256
from .feature_engineering import (
    CONTEXT,
    FEATURE_SETS,
    FINANCIAL,
    LINEAGE,
    engineer,
    target,
)
from .load import COLUMNS
from .model_evaluation import metrics, probabilities, rank
from .transform import MONEY

MODELS = ROOT / "models/step9"
RESULTS = ROOT / "data/exports/ml"
CHARTS = ROOT / "assets/charts/ml"
PINS = {
    "train": "cc7aae6ac429f3aaf3788b63a26f20be1b3ed3954e5516c387d0f4ede59991fa",
    "validation": "71b74c63cda2f5b474876d204a23142872981ae2a5ffd54815239ce6e78dce03",
}
OPTIONS = {
    "dummy": [{}],
    "logistic": [{}, {"C": 0.1}, {"C": 10.0}],
    "tree": [
        {},
        {"max_depth": 4, "min_samples_leaf": 3},
        {"max_depth": 8, "min_samples_leaf": 8},
    ],
    "forest": [
        {},
        {"max_depth": 7, "min_samples_leaf": 3},
        {"max_features": 0.7, "min_samples_leaf": 2},
    ],
    "gradient": [
        {},
        {"max_depth": 2, "learning_rate": 0.08},
        {"max_depth": 4, "learning_rate": 0.05},
    ],
    "xgboost": [
        {},
        {"max_depth": 3, "learning_rate": 0.1},
        {"max_depth": 4, "learning_rate": 0.07, "min_child_weight": 3},
    ],
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def warehouse_hash(c):
    """Recreate the Step 5 canonical serialization inside MySQL. Return only its hash."""
    pieces = []
    for name, cols in sorted(COLUMNS.items()):
        values = [
            f"JSON_QUOTE(CAST({col} AS CHAR))"
            if col in MONEY or name.startswith("dim_") and i == 1
            else col
            for i, col in enumerate(cols)
        ]
        seq = ", ',', ".join(values)
        pieces.append(f"""CONCAT('"{name}":{{', (SELECT GROUP_CONCAT(
        CONCAT(JSON_QUOTE(CAST({cols[0]} AS CHAR)), ':[', {seq}, ']')
        ORDER BY {cols[0]} SEPARATOR ',') FROM {name}), '}}')""")
    sql = (
        "SELECT /*+ SET_VAR(group_concat_max_len=4000000) */ SHA2(CONCAT('{', "
        + ", ',', ".join(pieces)
        + ", '}'),256)"
    )
    return c.exec_driver_sql(sql).scalar_one()


def integrity():
    with RAW.open("rb") as f:
        require(
            hashlib.file_digest(f, "sha256").hexdigest() == SHA256,
            "Raw checksum changed",
        )
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        require(warehouse_hash(c) == BASELINE, "Warehouse checksum changed")
    return BASELINE


def allowed(split):
    if split not in PINS:
        raise ValueError("Only training and validation permitted")
    return ML / f"{split}_manifest.csv"


def load_split(split):
    path = allowed(split)
    require(digest(path) == PINS[split], "Step 8 manifest changed")
    m = pd.read_csv(path)
    require(
        m.split.eq(split).all()
        and m.loan_id.is_unique
        and m.position.tolist() == list(range(len(m))),
        "Manifest alignment",
    )
    query = text(f"""SELECT loan_id,{",".join((*FINANCIAL, *CONTEXT))},loan_status
        FROM fact_loan_application JOIN dim_employment USING (employment_id)
        JOIN dim_loan_status USING (loan_status_id) WHERE loan_id IN :ids""").bindparams(
        bindparam("ids", expanding=True)
    )
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        require(
            c.exec_driver_sql("SELECT CURRENT_USER(),DATABASE()").one()
            == ("bank_reader@localhost", DATABASE),
            "Reader required",
        )
        raw = (
            pd.read_sql(
                query, c, params={"ids": m.loan_id.tolist()}, coerce_float=False
            )
            .set_index("loan_id")
            .loc[m.loan_id]
            .reset_index(drop=True)
        )
    for col in MONEY:
        require(raw[col].eq(raw[col].astype("int64")).all(), "Monetary precision")
        raw[col] = raw[col].astype("int64")
    y = target(raw.loan_status)
    require(y.eq(pd.read_csv(ML / f"{split}_y.csv").target).all(), "Target mismatch")
    x = engineer(raw)
    require(
        x.negative_residential.eq(m.negative_residential).all()
        and x.self_employed.eq(m.self_employed).all(),
        "Audit mismatch",
    )
    return x, y


def build(view, family, option=0):
    estimators = {
        "dummy": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(max_iter=2000),
        "tree": DecisionTreeClassifier(),
        "forest": RandomForestClassifier(n_estimators=100, n_jobs=1),
        "gradient": GradientBoostingClassifier(),
        "xgboost": XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.3,
            tree_method="hist",
            eval_metric="logloss",
            n_jobs=1,
        ),
    }
    clf = estimators[family].set_params(random_state=SEED, **OPTIONS[family][option])
    return Pipeline(
        [("preprocessing", pipeline(FEATURE_SETS[view])), ("classifier", clf)]
    )


def folds(y):
    return list(
        StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED).split(
            np.zeros(len(y)), y
        )
    )


def fit_fold(model, x, y, train, hold):
    require(not np.intersect1d(train, hold).size, "Overlapping folds")
    start = perf_counter()
    model.fit(x.iloc[train], y.iloc[train])
    seconds = perf_counter() - start
    scale = model[0][0].named_transformers_["scaled"]
    require(scale.n_samples_seen_ == len(train), "Scaler fit count")
    np.testing.assert_allclose(
        scale.mean_, x.iloc[train][scale.feature_names_in_].mean(), atol=1e-12
    )
    return {
        "fit_seconds": seconds,
        **metrics(y.iloc[hold], probabilities(model, x.iloc[hold])),
    }


def candidate(view, family, i):
    return f"{view}__{family}__{i}"


def search(x, y):
    rows = []
    splits = folds(y)
    for view, cols in FEATURE_SETS.items():
        for family, opts in OPTIONS.items():
            for i in range(len(opts)):
                for k, (train, hold) in enumerate(splits):
                    values = fit_fold(
                        build(view, family, i), x[list(cols)], y, train, hold
                    )
                    rows.append(
                        {
                            "candidate": candidate(view, family, i),
                            "view": view,
                            "family": family,
                            "option": i,
                            "fold": k,
                            **values,
                        }
                    )
        print("Completed training CV:", view, flush=True)
    fold_table = pd.DataFrame(rows)
    fold_table.to_csv(RESULTS / "folds.csv", index=False)
    groups = fold_table.groupby(["candidate", "view", "family", "option"])
    means = groups.mean().drop(columns="fold")
    stats = means.join(
        groups.std().drop(columns="fold").add_suffix("_sd")
    ).reset_index()
    ranked = rank(stats)
    ranked["selected"] = ~ranked.duplicated(["view", "family"])
    ranked.to_csv(RESULTS / "cv_search.csv", index=False)
    return ranked


def clean_params(model):
    return {
        k: (None if isinstance(v, float) and not np.isfinite(v) else v)
        for k, v in model[-1].get_params().items()
    }


def learning(x, y, choice):
    from sklearn.model_selection import learning_curve

    model = build(choice.view, choice.family, int(choice.option))
    sizes, a, b = learning_curve(
        model,
        x[list(FEATURE_SETS[choice.view])],
        y,
        train_sizes=[0.1, 0.25, 0.5, 0.75, 1.0],
        cv=folds(y),
        scoring="f1_macro",
        shuffle=True,
        random_state=SEED,
        n_jobs=1,
        error_score="raise",
    )
    pd.DataFrame(
        {
            "n": sizes,
            "train": a.mean(axis=1),
            "cv": b.mean(axis=1),
            "train_sd": a.std(axis=1, ddof=1),
            "cv_sd": b.std(axis=1, ddof=1),
        }
    ).to_csv(RESULTS / "learning.csv", index=False)


def train():
    integrity()
    for folder in [MODELS, RESULTS, CHARTS]:
        folder.mkdir(parents=True, exist_ok=True)
    x, y = load_split("train")
    require(
        set(pd.read_csv(allowed("train")).loan_id).isdisjoint(
            pd.read_csv(allowed("validation")).loan_id
        ),
        "Overlap",
    )
    info = {
        "seed": SEED,
        "pins": PINS,
        "warehouse": BASELINE,
        "raw": SHA256,
        "python": platform.python_version(),
        "versions": {
            name: version(name)
            for name in [
                "numpy",
                "pandas",
                "scipy",
                "scikit-learn",
                "xgboost",
                "joblib",
                "threadpoolctl",
                "matplotlib",
                "sqlalchemy",
                "mysql-connector-python",
            ]
        },
        "lineage": {k: sorted(v) for k, v in LINEAGE.items()},
        "sets": FEATURE_SETS,
        "grid": OPTIONS,
        "selection": "macro F1, balanced accuracy, ROC AUC descending, Brier and ECE ascending, then candidate ID",
        "threshold": 0.5,
        "models": {},
    }
    with threadpool_limits(limits=1):
        cv = search(x, y)
        xv, yv = load_split("validation")
        rows = []
        preds = pd.DataFrame({"target": yv})
        for r in cv[cv.selected | cv.option.eq(0)].itertuples():
            cols = list(FEATURE_SETS[r.view])
            model = build(r.view, r.family, r.option)
            start = perf_counter()
            model.fit(x[cols], y)
            elapsed = perf_counter() - start
            pv = probabilities(model, xv[cols])
            preds[r.candidate] = pv
            tr = metrics(y, probabilities(model, x[cols]))
            val = metrics(yv, pv)
            rows.append(
                {
                    "candidate": r.candidate,
                    "view": r.view,
                    "family": r.family,
                    "option": r.option,
                    "selected": r.selected,
                    "fit_seconds": elapsed,
                    "cv_macro": r.macro_f1,
                    "cv_sd": r.macro_f1_sd,
                    "gap": tr["macro_f1"] - val["macro_f1"],
                    **val,
                    **{"train_" + k: v for k, v in tr.items()},
                }
            )
            path = MODELS / (r.candidate + ".joblib")
            joblib.dump(model, path, compress=3)
            np.testing.assert_array_equal(
                pv, probabilities(joblib.load(path), xv[cols])
            )
            info["models"][r.candidate] = {
                "sha256": digest(path),
                "parameters": clean_params(model),
                "inputs": cols,
                "transformed": model[0].get_feature_names_out().tolist(),
                "fit_rows": len(y),
                "cv_selected": bool(r.selected),
            }
        table = rank(pd.DataFrame(rows))
        table.to_csv(RESULTS / "all_candidates.csv", index=False)
        table[table.option.eq(0)].to_csv(RESULTS / "baseline.csv", index=False)
        final = table[table.selected].copy()
        final.to_csv(RESULTS / "ranking.csv", index=False)
        preds.to_csv(RESULTS / "probabilities.csv", index=False)
        choice = final.iloc[0]
        info["winner"] = choice.candidate
        learning(x, y, choice)
    info["results"] = {
        k: digest(RESULTS / k)
        for k in [
            "folds.csv",
            "cv_search.csv",
            "all_candidates.csv",
            "baseline.csv",
            "ranking.csv",
            "probabilities.csv",
            "learning.csv",
        ]
    }
    payload = (
        json.dumps(info, indent=2, allow_nan=False)
        .replace("\n", os.linesep)
        .encode("utf8")
    )
    (MODELS / "manifest.json").write_bytes(payload)
    integrity()
    print("Top validation candidate:", info["winner"], len(rows), "distinct pipelines")
    return hashlib.sha256(payload).hexdigest()


def verified_pipeline(path, expected):
    payload = path.read_bytes()
    require(hashlib.sha256(payload).hexdigest() == expected, "Pipeline checksum")
    return joblib.load(BytesIO(payload))


def verify_run(expected=None):
    manifest = (MODELS / "manifest.json").read_bytes()
    require(
        hashlib.sha256(manifest).hexdigest()
        == (
            expected
            or "398da18bcfd3628da1e7dda06cc56ae77c9f3cd9c9e80a89a793e3cd0c354205"
        ),
        "Unrecognized training manifest",
    )
    info = json.loads(manifest)
    for name, sha in info["results"].items():
        require(digest(RESULTS / name) == sha, "Export checksum")

    def read(name):
        return pd.read_csv(RESULTS / (name + ".csv"), float_precision="round_trip")

    cv = read("cv_search")
    table = read("all_candidates")
    selected = read("ranking")
    base = read("baseline")
    probs = read("probabilities")
    records = read("folds")
    require(
        len(cv) == 64
        and len(records) == 320
        and records.groupby("candidate").size().eq(5).all(),
        "Fold coverage",
    )
    require(
        len(selected) == len(base) == 24 and base.option.eq(0).all(),
        "Missing configuration",
    )
    require(
        set(info["models"]) == set(table.candidate) == set(probs.columns) - {"target"},
        "Artifact mismatch",
    )
    require(
        selected.candidate.tolist() == rank(table[table.selected]).candidate.tolist()
        and selected.iloc[0].candidate == info["winner"],
        "Ranking",
    )
    require(
        set(rank(cv).drop_duplicates(["view", "family"]).candidate)
        == set(selected.candidate),
        "CV selection",
    )
    for split in PINS:
        x, y = load_split(split)
        for row in table.itertuples():
            path = MODELS / (row.candidate + ".joblib")
            meta = info["models"][row.candidate]
            model = verified_pipeline(path, meta["sha256"])
            cols = list(FEATURE_SETS[row.view])
            require(
                list(model.feature_names_in_) == cols == meta["inputs"],
                "Feature mismatch",
            )
            p = probabilities(model, x[cols])
            prefix = "train_" if split == "train" else ""
            if not prefix:
                np.testing.assert_array_equal(y, probs.target)
                np.testing.assert_allclose(p, probs[row.candidate], rtol=0, atol=1e-12)
            for key, value in metrics(y, p).items():
                np.testing.assert_allclose(
                    value, getattr(row, prefix + key), atol=1e-10
                )
            scores = records.loc[records.candidate == row.candidate, "macro_f1"]
            np.testing.assert_allclose(
                [scores.mean(), scores.std()], [row.cv_macro, row.cv_sd], atol=1e-12
            )
    integrity()
    return len(table)
