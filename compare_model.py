"""
Compare saved candidate models on an engine-disjoint validation split.

For each subset, this script:
1. Recreates the deterministic validation split used by train_model.py.
2. Evaluates each saved candidate artifact using validation MAE and RMSE.
3. Selects the lowest-MAE candidate (RMSE breaks ties).
4. Retrains the winner on all training engines.
5. Saves the final selected artifact as FD00X_best.joblib.

Run:
    python compare_model.py
"""

import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error

from models.registry import discover_models
from src.rul_predictor import RULPredictor
from train_model import (
    DATASET_DIR,
    FEATURE_COLUMNS,
    MODEL_DIR,
    discover_datasets,
    load_training_data,
    model_slug,
    save_predictor,
    split_training_data,
)


def evaluate(predictor, X, y):
    predictions = np.asarray(predictor.predict(X), dtype=float).reshape(-1)
    actual = np.asarray(y, dtype=float).reshape(-1)

    if predictions.shape != actual.shape:
        raise ValueError("Prediction and target lengths do not match")
    if not np.isfinite(predictions).all():
        raise ValueError("Model generated non-finite predictions")

    mae = float(mean_absolute_error(actual, predictions))
    rmse = float(np.sqrt(mean_squared_error(actual, predictions)))
    return mae, rmse


def compare_subset(subset, dataset_path, registry):
    dataframe = load_training_data(dataset_path, subset)
    X_train, X_validation, y_train, y_validation = split_training_data(dataframe)

    results = {}

    print(f"\n{'=' * 72}\nCOMPARING: {subset}\n{'=' * 72}")

    for name in registry:
        candidate_path = MODEL_DIR / f"{subset}__{model_slug(name)}.joblib"

        if not candidate_path.is_file():
            results[name] = {
                "status": "missing",
                "error": f"Candidate artifact not found: {candidate_path.name}",
            }
            print(f"[MISSING] {name}: {candidate_path.name}")
            continue

        started = time.perf_counter()
        try:
            predictor = joblib.load(candidate_path)

            if not isinstance(predictor, RULPredictor):
                raise TypeError("Artifact is not an RULPredictor")

            mae, rmse = evaluate(predictor, X_validation, y_validation)
            results[name] = {
                "status": "success",
                "mae": mae,
                "rmse": rmse,
                "artifact": candidate_path.name,
                "seconds": round(time.perf_counter() - started, 3),
            }
            print(f"[OK] {name:24s} MAE={mae:.5f} RMSE={rmse:.5f}")

        except Exception as exc:
            results[name] = {
                "status": "failed",
                "error": f"{type(exc).__name__}: {exc}",
            }
            print(f"[FAILED] {name}: {type(exc).__name__}: {exc}")

    successful = {
        name: result
        for name, result in results.items()
        if result["status"] == "success"
    }

    if not successful:
        print(f"[NO WINNER] No valid candidate for {subset}")
        return None, results

    winner_name = min(
        successful,
        key=lambda name: (
            successful[name]["mae"],
            successful[name]["rmse"],
        ),
    )

    # Refit only the selected model on all available training engines.
    winner = RULPredictor(registry[winner_name].build_estimator())
    winner.train(dataframe[FEATURE_COLUMNS], dataframe["RUL"])

    best_path = MODEL_DIR / f"{subset}_best.joblib"
    save_predictor(winner, best_path)

    # Confirm that the final selected artifact reloads and predicts.
    reloaded = joblib.load(best_path)
    if not isinstance(reloaded, RULPredictor):
        raise TypeError("Selected artifact failed its reload type check")
    sample_prediction = reloaded.predict(dataframe[FEATURE_COLUMNS].iloc[[0]])
    if len(sample_prediction) != 1 or not np.isfinite(sample_prediction).all():
        raise ValueError("Selected artifact failed its sample prediction check")

    print(f"\nSELECTED: {winner_name}")
    print(f"Validation MAE:  {successful[winner_name]['mae']:.5f}")
    print(f"Validation RMSE: {successful[winner_name]['rmse']:.5f}")
    print(f"Final artifact:  {best_path.name}")

    return winner_name, results


def main():
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    registry = discover_models()
    datasets = discover_datasets()

    print("=" * 72)
    print("COMPARE SAVED MODELS AND SELECT THE BEST PER DATASET")
    print("Selection metric: validation MAE | Tie-break: validation RMSE")
    print("=" * 72)

    selected = {}
    for subset, dataset_path in datasets.items():
        try:
            winner, _results = compare_subset(subset, dataset_path, registry)
            if winner is not None:
                selected[subset] = winner
        except Exception as exc:
            print(f"[DATASET FAILED] {subset}: {type(exc).__name__}: {exc}")

    print("\nSELECTION SUMMARY")
    for subset, model_name in selected.items():
        print(f"{subset}: {model_name} -> {subset}_best.joblib")

    if not selected:
        raise SystemExit("No best model was selected for any dataset.")

    print(f"\nMain application will load selected models from: {MODEL_DIR}")


if __name__ == "__main__":
    main()
