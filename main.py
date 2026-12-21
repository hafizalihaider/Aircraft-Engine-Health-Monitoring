
import logging
import math
import sys
from pathlib import Path

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor
from src.maintenance_manager import MaintenanceManager
from src.rul_predictor import RULPredictor
from src.database import Database


# ============================================================
# PROJECT CONFIGURATION
# ============================================================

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
database_path = project_dir / "database" / "prediction_history.db"

maintenance_manager = MaintenanceManager()

# Database is deliberately NOT initialized during module import.
database = None
database_error = None

# Startup problems are retained until the GUI is ready to display them.
startup_issues = []

logger = logging.getLogger("AircraftEngineHealthMonitoring")


# ============================================================
# STARTUP ISSUE MANAGEMENT
# ============================================================

def add_startup_issue(component, message):
    """Store a startup issue for later display inside the GUI."""
    issue = {
        "component": str(component),
        "message": str(message),
    }

    startup_issues.append(issue)
    logger.error("%s: %s", issue["component"], issue["message"])


def drain_startup_issues():
    """
    Return startup issues and clear the queue.

    The GUI should call this after its notification system is ready.
    """
    issues = startup_issues.copy()
    startup_issues.clear()
    return issues


def get_database_error():
    """Return the database initialization error, if any."""
    return database_error


def is_database_available():
    """Check whether the database is initialized and healthy."""
    if database is None:
        return False

    try:
        return database.health_check()
    except Exception:
        logger.exception("Database health check failed.")
        return False


# ============================================================
# FILE AND ASSET VALIDATION
# ============================================================

def is_git_lfs_pointer(path):
    """Detect an unhydrated Git LFS pointer instead of a real asset."""
    try:
        if not path.is_file():
            return False

        with path.open("rb") as file:
            header = file.read(128)

        return header.startswith(
            b"version https://git-lfs.github.com/spec/v1"
        )

    except OSError:
        return False


def validate_asset_file(path, component):
    """Validate that an asset exists and is not an LFS pointer."""
    if not path.is_file():
        raise FileNotFoundError(f"{component} file not found: {path}")

    if is_git_lfs_pointer(path):
        raise RuntimeError(
            f"{component} is a Git LFS pointer, not the actual file: "
            f"{path.name}. Run 'git lfs install' and 'git lfs pull'."
        )

    if path.stat().st_size == 0:
        raise ValueError(f"{component} file is empty: {path}")


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def initialize_database():
    """
    Initialize the existing production database.

    Production startup must never silently create a replacement database.
    """
    global database
    global database_error

    database = None
    database_error = None

    try:
        database = Database(
            database_path,
            create_if_missing=False,
        )

        if not database.health_check():
            raise RuntimeError(
                "The prediction history database failed its health check."
            )

        logger.info("Prediction history database initialized successfully.")
        return True

    except Exception as exc:
        database = None
        database_error = exc

        add_startup_issue(
            "Database",
            f"Prediction history is unavailable. {exc}",
        )

        return False


# ============================================================
# STARTUP ASSET CHECKS
# ============================================================

def check_dataset_assets():
    """Check whether all four required test datasets are available."""
    available = True

    for subset in subsets:
        path = dataset_dir / f"test_{subset}.txt"

        try:
            validate_asset_file(path, f"{subset} dataset")
        except Exception as exc:
            available = False
            add_startup_issue(f"{subset} dataset", str(exc))

    return available


def check_model_assets():
    """
    Check that each subset has exactly one available model file.

    Model files are not loaded here because the random forest models
    can be large. Actual model deserialization happens when needed.
    """
    available = True

    for subset in subsets:
        candidates = [
            model_dir / f"{subset}_capped125_random_forest.joblib",
            model_dir / f"{subset}_capped125_linear_regression.joblib",
        ]

        existing = [path for path in candidates if path.is_file()]

        try:
            if len(existing) != 1:
                raise RuntimeError(
                    f"Expected exactly one model for {subset}; "
                    f"found {len(existing)}: "
                    f"{[path.name for path in existing]}"
                )

            validate_asset_file(existing[0], f"{subset} model")

        except Exception as exc:
            available = False
            add_startup_issue(f"{subset} model", str(exc))

    return available


