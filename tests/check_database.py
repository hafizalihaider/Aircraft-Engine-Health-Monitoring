import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = PROJECT_DIR / "database" / "prediction_history.db"


def main():
    print("Checking production database:")
    print(DB_PATH)

    if not DB_PATH.is_file():
        print("\nERROR: Database does not exist.")
        return 1

    try:
        connection = sqlite3.connect(
            f"{DB_PATH.as_uri()}?mode=ro",
            uri=True
        )

        try:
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
                return 1

            count = connection.execute(
                "SELECT COUNT(*) FROM predictions"
            ).fetchone()[0]

            print("Prediction records:", count)
            print("\nDATABASE CHECK PASSED.")
            return 0

        finally:
            connection.close()

    except sqlite3.DatabaseError as error:
        print("\nINVALID DATABASE:", error)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
