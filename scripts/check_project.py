"""Read-only local audit. Run from repository root with the project interpreter."""

import ast
import json
import re
import subprocess
import sys
import time
from io import BytesIO
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def check(value, reason):
    if not value:
        raise ValueError(reason)


def timed(fn):
    t = time.perf_counter()
    result = fn()
    return result, round((time.perf_counter() - t) * 1000, 2)


def frozen(a, p):
    check(
        len(a) == len(p) == 640 and set(a) == {0, 1} and set(p) <= {0, 1},
        "sealed scores",
    )
    fp = sum(int(x == 0 and y == 1) for x, y in zip(a, p, strict=True))
    fn = sum(int(x == 1 and y == 0) for x, y in zip(a, p, strict=True))
    check(sum(a) == 398 and (fp, fn) == (1, 0), "confusion")
    return {
        "correct": 640 - fp - fn,
        "fp": fp,
        "fn": fn,
        "accuracy": (640 - fp - fn) / 640,
    }


def verify_snapshot(rows, outputs):
    from src.transform import RES, check_snapshot, outliers

    check_snapshot(rows)
    for path, content in outputs.items():
        check(path.read_bytes() == content, "processed export drift")
    return {
        "negative": sum(row[RES] < 0 for row in rows),
        "outliers": len({hit["loan_id"] for hit in outliers(rows)}),
    }


def scan():
    files = (
        subprocess.check_output(["git", "ls-files", "-co", "--exclude-standard", "-z"])
        .decode()
        .split("\0")
    )
    bad = []
    links = []
    paths = []
    pattern = re.compile(
        r"(?i)(?:-----BEGIN (?:RSA |OPENSSH )?PRIVATE KEY-----|gh[pousr]_[a-z0-9]{30,}|AKIA[A-Z0-9]{16}|://[^/\s:]+:[^/\s@]+@|(?:password|db_password|api_key|secret)\s*=\s*['\"][^'\"\n]{6,}['\"])"
    )
    for name in filter(None, files):
        f = Path(name)
        if not f.is_file():
            continue
        s = f.read_bytes().decode("utf8", "ignore")
        if pattern.search(s):
            bad.append(name)
        if re.search(r"[A-Za-z]:[\\/]Users[\\/]", s, re.IGNORECASE):
            paths.append(name)
        if f.suffix == ".md":
            for target in re.findall(r"\]\(([^ )]+)\)", s):
                if (
                    ":" not in target
                    and not (
                        f.parent / target.split("#")[0].replace("%20", " ")
                    ).exists()
                ):
                    links.append([name, target])
        if f.suffix == ".py":
            ast.parse(s, filename=name)
    private = [
        str(p)
        for d in [
            "models",
            "assets/screenshots",
            "assets/charts",
            "data",
            "powerbi",
            "tmp",
        ]
        for p in Path(d).rglob("*")
        if p.is_file() and p.name != ".gitkeep"
    ] + [".env"]
    ignored = subprocess.run(
        ["git", "check-ignore", "-z", "--stdin"],
        input="\0".join(private).encode() + b"\0",
        capture_output=True,
        check=True,
    )
    check(ignored.stdout.count(b"\0") == len(private), "private files not excluded")
    return {
        "ignored": len(private),
        "credential_review": bad,
        "absolute_paths": paths,
        "broken_links": links,
    }


