import sqlite3
import math

from pathlib import Path
from numbers import Real
from contextlib import closing


class Database:

    VALID_SUBSETS = {"FD001", "FD002", "FD003", "FD004"}

    VALID_STATUSES = {
        "Critical", "Severe Warning", "Warning", "Caution", "Normal",
    }

    def __init__(self, db_path=None):
        project_dir = Path(__file__).resolve().parent.parent
        if db_path is None:
            self.db_path = project_dir / "database" / "prediction_history.db"
        else:
            supplied_path = Path(db_path)
            self.db_path = supplied_path if supplied_path.is_absolute() else project_dir / supplied_path

        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.create_table()

    def create_table(self):
        query = """
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subset TEXT NOT NULL,
                unit_id INTEGER NOT NULL CHECK(unit_id > 0),
                cycle INTEGER NOT NULL CHECK(cycle > 0),
                predicted_rul REAL NOT NULL CHECK(predicted_rul >= 0 AND predicted_rul <= 125),
                status TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    connection.execute(query)
        except sqlite3.Error as error:
            raise RuntimeError("Failed to initialize prediction database.") from error

    @classmethod
    def _validate_prediction(
        cls, subset, unit_id, cycle, predicted_rul, status, recommendation,
        coerce_numeric=False,
    ):
        if not isinstance(subset, str) or subset.strip().upper() not in cls.VALID_SUBSETS:
            raise ValueError("Invalid dataset subset. Expected FD001, FD002, FD003, or FD004.")
        subset = subset.strip().upper()

        def positive_integer(name, value):
            if coerce_numeric:
                if isinstance(value, bool):
                    raise TypeError(f"{name} must be an integer.")
                try:
                    numeric = float(value)
                except (TypeError, ValueError):
                    raise TypeError(f"{name} must be an integer.")
                if not math.isfinite(numeric) or not numeric.is_integer():
                    raise TypeError(f"{name} must be an integer.")
                integer = int(numeric)
            else:
                if isinstance(value, bool) or not isinstance(value, int):
                    raise TypeError(f"{name} must be an integer.")
                integer = value
            if integer <= 0:
                raise ValueError(f"{name} must be positive.")
            return integer

        unit_id = positive_integer("unit_id", unit_id)
        cycle = positive_integer("cycle", cycle)

        if coerce_numeric:
            if isinstance(predicted_rul, bool):
                raise TypeError("Predicted RUL must be numerical.")
            try:
                predicted_rul = float(str(predicted_rul).replace(",", "").strip())
            except (TypeError, ValueError):
                raise TypeError("Predicted RUL must be numerical.")
        else:
            if isinstance(predicted_rul, bool) or not isinstance(predicted_rul, Real):
                raise TypeError("Predicted RUL must be numerical.")
            predicted_rul = float(predicted_rul)
        if not math.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
            raise ValueError("Predicted RUL must be finite and between 0 and 125.")

        if not isinstance(status, str) or status.strip() not in cls.VALID_STATUSES:
            raise ValueError("Invalid maintenance status.")
        status = status.strip()
        if not isinstance(recommendation, str) or not recommendation.strip():
            raise ValueError("Recommendation cannot be empty.")
        return subset, unit_id, cycle, predicted_rul, status, recommendation.strip()

    def save_prediction(self, subset, unit_id, cycle, predicted_rul, status, recommendation):
        values = self._validate_prediction(subset, unit_id, cycle, predicted_rul, status, recommendation)
        query = """
            INSERT INTO predictions (subset, unit_id, cycle, predicted_rul, status, recommendation)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    cursor = connection.execute(query, values)
                    record_id = cursor.lastrowid
            return record_id
        except sqlite3.Error as error:
            raise RuntimeError("Failed to save prediction.") from error

    def import_prediction_records(self, records):
        """Validate and insert a complete imported batch atomically.

        External record IDs are deliberately ignored; SQLite assigns new IDs.
        A malformed row aborts the entire import rather than partially importing it.
        """
        if isinstance(records, (str, bytes)):
            raise TypeError("Imported records must be an iterable of record objects.")
        try:
            records = list(records)
        except TypeError as error:
            raise TypeError("Imported records must be iterable.") from error
        if not records:
            raise ValueError("The selected file contains no prediction records.")

        validated = []
        for index, record in enumerate(records, start=1):
            if not isinstance(record, dict):
                raise TypeError(f"Imported record {index} must be a mapping.")
            try:
                values = self._validate_prediction(
                    record.get("subset"), record.get("unit_id"), record.get("cycle"),
                    record.get("predicted_rul"), record.get("status"), record.get("recommendation"),
                    coerce_numeric=True,
                )
            except (TypeError, ValueError) as error:
                raise ValueError(f"Imported record {index}: {error}") from error
            created_at = record.get("created_at")
            if created_at is not None:
                created_at = str(created_at).strip() or None
            validated.append((*values, created_at))

        query_with_timestamp = """
            INSERT INTO predictions (subset, unit_id, cycle, predicted_rul, status, recommendation, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """
        query_default_timestamp = """
            INSERT INTO predictions (subset, unit_id, cycle, predicted_rul, status, recommendation)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    for row in validated:
                        if row[-1] is None:
                            connection.execute(query_default_timestamp, row[:-1])
                        else:
                            connection.execute(query_with_timestamp, row)
            return len(validated)
        except sqlite3.Error as error:
            raise RuntimeError("Failed to import prediction history. No records were imported.") from error

    def get_prediction_history(self, limit=100):
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("Limit must be an integer.")
        if limit <= 0:
            raise ValueError("Limit must be positive.")
        query = """
            SELECT id, subset, unit_id, cycle, predicted_rul, status, recommendation, created_at
            FROM predictions ORDER BY id DESC LIMIT ?
        """
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                return connection.execute(query, (limit,)).fetchall()
        except sqlite3.Error as error:
            raise RuntimeError("Failed to retrieve prediction history.") from error

    def delete_prediction_records(self, record_ids):
        if isinstance(record_ids, (str, bytes)):
            raise TypeError("Record IDs must be supplied as an iterable of integers.")
        try:
            record_ids = list(record_ids)
        except TypeError as error:
            raise TypeError("Record IDs must be iterable.") from error
        if not record_ids:
            return 0
        validated_ids = []
        for record_id in record_ids:
            if isinstance(record_id, bool) or not isinstance(record_id, int):
                raise TypeError("Every record ID must be an integer.")
            if record_id <= 0:
                raise ValueError("Record IDs must be positive.")
            validated_ids.append(record_id)
        validated_ids = list(dict.fromkeys(validated_ids))
        placeholders = ", ".join("?" for _ in validated_ids)
        query = f"DELETE FROM predictions WHERE id IN ({placeholders})"
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    cursor = connection.execute(query, tuple(validated_ids))
                    deleted_count = cursor.rowcount
            return deleted_count
        except sqlite3.Error as error:
            raise RuntimeError("Failed to delete selected prediction records.") from error

    def delete_all_predictions(self):
        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    cursor = connection.execute("DELETE FROM predictions")
                    return cursor.rowcount
        except sqlite3.Error as error:
            raise RuntimeError("Failed to delete all prediction records.") from error
