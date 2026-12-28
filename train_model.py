
"""
Train all registered RUL models on each CMAPSS training subset.

Candidate artifacts:
    models/
        linear_regression/
        random_forest/
        svr/
        xgboost/

Each candidate artifact stores:
    - Trained estimator
    - Registered model display name
    - Automatically generated model slug
    - Feature metadata

Run:
    python train_model.py
"""

import os
import re
import tempfile
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, ParameterGrid
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.svm import SVR
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from src.rul_predictor import RULPredictor


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent
DATASET_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

EXPECTED_SUBSETS = (
    "FD001",
    "FD002",
    "FD003",
    "FD004",
)

MAX_RUL = 125
RANDOM_STATE = 42
VALIDATION_SIZE = 0.20

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

FEATURE_COLUMNS = COLUMNS[1:]
EXPECTED_FEATURE_COUNT = len(FEATURE_COLUMNS)


# ============================================================
# MODEL REGISTRY
# Add new model factories here.
# The registered name becomes the artifact display name.
# ============================================================

def tune_model(model_name, model_factory, X_train, y_train, groups):
    """Tune using grouped CV and macro per-engine MAE."""

    search_spaces = {
        "Random Forest": {
            "n_estimators": [100, 200],
            "max_depth": [None, 20],
        },
        "SVR": {
            "regressor__C": [1.0, 10.0],
            "regressor__epsilon": [0.1, 0.5],
        },
        "XGBoost": {
            "n_estimators": [200, 300],
            "max_depth": [4, 6],
        },
    }

    if model_name not in search_spaces:
        return {}

    groups = np.asarray(groups)
    y_values = np.asarray(y_train)

    if len(groups) != len(X_train):
        raise ValueError("Training groups do not match training samples.")

    if len(np.unique(groups)) < 3:
        raise ValueError("At least three engines are required for grouped CV.")

    splitter = GroupKFold(n_splits=3)
    results = []

    for params in ParameterGrid(search_spaces[model_name]):
        engine_errors = []

        for train_idx, val_idx in splitter.split(
            X_train, y_train, groups
        ):
            estimator = model_factory()
            estimator.set_params(**params)

            estimator.fit(
                X_train.iloc[train_idx],
                y_train.iloc[train_idx],
            )

            predictions = np.asarray(
                estimator.predict(X_train.iloc[val_idx])
            ).reshape(-1)

            actual = y_values[val_idx]

            if (
                len(predictions) != len(actual)
                or not np.isfinite(predictions).all()
            ):
                raise ValueError(
                    f"Invalid predictions during tuning: {model_name}"
                )

            fold_groups = groups[val_idx]

            for engine in np.unique(fold_groups):
                mask = fold_groups == engine

                engine_errors.append(
                    float(np.mean(np.abs(
                        predictions[mask] - actual[mask]
                    )))
                )

        macro_mae = float(np.mean(engine_errors))
        results.append((macro_mae, params))

        print(
            f"[TUNING] {model_name} | "
            f"Macro engine MAE: {macro_mae:.4f} | "
            f"Parameters: {params}"
        )

    # ParameterGrid provides deterministic ordering.
    best_mae, best_params = min(
        results,
        key=lambda item: item[0],
    )

    print(
        f"[BEST PARAMETERS] {model_name} | "
        f"Macro engine MAE: {best_mae:.4f} | "
        f"{best_params}"
    )

    return best_params

def discover_models():
    """Return all registered model factories."""

    models = {
        "Linear Regression": LinearRegression,

        "Random Forest": lambda: RandomForestRegressor(
            n_estimators=100,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),

        "SVR": lambda: Pipeline([
            ("scaler", StandardScaler()),
            (
                "regressor",
                SVR(
                    kernel="rbf",
                    C=10.0,
                    epsilon=0.1,
                ),
            ),
        ]),
    }

    try:
        from xgboost import XGBRegressor

        models["XGBoost"] = lambda: XGBRegressor(
            n_estimators=300,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.8,
            colsample_bytree=0.8,
            objective="reg:squarederror",
            random_state=RANDOM_STATE,
            n_jobs=-1,
            tree_method="hist",
        )

    except ImportError as exc:
        raise RuntimeError(
            "XGBoost is required for the configured model "
            "comparison. Install it before training."
        ) from exc

    return models


