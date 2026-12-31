import math
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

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


def test_connection_validation_failure_marks_database_unavailable(db):
    """A file-validation failure must clear stale availability state."""

    assert db._available is True

    db.db_path.write_bytes(
        b"version https://git-lfs.github.com/spec/v1\n"
        b"oid sha256:0123456789abcdef\n"
        b"size 123\n"
    )

    with pytest.raises(RuntimeError, match="Git LFS pointer"):
        db._connect()

    assert db._available is False


def test_incompatible_database_is_not_migrated(tmp_path):
    """An incompatible table must be rejected without schema changes."""

    database_path = tmp_path / "incompatible.db"

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            "CREATE TABLE predictions (id INTEGER PRIMARY KEY, unrelated TEXT)"
        )

    with pytest.raises(RuntimeError, match="schema is incomplete"):
        Database(database_path, create_if_missing=False)

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(predictions)"
            ).fetchall()
        }

    assert columns == {"id", "unrelated"}
    assert "snapshot_json" not in columns


def test_legacy_database_migration_preserves_records(tmp_path):
    """A valid legacy database must migrate without losing history."""

    database_path = tmp_path / "legacy.db"

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subset TEXT NOT NULL,
                unit_id INTEGER NOT NULL,
                cycle INTEGER NOT NULL,
                predicted_rul REAL NOT NULL,
                status TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        connection.execute(
            """
            INSERT INTO predictions (
                subset, unit_id, cycle, predicted_rul,
                status, recommendation
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("FD001", 1, 192, 12.5, "Critical", "Inspect"),
        )

    Database(database_path, create_if_missing=False)

    with sqlite3.connect(database_path) as connection:
        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(predictions)"
            ).fetchall()
        }

        record = connection.execute(
            """
            SELECT subset, unit_id, cycle, predicted_rul,
                   status, recommendation, snapshot_json
            FROM predictions
            WHERE id = 1
            """
        ).fetchone()

    assert "snapshot_json" in columns
    assert record[:6] == (
        "FD001", 1, 192, 12.5, "Critical", "Inspect"
    )
    assert record[6] is None


@pytest.mark.parametrize("value", ["1,2", "12,5", "1,,2", ",12", "12,", "1,23,456"])
def test_import_rejects_malformed_rul_commas(db, value):
    record = {
        "subset": "FD001",
        "unit_id": 1,
        "cycle": 10,
        "predicted_rul": value,
        "status": "Critical",
        "recommendation": "Inspect",
    }

    with pytest.raises(ValueError, match="Imported record 1"):
        db.import_prediction_records([record])

    assert db.get_prediction_history() == []


def test_import_accepts_valid_rul_decimal(db):
    record = {
        "subset": "FD001",
        "unit_id": 1,
        "cycle": 10,
        "predicted_rul": "12.5",
        "status": "Critical",
        "recommendation": "Inspect",
    }

    assert db.import_prediction_records([record]) == 1

    history = db.get_prediction_history()
    assert len(history) == 1
    assert history[0][4] == 12.5


def test_import_rolls_back_entire_batch_on_database_failure(db):
    """A database insertion failure must roll back the complete batch."""

    records = [
        {
            "subset": "FD001",
            "unit_id": 1,
            "cycle": 10,
            "predicted_rul": 12.5,
            "status": "Critical",
            "recommendation": "Inspect",
        },
        {
            "subset": "FD001",
            "unit_id": 2,
            "cycle": 20,
            "predicted_rul": 10.0,
            "status": "Warning",
            "recommendation": "Monitor",
        },
    ]

    with sqlite3.connect(db.db_path) as connection:
        connection.execute(
            """
            CREATE TRIGGER reject_second_import
            BEFORE INSERT ON predictions
            WHEN NEW.unit_id = 2
            BEGIN
                SELECT RAISE(ABORT, 'simulated insertion failure');
            END;
            """
        )

    with pytest.raises(RuntimeError, match="No records were imported"):
        db.import_prediction_records(records)

    assert db.get_prediction_history() == []
    assert db.health_check() is True


@pytest.mark.parametrize(
    "timestamp",
    [
        "2026-12-30 15:20:00",
        "2026-12-30 15:20:00.123456",
        "2026-12-30T15:20:00",
        "2026-12-30T15:20:00.123456",
        "2026-12-30T15:20:00Z",
        "2026-12-30",
        "30-12-2026 15:20:00",
        "30/12/2026 15:20:00",
    ],
)
def test_import_accepts_supported_timestamps(db, timestamp):
    record = {
        "subset": "FD001",
        "unit_id": 1,
        "cycle": 10,
        "predicted_rul": 12.5,
        "status": "Critical",
        "recommendation": "Inspect",
        "created_at": timestamp,
    }

    assert db.import_prediction_records([record]) == 1
    assert db.get_prediction_history()[0][7] == timestamp


@pytest.mark.parametrize(
    "timestamp",
    [
        "not-a-date",
        "2026-02-30 15:20:00",
        "2026-13-01",
        "30/30/2026 15:20:00",
    ],
)
def test_import_rejects_invalid_timestamps_atomically(db, timestamp):
    valid_record = {
        "subset": "FD001",
        "unit_id": 1,
        "cycle": 10,
        "predicted_rul": 12.5,
        "status": "Critical",
        "recommendation": "Inspect",
    }

    invalid_record = {
        **valid_record,
        "unit_id": 2,
        "created_at": timestamp,
    }

    with pytest.raises(ValueError, match="Imported record 2"):
        db.import_prediction_records([valid_record, invalid_record])

    assert db.get_prediction_history() == []


def test_import_empty_timestamp_uses_database_default(db):
    record = {
        "subset": "FD001",
        "unit_id": 1,
        "cycle": 10,
        "predicted_rul": 12.5,
        "status": "Critical",
        "recommendation": "Inspect",
        "created_at": "   ",
    }

    assert db.import_prediction_records([record]) == 1

    timestamp = db.get_prediction_history()[0][7]
    assert timestamp
    assert datetime.strptime(timestamp, "%Y-%m-%d %H:%M:%S")



def test_history_rejects_integer_overflow(db):
    with pytest.raises(ValueError, match="SQLite"):
        db.get_prediction_history(2**63)


def test_delete_rejects_integer_overflow(db):
    with pytest.raises(ValueError, match="SQLite"):
        db.delete_prediction_records([2**63])

    assert db.get_prediction_history() == []

if __name__ == "__main__":
    raise SystemExit(
        pytest.main([__file__, "-v"])
    )
