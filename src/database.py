
import sqlite3
import math
from pathlib import Path
from numbers import Real
from contextlib import closing


class Database:
    VALID_SUBSETS = {"FD001", "FD002", "FD003", "FD004"}
    VALID_STATUSES = {
        "Critical",
        "Severe Warning",
        "Warning",
        "Caution",
        "Normal"
    }

    def __init__(self, db_path=None):
        project_dir = Path(__file__).resolve().parent.parent

        if db_path is None:
            self.db_path = project_dir / "database" / "prediction_history.db"
        else:
            supplied_path = Path(db_path)

            if supplied_path.is_absolute():
                self.db_path = supplied_path
            else:
                self.db_path = project_dir / supplied_path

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

    def save_prediction(self, subset, unit_id, cycle, predicted_rul, status, recommendation):
        if not isinstance(subset, str) or subset not in self.VALID_SUBSETS:
            raise ValueError("Invalid dataset subset.")

        for name, value in [("unit_id", unit_id), ("cycle", cycle)]:
            if isinstance(value, bool) or not isinstance(value, int):
                raise TypeError(f"{name} must be an integer.")
            if value <= 0:
                raise ValueError(f"{name} must be positive.")

        if isinstance(predicted_rul, bool) or not isinstance(predicted_rul, Real):
            raise TypeError("Predicted RUL must be numerical.")

        predicted_rul = float(predicted_rul)

        if not math.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
            raise ValueError("Predicted RUL must be finite and between 0 and 125.")

        if not isinstance(status, str) or status not in self.VALID_STATUSES:
            raise ValueError("Invalid maintenance status.")

        if not isinstance(recommendation, str) or not recommendation.strip():
            raise ValueError("Recommendation cannot be empty.")

        query = """
            INSERT INTO predictions
            (subset, unit_id, cycle, predicted_rul, status, recommendation)
            VALUES (?, ?, ?, ?, ?, ?)
        """

        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                with connection:
                    cursor = connection.execute(
                        query,
                        (subset, unit_id, cycle, predicted_rul, status, recommendation.strip())
                    )
                    record_id = cursor.lastrowid

            return record_id

        except sqlite3.Error as error:
            raise RuntimeError("Failed to save prediction.") from error

    def get_prediction_history(self, limit=100):
        if isinstance(limit, bool) or not isinstance(limit, int):
            raise TypeError("Limit must be an integer.")

        if limit <= 0:
            raise ValueError("Limit must be positive.")

        query = """
            SELECT id, subset, unit_id, cycle, predicted_rul,
                   status, recommendation, created_at
            FROM predictions
            ORDER BY id DESC
            LIMIT ?
        """

        try:
            with closing(sqlite3.connect(self.db_path)) as connection:
                return connection.execute(query, (limit,)).fetchall()

        except sqlite3.Error as error:
            raise RuntimeError("Failed to retrieve prediction history.") from error
