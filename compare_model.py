
"""
Compare trained candidate models and select the best model
independently for each CMAPSS dataset.

Workflow:
    1. Load candidate artifacts from models/.
    2. Evaluate candidates on engine-disjoint validation data.
    3. Select the lowest-MAE candidate.
    4. Use RMSE as the tie-breaker.
    5. Retrain the winner using all training engines.
    6. Save the final selected model.

Final artifacts:
    models/FD001_best.joblib
    models/FD002_best.joblib
    models/FD003_best.joblib
    models/FD004_best.joblib

Run:
    python compare_model.py
"""

import time
from pathlib import Path

import joblib
import numpy as np

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
)

from src.rul_predictor import RULPredictor

from train_model import (
    FEATURE_COLUMNS,
    MODEL_DIR,
    discover_datasets,
    discover_models,
    load_training_data,
    model_slug,
    save_predictor,
    split_training_data,
)


# ============================================================
# MODEL EVALUATION
# ============================================================

def evaluate_model(predictor, X_validation, y_validation):
    """Calculate validation MAE and RMSE."""

    predictions = np.asarray(
        predictor.predict(X_validation),
        dtype=float,
    ).reshape(-1)

    actual = np.asarray(
        y_validation,
        dtype=float,
    ).reshape(-1)

    if predictions.shape != actual.shape:
        raise ValueError(
            "Prediction and target lengths do not match."
        )

    if not np.isfinite(predictions).all():
        raise ValueError(
            "Model generated non-finite predictions."
        )

    if not np.isfinite(actual).all():
        raise ValueError(
            "Validation targets contain non-finite values."
        )

    mae = float(
        mean_absolute_error(
            actual,
            predictions,
        )
    )

    rmse = float(
        np.sqrt(
            mean_squared_error(
                actual,
                predictions,
            )
        )
    )

    return mae, rmse


# ============================================================
# CANDIDATE VALIDATION
# ============================================================

def load_candidate(candidate_path):
    """Load and validate a candidate model artifact."""

    if not candidate_path.is_file():
        raise FileNotFoundError(
            f"Candidate artifact not found: "
            f"{candidate_path.name}"
        )

    predictor = joblib.load(candidate_path)

    if not isinstance(
        predictor,
        RULPredictor,
    ):
        raise TypeError(
            "Candidate artifact is not an RULPredictor."
        )

    if not getattr(
        predictor,
        "_is_trained",
        False,
    ):
        raise ValueError(
            "Candidate predictor is not trained."
        )

    if predictor.feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Candidate feature names do not match "
            "the expected CMAPSS feature order."
        )

    if predictor._feature_count != len(FEATURE_COLUMNS):
        raise ValueError(
            "Candidate feature count is incorrect."
        )

    return predictor


# ============================================================
# COMPARE MODELS FOR ONE DATASET
# ============================================================

