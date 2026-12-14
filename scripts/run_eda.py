"""Regenerate local EDA exports and execute each private notebook."""

import os
import sys
from pathlib import Path

import nbformat
import pandas as pd
from nbclient import NotebookClient
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.eda import BASELINE, OUT, ROOT, get_data, require, tables, validate
from src.eda_charts import CHARTS, plots

BOOKS = (
    "01_exploratory_data_analysis",
    "02_financial_analysis",
    "03_approval_pattern_analysis",
    "04_statistical_analysis",
)


def execute(path):
    nb = nbformat.read(path, as_version=4)
    NotebookClient(
        nb,
        kernel_name="python3",
        timeout=180,
        resources={"metadata": {"path": str(ROOT)}},
    ).execute()
    nbformat.validate(nb)
    codes = [cell for cell in nb.cells if cell.cell_type == "code"]
    require(
        all(cell.execution_count and cell.outputs for cell in codes), "Missing output"
    )
    require(
        not any(out.output_type == "error" for cell in codes for out in cell.outputs),
        "Notebook error",
    )
    nbformat.write(nb, path)
    saved = nbformat.read(path, as_version=4)
    count = sum(
        "image/png" in output.get("data", {})
        for cell in saved.cells
        for output in cell.get("outputs", [])
    )
    print(
        path.name, len(codes), "executed cells,", count, "embedded figures", flush=True
    )
    return count


def main():
    require(Path(sys.prefix) == ROOT / ".venv", "Use project .venv")
    os.environ["PATH"] = (
        str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"]
    )
    d = get_data()
    t = tables(d)
    OUT.mkdir(parents=True, exist_ok=True)
    for key, frame in t.items():
        path = OUT / f"{key}.csv"
        frame.to_csv(
            path,
            index=key not in {"low_approvals", "high_rejections"},
            encoding="utf-8",
        )
        require(len(frame) == len(pd.read_csv(path)), key)
    figures = sum(execute(ROOT / "notebooks" / f"{name}.ipynb") for name in BOOKS)
    specs = list(plots(d, t))
    require(figures == len(specs) == 31, "Figure count")
    for name, *_ in specs:
        with Image.open(CHARTS / f"{name}.png") as image:
            image.verify()
    html = list(CHARTS.glob("*.html"))
    require(
        len(html) == 6
        and all("Plotly.newPlot(" in p.read_text(encoding="utf8") for p in html),
        "Plotly outputs",
    )
    require(validate()["fingerprint"] == BASELINE, "Post-run drift")
    print(
        len(t),
        "tables,",
        figures,
        "PNGs,",
        len(html),
        "interactive charts. Warehouse verified.",
    )


if __name__ == "__main__":
    main()
