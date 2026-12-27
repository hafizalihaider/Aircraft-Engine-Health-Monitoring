
import logging
import math
import sys

from PySide6.QtCore import Qt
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

database = None
database_error = None

startup_issues = []

runtime_health_report = {
    "database": False,
    "datasets": False,
    "models": False,
    "analysis": False,
    "history": False,
    "online": False,
    "datasets_by_subset": {},
    "models_by_subset": {},
    "analysis_by_subset": {},
}

logger = logging.getLogger("AircraftEngineHealthMonitoring")


# ============================================================
# STARTUP ISSUE MANAGEMENT
# ============================================================

def add_startup_issue(component, message):
    """Store a startup issue for later GUI notification."""

    issue = {
        "component": str(component),
        "message": str(message),
    }

    startup_issues.append(issue)

    logger.error(
        "%s: %s",
        issue["component"],
        issue["message"],
    )


def drain_startup_issues():
    """Return queued startup issues and clear the queue."""

    issues = startup_issues.copy()
    startup_issues.clear()

    return issues


def get_database_error():
    """Return the database initialization error."""

    return database_error


def get_runtime_health_report():
    """Return a copy of the latest actual subsystem health report."""

    return {
        **runtime_health_report,
        "datasets_by_subset": dict(
            runtime_health_report["datasets_by_subset"]
        ),
        "models_by_subset": dict(
            runtime_health_report["models_by_subset"]
        ),
        "analysis_by_subset": dict(
            runtime_health_report["analysis_by_subset"]
        ),
    }


def is_database_available():
    """Check whether the initialized database is still healthy."""

    if database is None:
        return False

    try:
        return bool(database.health_check())

    except Exception:
        logger.exception("Database health check failed.")
        return False


# ============================================================
# FILE AND ASSET VALIDATION
# ============================================================

def is_git_lfs_pointer(path):
    """Detect an unhydrated Git LFS pointer."""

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
    """Verify that an asset exists and contains actual file data."""

    if not path.is_file():
        raise FileNotFoundError(
            f"{component} file not found: {path}"
        )

    if is_git_lfs_pointer(path):
        raise RuntimeError(
            f"{component} is a Git LFS pointer, not the actual file: "
            f"{path.name}. Run 'git lfs install' and 'git lfs pull'."
        )

    if path.stat().st_size == 0:
        raise ValueError(
            f"{component} file is empty: {path}"
        )


# ============================================================
# DATABASE INITIALIZATION
# ============================================================