def compare_subset(
    subset,
    dataset_path,
    registry,
):
    """Select and save the best model for one dataset."""

    print("\n" + "=" * 72)
    print(f"MODEL COMPARISON: {subset}")
    print("=" * 72)

    # Load this subset's training data.
    dataframe = load_training_data(
        dataset_path,
        subset,
    )

    # Recreate the deterministic engine-disjoint split.
    (
        X_train,
        X_validation,
        y_train,
        y_validation,
    ) = split_training_data(dataframe)

    results = {}

    # ========================================================
    # EVALUATE EVERY REGISTERED CANDIDATE
    # ========================================================

    for model_name in registry:

        candidate_path = MODEL_DIR / (
            f"{subset}__{model_slug(model_name)}.joblib"
        )

        started = time.perf_counter()

        try:
            predictor = load_candidate(
                candidate_path
            )

            mae, rmse = evaluate_model(
                predictor,
                X_validation,
                y_validation,
            )

            elapsed = (
                time.perf_counter() - started
            )

            results[model_name] = {
                "status": "success",
                "mae": mae,
                "rmse": rmse,
                "artifact": candidate_path.name,
                "seconds": round(elapsed, 3),
            }

            print(
                f"[SUCCESS] {model_name:24s} "
                f"MAE={mae:.5f} "
                f"RMSE={rmse:.5f} "
                f"Time={elapsed:.2f}s"
            )

        except Exception as exc:

            results[model_name] = {
                "status": "failed",
                "error": (
                    f"{type(exc).__name__}: {exc}"
                ),
            }

            print(
                f"[FAILED] {model_name}: "
                f"{type(exc).__name__}: {exc}"
            )

    # ========================================================
    # SELECT WINNER
    # ========================================================

    successful = {
        name: result
        for name, result in results.items()
        if result["status"] == "success"
    }

    if not successful:

        print(
            f"\n[NO WINNER] "
            f"No valid candidate exists for {subset}."
        )

        return None, results

    winner_name = min(
        successful,
        key=lambda name: (
            successful[name]["mae"],
            successful[name]["rmse"],
        ),
    )

    winner_result = successful[winner_name]

    print("\n" + "-" * 72)
    print(f"WINNER: {winner_name}")
    print(f"Validation MAE:  {winner_result['mae']:.5f}")
    print(f"Validation RMSE: {winner_result['rmse']:.5f}")
    print("-" * 72)

    # ========================================================
    # RETRAIN WINNER USING ALL TRAINING ENGINES
    # ========================================================

    print(
        f"\nRetraining {winner_name} "
        f"using all training engines..."
    )

    final_predictor = RULPredictor(
        registry[winner_name]()
    )

    final_predictor.train(
        dataframe[FEATURE_COLUMNS],
        dataframe["RUL"],
    )

    # ========================================================
    # SAVE FINAL SELECTED MODEL
    # ========================================================

    best_path = MODEL_DIR / (
        f"{subset}_best.joblib"
    )

    save_predictor(
        final_predictor,
        best_path,
    )

    # ========================================================
    # VERIFY FINAL SELECTED ARTIFACT
    # ========================================================

    reloaded = joblib.load(
        best_path
    )

    if not isinstance(
        reloaded,
        RULPredictor,
    ):
        raise TypeError(
            "Final selected artifact has an invalid type."
        )

    if not getattr(
        reloaded,
        "_is_trained",
        False,
    ):
        raise ValueError(
            "Final selected artifact is not trained."
        )

    if reloaded.feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Final selected artifact has incorrect feature names."
        )

    sample = dataframe[
        FEATURE_COLUMNS
    ].iloc[[0]]

    sample_prediction = np.asarray(
        reloaded.predict(sample),
        dtype=float,
    ).reshape(-1)

    if sample_prediction.shape != (1,):
        raise ValueError(
            "Final model failed its sample prediction check."
        )

    if not np.isfinite(
        sample_prediction
    ).all():
        raise ValueError(
            "Final model produced a non-finite prediction."
        )

    print("\n[SELECTED MODEL SAVED]")
    print(f"Dataset: {subset}")
    print(f"Algorithm: {winner_name}")
    print(f"Artifact: {best_path.name}")
    print(
        f"Sample prediction: "
        f"{sample_prediction[0]:.4f}"
    )

    return winner_name, results


# ============================================================
# COMPARE ALL DATASETS
# ============================================================

def main():

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    registry = discover_models()
    datasets = discover_datasets()

    if not registry:
        raise RuntimeError(
            "No models are registered."
        )

    if not datasets:
        raise RuntimeError(
            "No training datasets were discovered."
        )

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("MODEL COMPARISON AND SELECTION")
    print("=" * 72)

    print("\nSelection criteria:")
    print("  Primary metric: validation MAE")
    print("  Tie-breaker: validation RMSE")
    print("  Validation: engine-disjoint")
    print("  Final training: all available training engines")

    selected_models = {}

    for subset, dataset_path in datasets.items():

        try:

            winner, _results = compare_subset(
                subset,
                dataset_path,
                registry,
            )

            if winner is not None:
                selected_models[subset] = winner

        except Exception as exc:

            print(
                f"\n[DATASET FAILED] {subset}: "
                f"{type(exc).__name__}: {exc}"
            )

    # ========================================================
    # FINAL SELECTION REPORT
    # ========================================================

    print("\n" + "=" * 72)
    print("FINAL MODEL SELECTION REPORT")
    print("=" * 72)

    for subset in datasets:

        if subset in selected_models:

            print(
                f"[SELECTED] {subset}: "
                f"{selected_models[subset]} "
                f"-> {subset}_best.joblib"
            )

        else:

            print(
                f"[NOT SELECTED] {subset}: "
                f"No valid winner."
            )

    print("\nSelected models:", len(selected_models))
    print("Available datasets:", len(datasets))

    print(
        f"\nFinal model directory: {MODEL_DIR}"
    )

    if not selected_models:

        raise SystemExit(
            "No best model was selected."
        )

    if len(selected_models) != len(datasets):

        raise SystemExit(
            "Some datasets did not receive a selected model. "
            "Review the errors before using the application."
        )

    print(
        "\nModel selection completed successfully."
    )


if __name__ == "__main__":
    main()