# ============================================================
# MODEL NAMING AND PATHS
# ============================================================

def model_slug(name):
    """Convert an algorithm name into a safe filename/directory slug."""

    slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        name.lower(),
    ).strip("_")

    if not slug:
        raise ValueError(
            f"Invalid model name: {name}"
        )

    return slug


def get_model_directory(model_name):
    """Return the directory belonging to one algorithm."""

    return MODEL_DIR / model_slug(model_name)


def get_candidate_filename(model_name, subset):
    """Return a candidate filename containing both identifiers."""

    if subset not in EXPECTED_SUBSETS:
        raise ValueError(
            f"Unsupported dataset subset: {subset}"
        )

    return f"{subset}_{model_slug(model_name)}.joblib"


def get_candidate_path(model_name, subset):
    """Return the complete candidate artifact path."""

    return (
        get_model_directory(model_name)
        / get_candidate_filename(model_name, subset)
    )


# ============================================================
# DATASET DISCOVERY
# ============================================================

def discover_datasets():
    """Discover and validate all four required CMAPSS datasets."""

    if not DATASET_DIR.is_dir():
        raise FileNotFoundError(
            f"Dataset directory not found: {DATASET_DIR}"
        )

    datasets = {}

    for subset in EXPECTED_SUBSETS:
        path = DATASET_DIR / f"train_{subset}.txt"

        if not path.is_file():
            raise FileNotFoundError(
                f"Required training dataset is missing: {path}"
            )

        datasets[subset] = path

    return datasets


# ============================================================
# DATA LOADING AND VALIDATION
# ============================================================

def load_training_data(path, subset):
    """Load one training dataset and calculate capped RUL."""

    dataframe = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype=float,
    )

    if dataframe.empty:
        raise ValueError(
            f"{subset} training dataset is empty."
        )

    if dataframe.isna().any().any():
        raise ValueError(
            f"{subset} contains missing values."
        )

    values = dataframe.to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"{subset} contains non-finite values."
        )

    for column in ("unit_id", "cycle"):
        column_values = dataframe[column].to_numpy()

        if (column_values <= 0).any():
            raise ValueError(
                f"{subset}: invalid {column} values."
            )

        if not np.equal(
            column_values,
            np.floor(column_values),
        ).all():
            raise ValueError(
                f"{subset}: {column} must contain integers."
            )

    if dataframe.duplicated(
        ["unit_id", "cycle"]
    ).any():
        raise ValueError(
            f"{subset} contains duplicate engine-cycle records."
        )

    cycle_differences = (
        dataframe.groupby("unit_id")["cycle"]
        .apply(
            lambda values: (
                values.sort_values()
                .diff()
                .dropna()
            )
        )
    )

    if not cycle_differences.empty:
        if (cycle_differences != 1).any():
            raise ValueError(
                f"{subset} contains non-consecutive engine cycles."
            )

    maximum_cycles = (
        dataframe.groupby("unit_id")["cycle"]
        .transform("max")
    )

    dataframe["RUL"] = (
        maximum_cycles - dataframe["cycle"]
    ).clip(upper=MAX_RUL)

    if not np.isfinite(
        dataframe["RUL"].to_numpy(dtype=float)
    ).all():
        raise ValueError(
            f"{subset} generated invalid RUL targets."
        )

    return dataframe


# ============================================================
# ENGINE-DISJOINT VALIDATION SPLIT
# ============================================================

