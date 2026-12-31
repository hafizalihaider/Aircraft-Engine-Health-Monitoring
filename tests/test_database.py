import sys
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.database import Database


def test_prediction_storage_and_history(tmp_path):
    db = Database(tmp_path / "test_history.db")

    record_id = db.save_prediction(
        "FD001",
        1,
        192,
        12.5,
        "Critical",
        "Immediate inspection",
    )

    assert isinstance(record_id, int)
    assert record_id > 0

    history = db.get_prediction_history()

    assert history, "Prediction history should not be empty."

    matching_records = [
        record
        for record in history
        if record[0] == record_id
    ]

    assert len(matching_records) == 1
    assert matching_records[0][1] == "FD001"


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
