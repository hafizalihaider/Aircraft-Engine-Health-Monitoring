import pickle

import joblib
import pandas as pd
import pytest


def test_missing_dataset_detection(tmp_path):
    missing_dataset = tmp_path / "missing_test.txt"

    with pytest.raises(FileNotFoundError):
        pd.read_csv(missing_dataset)


def test_missing_model_detection(tmp_path):
    missing_model = tmp_path / "missing_model.joblib"

    with pytest.raises(FileNotFoundError):
        joblib.load(missing_model)


def test_corrupted_model_rejected(tmp_path):
    corrupt_model = tmp_path / "corrupt_test.joblib"

    corrupt_model.write_text(
        "This is not a valid joblib model",
        encoding="utf-8",
    )

    with pytest.raises(
        (
            pickle.UnpicklingError,
            ValueError,
            EOFError,
            OSError,
            ImportError,
        )
    ):
        joblib.load(corrupt_model)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
