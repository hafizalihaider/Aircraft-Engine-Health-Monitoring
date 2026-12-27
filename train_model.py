import json
import re
import time
from datetime import datetime
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GroupShuffleSplit

from models.registry import discover_models
from src.rul_predictor import RULPredictor


# ============================================================
# CONFIGURATION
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

RUN_ID = datetime.now().strftime("%Y%m%d_%H%M%S")
RUN_DIR = MODEL_DIR / "trained_models" / RUN_ID


# ============================================================
# DATASET DISCOVERY
# ============================================================

def discover_datasets():
    if not DATASET_DIR.is_dir():
        raise FileNotFoundError(
            f"Dataset directory not found: {DATASET_DIR}"
        )

    discovered = {}

    for train_path in sorted(DATASET_DIR.glob("train_*.txt")):
        dataset_id = train_path.stem.replace("train_", "", 1)

        if not dataset_id:
            continue

        test_path = DATASET_DIR / f"test_{dataset_id}.txt"
        rul_path = DATASET_DIR / f"RUL_{dataset_id}.txt"

        missing = [
            path.name
            for path in (test_path, rul_path)
            if not path.is_file()
        ]

        if missing:
            raise FileNotFoundError(
                f"Incomplete dataset {dataset_id}. "
                f"Missing files: {missing}"
            )

        discovered[dataset_id] = {
            "train": train_path,
            "test": test_path,
            "rul": rul_path,
        }

    if not discovered:
        raise RuntimeError(
            f"No compatible train_*.txt datasets found in {DATASET_DIR}"
        )

    return discovered


# ============================================================
# DATA VALIDATION AND LOADING
# ============================================================

def validate_engine_data(df, name, dataset_id):
    if df.empty:
        raise ValueError(f"{name} dataset {dataset_id} is empty")

    if list(df.columns) != COLUMNS:
        raise ValueError(f"Unexpected columns in {name} dataset {dataset_id}")

    if df.isna().any().any():
        raise ValueError(f"Missing values in {name} dataset {dataset_id}")

    values = df.to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"Non-finite values in {name} dataset {dataset_id}"
        )

    for column in ("unit_id", "cycle"):
        if (df[column] <= 0).any():
            raise ValueError(
                f"Non-positive {column} in {name} dataset {dataset_id}"
            )

        if not np.equal(
            df[column].to_numpy(),
            np.floor(df[column].to_numpy())
        ).all():
            raise ValueError(
                f"Non-integer {column} in {name} dataset {dataset_id}"
            )

    if df.duplicated(["unit_id", "cycle"]).any():
        raise ValueError(
            f"Duplicate engine-cycle records in {name} dataset {dataset_id}"
        )


def load_dataset(dataset_id, dataset_paths):
    paths = dataset_paths[dataset_id]

    train_df = pd.read_csv(
        paths["train"],
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype=float,
    )

    test_df = pd.read_csv(
        paths["test"],
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype=float,
    )

    rul_df = pd.read_csv(
        paths["rul"],
        sep=r"\s+",
        header=None,
        dtype=float,
    )

    validate_engine_data(train_df, "training", dataset_id)
    validate_engine_data(test_df, "test", dataset_id)

    if rul_df.empty or rul_df.shape[1] != 1:
        raise ValueError(
            f"Invalid reference RUL file for {dataset_id}"
        )

    rul_values = rul_df.iloc[:, 0].to_numpy(dtype=float)

    if not np.isfinite(rul_values).all():
        raise ValueError(f"Non-finite reference RUL in {dataset_id}")

    if (rul_values < 0).any():
        raise ValueError(f"Negative reference RUL in {dataset_id}")

    if not np.equal(rul_values, np.floor(rul_values)).all():
        raise ValueError(f"Non-integer reference RUL in {dataset_id}")

    train_ids = sorted(train_df["unit_id"].unique().astype(int).tolist())
    test_ids = sorted(test_df["unit_id"].unique().astype(int).tolist())

    if train_ids != list(range(1, len(train_ids) + 1)):
        raise ValueError(
            f"Unexpected training engine IDs in {dataset_id}"
        )

    if test_ids != list(range(1, len(test_ids) + 1)):
        raise ValueError(
            f"Unexpected test engine IDs in {dataset_id}"
        )

    if len(test_ids) != len(rul_values):
        raise ValueError(
            f"Test engine count does not match reference RUL count "
            f"for {dataset_id}"
        )

    test_rul = dict(
        zip(test_ids, rul_values.astype(int).tolist())
    )

    max_cycles = train_df.groupby("unit_id")["cycle"].transform("max")

    train_df["RUL"] = (max_cycles - train_df["cycle"]).clip(
        upper=MAX_RUL
    )

    return train_df, test_df, test_rul


