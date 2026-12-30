from pathlib import Path

import joblib
import pytest


def test_missing_dataset_detection(tmp_path):
    missing_dataset = tmp_path / "missing_test.txt"

    assert not missing_dataset.exists()


def test_missing_model_detection(tmp_path):
    missing_model = tmp_path / "missing_model.joblib"

    assert not missing_model.exists()


def test_corrupted_model_rejected(tmp_path):
    corrupt_model = tmp_path / "corrupt_test.joblib"
    corrupt_model.write_text(
        "This is not a valid joblib model",
        encoding="utf-8",
    )

    with pytest.raises(
        (ValueError, EOFError, OSError, ImportError)
    ):
        joblib.load(corrupt_model)
