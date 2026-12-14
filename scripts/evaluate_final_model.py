"""Rebuild final diagnostics only from the sealed one-time evaluation."""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.fairness_analysis import groups, interval
from src.final_evaluation import (
    CHARTS,
    OUT,
    digest,
    evaluate,
    inputs,
    integrity,
    locked,
    require,
    score_once,
)
from src.shap_explainability import render


def main():
    require(Path(sys.prefix) == ROOT / ".venv", "Project environment required")
    model, winner = locked()
    x, y, z, manifest = inputs(model)
    p = score_once(OUT, model, x, y)
    df = evaluate(y, p, winner)
    print(df.round(7).to_string(), flush=True)
    detail, gaps = groups(x, manifest, y, p)
    detail.to_csv(OUT / "subgroups.csv", index=False)
    gaps.to_csv(OUT / "parity.csv", index=False)
    errors = (p >= 0.5) != y
    path = model[-1].decision_path(z.loc[errors]) if errors.any() else None
    scaler = model[0][0].named_transformers_["scaled"]
    tree = model[-1].tree_
    records = []
    for case, i in enumerate(np.flatnonzero(errors)):
        for node in path[case].indices:
            j = tree.feature[node]
            if j < 0:
                continue
            threshold = tree.threshold[node]
            value = z.iloc[i, j]
            if j < len(scaler.mean_):
                threshold = threshold * scaler.scale_[j] + scaler.mean_[j]
                value = value * scaler.scale_[j] + scaler.mean_[j]
            records.append(
                {
                    "case": case + 1,
                    "error": "FP" if y[i] == 0 else "FN",
                    "field": z.columns[j],
                    "value": value,
                    "threshold": threshold,
                    "branch": "left" if value <= threshold else "right",
                }
            )
    pd.DataFrame(records).to_csv(OUT / "error_paths.csv", index=False)
    residual = render(model, x, y, z, p)
    info = {
        "background": 2988,
        "rows": len(p),
        "max_additivity_error": residual,
        "accuracy_wilson": interval(int((~errors).sum()), len(y)),
        "min_margin": float(abs(p - 0.5).min()),
        "warehouse": integrity(),
        "receipt": digest(OUT / "receipt.json"),
        "outputs": {
            str(k.relative_to(ROOT).as_posix()): digest(k)
            for k in [
                *OUT.glob("*.csv"),
                *CHARTS.glob("*.png"),
                OUT.parent / "final_test_metrics.csv",
            ]
        },
    }
    (OUT / "verification.json").write_text(json.dumps(info, indent=2), encoding="utf8")
    print("Verified", len(info["outputs"]), "files. Maximum SHAP residual", residual)


if __name__ == "__main__":
    main()