# ============================================================
# VALIDATION SPLIT
# ============================================================

def prepare_data(train_df):
    X = train_df[FEATURE_COLUMNS]
    y = train_df["RUL"]
    groups = train_df["unit_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=VALIDATION_SIZE,
        random_state=RANDOM_STATE,
    )

    train_idx, val_idx = next(
        splitter.split(X, y, groups=groups)
    )

    X_train = X.iloc[train_idx]
    X_val = X.iloc[val_idx]

    y_train = y.iloc[train_idx]
    y_val = y.iloc[val_idx]

    train_engines = set(groups.iloc[train_idx])
    val_engines = set(groups.iloc[val_idx])

    if train_engines.intersection(val_engines):
        raise RuntimeError(
            "Engine leakage detected in validation split"
        )

    return X_train, X_val, y_train, y_val


# ============================================================
# MODEL EVALUATION
# ============================================================

def evaluate_model(predictor, X, y):
    predictions = np.asarray(
        predictor.predict(X),
        dtype=float,
    ).reshape(-1)

    actual = np.asarray(y, dtype=float).reshape(-1)

    if len(predictions) != len(actual):
        raise ValueError("Prediction and target lengths differ")

    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite predictions detected")

    mae = float(mean_absolute_error(actual, predictions))
    rmse = float(np.sqrt(mean_squared_error(actual, predictions)))

    return mae, rmse


def compare_models(X_train, X_val, y_train, y_val, model_registry):
    results = {}

    print("\nMODEL VALIDATION")
    print("-" * 65)

    for name, model_definition in model_registry.items():
        print(f"\nTraining: {name}")

        start_time = time.perf_counter()

        try:
            estimator = model_definition.build_estimator()
            predictor = RULPredictor(estimator)

            predictor.train(X_train, y_train)

            mae, rmse = evaluate_model(
                predictor,
                X_val,
                y_val,
            )

            elapsed = time.perf_counter() - start_time

            results[name] = {
                "status": "success",
                "mae": mae,
                "rmse": rmse,
                "training_seconds": round(elapsed, 3),
            }

            print(
                f"MAE: {mae:.4f} | "
                f"RMSE: {rmse:.4f} | "
                f"Time: {elapsed:.2f}s"
            )

        except Exception as exc:
            elapsed = time.perf_counter() - start_time

            results[name] = {
                "status": "failed",
                "error": str(exc),
                "training_seconds": round(elapsed, 3),
            }

            print(f"FAILED: {type(exc).__name__}: {exc}")

    successful = {
        name: result
        for name, result in results.items()
        if result["status"] == "success"
    }

    if not successful:
        raise RuntimeError(
            "Every candidate model failed validation"
        )

    best_name = min(
        successful,
        key=lambda name: (
            successful[name]["mae"],
            successful[name]["rmse"],
        ),
    )

    return results, best_name


# ============================================================
# FINAL MODEL TRAINING
# ============================================================

def train_final_model(model_definition, X, y):
    estimator = model_definition.build_estimator()

    predictor = RULPredictor(estimator)
    predictor.train(X, y)

    return predictor


# ============================================================
# OFFICIAL NASA TEST EVALUATION
# ============================================================

def evaluate_test_set(predictor, test_df, test_rul):
    test_last = (
        test_df
        .sort_values(["unit_id", "cycle"])
        .groupby("unit_id", sort=True)
        .tail(1)
        .sort_values("unit_id")
    )

    X_test = test_last[FEATURE_COLUMNS]

    y_test = test_last["unit_id"].astype(int).map(test_rul)

    if y_test.isna().any():
        raise ValueError(
            "Missing reference RUL for one or more test engines"
        )

    original_mae, original_rmse = evaluate_model(
        predictor,
        X_test,
        y_test,
    )

    capped_targets = y_test.clip(upper=MAX_RUL)

    capped_mae, capped_rmse = evaluate_model(
        predictor,
        X_test,
        capped_targets,
    )

    return {
        "original_rul": {
            "mae": original_mae,
            "rmse": original_rmse,
        },
        "capped_rul": {
            "mae": capped_mae,
            "rmse": capped_rmse,
        },
        "test_engine_count": int(len(X_test)),
    }


# ============================================================
# MANIFEST
# ============================================================

def save_manifest(manifest):
    manifest_path = RUN_DIR / "model_selection_manifest.json"

    temporary_path = RUN_DIR / "model_selection_manifest.tmp"

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(manifest, file, indent=4)

    temporary_path.replace(manifest_path)


