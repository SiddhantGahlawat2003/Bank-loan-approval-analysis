"""Synthetic tests for release safeguards."""

import sys
from pathlib import Path
from unittest.mock import Mock, patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.check_project import frozen
from src.db import get_engine
from src.model_training import verified_pipeline


@pytest.mark.parametrize(
    "options,user",
    [({}, "bank_etl"), ({"qa": True}, "bank_reader"), ({"etl": True}, "bank_qa")],
)
def test_role_mixup(options, user):
    with (
        patch("src.db.dotenv_values", return_value={}),
        patch.dict(
            "os.environ",
            {prefix + "DB_USER": user for prefix in ["BANK_", "BANK_ETL_", "BANK_QA_"]}
            | {
                prefix + "DB_PASSWORD": "x"
                for prefix in ["BANK_", "BANK_ETL_", "BANK_QA_"]
            },
            clear=True,
        ),
        patch("src.db.create_engine") as create,
    ):
        with pytest.raises(ValueError, match="designated"):
            get_engine(**options)
        create.assert_not_called()


def test_untrusted_pipeline():
    p = Mock(spec=Path)
    p.read_bytes.return_value = b"tampered"
    with patch("joblib.load") as loader, pytest.raises(ValueError, match="checksum"):
        verified_pipeline(p, "0" * 64)
    loader.assert_not_called()


def test_cached_prediction_guard():
    a = [1] * 398 + [0] * 242
    p = [1] * 399 + [0] * 241
    assert frozen(a, p)["correct"] == 639
    for invalid in (p[:-1], a, [float("nan")] + p[1:], [0] + p[1:]):
        with pytest.raises(ValueError):
            frozen(a, invalid)


def test_download_changes_with_filter_and_order():
    import pandas as pd

    from dashboard.components import download_bytes

    frame = pd.DataFrame({"status": ["Approved", "Rejected"], "term": [2, 4]})
    state = {}
    for d in (frame, frame.iloc[::-1], frame.iloc[:1], frame.iloc[:0], frame):
        result = download_bytes(d, state)
        assert result == d.to_csv(index=False).encode("utf-8-sig")
        assert download_bytes(d.copy(), state) is result
    frame.iloc[0, 1] = 10
    assert download_bytes(frame, state) != result