def initialize_runtime():
    """
    Check application subsystems without preventing GUI startup.

    Returns a health report. Recoverable failures are queued for
    notification after the main window is ready.
    """
    database_ok = initialize_database()
    datasets_ok = check_dataset_assets()
    models_ok = check_model_assets()

    return {
        "database": database_ok,
        "datasets": datasets_ok,
        "models": models_ok,
        "online": database_ok and datasets_ok and models_ok,
    }


# ============================================================
# DATASET MANAGEMENT
# ============================================================

def load_dataset(subset):
    """Load and validate one CMAPSS test dataset."""
    if subset not in subsets:
        raise ValueError(f"Invalid dataset subset: {subset}")

    import numpy as np
    import pandas as pd

    path = dataset_dir / f"test_{subset}.txt"

    validate_asset_file(path, f"{subset} dataset")

    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=columns,
    )

    if df.empty:
        raise ValueError(f"Dataset is empty: {path}")

    if list(df.columns) != columns:
        raise ValueError(
            f"Dataset column structure is invalid: {path}"
        )

    for column in columns:
        df[column] = pd.to_numeric(df[column], errors="raise")

    values = df[columns].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"Dataset contains NaN or infinite values: {path}"
        )

    if (df["unit_id"] <= 0).any():
        raise ValueError("Dataset contains invalid engine IDs.")

    if (df["cycle"] <= 0).any():
        raise ValueError("Dataset contains invalid cycle numbers.")

    if df.duplicated(subset=["unit_id", "cycle"]).any():
        raise ValueError(
            "Dataset contains duplicate engine-cycle records."
        )

    return df


def get_engine_catalog():
    """Return all available (subset, engine ID) pairs."""
    catalog = []

    for subset in subsets:
        df = load_dataset(subset)

        for unit_id in sorted(df["unit_id"].unique()):
            catalog.append((subset, int(unit_id)))

    return catalog


def load_engine(df, unit_id):
    """Construct an Engine object from its dataset records."""
    engine_data = (
        df[df["unit_id"] == unit_id]
        .sort_values("cycle")
    )

    if engine_data.empty:
        raise ValueError(f"Engine {unit_id} not found in dataset.")

    engine = Engine(int(unit_id))

    for _, row in engine_data.iterrows():
        cycle = EngineCycle(
            int(row["cycle"]),
            row[setting_columns].tolist(),
            row[sensor_columns].tolist(),
        )

        engine.add_cycle(cycle)

    return engine


# ============================================================
# MODEL MANAGEMENT
# ============================================================