def initialize_database():
    """
    Initialize the existing production database.

    Never silently create a replacement production database.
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

        logger.info(
            "Prediction history database initialized successfully."
        )

        return True

    except Exception as exc:
        database = None
        database_error = exc

        add_startup_issue(
            "History",
            f"Prediction history is unavailable. {exc}",
        )

        return False


# ============================================================
# DATASET MANAGEMENT
# ============================================================

def load_dataset(subset):
    """Load and validate one CMAPSS test dataset."""

    if subset not in subsets:
        raise ValueError(
            f"Invalid dataset subset: {subset}"
        )

    import numpy as np
    import pandas as pd

    path = dataset_dir / f"test_{subset}.txt"

    validate_asset_file(
        path,
        f"{subset} dataset",
    )

    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=columns,
    )

    if df.empty:
        raise ValueError(
            f"Dataset is empty: {path}"
        )

    if list(df.columns) != columns:
        raise ValueError(
            f"Dataset column structure is invalid: {path}"
        )

    for column in columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="raise",
        )

    values = df[columns].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"Dataset contains NaN or infinite values: {path}"
        )

    if (df["unit_id"] <= 0).any():
        raise ValueError(
            "Dataset contains invalid engine IDs."
        )

    if (df["cycle"] <= 0).any():
        raise ValueError(
            "Dataset contains invalid cycle numbers."
        )

    if df.duplicated(
        subset=["unit_id", "cycle"]
    ).any():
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
            catalog.append(
                (subset, int(unit_id))
            )

    return catalog


def load_engine(df, unit_id):
    """Construct an Engine object from its dataset records."""

    engine_data = (
        df[df["unit_id"] == unit_id]
        .sort_values("cycle")
    )

    if engine_data.empty:
        raise ValueError(
            f"Engine {unit_id} not found in dataset."
        )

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
    """Load the selected trained model from the latest successful run."""
    import json
    import joblib

    if subset not in subsets:
        raise ValueError(f"Unsupported dataset subset: {subset}")

    trained_root = (model_dir / "trained_models").resolve()

    if not trained_root.is_dir():
        raise FileNotFoundError(
            f"Trained model directory not found: {trained_root}"
        )

    for run_dir in sorted(trained_root.iterdir(), reverse=True):
        if not run_dir.is_dir():
            continue

        manifest_path = run_dir / "model_selection_manifest.json"

        if not manifest_path.is_file():
            continue

        try:
            with manifest_path.open("r", encoding="utf-8") as file:
                manifest = json.load(file)

            result = manifest.get("results", {}).get(subset, {})

            if result.get("status") != "success":
                continue

            artifact = result.get("artifact")

            if not artifact:
                continue

            model_path = (project_dir / artifact).resolve()

            try:
                model_path.relative_to(trained_root)
            except ValueError:
                raise RuntimeError(
                    f"Model artifact is outside trained_models: {model_path}"
                )

            if not model_path.is_file():
                raise FileNotFoundError(
                    f"Trained model artifact missing: {model_path}"
                )

            predictor = joblib.load(model_path)

            if not isinstance(predictor, RULPredictor):
                raise TypeError(
                    f"Invalid model artifact type: {type(predictor).__name__}"
                )

            logger.info(
                "Loaded %s model for %s from run %s",
                result.get("selected_model", "Unknown"),
                subset,
                manifest.get("run_id", run_dir.name),
            )

            return predictor

        except (json.JSONDecodeError, OSError) as exc:
            logger.warning(
                "Could not read training manifest %s: %s",
                manifest_path,
                exc,
            )
            continue

    raise RuntimeError(
        f"No successful trained model found for {subset}."
    )


def check_dataset_assets():
    """
    Load and validate every required dataset.

    File existence alone does not qualify as dataset readiness.
    """

    results = {}

    for subset in subsets:
        try:
            dataframe = load_dataset(subset)

            if dataframe.empty:
                raise ValueError(
                    f"{subset} contains no engine records."
                )

            results[subset] = True

            logger.info(
                "%s dataset validation passed: %s records.",
                subset,
                len(dataframe),
            )

        except Exception as exc:
            results[subset] = False

            add_startup_issue(
                f"{subset} dataset",
                str(exc),
            )

    return results


# ============================================================
# REAL STARTUP MODEL AND ANALYSIS CHECKS
# ============================================================

def check_model_assets(dataset_results):
    """
    Validate model deserialization independently from dataset health.

    Sample inference is performed only when the corresponding
    dataset has passed validation.

    Analysis result meanings:
        True  = model and sample inference passed.
        False = model or inference validation failed.
        None  = analysis could not be tested because its dataset
                was unavailable.
    """

    model_results = {}
    analysis_results = {}

    for subset in subsets:
        try:
            predictor = load_predictor(subset)

            model_results[subset] = True

            logger.info(
                "%s model deserialization passed.",
                subset,
            )

        except Exception as exc:
            model_results[subset] = False
            analysis_results[subset] = False

            add_startup_issue(
                f"{subset} model",
                str(exc),
            )
            continue

        if not dataset_results.get(subset, False):
            analysis_results[subset] = None

            logger.warning(
                "%s analysis inference check skipped: "
                "dataset validation failed.",
                subset,
            )
            continue

        try:
            dataframe = load_dataset(subset)

            sample_features = dataframe[
                feature_columns
            ].iloc[[0]]

            prediction = predictor.predict(sample_features)

            if len(prediction) != 1:
                raise ValueError(
                    f"{subset} model returned an invalid "
                    "number of prediction results."
                )

            predicted_value = float(prediction[0])

            if not math.isfinite(predicted_value):
                raise ValueError(
                    f"{subset} model returned a non-finite "
                    "sample prediction."
                )

            analysis_results[subset] = True

            logger.info(
                "%s analysis validation passed. "
                "Sample prediction: %.4f",
                subset,
                predicted_value,
            )

        except Exception as exc:
            analysis_results[subset] = False

            add_startup_issue(
                f"{subset} analysis",
                str(exc),
            )

    return model_results, analysis_results


# ============================================================
# RUNTIME HEALTH INITIALIZATION
# ============================================================

def initialize_runtime():
    """
    Initialize and test application subsystems independently.

    Dataset and model checks perform actual loading and inference.
    History readiness requires database initialization and a real
    prediction-history query.
    """

    global runtime_health_report

    startup_issues.clear()

    database_ok = initialize_database()

    dataset_results = check_dataset_assets()

    model_results, analysis_results = check_model_assets(
        dataset_results
    )

    datasets_ok = (
        bool(dataset_results)
        and all(dataset_results.values())
    )

    models_ok = (
        bool(model_results)
        and all(model_results.values())
    )

    analysis_ok = (
        bool(analysis_results)
        and all(
            result is True
            for result in analysis_results.values()
        )
    )

    analysis_status = analysis_ok

    history_ok = False
    history_error = None

    if database_ok:
        try:
            history_records = database.get_prediction_history(
                limit=1
            )

            if history_records is None:
                raise RuntimeError(
                    "The prediction-history query returned no valid result."
                )

            history_ok = True

            logger.info(
                "Prediction history query passed. "
                "Records retrieved: %s",
                len(history_records),
            )

        except Exception as exc:
            history_error = str(exc)

            add_startup_issue(
                "History",
                "The database initialized, but the actual "
                f"prediction-history query failed: {exc}",
            )

    else:
        history_error = str(
            database_error or "Database initialization failed."
        )

    online = (
        database_ok
        and datasets_ok
        and analysis_ok
        and history_ok
    )

    runtime_health_report = {
        "database": database_ok,
        "datasets": datasets_ok,
        "models": models_ok,
        "analysis": analysis_status,
        "history": history_ok,
        "history_error": history_error,
        "online": online,
        "datasets_by_subset": dict(dataset_results),
        "models_by_subset": dict(model_results),
        "analysis_by_subset": dict(analysis_results),
    }

    logger.info(
        "Runtime health report: %s",
        runtime_health_report,
    )

    return get_runtime_health_report()


# ============================================================
# ENGINE RUL PREDICTION
# ============================================================

def predict_engine(
    subset,
    unit_id,
    selected_cycle=None,
    save=False,
):
    """
    Predict engine RUL and optionally save the prediction.

    Prediction and history persistence are independent.
    A database failure does not discard a valid prediction.
    """

    if subset not in subsets:
        raise ValueError(
            "Invalid dataset subset."
        )

    if isinstance(unit_id, bool) or not isinstance(unit_id, int):
        raise TypeError(
            "Engine ID must be an integer."
        )

    if unit_id <= 0:
        raise ValueError(
            "Engine ID must be positive."
        )

    if not isinstance(save, bool):
        raise TypeError(
            "Save must be a boolean."
        )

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
        selected_cycle = int(
            engine_data["cycle"].iloc[-1]
        )

    if (
        isinstance(selected_cycle, bool)
        or not isinstance(selected_cycle, int)
    ):
        raise TypeError(
            "Selected cycle must be an integer."
        )

    if selected_cycle <= 0:
        raise ValueError(
            "Selected cycle must be positive."
        )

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

    predicted_rul = float(
        predictor.predict(features)[0]
    )

    if not math.isfinite(predicted_rul):
        raise ValueError(
            "Model generated a NaN or infinite RUL prediction."
        )

    predicted_rul = max(
        0.0,
        min(predicted_rul, 125.0),
    )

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
        zip(
            sensor_columns,
            selected_row[sensor_columns].tolist(),
        )
    )

    operating_settings = dict(
        zip(
            setting_columns,
            selected_row[setting_columns].tolist(),
        )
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

                feature_values = {
                    column: float(selected_row[column])
                    for column in feature_columns
                }

                snapshot = {
                    "model_name": type(
                        predictor.model
                    ).__name__,

                    "dataset": subset,

                    "engine_id": int(unit_id),

                    "cycle": int(selected_cycle),

                    "max_cycle": int(
                        engine_data["cycle"].max()
                    ),

                    "predicted_rul": float(predicted_rul),

                    "health_status": str(health_status),

                    "maintenance_status": str(
                        maintenance["status"]
                    ),

                    "recommendation": str(
                        maintenance["recommendation"]
                    ),

                    "sensor_values": {
                        key: float(value)
                        for key, value in sensor_values.items()
                    },

                    "operating_settings": {
                        key: float(value)
                        for key, value in operating_settings.items()
                    },

                    "feature_values": feature_values,
                }

                record_id = database.save_prediction(
                    subset=subset,
                    unit_id=unit_id,
                    cycle=selected_cycle,
                    predicted_rul=predicted_rul,
                    status=maintenance["status"],
                    recommendation=maintenance["recommendation"],
                    snapshot=snapshot,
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
        "max_cycle": int(
            engine_data["cycle"].max()
        ),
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
    """Require a healthy initialized database for history operations."""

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
    Launch the application with application-controlled startup errors.
    """

    from PySide6.QtGui import QSurfaceFormat
    from PySide6.QtWidgets import (
        QApplication,
        QMainWindow,
        QLabel,
    )

    surface_format = QSurfaceFormat()
    surface_format.setRenderableType(
        QSurfaceFormat.RenderableType.OpenGL
    )
    surface_format.setAlphaBufferSize(8)
    surface_format.setDepthBufferSize(24)
    surface_format.setStencilBufferSize(8)
    surface_format.setSamples(0)

    QSurfaceFormat.setDefaultFormat(surface_format)

    app = QApplication(sys.argv)
    app.setApplicationName(
        "Aircraft Engine Health Monitoring System"
    )

    try:
        from gui.main_window import MainWindow

        window = MainWindow()
        window.show()

    except Exception as exc:
        logger.exception(
            "The main application window could not be initialized."
        )

        from gui.workspace_panels import show_glass_notification

        fallback_window = QMainWindow()
        fallback_window.setWindowTitle(
            "Aircraft Engine Health Monitoring System"
        )
        fallback_window.resize(650, 250)

        message_label = QLabel(
            "The application could not complete startup.\n"
            "Review the error notification for details."
        )
        message_label.setWordWrap(True)
        message_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        fallback_window.setCentralWidget(message_label)
        fallback_window.show()

        notification = show_glass_notification(
            fallback_window,
            "Application Startup Failed",
            f"{type(exc).__name__}: {exc}",
            "error",
        )

        notification.finished.connect(
            fallback_window.close
        )

        sys.exit(app.exec())

    sys.exit(app.exec())


if __name__ == "__main__":
    launch_application()
