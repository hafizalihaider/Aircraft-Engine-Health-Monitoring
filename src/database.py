
"""
SQLite database layer for Aircraft Engine Health Monitoring System.

Features:
    - Explicit database availability and integrity checks.
    - Optional database creation for tests and first-time setup.
    - Read/write mode that prevents accidental recreation of a missing
      production database.
    - Git LFS pointer detection.
    - Schema validation without silently repairing or replacing databases.
    - Prediction validation and atomic history imports.
    - Clear exceptions that preserve their original causes.

Production startup should construct the database with:

    Database(db_path, create_if_missing=False)

The default create_if_missing=True is retained for compatibility with
existing tests and scripts that create temporary databases.
"""

from __future__ import annotations

import math
from datetime import datetime
import sqlite3
import json
from contextlib import closing
from numbers import Real
from pathlib import Path
from typing import Optional
from urllib.parse import quote


class Database:
    """Manage prediction-history storage in SQLite."""

    VALID_SUBSETS = {
        "FD001",
        "FD002",
        "FD003",
        "FD004",
    }

    VALID_STATUSES = {
        "Critical",
        "Severe Warning",
        "Warning",
        "Caution",
        "Normal",
    }

    REQUIRED_COLUMNS = {
        "id",
        "subset",
        "unit_id",
        "cycle",
        "predicted_rul",
        "status",
        "recommendation",
        "created_at",
        "snapshot_json",
    }

    LFS_POINTER_SIGNATURE = (
        b"version https://git-lfs.github.com/spec/v1"
    )

    CONNECTION_TIMEOUT = 10

    def __init__(
        self,
        db_path: Optional[str | Path] = None,
        create_if_missing: bool = True,
    ):
        """
        Initialize the database interface.

        Existing databases are migrated additively to support
        prediction snapshots. Existing prediction records are preserved.
        """

        if not isinstance(create_if_missing, bool):
            raise TypeError(
                "create_if_missing must be a boolean."
            )

        project_dir = Path(__file__).resolve().parent.parent

        if db_path is None:
            self.db_path = (
                project_dir
                / "database"
                / "prediction_history.db"
            )
        else:
            supplied_path = Path(db_path).expanduser()

            if supplied_path.is_absolute():
                self.db_path = supplied_path
            else:
                self.db_path = project_dir / supplied_path

        self.db_path = self.db_path.resolve()
        self.create_if_missing = create_if_missing
        self._available = False

        self._validate_database_path()

        if not self.db_path.exists():

            if not self.create_if_missing:
                raise FileNotFoundError(
                    "Prediction history database was not found: "
                    f"{self.db_path}"
                )

            self.db_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            self.create_table()

        else:

            self._validate_existing_file()

            # Validate the legacy schema before modifying it.
            self._validate_schema(allow_missing_snapshot=True)

            # Add the snapshot column only to a compatible database.
            self._ensure_snapshot_column()

            if self.create_if_missing:
                self.create_table()
            else:
                self._validate_schema()

        self._available = True

    # ========================================================
    # DATABASE PATH AND FILE VALIDATION
    # ========================================================

    def _validate_database_path(self) -> None:
        """Validate the configured database path."""

        if self.db_path.exists() and not self.db_path.is_file():

            raise RuntimeError(
                "The configured database path is not a file: "
                f"{self.db_path}"
            )

        if not self.db_path.parent.exists():

            if not self.create_if_missing:

                raise FileNotFoundError(
                    "The database directory does not exist: "
                    f"{self.db_path.parent}"
                )

    def _validate_existing_file(self) -> None:
        """
        Check that the existing file is a usable SQLite database file.

        Detect Git LFS pointer files before SQLite attempts to open them.
        """

        if not self.db_path.exists():

            raise FileNotFoundError(
                f"Database file does not exist: {self.db_path}"
            )

        if not self.db_path.is_file():

            raise RuntimeError(
                f"Database path is not a regular file: {self.db_path}"
            )

        try:

            file_size = self.db_path.stat().st_size

        except OSError as error:

            raise RuntimeError(
                "Unable to inspect the prediction database file."
            ) from error

        if file_size == 0:

            raise RuntimeError(
                "The prediction database file is empty. "
                "It may be incomplete or corrupted."
            )

        try:

            with self.db_path.open("rb") as file:

                signature = file.read(
                    len(self.LFS_POINTER_SIGNATURE)
                )

        except OSError as error:

            raise RuntimeError(
                "Unable to read the prediction database file."
            ) from error

        if signature == self.LFS_POINTER_SIGNATURE:

            raise RuntimeError(
                "The prediction database is a Git LFS pointer, "
                "not the actual database file. "
                "Install Git LFS and run 'git lfs pull' "
                "to retrieve the database asset."
            )

    # ========================================================
    # CONNECTION MANAGEMENT
    # ========================================================

    def _connection_uri(self) -> str:
        """
        Return a SQLite URI that opens an existing database.

        mode=rw prevents SQLite from creating a new empty file if
        the database disappears after initialization.
        """

        encoded_path = quote(
            str(self.db_path),
            safe="/:\\",
        )

        return f"file:{encoded_path}?mode=rw"

    def _connect(self) -> sqlite3.Connection:
        """
        Open a connection to an existing database.

        Every operation uses its own connection. This avoids sharing
        SQLite connections across GUI and worker threads.
        """

        if not self.db_path.exists():

            self._available = False

            raise FileNotFoundError(
                f"Prediction database is unavailable: {self.db_path}"
            )

        try:
            self._validate_existing_file()

        except Exception:
            self._available = False
            raise

        try:

            connection = sqlite3.connect(
                self._connection_uri(),
                uri=True,
                timeout=self.CONNECTION_TIMEOUT,
            )

            connection.execute(
                "PRAGMA foreign_keys = ON"
            )

            return connection

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Unable to connect to the prediction database."
            ) from error

    # ========================================================
    # DATABASE CREATION
    # ========================================================

    def create_table(self) -> None:
        """
        Create the prediction table when creation is permitted.

        This method does not silently recreate a missing production
        database when create_if_missing=False.
        """

        if not self.create_if_missing:

            raise RuntimeError(
                "Database creation is disabled for this instance."
            )

        query = """
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subset TEXT NOT NULL,
                unit_id INTEGER NOT NULL CHECK(unit_id > 0),
                cycle INTEGER NOT NULL CHECK(cycle > 0),
                predicted_rul REAL NOT NULL
                    CHECK(predicted_rul >= 0 AND predicted_rul <= 125),
                status TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                snapshot_json TEXT
            )
        """

        try:

            self.db_path.parent.mkdir(
                parents=True,
                exist_ok=True,
            )

            with closing(
                sqlite3.connect(
                    str(self.db_path),
                    timeout=self.CONNECTION_TIMEOUT,
                )
            ) as connection:

                with connection:

                    connection.execute(query)

            self._validate_schema()

            self._available = True

        except (sqlite3.Error, OSError, RuntimeError) as error:

            self._available = False

            raise RuntimeError(
                "Failed to initialize the prediction database."
            ) from error

    def _ensure_snapshot_column(self) -> None:
        """
        Add snapshot_json to an existing prediction table.

        This is an additive migration. Existing history records
        remain intact and receive NULL for the new column.
        """

        try:

            with closing(self._connect()) as connection:

                with connection:

                    columns = connection.execute(
                        "PRAGMA table_info(predictions)"
                    ).fetchall()

                    existing_columns = {
                        column[1]
                        for column in columns
                    }

                    if "snapshot_json" not in existing_columns:

                        connection.execute(
                            """
                            ALTER TABLE predictions
                            ADD COLUMN snapshot_json TEXT
                            """
                        )

            self._available = True

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Failed to migrate the prediction history database."
            ) from error
        
    # ========================================================
    # SCHEMA VALIDATION
    # ========================================================

    def _validate_schema(
        self,
        allow_missing_snapshot: bool = False,
    ) -> None:
        """
        Verify database integrity and the required prediction columns.

        During legacy migration, snapshot_json may be absent.
        No schema changes are performed by this method.
        """

        try:

            with closing(self._connect()) as connection:

                integrity_result = connection.execute(
                    "PRAGMA quick_check"
                ).fetchone()

                if (
                    integrity_result is None
                    or integrity_result[0] != "ok"
                ):

                    raise RuntimeError(
                        "Database integrity check failed: "
                        f"{integrity_result}"
                    )

                table_result = connection.execute(
                    """
                    SELECT name
                    FROM sqlite_master
                    WHERE type = 'table'
                    AND name = 'predictions'
                    """
                ).fetchone()

                if table_result is None:

                    raise RuntimeError(
                        "The database does not contain the "
                        "required 'predictions' table."
                    )

                columns = connection.execute(
                    "PRAGMA table_info(predictions)"
                ).fetchall()

                existing_columns = {
                    column[1]
                    for column in columns
                }

                required_columns = self.REQUIRED_COLUMNS

                if allow_missing_snapshot:
                    required_columns = (
                        self.REQUIRED_COLUMNS - {"snapshot_json"}
                    )

                missing_columns = (
                    required_columns - existing_columns
                )

                if missing_columns:

                    missing = ", ".join(
                        sorted(missing_columns)
                    )

                    raise RuntimeError(
                        "The prediction database schema is incomplete. "
                        f"Missing columns: {missing}"
                    )

            self._available = True

        except (sqlite3.Error, OSError) as error:

            self._available = False

            raise RuntimeError(
                "Unable to validate the prediction database schema."
            ) from error

        except RuntimeError:

            self._available = False

            raise

    # ========================================================
    # HEALTH AND AVAILABILITY
    # ========================================================

    @property
    def is_available(self) -> bool:
        """Return the most recently known database availability."""

        return self._available

    def health_check(self) -> bool:
        """
        Perform a fresh database integrity and schema check.

        Returns:
            True if the database is usable.

        Raises:
            RuntimeError or FileNotFoundError if it is unavailable.
        """

        self._available = False

        self._validate_existing_file()
        self._validate_schema()

        return True

    # ========================================================
    # PREDICTION VALIDATION
    # ========================================================

    @classmethod
    def _validate_prediction(
        cls,
        subset,
        unit_id,
        cycle,
        predicted_rul,
        status,
        recommendation,
        coerce_numeric=False,
    ):
        """Validate and normalize a prediction record."""

        if (
            not isinstance(subset, str)
            or subset.strip().upper() not in cls.VALID_SUBSETS
        ):

            raise ValueError(
                "Invalid dataset subset. "
                "Expected FD001, FD002, FD003, or FD004."
            )

        subset = subset.strip().upper()

        def positive_integer(name, value):

            if coerce_numeric:

                if isinstance(value, bool):

                    raise TypeError(
                        f"{name} must be an integer."
                    )

                try:

                    numeric = float(value)

                except (TypeError, ValueError):

                    raise TypeError(
                        f"{name} must be an integer."
                    )

                if (
                    not math.isfinite(numeric)
                    or not numeric.is_integer()
                ):

                    raise TypeError(
                        f"{name} must be an integer."
                    )

                integer = int(numeric)

            else:

                if (
                    isinstance(value, bool)
                    or not isinstance(value, int)
                ):

                    raise TypeError(
                        f"{name} must be an integer."
                    )

                integer = value

            if integer <= 0:

                raise ValueError(
                    f"{name} must be positive."
                )

            return integer

        unit_id = positive_integer(
            "unit_id",
            unit_id,
        )

        cycle = positive_integer(
            "cycle",
            cycle,
        )

        if coerce_numeric:

            if isinstance(predicted_rul, bool):

                raise TypeError(
                    "Predicted RUL must be numerical."
                )

            try:

                numeric_text = str(predicted_rul).strip()

                # Accept commas only as valid thousands separators.
                if "," in numeric_text:
                    import re

                    if not re.fullmatch(
                        r"[+-]?(?:[0-9]{1,3}(?:,[0-9]{3})+)(?:\\.[0-9]*)?",
                        numeric_text,
                    ):
                        raise ValueError("Invalid thousands separators.")

                    numeric_text = numeric_text.replace(",", "")

                predicted_rul = float(numeric_text)

            except (TypeError, ValueError):

                raise TypeError(
                    "Predicted RUL must be numerical."
                )

        else:

            if (
                isinstance(predicted_rul, bool)
                or not isinstance(predicted_rul, Real)
            ):

                raise TypeError(
                    "Predicted RUL must be numerical."
                )

            predicted_rul = float(predicted_rul)

        if (
            not math.isfinite(predicted_rul)
            or not 0 <= predicted_rul <= 125
        ):

            raise ValueError(
                "Predicted RUL must be finite and between 0 and 125."
            )

        if (
            not isinstance(status, str)
            or status.strip() not in cls.VALID_STATUSES
        ):

            raise ValueError(
                "Invalid maintenance status."
            )

        status = status.strip()

        if (
            not isinstance(recommendation, str)
            or not recommendation.strip()
        ):

            raise ValueError(
                "Recommendation cannot be empty."
            )

        return (
            subset,
            unit_id,
            cycle,
            predicted_rul,
            status,
            recommendation.strip(),
        )

    # ========================================================
    # SAVE PREDICTION
    # ========================================================

    def save_prediction(
        self,
        subset,
        unit_id,
        cycle,
        predicted_rul,
        status,
        recommendation,
        snapshot=None,
    ):
        """Validate and save one prediction with its complete snapshot."""

        values = self._validate_prediction(
            subset,
            unit_id,
            cycle,
            predicted_rul,
            status,
            recommendation,
        )

        if snapshot is not None:

            if not isinstance(snapshot, dict):

                raise TypeError(
                    "Prediction snapshot must be a dictionary."
                )

            try:

                snapshot_json = json.dumps(
                    snapshot,
                    allow_nan=False,
                    separators=(",", ":"),
                )

            except (TypeError, ValueError) as error:

                raise ValueError(
                    "Prediction snapshot contains invalid data."
                ) from error

        else:

            snapshot_json = None

        query = """
            INSERT INTO predictions (
                subset,
                unit_id,
                cycle,
                predicted_rul,
                status,
                recommendation,
                snapshot_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        try:

            with closing(self._connect()) as connection:

                with connection:

                    cursor = connection.execute(
                        query,
                        (*values, snapshot_json),
                    )

                    record_id = cursor.lastrowid

            self._available = True

            return record_id

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Failed to save prediction."
            ) from error

        except (OSError, FileNotFoundError):

            self._available = False

            raise

    # ========================================================
    # IMPORT PREDICTION HISTORY
    # ========================================================


    @staticmethod
    def _validate_created_at(value):
        """Validate imported timestamps without changing their representation."""

        if value is None:
            return None

        text = str(value).strip()

        if not text:
            return None

        try:
            datetime.fromisoformat(text.replace("Z", "+00:00"))
            return text
        except ValueError:
            pass

        formats = (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
            "%d-%m-%Y %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
        )

        for fmt in formats:
            try:
                datetime.strptime(text, fmt)
                return text
            except ValueError:
                continue

        raise ValueError("Invalid prediction timestamp.")


    def import_prediction_records(self, records):
        """
        Validate and atomically import prediction records and snapshots.

        External record IDs are ignored. SQLite generates new IDs.
        """

        if isinstance(records, (str, bytes)):
            raise TypeError(
                "Imported records must be an iterable of record objects."
            )

        try:
            records = list(records)
        except TypeError as error:
            raise TypeError(
                "Imported records must be iterable."
            ) from error

        if not records:
            raise ValueError(
                "The selected file contains no prediction records."
            )

        validated = []

        for index, record in enumerate(records, start=1):

            if not isinstance(record, dict):
                raise TypeError(
                    f"Imported record {index} must be a mapping."
                )

            try:
                values = self._validate_prediction(
                    record.get("subset"),
                    record.get("unit_id"),
                    record.get("cycle"),
                    record.get("predicted_rul"),
                    record.get("status"),
                    record.get("recommendation"),
                    coerce_numeric=True,
                )

            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Imported record {index}: {error}"
                ) from error

            try:
                created_at = self._validate_created_at(
                    record.get("created_at")
                )
            except (TypeError, ValueError) as error:
                raise ValueError(
                    f"Imported record {index}: {error}"
                ) from error

            snapshot = record.get("snapshot")

            if snapshot is not None:

                if not isinstance(snapshot, dict):
                    raise ValueError(
                        f"Imported record {index}: "
                        "snapshot must be a dictionary."
                    )

                try:
                    snapshot_json = json.dumps(
                        snapshot,
                        allow_nan=False,
                        separators=(",", ":"),
                    )

                except (TypeError, ValueError) as error:
                    raise ValueError(
                        f"Imported record {index}: "
                        "snapshot contains invalid data."
                    ) from error

            else:
                snapshot_json = None

            validated.append(
                (*values, created_at, snapshot_json)
            )

        query = """
            INSERT INTO predictions (
                subset,
                unit_id,
                cycle,
                predicted_rul,
                status,
                recommendation,
                created_at,
                snapshot_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """

        query_default_timestamp = """
            INSERT INTO predictions (
                subset,
                unit_id,
                cycle,
                predicted_rul,
                status,
                recommendation,
                snapshot_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """

        try:
            with closing(self._connect()) as connection:

                with connection:

                    for row in validated:

                        if row[-2] is None:
                            connection.execute(
                                query_default_timestamp,
                                (*row[:-2], row[-1]),
                            )

                        else:
                            connection.execute(
                                query,
                                row,
                            )

            self._available = True
            return len(validated)

        except sqlite3.Error as error:
            self._available = False

            raise RuntimeError(
                "Failed to import prediction history. "
                "No records were imported."
            ) from error

        except (OSError, FileNotFoundError):
            self._available = False
            raise

    # ========================================================
    # RETRIEVE PREDICTION HISTORY
    # ========================================================

    def get_prediction_history(self, limit=100):
        """Retrieve the most recent prediction records."""

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
        ):

            raise TypeError(
                "Limit must be an integer."
            )

        if limit <= 0:

            raise ValueError(
                "Limit must be positive."
            )

        if limit > (2**63 - 1):

            raise ValueError(
                "Limit exceeds SQLite's supported integer range."
            )

        query = """
            SELECT
                id,
                subset,
                unit_id,
                cycle,
                predicted_rul,
                status,
                recommendation,
                created_at,
                snapshot_json
            FROM predictions
            ORDER BY id DESC
            LIMIT ?
        """

        try:

            with closing(self._connect()) as connection:

                records = connection.execute(
                    query,
                    (limit,),
                ).fetchall()

            self._available = True

            return records

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Failed to retrieve prediction history."
            ) from error

        except (OSError, FileNotFoundError):

            self._available = False

            raise

    # ========================================================
    # DELETE SELECTED RECORDS
    # ========================================================

    def delete_prediction_records(self, record_ids):
        """Delete selected prediction records."""

        if isinstance(record_ids, (str, bytes)):

            raise TypeError(
                "Record IDs must be supplied as an iterable of integers."
            )

        try:

            record_ids = list(record_ids)

        except TypeError as error:

            raise TypeError(
                "Record IDs must be iterable."
            ) from error

        if not record_ids:
            return 0

        validated_ids = []

        for record_id in record_ids:

            if (
                isinstance(record_id, bool)
                or not isinstance(record_id, int)
            ):

                raise TypeError(
                    "Every record ID must be an integer."
                )

            if record_id <= 0:

                raise ValueError(
                    "Record IDs must be positive."
                )

            if record_id > (2**63 - 1):

                raise ValueError(
                    "Record IDs exceed SQLite's supported integer range."
                )

            validated_ids.append(record_id)

        validated_ids = list(
            dict.fromkeys(validated_ids)
        )

        placeholders = ", ".join(
            "?" for _ in validated_ids
        )

        query = (
            "DELETE FROM predictions "
            f"WHERE id IN ({placeholders})"
        )

        try:

            with closing(self._connect()) as connection:

                with connection:

                    cursor = connection.execute(
                        query,
                        tuple(validated_ids),
                    )

                    deleted_count = cursor.rowcount

            self._available = True

            return deleted_count

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Failed to delete selected prediction records."
            ) from error

        except (OSError, FileNotFoundError):

            self._available = False

            raise

    # ========================================================
    # DELETE ALL RECORDS
    # ========================================================

    def delete_all_predictions(self):
        """Delete all prediction records without dropping the table."""

        try:

            with closing(self._connect()) as connection:

                with connection:

                    cursor = connection.execute(
                        "DELETE FROM predictions"
                    )

                    deleted_count = cursor.rowcount

            self._available = True

            return deleted_count

        except sqlite3.Error as error:

            self._available = False

            raise RuntimeError(
                "Failed to delete all prediction records."
            ) from error

        except (OSError, FileNotFoundError):

            self._available = False

            raise