def report_checks():
    import runpy
    from collections import Counter

    folder = ROOT / "powerbi"
    runpy.run_path(str(folder / "verify.py"))
    pages = {f.parent.name for f in folder.rglob("page.json")}
    bookmarks = {
        json.loads(f.read_text())["name"] for f in folder.rglob("*.bookmark.json")
    }
    groups = Counter()
    nav = reset = tips = 0
    for f in folder.rglob("visual.json"):
        v = json.loads(f.read_text())["visual"]
        objects = v["visualContainerObjects"]
        if "syncGroup" in v:
            sync = v["syncGroup"]
            if sync["groupName"].startswith("Warehouse"):
                check(sync["filterChanges"] and sync["fieldChanges"], "sync")
                groups[sync["groupName"]] += 1
        if "visualTooltip" in objects:
            tips += 1
        if "visualLink" in objects:
            props = objects["visualLink"][0]["properties"]

            def literal(name, props=props):
                return props[name]["expr"]["Literal"]["Value"].strip("'")

            if literal("type") == "PageNavigation":
                check(literal("navigationSection") in pages, "destination")
                nav += 1
            else:
                check(literal("bookmark") in bookmarks, "bookmark")
                reset += 1
    model = json.loads(next(folder.rglob("model.bim")).read_text())["model"]
    counts = [
        len(pages),
        sum(len(t.get("measures", [])) for t in model["tables"]),
        len(list(folder.rglob("visual.json"))),
        len(model["tables"]),
        len(model["relationships"]),
    ]
    check(
        counts == [8, 79, 196, 14, 3]
        and nav == 64
        and reset == 8
        and len(groups) == 8
        and set(groups.values()) == {5},
        "report controls",
    )
    return {
        "counts": counts,
        "navigation": nav,
        "reset": reset,
        "sync": groups,
        "tooltips": tips,
    }


