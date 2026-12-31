"""
Train and tune every registered RUL model on each CMAPSS subset.

For each subset:
1. Reserve a deterministic engine-disjoint validation set.
2. Tune each algorithm on the remaining training engines using GroupKFold.
3. Save the tuned candidate and its hyperparameter/CV metadata.

Candidate artifacts:
    models/<algorithm_slug>/<subset>_<algorithm_slug>.joblib

Run:
    python train_model.py --retrain-candidates
"""

import argparse
import json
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
from sklearn.model_selection import (
    GroupKFold,
    GroupShuffleSplit,
    GridSearchCV,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR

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
CV_FOLDS = 3

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

FEATURE_COLUMNS = COLUMNS[1:]
EXPECTED_FEATURE_COUNT = len(FEATURE_COLUMNS)


# ============================================================
# MODEL REGISTRY
# ============================================================

def discover_models():
    """Return registered estimator factories."""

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
            "XGBoost is required. Install xgboost before training."
        ) from exc

    return models


# ============================================================
# HYPERPARAMETER SEARCH SPACES
# ============================================================

def discover_parameter_grids():
    """
    Return explicit, bounded hyperparameter search spaces.

    Every parameter is compatible with its corresponding estimator.
    """

    return {
        "Linear Regression": {
            "fit_intercept": [
                True,
                False,
            ],
        },

        "Random Forest": {
            "n_estimators": [
                100,
                200,
            ],
            "max_features": [
                1.0,
                "sqrt",
            ],
            "min_samples_leaf": [
                1,
                2,
            ],
        },

        "SVR": {
            "regressor__C": [
                1.0,
                10.0,
                50.0,
            ],
            "regressor__epsilon": [
                0.1,
                0.5,
            ],
            "regressor__gamma": [
                "scale",
            ],
        },

        "XGBoost": {
            "n_estimators": [
                200,
                300,
            ],
            "max_depth": [
                4,
                6,
            ],
            "learning_rate": [
                0.03,
                0.05,
            ],
        },
    }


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

    return (
        f"{subset}_{model_slug(model_name)}.joblib"
    )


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
    """
    Reserve engines for final candidate comparison.

    The reserved validation engines are excluded from
    hyperparameter tuning and candidate fitting.
    """

    X = dataframe[FEATURE_COLUMNS]
    y = dataframe["RUL"]
    groups = dataframe["unit_id"]

    if groups.nunique() < CV_FOLDS + 1:
        raise ValueError(
            f"At least {CV_FOLDS + 1} engines are required "
            "for the validation split and grouped cross-validation."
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
# JSON-COMPATIBLE METADATA
# ============================================================

def json_compatible(value):
    """Convert estimator parameters into JSON-compatible values."""

    if isinstance(value, dict):
        return {
            str(key): json_compatible(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            json_compatible(item)
            for item in value
        ]

    if isinstance(value, np.generic):
        return value.item()

    if isinstance(value, (str, int, float, bool)) or value is None:
        return value

    return repr(value)


# ============================================================
# HYPERPARAMETER TUNING
# ============================================================

def tune_estimator(
    model_name,
    estimator,
    X_train,
    y_train,
    groups,
):
    """
    Tune an estimator using engine-grouped cross-validation.

    Only the training engines are passed to this function.
    The held-out comparison-validation engines are never used.

    Optimization objective:
        Negative mean absolute error.

    The winning parameters are then used to fit a fresh
    estimator on all available candidate-training rows.
    """

    parameter_grids = discover_parameter_grids()

    if model_name not in parameter_grids:
        raise KeyError(
            f"No hyperparameter grid registered for {model_name}."
        )

    unique_engines = pd.Series(groups).nunique()

    folds = min(
        CV_FOLDS,
        unique_engines,
    )

    if folds < 2:
        raise ValueError(
            "At least two distinct engines are required for CV."
        )

    cv = GroupKFold(
        n_splits=folds
    )

    search = GridSearchCV(
        estimator=estimator,
        param_grid=parameter_grids[model_name],
        scoring="neg_mean_absolute_error",
        cv=cv,
        refit=False,
        n_jobs=1,
        error_score="raise",
        return_train_score=False,
    )

    search.fit(
        X_train,
        y_train,
        groups=np.asarray(groups),
    )

    if not np.isfinite(search.best_score_):
        raise ValueError(
            f"Hyperparameter search produced an invalid score "
            f"for {model_name}."
        )

    best_estimator = estimator.set_params(
        **search.best_params_
    )

    predictor = RULPredictor(
        best_estimator
    )

    predictor.set_model_identity(
        model_name
    )

    predictor.train(
        X_train,
        y_train,
    )

    predictor._tuning_metadata = {
        "method": "GridSearchCV",
        "cv": "GroupKFold",
        "cv_folds": int(folds),
        "scoring": "negative_mean_absolute_error",
        "best_cv_mae": float(-search.best_score_),
        "best_params": json_compatible(search.best_params_),
        "tuning_engine_count": int(unique_engines),
        "search_space": json_compatible(
            parameter_grids[model_name]
        ),
    }

    return predictor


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

    algorithm_slug = model_slug(
        identity["name"]
    )

    if len(relative_path.parts) != 2:
        raise ValueError(
            "Candidate artifacts must be saved inside "
            "models/<algorithm_slug>/."
        )

    directory_slug = relative_path.parts[0]

    if directory_slug != algorithm_slug:
        raise ValueError(
            f"Model directory mismatch. Expected "
            f"'{algorithm_slug}', received '{directory_slug}'."
        )

    filename = relative_path.name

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

        validate_artifact_destination(
            reloaded,
            destination,
        )

        os.replace(
            temporary_name,
            destination,
        )

    finally:
        if os.path.exists(temporary_name):
            os.remove(temporary_name)

    return destination


# ============================================================
# TRAIN ONE TUNED CANDIDATE
# ============================================================

def train_one_model(
    model_name,
    model_factory,
    subset,
    X_train,
    y_train,
    groups,
):
    """Tune, fit, and save one algorithm for one dataset."""

    started = time.perf_counter()

    destination = get_candidate_path(
        model_name,
        subset,
    )

    predictor = tune_estimator(
        model_name,
        model_factory(),
        X_train,
        y_train,
        groups,
    )

    save_predictor(
        predictor,
        destination,
    )

    metadata = predictor._tuning_metadata

    elapsed = time.perf_counter() - started

    print(
        f"[SAVED] {model_name} | {subset} | "
        f"CV MAE: {metadata['best_cv_mae']:.4f} | "
        f"Parameters: {metadata['best_params']} | "
        f"{destination.relative_to(MODEL_DIR)} | "
        f"{elapsed:.2f}s"
    )

    return destination


# ============================================================
# TRAIN ALL REGISTERED MODELS
# ============================================================

def train_registered_models():
    """Tune and train every registered algorithm on all four datasets."""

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

    parameter_grids = discover_parameter_grids()

    missing_grids = (
        set(registry) - set(parameter_grids)
    )

    if missing_grids:
        raise RuntimeError(
            "Missing hyperparameter grids for: "
            + ", ".join(sorted(missing_grids))
        )

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("GROUPED HYPERPARAMETER TUNING AND MODEL TRAINING")
    print("=" * 72)

    print(
        f"Cross-validation: GroupKFold ({CV_FOLDS} folds)"
    )

    print(
        "Optimization objective: negative mean absolute error"
    )

    print(
        "Final comparison-validation engines remain held out."
    )

    print("\nRegistered algorithms:")

    for name in registry:
        print(
            f"  - {name} -> {model_slug(name)}/"
        )

    print("\nRequired datasets:")

    for subset in datasets:
        print(
            f"  - {subset}"
        )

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

            X_train, _, y_train, _ = (
                split_training_data(dataframe)
            )

            groups = dataframe.loc[
                X_train.index,
                "unit_id",
            ]

            print(
                f"Training records: {len(X_train)}"
            )

            print(
                f"Training engines: {groups.nunique()}"
            )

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
                    groups,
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
            f"{subset} / {name}: "
            f"{type(exc).__name__}: {exc}"
            for subset, name, exc in failures
        )

        raise RuntimeError(
            "Tuning/training was incomplete. "
            "Comparison must not proceed.\n"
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
        "\nAll tuned candidate models were saved successfully."
    )

    return summary


def main(argv=None):
    """Require explicit authorization before candidate retraining."""

    parser = argparse.ArgumentParser(
        description="Tune and train experimental CMAPSS candidate models."
    )

    parser.add_argument(
        "--retrain-candidates",
        action="store_true",
        help=(
            "Authorize retraining and replacement of existing "
            "experimental candidate artifacts."
        ),
    )

    args = parser.parse_args(argv)

    if not args.retrain_candidates:
        parser.print_usage()
        print(
            "[BLOCKED] Candidate training was not authorized. "
            "No models were trained or saved."
        )
        print(
            "To authorize candidate retraining, run: "
            "python train_model.py --retrain-candidates"
        )
        return 2

    train_registered_models()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
