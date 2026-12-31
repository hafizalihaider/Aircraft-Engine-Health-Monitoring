
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import joblib
import pandas as pd
import pytest


# Resolve project root independently of the working directory.
PROJECT_DIR = Path(__file__).resolve().parents[1]

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


from src.database import Database
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor
from src.maintenance_manager import MaintenanceManager
from src.rul_predictor import RULPredictor


DATA_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

MAX_RUL = 125.0

SELECTED_MODELS = {
    "FD001": "FD001_svr.joblib",
    "FD002": "FD002_xgboost.joblib",
    "FD003": "FD003_xgboost.joblib",
    "FD004": "FD004_random_forest.joblib",
}

SETTING_COLUMNS = [
    f"setting_{i}" for i in range(1, 4)
]

SENSOR_COLUMNS = [
    f"sensor_{i}" for i in range(1, 22)
]

COLUMNS = (
    ["unit_id", "cycle"]
    + SETTING_COLUMNS
    + SENSOR_COLUMNS
)


@pytest.mark.parametrize("subset", list(SELECTED_MODELS))
def test_backend_integration(subset, tmp_path):
    """
    Test dataset processing, prediction, maintenance classification,
    and database persistence for each selected model.

    The prediction boundary reproduces the live application pipeline:
    reject non-finite outputs, then constrain RUL to [0, MAX_RUL].
    """

    test_path = DATA_DIR / f"test_{subset}.txt"
    model_path = MODEL_DIR / SELECTED_MODELS[subset]

    assert test_path.is_file(), (
        f"Dataset not found: {test_path}"
    )

    assert model_path.is_file(), (
        f"Selected model not found: {model_path}"
    )

    data = pd.read_csv(
        test_path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
    )

    assert not data.empty, (
        f"{subset}: Dataset is empty."
    )

    model = joblib.load(model_path)

    assert isinstance(model, RULPredictor), (
        f"{subset}: Loaded object is not a RULPredictor."
    )

    expected_features = model.feature_names

    assert expected_features, (
        f"{subset}: Loaded model has no registered feature names."
    )

    missing_features = [
        feature
        for feature in expected_features
        if feature not in data.columns
    ]

    assert not missing_features, (
        f"{subset}: Missing model features: "
        f"{missing_features}"
    )

    # Each test receives an isolated temporary database.
    database_path = (
        tmp_path / f"{subset}_integration_test.db"
    )

    database = Database(str(database_path))
    maintenance_manager = MaintenanceManager()

    total_engines = 0

    for engine_id, engine_data in data.groupby("unit_id"):
        engine_data = engine_data.sort_values("cycle")

        engine = Engine(int(engine_id))

        for _, row in engine_data.iterrows():
            engine.add_cycle(
                EngineCycle(
                    int(row["cycle"]),
                    row[SETTING_COLUMNS].tolist(),
                    row[SENSOR_COLUMNS].tolist(),
                )
            )

        monitor = HealthMonitor(engine)

        latest_row = engine_data.iloc[[-1]]

        features = latest_row[
            expected_features
        ]

        raw_predictions = model.predict(features)

        assert len(raw_predictions) == 1, (
            f"{subset}, Engine {engine_id}: "
            "Model returned an invalid number of predictions."
        )

        raw_prediction = float(
            raw_predictions[0]
        )

        assert pd.notna(raw_prediction), (
            f"{subset}, Engine {engine_id}: "
            "Model returned a missing prediction."
        )

        assert raw_prediction not in (
            float("inf"),
            float("-inf"),
        ), (
            f"{subset}, Engine {engine_id}: "
            f"Non-finite prediction: {raw_prediction}"
        )

        # Match the production prediction boundary in main.py.
        predicted_rul = max(
            0.0,
            min(raw_prediction, MAX_RUL),
        )

        assert 0.0 <= predicted_rul <= MAX_RUL

        maintenance = (
            maintenance_manager.get_recommendation(
                predicted_rul
            )
        )

        record_id = database.save_prediction(
            subset,
            engine.unit_id,
            int(latest_row["cycle"].iloc[0]),
            predicted_rul,
            maintenance["status"],
            maintenance["recommendation"],
        )

        assert len(engine.cycles) == len(engine_data)

        assert len(
            monitor.get_sensor_trends()
        ) == 21

        assert record_id is not None
        assert record_id > 0

        total_engines += 1

    with closing(
        sqlite3.connect(database.db_path)
    ) as connection:
        saved_count = connection.execute(
            "SELECT COUNT(*) FROM predictions"
        ).fetchone()[0]

    assert saved_count == total_engines, (
        f"{subset}: Expected {total_engines} database "
        f"records, found {saved_count}."
    )


if __name__ == "__main__":
    raise SystemExit(
        pytest.main([__file__, "-v"])
    )
