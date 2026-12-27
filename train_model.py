"""
Train every registered RUL model and save one candidate artifact per subset.

Candidate artifacts are saved directly in models/:
    FD001__linear_regression.joblib
    FD001__random_forest.joblib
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
from sklearn.model_selection import GroupShuffleSplit

from models.registry import discover_models
from src.rul_predictor import RULPredictor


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


def model_slug(name):
    """Convert a registered model name into a stable filename component."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    if not slug:
        raise ValueError(f"Model name cannot produce a filename: {name!r}")
    return slug


def discover_datasets():
    """Find training subsets without mixing data between subsets."""
    if not DATASET_DIR.is_dir():
        raise FileNotFoundError(f"Dataset directory not found: {DATASET_DIR}")

    datasets = {}
    for path in sorted(DATASET_DIR.glob("train_*.txt")):
        subset = path.stem.removeprefix("train_")
        if subset:
            datasets[subset] = path

    if not datasets:
        raise FileNotFoundError(f"No train_*.txt files found in {DATASET_DIR}")

    return datasets


def load_training_data(path, subset):
    """Load one CMAPSS training file and calculate capped cycle-level RUL."""
    dataframe = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype=float,
    )

    if dataframe.empty:
        raise ValueError(f"{subset} training data is empty")

    if dataframe.isna().any().any():
        raise ValueError(f"{subset} training data contains missing values")

    values = dataframe.to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError(f"{subset} training data contains non-finite values")

    for column in ("unit_id", "cycle"):
        column_values = dataframe[column].to_numpy()
        if (column_values <= 0).any():
            raise ValueError(f"{subset}: {column} must be positive")
        if not np.equal(column_values, np.floor(column_values)).all():
            raise ValueError(f"{subset}: {column} must contain integers")

    if dataframe.duplicated(["unit_id", "cycle"]).any():
        raise ValueError(f"{subset} contains duplicate engine-cycle rows")

    max_cycles = dataframe.groupby("unit_id")["cycle"].transform("max")
    dataframe["RUL"] = (max_cycles - dataframe["cycle"]).clip(upper=MAX_RUL)
    return dataframe


def split_training_data(dataframe):
    """Create an engine-disjoint training/validation split."""
    X = dataframe[FEATURE_COLUMNS]
    y = dataframe["RUL"]
    groups = dataframe["unit_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=VALIDATION_SIZE,
        random_state=RANDOM_STATE,
    )
    train_indices, validation_indices = next(
        splitter.split(X, y, groups=groups)
    )

    train_engines = set(groups.iloc[train_indices])
    validation_engines = set(groups.iloc[validation_indices])
    if train_engines.intersection(validation_engines):
        raise RuntimeError("Engine leakage detected in validation split")

    return (
        X.iloc[train_indices],
        X.iloc[validation_indices],
        y.iloc[train_indices],
        y.iloc[validation_indices],
    )


def save_predictor(predictor, destination):
    """Write an artifact atomically so an interrupted save cannot corrupt it."""
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=destination.stem + "_",
        suffix=".tmp",
        dir=destination.parent,
    )
    os.close(file_descriptor)

    try:
        joblib.dump(predictor, temporary_name)
        # Confirm the temporary artifact can be deserialized before replacing.
        reloaded = joblib.load(temporary_name)
        if not isinstance(reloaded, RULPredictor):
            raise TypeError("Saved artifact did not reload as RULPredictor")
        os.replace(temporary_name, destination)
    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)


def train_registered_models():
    registry = discover_models()
    datasets = discover_datasets()
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    slugs = [model_slug(name) for name in registry]
    if len(slugs) != len(set(slugs)):
        raise ValueError("Two registered models produce the same artifact filename")

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING — TRAIN ALL REGISTERED MODELS")
    print("=" * 72)
    print("Registered models:", ", ".join(registry))
    print("Datasets:", ", ".join(datasets))

    summary = {}

    for subset, dataset_path in datasets.items():
        print(f"\n{'=' * 72}\nDATASET: {subset}\n{'=' * 72}")
        try:
            dataframe = load_training_data(dataset_path, subset)
            X_train, _X_validation, y_train, _y_validation = split_training_data(
                dataframe
            )
            subset_results = {}

            for name, definition in registry.items():
                started = time.perf_counter()
                artifact_path = MODEL_DIR / (
                    f"{subset}__{model_slug(name)}.joblib"
                )

                try:
                    predictor = RULPredictor(definition.build_estimator())
                    predictor.train(X_train, y_train)
                    save_predictor(predictor, artifact_path)

                    elapsed = time.perf_counter() - started
                    subset_results[name] = {
                        "status": "saved",
                        "artifact": artifact_path.name,
                        "training_seconds": round(elapsed, 3),
                    }
                    print(
                        f"[SAVED] {name} -> {artifact_path.name} "
                        f"({elapsed:.2f}s)"
                    )
                except Exception as exc:
                    elapsed = time.perf_counter() - started
                    subset_results[name] = {
                        "status": "failed",
                        "error": f"{type(exc).__name__}: {exc}",
                        "training_seconds": round(elapsed, 3),
                    }
                    print(f"[FAILED] {name}: {type(exc).__name__}: {exc}")

            summary[subset] = subset_results

            if not any(item["status"] == "saved" for item in subset_results.values()):
                print(f"[DATASET FAILED] No model could be trained for {subset}")

        except Exception as exc:
            summary[subset] = {
                "_dataset": {
                    "status": "failed",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            }
            print(f"[DATASET FAILED] {subset}: {type(exc).__name__}: {exc}")

    print("\nTRAINING SUMMARY")
    for subset, results in summary.items():
        saved = sum(
            1 for result in results.values()
            if result.get("status") == "saved"
        )
        failed = sum(
            1 for result in results.values()
            if result.get("status") == "failed"
        )
        print(f"{subset}: {saved} saved, {failed} failed")

    print(f"\nModel artifacts are in: {MODEL_DIR}")


if __name__ == "__main__":
    train_registered_models()