def load_predictor(subset):
    """Load and validate the model associated with a dataset subset."""
    if subset not in subsets:
        raise ValueError(f"Invalid dataset subset: {subset}")

    import joblib

    candidates = [
        model_dir / f"{subset}_capped125_random_forest.joblib",
        model_dir / f"{subset}_capped125_linear_regression.joblib",
    ]

    existing = [path for path in candidates if path.is_file()]

    if len(existing) != 1:
        found = [path.name for path in existing]

        raise RuntimeError(
            f"Expected exactly one selected model for {subset}. "
            f"Found {len(existing)}: {found}"
        )

    model_path = existing[0]
    validate_asset_file(model_path, f"{subset} model")

    predictor = joblib.load(model_path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(f"Invalid model format: {subset}")

    return predictor


# ============================================================
# ENGINE RUL PREDICTION
# ============================================================

def predict_engine(subset, unit_id, selected_cycle=None, save=False):
    """
    Predict engine RUL and optionally save the prediction.

    Prediction and history persistence are independent:
    a database failure does not discard a successful prediction.
    """
    import pandas as pd

    if subset not in subsets:
        raise ValueError("Invalid dataset subset.")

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
        raise ValueError(
            f"Engine {unit_id} not found in {subset}."
        )

    if selected_cycle is None:
        selected_cycle = int(engine_data["cycle"].iloc[-1])

    if (
        isinstance(selected_cycle, bool)
        or not isinstance(selected_cycle, int)
    ):
        raise TypeError("Selected cycle must be an integer.")

    if selected_cycle <= 0:
        raise ValueError("Selected cycle must be positive.")

    selected_data = engine_data[
        engine_data["cycle"] == selected_cycle
    ]

    if selected_data.empty:
        raise ValueError(
            f"Cycle {selected_cycle} is unavailable "
            f"for engine {unit_id}."
        )

    history_df = engine_data[
        engine_data["cycle"] <= selected_cycle
    ].copy()

    selected_row = selected_data.iloc[0]
    features = selected_data[feature_columns]

    predictor = load_predictor(subset)
    predicted_rul = float(predictor.predict(features)[0])

    if not math.isfinite(predicted_rul):
        raise ValueError(
            "Model generated a NaN or infinite RUL prediction."
        )

    predicted_rul = max(0.0, min(predicted_rul, 125.0))

    engine = Engine(unit_id)

    for _, row in history_df.iterrows():
        cycle = EngineCycle(
            int(row["cycle"]),
            row[setting_columns].tolist(),
            row[sensor_columns].tolist(),
        )

        engine.add_cycle(cycle)

    health_monitor = HealthMonitor(engine)
    health_status = health_monitor.get_health_status()

    maintenance = maintenance_manager.get_recommendation(
        predicted_rul
    )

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
    persistence_error = None

    if save:
        if database is None:
            persistence_error = (
                "Prediction was calculated, but history could not "
                "be saved because the database is unavailable."
            )
        else:
            try:
                record_id = database.save_prediction(
                    subset=subset,
                    unit_id=unit_id,
                    cycle=selected_cycle,
                    predicted_rul=predicted_rul,
                    status=maintenance["status"],
                    recommendation=maintenance["recommendation"],
                )

            except Exception as exc:
                persistence_error = (
                    "Prediction was calculated successfully, but "
                    f"saving it to history failed: {exc}"
                )

                logger.exception(
                    "Could not save prediction history."
                )

    return {
        "subset": subset,
        "unit_id": unit_id,
        "cycle": selected_cycle,
        "max_cycle": int(engine_data["cycle"].max()),
        "predicted_rul": predicted_rul,
        "health_status": health_status,
        "maintenance_status": maintenance["status"],
        "recommendation": maintenance["recommendation"],
        "sensor_values": sensor_values,
        "operating_settings": operating_settings,
        "sensor_history": sensor_history,
        "record_id": record_id,
        "persistence_error": persistence_error,
    }


# ============================================================
# PREDICTION HISTORY OPERATIONS
# ============================================================

def _require_database():
    """Raise a clear error when history operations are unavailable."""
    if database is None:
        raise RuntimeError(
            "Prediction history is unavailable because the "
            "database failed to initialize."
        )

    if not database.health_check():
        raise RuntimeError(
            "Prediction history database is not healthy."
        )

    return database


def get_prediction_history(limit=100):
    return _require_database().get_prediction_history(limit)


def import_prediction_records(records):
    return _require_database().import_prediction_records(records)


def delete_prediction_records(record_ids):
    return _require_database().delete_prediction_records(record_ids)


def delete_all_prediction_records():
    return _require_database().delete_all_predictions()


# ============================================================
# APPLICATION LAUNCHER
# ============================================================

def launch_application():
    """
    Start Qt first, then initialize recoverable application services.

    Missing datasets, models, or database files should not prevent
    the main window from opening.
    """
    from PySide6.QtWidgets import QApplication

    from gui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("Aircraft Engine Health Monitoring System")

    try:
        initialize_runtime()
    except Exception as exc:
        # A subsystem initialization bug should not prevent the GUI
        # from opening if the Qt runtime is still operational.
        add_startup_issue(
            "Application startup",
            f"An unexpected startup error occurred: {exc}",
        )

        logger.exception("Unexpected runtime initialization failure.")

    try:
        window = MainWindow()
        window.show()

        # MainWindow integration will drain and display these issues
        # using the existing GlassNotification component.
        sys.exit(app.exec())

    except Exception:
        logger.exception("The main window could not be initialized.")
        raise


if __name__ == "__main__":
    launch_application()