# ============================================================
# MAIN TRAINING PIPELINE
# ============================================================

def main():
    RUN_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("MODEL TRAINING AND SELECTION PIPELINE")
    print("=" * 70)

    model_registry = discover_models()
    dataset_registry = discover_datasets()

    print("\nDiscovered models:")
    for name in model_registry:
        print(f"  - {name}")

    print("\nDiscovered datasets:")
    for dataset_id in dataset_registry:
        print(f"  - {dataset_id}")

    manifest = {
        "run_id": RUN_ID,
        "created_at": datetime.now().isoformat(),
        "configuration": {
            "max_rul": MAX_RUL,
            "validation_size": VALIDATION_SIZE,
            "random_state": RANDOM_STATE,
            "selection_metric": "MAE",
            "tie_breaker": "RMSE",
            "feature_columns": FEATURE_COLUMNS,
            "validation_strategy": "GroupShuffleSplit by engine",
        },
        "discovered_models": list(model_registry.keys()),
        "discovered_datasets": list(dataset_registry.keys()),
        "results": {},
    }

    save_manifest(manifest)

    for dataset_id in dataset_registry:
        print("\n" + "=" * 70)
        print(f"PROCESSING DATASET: {dataset_id}")
        print("=" * 70)

        try:
            train_df, test_df, test_rul = load_dataset(
                dataset_id,
                dataset_registry,
            )

            print(
                f"Training rows: {len(train_df)} | "
                f"Training engines: {train_df['unit_id'].nunique()}"
            )

            print(
                f"Test rows: {len(test_df)} | "
                f"Test engines: {test_df['unit_id'].nunique()}"
            )

            X_train, X_val, y_train, y_val = prepare_data(
                train_df
            )

            validation_results, best_name = compare_models(
                X_train,
                X_val,
                y_train,
                y_val,
                model_registry,
            )

            print("\n" + "-" * 65)
            print(f"SELECTED MODEL: {best_name}")
            print("-" * 65)

            # Retrain the winner using all available training engines.
            X_full = train_df[FEATURE_COLUMNS]
            y_full = train_df["RUL"]

            final_predictor = train_final_model(
                model_registry[best_name],
                X_full,
                y_full,
            )

            slug = re.sub(
                r"[^a-z0-9]+",
                "_",
                best_name.lower(),
            ).strip("_")

            model_path = RUN_DIR / (
                f"{dataset_id}_capped{MAX_RUL}_{slug}.joblib"
            )

            joblib.dump(final_predictor, model_path)

            # Verify that the saved artifact can be reloaded.
            loaded_predictor = joblib.load(model_path)

            # Official test data is used only after model selection.
            test_results = evaluate_test_set(
                loaded_predictor,
                test_df,
                test_rul,
            )

            dataset_result = {
                "status": "success",
                "selected_model": best_name,
                "validation_results": validation_results,
                "official_test_results": test_results,
                "artifact": str(model_path.relative_to(PROJECT_DIR)),
                "training_rows": int(len(train_df)),
                "training_engines": int(
                    train_df["unit_id"].nunique()
                ),
            }

            manifest["results"][dataset_id] = dataset_result
            save_manifest(manifest)

            print("\nOFFICIAL NASA TEST RESULTS")
            print(
                f"Original RUL MAE: "
                f"{test_results['original_rul']['mae']:.4f}"
            )
            print(
                f"Original RUL RMSE: "
                f"{test_results['original_rul']['rmse']:.4f}"
            )
            print(
                f"Capped RUL MAE: "
                f"{test_results['capped_rul']['mae']:.4f}"
            )
            print(
                f"Capped RUL RMSE: "
                f"{test_results['capped_rul']['rmse']:.4f}"
            )

            print(f"\nSaved artifact: {model_path}")

        except Exception as exc:
            manifest["results"][dataset_id] = {
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
            }

            save_manifest(manifest)

            print(
                f"\nDATASET FAILED: {dataset_id}: "
                f"{type(exc).__name__}: {exc}"
            )

    successful = [
        dataset_id
        for dataset_id, result in manifest["results"].items()
        if result["status"] == "success"
    ]

    failed = [
        dataset_id
        for dataset_id, result in manifest["results"].items()
        if result["status"] == "failed"
    ]

    print("\n" + "=" * 70)
    print("TRAINING PIPELINE SUMMARY")
    print("=" * 70)

    print(f"Successful datasets: {successful}")
    print(f"Failed datasets: {failed}")
    print(f"Manifest: {RUN_DIR / 'model_selection_manifest.json'}")


if __name__ == "__main__":
    main()
