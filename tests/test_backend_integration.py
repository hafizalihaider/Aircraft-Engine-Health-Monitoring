
from pathlib import Path
from contextlib import closing
import joblib
import pandas as pd
import sqlite3

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor
from src.rul_predictor import RULPredictor
from src.maintenance_manager import MaintenanceManager
from src.database import Database

DATA_DIR = Path("dataset/CMAPSSData")
MODEL_DIR = Path("models")

columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

database = Database("database/integration_test.db")
maintenance_manager = MaintenanceManager()

with closing(sqlite3.connect(database.db_path)) as connection:
    initial_count = connection.execute(
        "SELECT COUNT(*) FROM predictions"
    ).fetchone()[0]

total_engines = 0

for subset in ["FD001", "FD002", "FD003", "FD004"]:
    test_path = DATA_DIR / f"test_{subset}.txt"
    model_path = MODEL_DIR / f"{subset}_capped125_random_forest.joblib"

    if not test_path.exists():
        raise FileNotFoundError(f"Dataset not found: {test_path}")

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    data = pd.read_csv(test_path, sep=r"\s+", header=None, names=columns)
    model = joblib.load(model_path)

    if not isinstance(model, RULPredictor):
        raise TypeError(f"{subset}: Saved object is not a RULPredictor")

    subset_count = 0

    for engine_id, engine_data in data.groupby("unit_id"):
        engine_data = engine_data.sort_values("cycle")
        engine = Engine(int(engine_id))

        for _, row in engine_data.iterrows():
            cycle = EngineCycle(
                int(row["cycle"]),
                row[["setting_1", "setting_2", "setting_3"]].tolist(),
                row[[f"sensor_{i}" for i in range(1, 22)]].tolist()
            )
            engine.add_cycle(cycle)

        monitor = HealthMonitor(engine)
        latest_row = engine_data.iloc[[-1]]
        features = latest_row[list(model.model.feature_names_in_)]

        predicted_rul = float(model.predict(features)[0])
        maintenance = maintenance_manager.get_recommendation(predicted_rul)

        record_id = database.save_prediction(
            subset,
            engine.unit_id,
            int(latest_row["cycle"].iloc[0]),
            predicted_rul,
            maintenance["status"],
            maintenance["recommendation"]
        )

        assert len(engine.cycles) == len(engine_data)
        assert len(monitor.get_sensor_trends()) == 21
        assert 0 <= predicted_rul <= 125
        assert record_id > 0

        subset_count += 1

    total_engines += subset_count
    print(f"{subset}: {subset_count} engines integrated successfully")

with closing(sqlite3.connect(database.db_path)) as connection:
    final_count = connection.execute(
        "SELECT COUNT(*) FROM predictions"
    ).fetchone()[0]

saved_count = final_count - initial_count

assert saved_count == total_engines

print(f"\nTotal engines processed: {total_engines}")
print(f"New database records: {saved_count}")
print("All four subsets passed full backend integration.")
