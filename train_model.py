
"""
Train all registered RUL models on each CMAPSS training subset.

Saved artifacts:
    models/FD001__linear_regression.joblib
    models/FD001__random_forest.joblib
    models/FD001__xgboost.joblib
    ...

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

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupShuffleSplit
from sklearn.svm import SVR

from src.rul_predictor import RULPredictor


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent
DATASET_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

MAX_RUL = 125
RANDOM_STATE = 42
VALIDATION_SIZE = 0.20

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

FEATURE_COLUMNS = COLUMNS[1:]


# ============================================================
# MODEL REGISTRY
# Add new model factories here.
# ============================================================

def discover_models():
    """Return all registered model factories."""

    models = {
        "Linear Regression": LinearRegression,

        "Random Forest": lambda: RandomForestRegressor(
            n_estimators=100,
            random_state=RANDOM_STATE,
            n_jobs=-1,
        ),

        "SVR": lambda: SVR(
            kernel="rbf",
            C=10.0,
            epsilon=0.1,
        ),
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

    except ImportError:
        print("[SKIPPED] XGBoost is not installed.")

    return models


# ============================================================
# MODEL NAME
# ============================================================

def model_slug(name):
    """Convert a model name into a safe filename component."""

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


# ============================================================
# DATASET DISCOVERY
# ============================================================

def discover_datasets():
    """Discover available CMAPSS training subsets."""

    if not DATASET_DIR.is_dir():
        raise FileNotFoundError(
            f"Dataset directory not found: {DATASET_DIR}"
        )

    datasets = {}

    for path in sorted(DATASET_DIR.glob("train_*.txt")):
        subset = path.stem.removeprefix("train_")

        if subset:
            datasets[subset] = path

    if not datasets:
        raise FileNotFoundError(
            f"No training datasets found in {DATASET_DIR}"
        )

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

    maximum_cycles = (
        dataframe.groupby("unit_id")["cycle"]
        .transform("max")
    )

    dataframe["RUL"] = (
        maximum_cycles - dataframe["cycle"]
    ).clip(upper=MAX_RUL)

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
# ARTIFACT SAVING
# ============================================================

def save_predictor(predictor, destination):
    """Save a model atomically and verify deserialization."""

    destination = Path(destination)

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=destination.stem + "_",
        suffix=".tmp",
        dir=MODEL_DIR,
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

        if not isinstance(
            reloaded,
            RULPredictor,
        ):
            raise TypeError(
                "Saved artifact is not a valid RULPredictor."
            )

        os.replace(
            temporary_name,
            destination,
        )

    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)


# ============================================================
# TRAIN ALL REGISTERED MODELS
# ============================================================

def train_registered_models():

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
            "Duplicate model filename detected in registry."
        )

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("TRAINING ALL REGISTERED MODELS")
    print("=" * 72)

    print("\nRegistered models:")

    for name in registry:
        print(f"  - {name}")

    print("\nAvailable datasets:")

    for subset in datasets:
        print(f"  - {subset}")

    summary = {}

    for subset, dataset_path in datasets.items():

        print(f"\n{'=' * 72}")
        print(f"TRAINING DATASET: {subset}")
        print("=" * 72)

        try:
            dataframe = load_training_data(
                dataset_path,
                subset,
            )

            X_train, _, y_train, _ = (
                split_training_data(dataframe)
            )

        except Exception as exc:

            print(
                f"[DATASET FAILED] {subset}: "
                f"{type(exc).__name__}: {exc}"
            )

            summary[subset] = {}
            continue

        subset_results = {}

        for name, model_factory in registry.items():

            started = time.perf_counter()

            artifact_path = MODEL_DIR / (
                f"{subset}__{model_slug(name)}.joblib"
            )

            try:
                estimator = model_factory()

                predictor = RULPredictor(
                    estimator
                )

                predictor.train(
                    X_train,
                    y_train,
                )

                save_predictor(
                    predictor,
                    artifact_path,
                )

                elapsed = (
                    time.perf_counter() - started
                )

                subset_results[name] = "SAVED"

                print(
                    f"[SAVED] {name} -> "
                    f"{artifact_path.name} "
                    f"({elapsed:.2f}s)"
                )

            except Exception as exc:

                subset_results[name] = "FAILED"

                print(
                    f"[FAILED] {name}: "
                    f"{type(exc).__name__}: {exc}"
                )

        summary[subset] = subset_results

    # ========================================================
    # FINAL TRAINING REPORT
    # ========================================================

    print("\n")
    print("=" * 72)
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
            f"{subset}: "
            f"{saved} saved, {failed} failed"
        )

    print("-" * 72)

    print(f"Total saved: {total_saved}")
    print(f"Total failed: {total_failed}")

    print(f"\nModel directory: {MODEL_DIR}")

    if total_saved == 0:
        raise RuntimeError(
            "Training finished without saving any models."
        )


if __name__ == "__main__":
    train_registered_models()
