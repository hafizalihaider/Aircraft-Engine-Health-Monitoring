import math

import pytest

from src.database import Database


@pytest.fixture
def db(tmp_path):
    """Provide an isolated database for each validation test."""

    return Database(tmp_path / "test_validation.db")


def test_valid_prediction_storage(db):
    record_id = db.save_prediction(
        "FD001", 1, 192, 12.5,
        "Critical", "Immediate inspection"
    )
    assert record_id > 0


@pytest.mark.parametrize(
    "record",
    [
        ("FD005", 1, 192, 12.5, "Critical", "Inspect"),
        ("FD001", -1, 192, 12.5, "Critical", "Inspect"),
        ("FD001", 1, 0, 12.5, "Critical", "Inspect"),
        ("FD001", 1, 192, -1, "Critical", "Inspect"),
        ("FD001", 1, 192, 126, "Critical", "Inspect"),
        ("FD001", 1, 192, math.nan, "Critical", "Inspect"),
        ("FD001", 1, 192, 12.5, "Unknown", "Inspect"),
        ("FD001", 1, 192, 12.5, "Critical", ""),
        ("FD001", True, 192, 12.5, "Critical", "Inspect"),
        ("FD001", 1.5, 192, 12.5, "Critical", "Inspect"),
        ("FD001", 1, True, 12.5, "Critical", "Inspect"),
        ("FD001", 1, 192, True, "Critical", "Inspect"),
        ("FD001", 1, 192, math.inf, "Critical", "Inspect"),
        ("FD001", 1, 192, 12.5, "Critical", "   "),
    ],
)
def test_invalid_prediction_rejected(db, record):
    with pytest.raises((ValueError, TypeError)):
        db.save_prediction(*record)


def test_history_limit_rejects_zero(db):
    with pytest.raises(ValueError):
        db.get_prediction_history(0)


@pytest.mark.parametrize("limit", [True, 1.5, "10"])
def test_history_limit_rejects_invalid_types(db, limit):
    with pytest.raises((ValueError, TypeError)):
        db.get_prediction_history(limit)


def test_prediction_history_retrieval(db):
    record_id = db.save_prediction(
        "FD001", 1, 192, 12.5,
        "Critical", "Immediate inspection"
    )
    history = db.get_prediction_history()

    assert len(history) >= 1
    assert any(record[0] == record_id for record in history)
