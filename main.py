
import logging
import math
import sys, re
from numbers import Integral
from pathlib import Path

from PySide6.QtCore import Qt

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor
from src.maintenance_manager import MaintenanceManager
from src.rul_predictor import RULPredictor
from src.database import Database
from src.error_handler import install_global_exception_handlers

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

MAX_RUL = 125.0
EXPECTED_FEATURE_COUNT = len(feature_columns)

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
    "history_error": None,
    "datasets_by_subset": {},
    "models_by_subset": {},
    "analysis_by_subset": {},
    "model_identities_by_subset": {},
    "available_models_by_subset": {},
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
    """Return an independent copy of the latest health report."""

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

    dataframe = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=columns,
    )

    if dataframe.empty:
        raise ValueError(
            f"Dataset is empty: {path}"
        )

    if list(dataframe.columns) != columns:
        raise ValueError(
            f"Dataset column structure is invalid: {path}"
        )

    for column in columns:
        dataframe[column] = pd.to_numeric(
            dataframe[column],
            errors="raise",
        )

    values = dataframe[columns].to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"Dataset contains NaN or infinite values: {path}"
        )

    for column in ("unit_id", "cycle"):
        if (dataframe[column] <= 0).any():
            raise ValueError(
                f"Dataset contains invalid {column} values."
            )

        if not (
            dataframe[column] % 1 == 0
        ).all():
            raise ValueError(
                f"Dataset contains non-integer {column} values."
            )

    if dataframe.duplicated(
        subset=["unit_id", "cycle"]
    ).any():
        raise ValueError(
            "Dataset contains duplicate engine-cycle records."
        )

    return dataframe


def get_engine_catalog():
    """Return all available (subset, engine ID) pairs."""

    catalog = []

    for subset in subsets:
        dataframe = load_dataset(subset)

        for unit_id in sorted(
            dataframe["unit_id"].unique()
        ):
            catalog.append(
                (subset, int(unit_id))
            )

    return catalog


def load_engine(dataframe, unit_id):
    """Construct an Engine object from its dataset records."""

    engine_data = (
        dataframe[
            dataframe["unit_id"] == unit_id
        ]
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

def discover_selected_model(subset):
    """
    Find the single selected model for a dataset.

    Expected examples:
        FD001_linear_regression.joblib
        FD002_random_forest.joblib
        FD003_svr.joblib
        FD004_xgboost.joblib

    Candidate artifacts inside algorithm subdirectories are
    deliberately excluded.
    """

    if subset not in subsets:
        raise ValueError(
            f"Unsupported dataset subset: {subset}"
        )

    model_root = model_dir.resolve()

    if not model_root.is_dir():
        raise FileNotFoundError(
            f"Model directory not found: {model_root}"
        )

    matches = sorted(
        path
        for path in model_root.glob(
            f"{subset}_*.joblib"
        )
        if path.is_file()
    )

    if not matches:
        raise FileNotFoundError(
            f"No selected model found for {subset}. "
            f"Expected a file such as "
            f"{subset}_random_forest.joblib. "
            "Run train_model.py and compare_model.py first."
        )

    if len(matches) > 1:
        filenames = ", ".join(
            path.name for path in matches
        )

        raise RuntimeError(
            f"Multiple selected models found for {subset}: "
            f"{filenames}. Run compare_model.py to regenerate "
            "the selection."
        )

    selected_path = matches[0].resolve()

    try:
        selected_path.relative_to(model_root)

    except ValueError:
        raise RuntimeError(
            "Selected model path is outside the models directory."
        )

    algorithm_name = selected_path.stem[
        len(subset) + 1:
    ]

    if not algorithm_name:
        raise ValueError(
            f"Selected model filename has no algorithm name: "
            f"{selected_path.name}"
        )

    return selected_path, algorithm_name

def validate_predictor(predictor, subset):
    """Validate predictor structure and embedded model identity."""

    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            f"Invalid model artifact type: "
            f"{type(predictor).__name__}"
        )

    if getattr(predictor, "_is_trained", False) is not True:
        raise ValueError(
            f"The selected model for {subset} is not trained."
        )

    feature_count = getattr(
        predictor,
        "_feature_count",
        None,
    )

    if feature_count != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Feature count mismatch for {subset}. "
            f"Expected {EXPECTED_FEATURE_COUNT}, "
            f"received {feature_count}."
        )

    model_features = predictor.feature_names

    if model_features is None:
        raise ValueError(
            f"The selected model for {subset} has no feature metadata."
        )

    if list(model_features) != feature_columns:
        raise ValueError(
            f"Feature names or feature order mismatch for {subset}."
        )

    identity = predictor.get_model_identity()

    if not isinstance(identity, dict):
        raise ValueError(
            f"Model identity metadata is missing or invalid for {subset}."
        )

    model_name = identity.get("name")
    model_slug = identity.get("slug")

    if (
        not isinstance(model_name, str)
        or not model_name.strip()
        or model_name != model_name.strip()
    ):
        raise ValueError(
            f"Invalid model display name for {subset}."
        )

    expected_slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        model_name.lower(),
    ).strip("_")

    if (
        not isinstance(model_slug, str)
        or not model_slug
        or model_slug != expected_slug
    ):
        raise ValueError(
            f"Model identity inconsistency for {subset}. "
            f"Display name '{model_name}' should generate "
            f"slug '{expected_slug}', received '{model_slug}'."
        )

    return predictor