def split_training_data(dataframe):
    """Split by engine, preventing engine leakage."""

    X = dataframe[FEATURE_COLUMNS]
    y = dataframe["RUL"]
    groups = dataframe["unit_id"]

    if groups.nunique() < 2:
        raise ValueError(
            "At least two engines are required for validation."
        )

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=VALIDATION_SIZE,
        random_state=RANDOM_STATE,
    )

    train_indices, validation_indices = next(
        splitter.split(
            X,
            y,
            groups=groups,
        )
    )

    train_engines = set(
        groups.iloc[train_indices]
    )

    validation_engines = set(
        groups.iloc[validation_indices]
    )

    if train_engines.intersection(validation_engines):
        raise RuntimeError(
            "Engine leakage detected in validation split."
        )

    return (
        X.iloc[train_indices],
        X.iloc[validation_indices],
        y.iloc[train_indices],
        y.iloc[validation_indices],
    )


# ============================================================
# PREDICTOR VALIDATION
# ============================================================

def validate_predictor(predictor):
    """Validate the trained RULPredictor before saving."""

    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            "Artifact must be an RULPredictor."
        )

    if getattr(predictor, "_is_trained", False) is not True:
        raise ValueError(
            "Predictor is not marked as trained."
        )

    if predictor._feature_count != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_FEATURE_COUNT} features, "
            f"received {predictor._feature_count}."
        )

    if predictor.feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Predictor feature names or feature order are incorrect."
        )

    identity = predictor.get_model_identity()

    if not identity:
        raise ValueError(
            "Predictor is missing its registered model identity."
        )

    if identity["slug"] != model_slug(identity["name"]):
        raise ValueError(
            "Predictor model identity metadata is inconsistent."
        )

    return predictor

def validate_artifact_destination(predictor, destination):
    """Ensure artifact identity matches its destination path."""

    destination = Path(destination).resolve()
    model_root = MODEL_DIR.resolve()

    try:
        relative_path = destination.relative_to(model_root)
    except ValueError as error:
        raise ValueError(
            f"Artifact destination must be inside {model_root}."
        ) from error

    identity = predictor.get_model_identity()

    if not identity:
        raise ValueError(
            "Cannot validate destination without model identity."
        )

    model_name = identity["name"]
    algorithm_slug = model_slug(model_name)

    if len(relative_path.parts) == 1:
        # Selected artifact at models/ root.
        filename = relative_path.name

    elif len(relative_path.parts) == 2:
        # Candidate artifact inside models/<algorithm_slug>/.
        directory_slug = relative_path.parts[0]

        if directory_slug != algorithm_slug:
            raise ValueError(
                f"Model directory mismatch. Expected "
                f"'{algorithm_slug}', received '{directory_slug}'."
            )

        filename = relative_path.name

    else:
        raise ValueError(
            f"Invalid model artifact directory structure: "
            f"{relative_path}"
        )

    expected_names = {
        f"{subset}_{algorithm_slug}.joblib"
        for subset in EXPECTED_SUBSETS
    }

    if filename not in expected_names:
        raise ValueError(
            f"Artifact filename mismatch. Expected one of "
            f"{sorted(expected_names)}, received '{filename}'."
        )

    return destination

# ============================================================
# ARTIFACT SAVING
# ============================================================

def save_predictor(predictor, destination):
    """
    Save a predictor atomically and verify deserialization.

    The temporary file is created in the destination directory,
    keeping the final replacement on the same filesystem.
    """

    validate_predictor(predictor)

    destination = validate_artifact_destination(
        predictor,
        destination,
    )

    destination.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=destination.stem + "_",
        suffix=".tmp",
        dir=destination.parent,
    )

    os.close(file_descriptor)

    try:
        joblib.dump(
            predictor,
            temporary_name,
        )

        reloaded = joblib.load(
            temporary_name
        )

        validate_predictor(reloaded)

        os.replace(
            temporary_name,
            destination,
        )

    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)

    return destination


# ============================================================
# TRAIN ONE MODEL
# ============================================================

