
import sqlite3
from pathlib import Path
import math
from numbers import Real
from contextlib import closing

class Database:
    def __init__(self, db_path="database/prediction_history.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.create_table()

    def create_table(self):
        with closing(sqlite3.connect(self.db_path)) as connection:
            with connection:
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS predictions (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        subset TEXT NOT NULL,
                        unit_id INTEGER NOT NULL,
                        cycle INTEGER NOT NULL,
                        predicted_rul REAL NOT NULL,
                        status TEXT NOT NULL,
                        recommendation TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)



    def save_prediction(self, subset, unit_id, cycle, predicted_rul, status, recommendation):
        if subset not in ["FD001", "FD002", "FD003", "FD004"]:
            raise ValueError("Invalid dataset subset")

        for name, value in [("unit_id", unit_id), ("cycle", cycle)]:
            if not isinstance(value, int) or isinstance(value, bool):
                raise TypeError(f"{name} must be an integer")
            if value <= 0:
                raise ValueError(f"{name} must be positive")

        if isinstance(predicted_rul, bool) or not isinstance(predicted_rul, Real):
            raise TypeError("Predicted RUL must be numerical")

        if not math.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
            raise ValueError("Predicted RUL must be between 0 and 125")

        valid_statuses = {
            "Critical",
            "Severe Warning",
            "Warning",
            "Caution",
            "Normal"
        }

        if status not in valid_statuses:
            raise ValueError("Invalid maintenance status")

        if not isinstance(recommendation, str) or not recommendation.strip():
            raise ValueError("Recommendation cannot be empty")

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
                        (subset, unit_id, cycle, float(predicted_rul), status, recommendation)
                    )
                    record_id = cursor.lastrowid

            return record_id

        except sqlite3.Error as error:
            raise RuntimeError("Failed to save prediction") from error



    def get_prediction_history(self, limit=100):
        if not isinstance(limit, int) or isinstance(limit, bool):
            raise TypeError("Limit must be an integer")

        if limit <= 0:
            raise ValueError("Limit must be positive")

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
            raise RuntimeError("Failed to retrieve prediction history") from error