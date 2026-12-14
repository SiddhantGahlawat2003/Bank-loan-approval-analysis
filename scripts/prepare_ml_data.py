"""Generate the private Step 8 data package using the project interpreter."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_preparation import prepare_ml

if __name__ == "__main__":
    if Path(sys.prefix) != ROOT / ".venv":
        sys.exit("Run with the project .venv interpreter")
    print(json.dumps(prepare_ml(), indent=2))
