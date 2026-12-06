
import pandas as pd
import joblib
from pathlib import Path
<<<<<<< HEAD

=======
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.rul_predictor import RULPredictor
from src.health_monitor import HealthMonitor
from src.maintenance_manager import MaintenanceManager
from src.database import Database

<<<<<<< HEAD

columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

=======
columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1, 4)] + [f"sensor_{i}" for i in range(1, 22)]
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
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
<<<<<<< HEAD
        cycle = EngineCycle(
            int(row["cycle"]),
            row[setting_columns].tolist(),
            row[sensor_columns].tolist()
        )
=======
        operating_settings = row[setting_columns].tolist()
        sensor_data = row[sensor_columns].tolist()
        cycle = EngineCycle(int(row["cycle"]), operating_settings, sensor_data)
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
        engine.add_cycle(cycle)

    return engine


def load_dataset(subset):
    if subset not in subsets:
        raise ValueError("Invalid dataset subset")

    path = dataset_dir / f"test_{subset}.txt"

<<<<<<< HEAD
    if not path.is_file():
        raise FileNotFoundError(f"Dataset not found: {path}")

    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=columns
    )

    if df.empty:
        raise ValueError(f"Dataset is empty: {path}")

    return df
=======
    if not path.exists():
        raise FileNotFoundError(f"Dataset not found: {path}")

    return pd.read_csv(path, sep=r"\s+", header=None, names=columns)
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a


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

<<<<<<< HEAD
    candidates = [
        model_dir / f"{subset}_capped125_random_forest.joblib",
        model_dir / f"{subset}_capped125_linear_regression.joblib"
    ]

    existing = [path for path in candidates if path.is_file()]

    if len(existing) != 1:
        found = [path.name for path in existing]
        raise RuntimeError(
            f"Expected exactly one selected model for {subset}. "
            f"Found {len(existing)}: {found}"
        )

    predictor = joblib.load(existing[0])
=======
    path = model_dir / f"{subset}_capped125_random_forest.joblib"

    if not path.exists():
        raise FileNotFoundError(f"Model not found: {path}")

    predictor = joblib.load(path)
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a

    if not isinstance(predictor, RULPredictor):
        raise TypeError(f"Invalid model format: {subset}")

    return predictor


<<<<<<< HEAD
def predict_engine(subset, unit_id, selected_cycle=None, save=False):
    if subset not in subsets:
        raise ValueError("Invalid dataset subset")

    if isinstance(unit_id, bool) or not isinstance(unit_id, int):
        raise TypeError("Engine ID must be an integer.")

    if unit_id <= 0:
        raise ValueError("Engine ID must be positive.")

    if not isinstance(save, bool):
        raise TypeError("Save must be a boolean.")

    df = load_dataset(subset)

    engine_data = (
        df[df["unit_id"] == unit_id]
        .sort_values("cycle")
        .reset_index(drop=True)
    )

    if engine_data.empty:
        raise ValueError(f"Engine {unit_id} not found in {subset}")

    if selected_cycle is None:
        selected_cycle = int(engine_data["cycle"].iloc[-1])

    if isinstance(selected_cycle, bool) or not isinstance(selected_cycle, int):
        raise TypeError("Selected cycle must be an integer.")

    if selected_cycle <= 0:
        raise ValueError("Selected cycle must be positive.")

    selected_data = engine_data[
        engine_data["cycle"] == selected_cycle
    ]

    if selected_data.empty:
        raise ValueError(
            f"Cycle {selected_cycle} is unavailable for engine {unit_id}"
        )

    history_df = engine_data[
        engine_data["cycle"] <= selected_cycle
    ].copy()

    selected_row = selected_data.iloc[0]

    features = selected_data[feature_columns]

    predictor = load_predictor(subset)
    predicted_rul = float(predictor.predict(features)[0])

    if not pd.notna(predicted_rul):
        raise ValueError("Model generated an invalid RUL prediction.")

    predicted_rul = max(0.0, min(predicted_rul, 125.0))

    engine = Engine(unit_id)

    for _, row in history_df.iterrows():
        cycle = EngineCycle(
            int(row["cycle"]),
            row[setting_columns].tolist(),
            row[sensor_columns].tolist()
        )
        engine.add_cycle(cycle)

=======
def predict_engine(subset, unit_id):
    if not isinstance(unit_id, int) or isinstance(unit_id, bool) or unit_id <= 0:
        raise ValueError("Engine ID must be a positive integer")

    df = load_dataset(subset)
    engine = load_engine(df, unit_id)

    final_cycle = engine.cycles[-1]

    features = pd.DataFrame(
        [[final_cycle.cycle_number] + list(final_cycle.operating_settings) + list(final_cycle.get_sensor_data())],
        columns=feature_columns
    )

    predictor = load_predictor(subset)
    predicted_rul = float(predictor.predict(features)[0])

>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
    health_monitor = HealthMonitor(engine)
    health_status = health_monitor.get_health_status()

    maintenance = maintenance_manager.get_recommendation(predicted_rul)

<<<<<<< HEAD
    sensor_values = dict(
        zip(sensor_columns, selected_row[sensor_columns].tolist())
    )

    operating_settings = dict(
        zip(setting_columns, selected_row[setting_columns].tolist())
    )

    sensor_history = history_df[
        ["cycle"] + sensor_columns
    ].to_dict("records")

    record_id = None

    if save:
        record_id = database.save_prediction(
            subset=subset,
            unit_id=unit_id,
            cycle=selected_cycle,
            predicted_rul=predicted_rul,
            status=maintenance["status"],
            recommendation=maintenance["recommendation"]
        )

    return {
        "subset": subset,
        "unit_id": unit_id,
        "cycle": selected_cycle,
        "max_cycle": int(engine_data["cycle"].max()),
=======
    sensor_values = dict(zip(sensor_columns, final_cycle.get_sensor_data()))

    sensor_history = (
        df.loc[df["unit_id"] == unit_id, ["cycle"] + sensor_columns]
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
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
        "predicted_rul": predicted_rul,
        "health_status": health_status,
        "maintenance_status": maintenance["status"],
        "recommendation": maintenance["recommendation"],
        "sensor_values": sensor_values,
<<<<<<< HEAD
        "operating_settings": operating_settings,
=======
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
        "sensor_history": sensor_history,
        "record_id": record_id
    }

<<<<<<< HEAD

=======
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
def get_prediction_history(limit=100):
    return database.get_prediction_history(limit)


def launch_application():
<<<<<<< HEAD
    import sys
    from PySide6.QtWidgets import QApplication
    from gui.main_window import MainWindow

    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())
=======
    import tkinter as tk
    from src.gui import AircraftHealthMonitorGUI

    root = tk.Tk()
    app = AircraftHealthMonitorGUI(root)
    root.mainloop()
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a


if __name__ == "__main__":
    launch_application()