def audit():
    import joblib
    import nbformat
    import numpy as np
    import pandas as pd
    from PIL import Image

    from dashboard import data_service as ds
    from src import analytics as sql
    from src.data_preparation import ML, pipeline
    from src.db import get_engine
    from src.etl import prepare
    from src.feature_engineering import FEATURE_SETS
    from src.load import read_tables, reconcile
    from src.model_training import clean_params, integrity

    out = {"git": scan(), "warehouse": integrity()}
    rows, outputs = prepare()
    out["exceptions"] = verify_snapshot(rows, outputs)
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        reconcile(c, rows)
    m = json.loads(ds.verified(ds.ART / "manifest.json", ds.TRAIN_PIN))
    check(
        len(m["models"]) == 33 and m["winner"] == ds.TREE and m["threshold"] == 0.5,
        "selection",
    )
    for key, meta in m["models"].items():
        blob = ds.verified(ds.ART / (key + ".joblib"), meta["sha256"])
        model = joblib.load(BytesIO(blob))
        expected = pipeline(meta["inputs"]).named_steps["columns"]
        fitted = model[0].named_steps["columns"]
        check(fitted.remainder == expected.remainder, "unexpected feature passthrough")
        for actual, spec in zip(
            fitted.transformers, expected.transformers, strict=True
        ):
            name, step, cols = actual
            label, wanted, fields = spec
            check((name, cols) == (label, fields), "feature routing")
            check(
                type(step) is type(wanted)
                and (
                    step == wanted
                    if isinstance(step, str)
                    else step.get_params() == wanted.get_params()
                ),
                "transformer configuration",
            )
        check(
            model[0].get_feature_names_out().tolist() == meta["transformed"],
            "transformed feature mismatch",
        )
        check(
            json.loads(json.dumps(clean_params(model))) == meta["parameters"],
            "model parameters",
        )
        check(
            list(model.feature_names_in_)
            == meta["inputs"]
            == list(FEATURE_SETS[key.split("__")[0]]),
            "inputs",
        )
        check(
            hasattr(
                model.named_steps["preprocessing"].named_steps["columns"],
                "transformers_",
            )
            and list(model.classes_) == [0, 1],
            "pipeline",
        )
    for name, sha in m["results"].items():
        ds.verified(ds.ML / name, sha)
    from src.final_evaluation import DATA_SHA

    meta = json.loads(ds.verified(ML / "metadata.json", DATA_SHA))
    for name, sha in meta["sha256"].items():
        ds.verified(ML / name, sha)
    index = json.loads(ds.verified(ds.ML / "final/verification.json", ds.PIN))
    check(len(index["outputs"]) == 20, "seal size")
    for name, sha in index["outputs"].items():
        ds.verified(ROOT / name, sha)
    scores = ds.sealed("final/scores.csv")
    out["test"] = frozen(scores.actual, scores.probability)
    sh = ds.sealed("final/shap_contributions.csv")
    g = ds.sealed("final/shap_global.csv").set_index("feature")
    np.testing.assert_allclose(
        sh.abs().mean(), g.loc[sh.columns, "mean_absolute"], atol=1e-8
    )
    np.testing.assert_allclose(
        scores.probability - sh.sum(axis=1),
        ds.sealed("final/shap_examples.csv").base.iloc[0],
        atol=1e-6,
    )
    sub = ds.sealed("final/subgroups.csv")
    for _, d in sub.groupby("attribute"):
        check(
            (d.support.sum(), d.fp.sum(), d.fn.sum(), d.selected.sum())
            == (640, 1, 0, 399),
            "subgroups",
        )
        np.testing.assert_allclose(d.selection, d.selected / d.support)
    out.update(
        models=len(m["models"]),
        sealed=len(index["outputs"]),
        shap_rows=len(sh),
        groups=len(sub),
    )
    books = list(Path("notebooks").glob("0*.ipynb"))
    check(len(books) == 7, "notebooks")
    for f in books:
        n = nbformat.read(f, as_version=4)
        nbformat.validate(n)
        for cell in n.cells:
            if cell.cell_type == "code":
                compile(cell.source, str(f), "exec")
                check(
                    cell.execution_count
                    and all(o.output_type != "error" for o in cell.outputs),
                    "cell",
                )
    out["notebooks"] = len(books)
    charts = list(Path("assets/charts").rglob("*.png"))
    for f in charts:
        with Image.open(f) as im:
            im.verify()
    html = list(Path("assets/charts").rglob("*.html"))
    for f in html:
        check("Plotly.newPlot" in f.read_text(encoding="utf8"), "plotly")
    out.update(png=len(charts), html=len(html))
    exports = list(Path("data/exports").rglob("*.csv"))
    for f in exports:
        check(not pd.read_csv(f).empty, str(f))
    out["csv"] = len(exports)
    with get_engine(qa=True).connect() as c:
        check(not any(read_tables(c).values()), "QA changed")
    from tempfile import TemporaryDirectory
    from unittest.mock import patch

    with (
        TemporaryDirectory(dir="tmp") as folder,
        patch.object(sql, "EXPORT", Path(folder)),
    ):
        original = ROOT / "data/exports/sql_analysis"
        sql.run()
        for i in range(1, 51):
            name = f"Q{i:02}.csv"
            pd.testing.assert_frame_equal(
                pd.read_csv(original / name), pd.read_csv(Path(folder) / name)
            )
    out["queries"] = 50
    with get_engine().connect() as c:
        c.exec_driver_sql("START TRANSACTION READ ONLY")
        times = {
            i: [timed(lambda q=q: c.exec_driver_sql(q).all())[1] for _ in range(3)]
            for i, (_, q) in sql.queries().items()
        }
        out["sql_ms"] = times
        print("Slowest", sorted(times, key=lambda k: median(times[k]))[-3:])
    check(integrity() == out["warehouse"], "warehouse")
    out["powerbi"] = report_checks()
    out["baseline"] = pd.read_csv(original / "Q01.csv").iloc[0].to_dict()
    out["qa_empty"] = True
    return out


if __name__ == "__main__":
    check(
        Path.cwd() == ROOT and Path(sys.prefix).resolve() == ROOT / ".venv",
        "use project environment",
    )
    (ROOT / "tmp").mkdir(exist_ok=True)
    result = audit()
    (ROOT / "reports/project_health_report.json").write_text(
        json.dumps(result, indent=2), encoding="utf8"
    )
    print("Core checks complete. Review scanner findings in the private report.")
    if any(
        result["git"][key]
        for key in ("broken_links", "credential_review", "absolute_paths")
    ):
        sys.exit("Review Git scan findings")