def train_one_model(
    model_name,
    model_factory,
    subset,
    X_train,
    y_train,
    groups,
):
    """Tune, refit on the complete training partition, and save."""

    start_time = time.perf_counter()

    destination = get_candidate_path(model_name, subset)

    best_params = tune_model(
        model_name,
        model_factory,
        X_train,
        y_train,
        groups,
    )

    estimator = model_factory()

    if best_params:
        estimator.set_params(**best_params)

    predictor = RULPredictor(estimator)
    predictor.set_model_identity(model_name)
    predictor.train(X_train, y_train)

    save_predictor(predictor, destination)

    elapsed = time.perf_counter() - start_time

    print(
        f"[SAVED] {model_name} | {subset} | "
        f"Parameters: {best_params or 'default'} | "
        f"Time: {elapsed:.2f}s | {destination}"
    )

    return destination

# ============================================================
# TRAIN ALL REGISTERED MODELS
# ============================================================

def train_registered_models():
    """Train every registered algorithm on all four datasets."""

    registry = discover_models()
    datasets = discover_datasets()

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    if not registry:
        raise RuntimeError(
            "No models are registered."
        )

    slugs = [
        model_slug(name)
        for name in registry
    ]

    if len(slugs) != len(set(slugs)):
        raise ValueError(
            "Duplicate model directory names detected."
        )

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("MODEL TRAINING")
    print("=" * 72)

    print("\nRegistered algorithms:")

    for name in registry:
        print(
            f"  - {name} -> {model_slug(name)}/"
        )

    print("\nRequired datasets:")

    for subset in datasets:
        print(f"  - {subset}")

    summary = {}
    failures = []

    for subset, dataset_path in datasets.items():
        print("\n" + "=" * 72)
        print(f"TRAINING DATASET: {subset}")
        print("=" * 72)

        try:
            dataframe = load_training_data(
                dataset_path,
                subset,
            )

            X_train, _, y_train, _ = split_training_data(dataframe)

            train_groups = dataframe.loc[
                X_train.index, "unit_id"
            ].to_numpy()

            print(f"Training records: {len(X_train)}")
            print(f"Training engines: {len(np.unique(train_groups))}")

        except Exception as exc:
            raise RuntimeError(
                f"Could not prepare {subset}: "
                f"{type(exc).__name__}: {exc}"
            ) from exc

        summary[subset] = {}

        for model_name, model_factory in registry.items():
            try:
                train_one_model(
                    model_name,
                    model_factory,
                    subset,
                    X_train,
                    y_train,
                    train_groups,
                )

                summary[subset][model_name] = "SAVED"

            except Exception as exc:
                summary[subset][model_name] = "FAILED"

                failures.append(
                    (subset, model_name, exc)
                )

                print(
                    f"[FAILED] {model_name} on {subset}: "
                    f"{type(exc).__name__}: {exc}"
                )

    # ========================================================
    # TRAINING SUMMARY
    # ========================================================

    print("\n" + "=" * 72)
    print("TRAINING SUMMARY")
    print("=" * 72)

    total_saved = 0
    total_failed = 0

    for subset, results in summary.items():
        saved = sum(
            status == "SAVED"
            for status in results.values()
        )

        failed = sum(
            status == "FAILED"
            for status in results.values()
        )

        total_saved += saved
        total_failed += failed

        print(
            f"{subset}: {saved} saved, {failed} failed"
        )

    print("-" * 72)
    print(f"Total saved:  {total_saved}")
    print(f"Total failed: {total_failed}")
    print(f"Model directory: {MODEL_DIR}")

    if failures:
        details = "\n".join(
            f"{subset} / {name}: {exc}"
            for subset, name, exc in failures
        )

        raise RuntimeError(
            "Training was incomplete. Comparison must not proceed.\n"
            + details
        )

    expected_count = (
        len(registry) * len(EXPECTED_SUBSETS)
    )

    if total_saved != expected_count:
        raise RuntimeError(
            f"Expected {expected_count} candidate models, "
            f"but saved {total_saved}."
        )

    print(
        "\nAll registered candidate models were trained successfully."
    )

    return summary


if __name__ == "__main__":
    train_registered_models()