def _load_selected_predictor(subset):
    """Load and fully validate the selected model artifact."""

    import joblib

    model_path, algorithm_slug = discover_selected_model(subset)

    if is_git_lfs_pointer(model_path):
        raise RuntimeError(
            f"Selected model {model_path.name} is a Git LFS pointer."
        )

    if model_path.stat().st_size == 0:
        raise ValueError(
            f"Selected model is empty: {model_path.name}"
        )

    predictor = joblib.load(model_path)

    validate_predictor(predictor, subset)

    identity = predictor.get_model_identity()

    if not identity:
        raise ValueError(
            f"Model identity metadata is missing: {model_path.name}."
        )

    if identity["slug"] != algorithm_slug:
        raise ValueError(
            f"Selected artifact identity mismatch for {subset}. "
            f"Filename slug: '{algorithm_slug}'. "
            f"Embedded model name: '{identity['name']}'. "
            f"Embedded slug: '{identity['slug']}'."
        )

    logger.info(
        "Loaded %s | Model: %s | Artifact: %s",
        subset,
        identity["name"],
        model_path.name,
    )

    return predictor


def _recover_selected_model(subset):
    """Re-run candidate comparison and selection for one dataset."""

    from compare_model import compare_subset
    from train_model import discover_datasets, discover_models

    logger.warning(
        "Attempting automatic model-selection recovery for %s.",
        subset,
    )

    datasets = discover_datasets()
    registry = discover_models()

    if subset not in datasets:
        raise FileNotFoundError(
            f"Training dataset unavailable for recovery: {subset}"
        )

    if not registry:
        raise RuntimeError(
            "No registered candidate algorithms are available."
        )

    result = compare_subset(
        subset,
        datasets[subset],
        registry,
    )

    logger.info(
        "Recovery selection completed for %s: %s",
        subset,
        result["model_name"],
    )


def load_predictor(subset):
    """
    Load the selected model without modifying or regenerating
    existing model artifacts.

    Any loading or validation failure is propagated to the caller.
    Recovery must be explicitly requested.
    """
    logger.info("Loading selected model for %s.", subset)

    try:
        predictor = _load_selected_predictor(subset)

    except Exception:
        logger.exception(
            "Selected model loading failed for %s. "
            "Automatic recovery was not attempted.",
            subset,
        )
        raise

    logger.info("Selected model loaded successfully for %s.", subset)

    return predictor

def load_selected_predictor_strict(subset):
    """
    Load and validate the existing selected model.
    Never trigger automatic recovery or retraining.
    """
    return _load_selected_predictor(subset)
    
# ============================================================
# DATASET STARTUP CHECKS
# ============================================================

def check_dataset_assets():
    """Load and validate every required dataset."""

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
# MODEL AND ANALYSIS STARTUP CHECKS
# ============================================================

def discover_available_models(subset, selected_slug):
    """Discover and validate alternative models for one FD subset."""

    import joblib

    available = {}

    for model_directory in model_dir.iterdir():
        if not model_directory.is_dir():
            continue

        for artifact in model_directory.glob(
            f"{subset}_*.joblib"
        ):
            algorithm_slug = artifact.stem[len(subset) + 1:]

            if not algorithm_slug or algorithm_slug == selected_slug:
                continue

            try:
                if is_git_lfs_pointer(artifact):
                    raise ValueError("Git LFS pointer artifact.")

                if artifact.stat().st_size == 0:
                    raise ValueError("Empty model artifact.")

                predictor = joblib.load(artifact)

                validate_predictor(predictor, subset)

                identity = predictor.get_model_identity()

                if identity["slug"] != algorithm_slug:
                    raise ValueError(
                        "Filename and embedded model identity mismatch."
                    )

                if model_directory.name != algorithm_slug:
                    raise ValueError(
                        "Model directory and artifact identity mismatch."
                    )

                available[algorithm_slug] = identity["name"]

                logger.info(
                    "Alternative model validated: %s | %s",
                    subset,
                    identity["name"],
                )

            except Exception as exc:
                logger.warning(
                    "Alternative model unavailable: %s | %s",
                    artifact.name,
                    exc,
                )

    return available

