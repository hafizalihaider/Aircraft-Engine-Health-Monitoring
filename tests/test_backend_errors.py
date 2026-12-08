
from pathlib import Path
from contextlib import closing
import sys
import sqlite3

import joblib
import pandas as pd

# --------------------------------------------------
# Project root and imports
# --------------------------------------------------

PROJECT_DIR = Path(__file__).resolve().parent.parent

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor
from src.rul_predictor import RULPredictor
from src.maintenance_manager import MaintenanceManager
from src.database import Database


# --------------------------------------------------
# Project paths and configuration
# --------------------------------------------------

DATA_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

DATABASE_PATH = (
    PROJECT_DIR / "database" / "integration_test.db"
)

SUBSETS = ["FD001", "FD002", "FD003", "FD004"]

MAX_RUL = 125

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)


# --------------------------------------------------
# Database initialization
# --------------------------------------------------

DATABASE_PATH.parent.mkdir(
    parents=True,
    exist_ok=True
)

database = Database(str(DATABASE_PATH))

maintenance_manager = MaintenanceManager()


# --------------------------------------------------
# Initial database record count
# --------------------------------------------------

with closing(
    sqlite3.connect(database.db_path)
) as connection:

    initial_count = connection.execute(
        "SELECT COUNT(*) FROM predictions"
    ).fetchone()[0]


# --------------------------------------------------
# Backend integration
# --------------------------------------------------

total_engines = 0

for subset in SUBSETS:

    print(f"\nProcessing {subset}...")

    test_path = DATA_DIR / f"test_{subset}.txt"

    model_path = (
        MODEL_DIR / f"{subset}_capped125_random_forest.joblib"
    )

    # Validate required files
    if not test_path.is_file():
        raise FileNotFoundError(
            f"Dataset not found: {test_path}"
        )

    if not model_path.is_file():
        raise FileNotFoundError(
            f"Trained model not found: {model_path}"
        )

    # Load dataset
    data = pd.read_csv(
        test_path,
        sep=r"\s+",
        header=None,
        names=COLUMNS
    )

    # Load trained model
    model = joblib.load(model_path)

    if not isinstance(model, RULPredictor):
        raise TypeError(
            f"{subset}: Loaded object is not a RULPredictor."
        )

    if data.empty:
        raise ValueError(
            f"{subset}: Dataset contains no engine records."
        )

    expected_features = list(
        model.model.feature_names_in_
    )

    missing_features = [
        feature
        for feature in expected_features
        if feature not in data.columns
    ]

    if missing_features:
        raise ValueError(
            f"{subset}: Missing model features: "
            f"{missing_features}"
        )

    subset_count = 0

    # Process individual engines
    for engine_id, engine_data in data.groupby("unit_id"):

        engine_data = engine_data.sort_values("cycle")

        engine = Engine(int(engine_id))

        # Build operating cycles
        for _, row in engine_data.iterrows():

            cycle = EngineCycle(
                int(row["cycle"]),

                row[
                    ["setting_1", "setting_2", "setting_3"]
                ].tolist(),

                row[
                    [f"sensor_{i}" for i in range(1, 22)]
                ].tolist()
            )

            engine.add_cycle(cycle)

        # Analyze engine health
        monitor = HealthMonitor(engine)

        latest_row = engine_data.iloc[[-1]]

        features = latest_row[expected_features]

        # Predict remaining useful life
        predicted_rul = float(
            model.predict(features)[0]
        )

        if not 0 <= predicted_rul <= MAX_RUL:
            raise ValueError(
                f"{subset}, Engine {engine_id}: "
                f"Invalid predicted RUL: {predicted_rul}"
            )

        # Generate maintenance recommendation
        maintenance = maintenance_manager.get_recommendation(
            predicted_rul
        )

        # Save prediction
        record_id = database.save_prediction(
            subset,
            engine.unit_id,
            int(latest_row["cycle"].iloc[0]),
            predicted_rul,
            maintenance["status"],
            maintenance["recommendation"]
        )

        # Validate processing
        assert len(engine.cycles) == len(engine_data), (
            f"{subset}, Engine {engine_id}: "
            "Cycle count mismatch."
        )

        assert len(monitor.get_sensor_trends()) == 21, (
            f"{subset}, Engine {engine_id}: "
            "Sensor trend analysis failed."
        )

        assert record_id is not None and record_id > 0, (
            f"{subset}, Engine {engine_id}: "
            "Database insertion failed."
        )

        subset_count += 1

    total_engines += subset_count

    print(
        f"{subset}: {subset_count} engines "
        "integrated successfully."
    )


# --------------------------------------------------
# Verify database persistence
# --------------------------------------------------

with closing(
    sqlite3.connect(database.db_path)
) as connection:

    final_count = connection.execute(
        "SELECT COUNT(*) FROM predictions"
    ).fetchone()[0]

saved_count = final_count - initial_count


# --------------------------------------------------
# Final validation
# --------------------------------------------------

assert saved_count == total_engines, (
    f"Database record mismatch: "
    f"Expected {total_engines}, saved {saved_count}."
)

print("\n" + "=" * 55)
print("BACKEND INTEGRATION TEST RESULTS")
print("=" * 55)

print(f"Total engines processed: {total_engines}")
print(f"New database records: {saved_count}")
print(f"Database location: {DATABASE_PATH}")

print("\nFD001: PASS")
print("FD002: PASS")
print("FD003: PASS")
print("FD004: PASS")

print("\nAll four subsets passed full backend integration.")
print("All predictions were successfully saved to SQLite.")
