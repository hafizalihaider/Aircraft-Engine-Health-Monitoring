
import pandas as pd
import joblib
from pathlib import Path

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.rul_predictor import RULPredictor
from src.health_monitor import HealthMonitor
from src.maintenance_manager import MaintenanceManager
from src.database import Database


columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

feature_columns = columns[1:]
setting_columns = columns[2:5]
sensor_columns = columns[5:]
subsets = ["FD001", "FD002", "FD003", "FD004"]

project_dir = Path(__file__).resolve().parent
dataset_dir = project_dir / "dataset" / "CMAPSSData"
model_dir = project_dir / "models"

maintenance_manager = MaintenanceManager()
database = Database(project_dir / "database" / "prediction_history.db")


def load_engine(df, unit_id):
    engine_data = df[df["unit_id"] == unit_id].sort_values("cycle")

    if engine_data.empty:
        raise ValueError(f"Engine {unit_id} not found in dataset")

    engine = Engine(int(unit_id))

    for _, row in engine_data.iterrows():
        operating_settings = row[setting_columns].tolist()
        sensor_data = row[sensor_columns].tolist()

        cycle = EngineCycle(
            int(row["cycle"]),
            operating_settings,
            sensor_data
        )

        engine.add_cycle(cycle)

    return engine


def load_dataset(subset):
    if subset not in subsets:
        raise ValueError("Invalid dataset subset")

    path = dataset_dir / f"test_{subset}.txt"

    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    return pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=columns
    )


def get_engine_catalog():
    catalog = []

    for subset in subsets:
        df = load_dataset(subset)

        for unit_id in sorted(df["unit_id"].unique()):
            catalog.append((subset, int(unit_id)))

    return catalog


def load_predictor(subset):
    if subset not in subsets:
        raise ValueError("Invalid dataset subset")

    path = model_dir / f"{subset}_capped125_random_forest.joblib"

    if not path.exists():
        raise FileNotFoundError(f"Model not found: {path}")

    predictor = joblib.load(path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(f"Invalid model format: {subset}")

    return predictor


def predict_engine(subset, unit_id):
    if not isinstance(unit_id, int) or isinstance(unit_id, bool) or unit_id <= 0:
        raise ValueError("Engine ID must be a positive integer.")

    df = load_dataset(subset)
    engine = load_engine(df, unit_id)

    final_cycle = engine.cycles[-1]

    features = pd.DataFrame(
        [[
            final_cycle.cycle_number
        ] + list(final_cycle.operating_settings) + list(final_cycle.get_sensor_data())],
        columns=feature_columns
    )

    predictor = load_predictor(subset)
    predicted_rul = float(predictor.predict(features)[0])

    health_monitor = HealthMonitor(engine)
    health_status = health_monitor.get_health_status()

    maintenance = maintenance_manager.get_recommendation(predicted_rul)

    sensor_values = dict(
        zip(sensor_columns, final_cycle.get_sensor_data())
    )

    operating_settings = dict(
        zip(setting_columns, final_cycle.operating_settings)
    )

    sensor_history = (
        df.loc[
            df["unit_id"] == unit_id,
            ["cycle"] + sensor_columns
        ]
        .sort_values("cycle")
        .to_dict("records")
    )

    record_id = database.save_prediction(
        subset=subset,
        unit_id=unit_id,
        cycle=final_cycle.cycle_number,
        predicted_rul=predicted_rul,
        status=maintenance["status"],
        recommendation=maintenance["recommendation"]
    )

    return {
        "subset": subset,
        "unit_id": unit_id,
        "cycle": final_cycle.cycle_number,
        "predicted_rul": predicted_rul,
        "health_status": health_status,
        "maintenance_status": maintenance["status"],
        "recommendation": maintenance["recommendation"],
        "sensor_values": sensor_values,
        "operating_settings": operating_settings,
        "sensor_history": sensor_history,
        "record_id": record_id
    }


def get_prediction_history(limit=100):
    return database.get_prediction_history(limit)


def launch_application():
    import sys
    from PySide6.QtWidgets import QApplication
    from gui.main_window import MainWindow

    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    launch_application()
