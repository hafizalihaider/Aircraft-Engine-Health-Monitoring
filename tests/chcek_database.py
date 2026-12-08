
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent

DB_PATH = PROJECT_DIR / "database" / "prediction_history.db"

print("Checking production database:")
print(DB_PATH)

if not DB_PATH.exists():
    print("\nDatabase does not exist.")
    raise SystemExit(1)

try:
    connection = sqlite3.connect(
        f"{DB_PATH.as_uri()}?mode=ro",
        uri=True
    )

    tables = connection.execute(
        """
        SELECT name
        FROM sqlite_master
        WHERE type = 'table'
        """
    ).fetchall()

    print("\nTables:", tables)

    if ("predictions",) not in tables:
        print("ERROR: Predictions table not found.")
    else:
        count = connection.execute(
            "SELECT COUNT(*) FROM predictions"
        ).fetchone()[0]

        print("Prediction records:", count)

    connection.close()

except sqlite3.DatabaseError as error:
    print("\nINVALID DATABASE:", error)
