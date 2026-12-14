"""Train Step 9 candidates using only the pinned development partitions."""

import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
for key in (
    "OMP_NUM_THREADS",
    "OPENBLAS_NUM_THREADS",
    "MKL_NUM_THREADS",
    "NUMEXPR_NUM_THREADS",
):
    os.environ[key] = "1"
from src.model_evaluation import charts
from src.model_training import CHARTS, RESULTS, train, verify_run

if __name__ == "__main__":
    if Path(sys.prefix) != root / ".venv":
        sys.exit("Use the project's .venv")
    expected = train() if "--verify-only" not in sys.argv else None
    print(verify_run(expected), "pipelines reconciled")
    charts(RESULTS, CHARTS)
