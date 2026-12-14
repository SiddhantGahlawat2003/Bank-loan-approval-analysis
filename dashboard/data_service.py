"""Read-only sources with independent integrity checks for each page."""

import hashlib
import json
from io import BytesIO
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
ML = ROOT / "data/exports/ml"
ART = ROOT / "models/step9"
PIN = "41142c947f5d397fc562108bd868a1a5e3ccbec89f82b8fd09654d2b4c688b58"
TRAIN_PIN = "398da18bcfd3628da1e7dda06cc56ae77c9f3cd9c9e80a89a793e3cd0c354205"
TREE = "engineered__tree__0"
TREE_PIN = "8f25dee60053a5936125c2c519eeb2ed922d5bafc1f563b28f0915c171ef7ee2"


def verified(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError("Integrity mismatch")
    return data


@st.cache_data(ttl=300, show_spinner=False)
def warehouse():
    from src.analytics import controls, queries
    from src.db import DATABASE, get_engine
    from src.eda import get_data

    data = get_data()
    sql = queries()
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        if c.exec_driver_sql("SELECT CURRENT_USER(), DATABASE()").one() != (
            "bank_reader@localhost",
            DATABASE,
        ):
            raise ValueError("Reader required")
        checks = {
            i: [dict(r) for r in c.exec_driver_sql(sql[i][1]).mappings()]
            for i in (1, 2, 47)
        }
        controls(checks, data.to_dict("records"))
    return data


def sealed(filename):
    index = json.loads(verified(ML / "final/verification.json", PIN))
    path = ML / filename
    sha = index["outputs"][path.relative_to(ROOT).as_posix()]
    return pd.read_csv(BytesIO(verified(path, sha)))


def validation():
    index = json.loads(verified(ART / "manifest.json", TRAIN_PIN))
    return pd.read_csv(
        BytesIO(verified(ML / "ranking.csv", index["results"]["ranking.csv"]))
    )


# Fictional values deliberately outside the source's rounded increments.
EXAMPLES = {
    "A · Longer term": (
        681,
        14,
        1850123,
        5340123,
        2410123,
        1310123,
        2540123,
        1010123,
        2,
        "Yes",
    ),
    "B · Lower score": (
        423,
        10,
        2910123,
        5900123,
        3430123,
        1250123,
        3610123,
        1590123,
        0,
        "No",
    ),
    "C · Short term": (
        472,
        2,
        1680123,
        5660123,
        2100123,
        1330123,
        2910123,
        850123,
        1,
        "Yes",
    ),
    "D · Asset shortfall": (
        733,
        12,
        2430123,
        9020123,
        1230123,
        2190123,
        3680123,
        651123,
        3,
        "No",
    ),
}


def simulate(key):
    if key not in EXAMPLES:
        raise ValueError("Choose a preset")
    import joblib

    from src.feature_engineering import ASSETS, FEATURE_SETS, engineer

    fields = [
        "cibil_score",
        "loan_term",
        "income_annum",
        "loan_amount",
        *ASSETS,
        "no_of_dependents",
        "self_employed",
    ]
    frame = engineer(pd.DataFrame([EXAMPLES[key]], columns=fields))[
        list(FEATURE_SETS["engineered"])
    ]
    if frame.isna().any().any():
        raise ValueError("Invalid scenario")
    # Verify the exact bytes that will be deserialized. No paths from the UI.
    model = joblib.load(BytesIO(verified(ART / (TREE + ".joblib"), TREE_PIN)))
    if list(model.feature_names_in_) != list(frame) or list(model.classes_) != [0, 1]:
        raise ValueError("Pipeline mismatch")
    score = float(model.predict_proba(frame)[0, 1])
    return frame.iloc[0], score