def check_model_assets(dataset_results):
    """
    Validate model loading independently from dataset health.

    Analysis result meanings:
        True  = model and sample inference passed.
        False = model or inference validation failed.
        None  = inference could not be tested because its dataset
                was unavailable.
    """
    model_identities = {}
    model_results = {}
    analysis_results = {}
    available_models = {}
    
    for subset in subsets:
        try:
            predictor = load_predictor(subset)

            identity = predictor.get_model_identity()

            if isinstance(identity, dict) and identity.get("name"):
                model_identities[subset] = dict(identity)
                model_results[subset] = True

            logger.info(
                "%s model validation passed.",
                subset,
            )

            available_models[subset] = discover_available_models(
                subset,
                identity.get("slug"),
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

            prediction = predictor.predict(
                sample_features
            )

            if len(prediction) != 1:
                raise ValueError(
                    f"{subset} model returned an invalid "
                    "number of prediction results."
                )

            predicted_value = float(
                prediction[0]
            )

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

    return (
        model_results,
        analysis_results,
        model_identities,
        available_models,
    )

# ============================================================
# RUNTIME HEALTH INITIALIZATION
# ============================================================

def initialize_runtime():
    """Initialize and test application subsystems independently."""

    global runtime_health_report

    startup_issues.clear()

    database_ok = initialize_database()

    dataset_results = check_dataset_assets()

    (
        model_results,
        analysis_results,
        model_identities,
        available_models,
    ) = check_model_assets(dataset_results)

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

    history_ok = False
    history_error = None

    if database_ok:
        try:
            history_records = database.get_prediction_history(
                limit=1
            )

            if history_records is None:
                raise RuntimeError(
                    "The prediction-history query returned "
                    "an invalid result."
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
        and models_ok
        and analysis_ok
        and history_ok
    )

    runtime_health_report = {
        "database": database_ok,
        "datasets": datasets_ok,
        "models": models_ok,
        "analysis": analysis_ok,
        "history": history_ok,
        "history_error": history_error,
        "online": online,
        "datasets_by_subset": dict(dataset_results),
        "models_by_subset": dict(model_results),
        "model_identities_by_subset": dict(model_identities),
        "available_models_by_subset": dict(available_models),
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

    if isinstance(unit_id, bool) or not isinstance(unit_id, Integral):
        raise TypeError(
            "Engine ID must be an integer."
        )

    unit_id = int(unit_id)

    if unit_id <= 0:
        raise ValueError(
            "Engine ID must be positive."
        )

    if not isinstance(save, bool):
        raise TypeError(
            "Save must be a boolean."
        )

    dataframe = load_dataset(subset)

    engine_data = (
        dataframe[
            dataframe["unit_id"] == unit_id
        ]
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
        or not isinstance(selected_cycle, Integral)
    ):
        raise TypeError(
            "Selected cycle must be an integer."
        )

    selected_cycle = int(selected_cycle)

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

    features = selected_data[
        feature_columns
    ]

    predictor = load_predictor(subset)

    model_identity = predictor.get_model_identity()
    model_name = model_identity["name"]

    prediction = predictor.predict(features)

    if len(prediction) != 1:
        raise ValueError(
            "Model returned an invalid number of predictions."
        )

    predicted_rul = float(prediction[0])

    if not math.isfinite(predicted_rul):
        raise ValueError(
            "Model generated a NaN or infinite RUL prediction."
        )

    predicted_rul = max(
        0.0,
        min(predicted_rul, MAX_RUL),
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

    sensor_values = {
        key: float(value)
        for key, value in zip(
            sensor_columns,
            selected_row[sensor_columns].tolist(),
        )
    }

    operating_settings = {
        key: float(value)
        for key, value in zip(
            setting_columns,
            selected_row[setting_columns].tolist(),
        )
    }

    sensor_history = history_df[
        ["cycle"] + sensor_columns
    ].to_dict("records")

    record_id = None
    persistence_error = None


    if save:
        try:
            # Initialize the existing database on demand.
            # Do not recreate it if the production database is missing.
            if database is None:
                if not initialize_database():
                    raise RuntimeError(
                        f"Database initialization failed: "
                        f"{get_database_error()}"
                    )

            if not database.health_check():
                raise RuntimeError(
                    "The prediction history database is not healthy."
                )

            feature_values = {
                column: float(selected_row[column])
                for column in feature_columns
            }

            snapshot = {
                "model_name": model_name,
                "dataset": subset,
                "engine_id": unit_id,
                "cycle": selected_cycle,
                "max_cycle": int(
                    engine_data["cycle"].max()
                ),
                "predicted_rul": predicted_rul,
                "health_status": str(health_status),
                "maintenance_status": str(
                    maintenance["status"]
                ),
                "recommendation": str(
                    maintenance["recommendation"]
                ),
                "sensor_values": sensor_values,
                "operating_settings": operating_settings,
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
        "model_name": model_name,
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

    try:
        if not database.health_check():
            raise RuntimeError(
                "Prediction history database is not healthy."
            )

    except Exception as exc:
        raise RuntimeError(
            f"Prediction history database health check failed: {exc}"
        ) from exc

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
    """Launch the application with application-controlled startup errors."""

    error_handler = install_global_exception_handlers()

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

        fallback_window.setCentralWidget(
            message_label
        )
        fallback_window.show()

        try:
            from gui.workspace_panels import show_glass_notification

            notification = show_glass_notification(
                fallback_window,
                "Application Startup Failed",
                f"{type(exc).__name__}: {exc}",
                "error",
            )

            notification.finished.connect(
                fallback_window.close
            )

        except Exception:
            logger.exception(
                "Could not display the startup error notification."
            )

            message_label.setText(
                "The application could not start.\n\n"
                f"{type(exc).__name__}: {exc}"
            )

    sys.exit(app.exec())


if __name__ == "__main__":
    launch_application()


