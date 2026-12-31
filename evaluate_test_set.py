
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

import main


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_DIR = Path(main.project_dir)
DATASET_DIR = Path(main.dataset_dir)
OUTPUT_DIR = PROJECT_DIR / "evaluation_reports"

MAX_RUL = float(main.MAX_RUL)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ============================================================
# FILE VALIDATION AND INTEGRITY
# ============================================================

def calculate_sha256(path):
    """Calculate a file's SHA-256 checksum."""

    digest = hashlib.sha256()

    with Path(path).open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    return digest.hexdigest()


def validate_file(path, description):
    """Validate that a required evaluation file exists."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"{description} not found: {path}"
        )

    if path.stat().st_size == 0:
        raise ValueError(
            f"{description} is empty: {path}"
        )

    return path


# ============================================================
# OFFICIAL TEST LABELS
# ============================================================

def load_official_rul_labels(subset, engine_ids):
    """
    Load official NASA CMAPSS RUL labels.

    Labels correspond to engines ordered by ascending unit_id.
    Each label represents remaining useful life after the
    engine's final observation in the test dataset.
    """

    path = validate_file(
        DATASET_DIR / f"RUL_{subset}.txt",
        f"{subset} official RUL labels",
    )

    labels = np.loadtxt(
        path,
        dtype=float,
        ndmin=1,
    )

    if labels.ndim != 1 or len(labels) == 0:
        raise ValueError(
            f"Invalid official RUL label structure: {path}"
        )

    if not np.isfinite(labels).all():
        raise ValueError(
            f"Official RUL labels contain non-finite values: {path}"
        )

    if (labels < 0).any():
        raise ValueError(
            f"Official RUL labels contain negative values: {path}"
        )

    if not np.equal(labels, np.floor(labels)).all():
        raise ValueError(
            f"Official RUL labels must be integers: {path}"
        )

    ordered_engine_ids = sorted(
        int(engine_id) for engine_id in engine_ids
    )

    if ordered_engine_ids != list(
        range(1, len(ordered_engine_ids) + 1)
    ):
        raise ValueError(
            f"{subset} test engine IDs are not the expected "
            "consecutive sequence starting at 1."
        )

    if len(labels) != len(ordered_engine_ids):
        raise ValueError(
            f"{subset} label count mismatch: "
            f"{len(labels)} labels for "
            f"{len(ordered_engine_ids)} engines."
        )

    return labels, path


# ============================================================
# FINAL OBSERVATION EXTRACTION
# ============================================================

def extract_final_engine_observations(dataframe, subset):
    """Extract exactly one final observation per test engine."""

    if dataframe.empty:
        raise ValueError(
            f"{subset} test dataset is empty."
        )

    required_columns = (
        ["unit_id", "cycle"] + main.feature_columns
    )

    missing_columns = [
        column
        for column in required_columns
        if column not in dataframe.columns
    ]

    if missing_columns:
        raise ValueError(
            f"{subset} dataset is missing columns: "
            f"{missing_columns}"
        )

    final_rows = (
        dataframe
        .sort_values(
            ["unit_id", "cycle"],
            ascending=True,
        )
        .groupby(
            "unit_id",
            sort=True,
            as_index=False,
        )
        .tail(1)
        .sort_values("unit_id")
        .reset_index(drop=True)
    )

    if final_rows["unit_id"].duplicated().any():
        raise ValueError(
            f"{subset} contains duplicate final engine observations."
        )

    if len(final_rows) != dataframe["unit_id"].nunique():
        raise ValueError(
            f"{subset} final observation extraction failed."
        )

    features = final_rows[
        main.feature_columns
    ].copy()

    if list(features.columns) != main.feature_columns:
        raise ValueError(
            "Feature order does not match the trained model."
        )

    if not np.isfinite(
        features.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            f"{subset} final observations contain invalid features."
        )

    return final_rows, features


# ============================================================
# METRICS
# ============================================================

def _validate_metric_arrays(actual, predicted):
    """Validate arrays shared by regression metrics."""

    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    if (
        actual.ndim != 1
        or predicted.ndim != 1
        or len(actual) != len(predicted)
        or len(actual) == 0
        or not np.isfinite(actual).all()
        or not np.isfinite(predicted).all()
    ):
        raise ValueError(
            "Invalid arrays supplied for metric calculation."
        )

    return actual, predicted


def calculate_metrics(actual, predicted):
    """Calculate standard regression evaluation metrics."""

    actual, predicted = _validate_metric_arrays(
        actual,
        predicted,
    )

    errors = predicted - actual
    absolute_errors = np.abs(errors)

    return {
        "sample_count": int(len(actual)),
        "mae": float(np.mean(absolute_errors)),
        "rmse": float(np.sqrt(np.mean(errors ** 2))),
        "median_absolute_error": float(
            np.median(absolute_errors)
        ),
        "max_absolute_error": float(
            np.max(absolute_errors)
        ),
    }


def calculate_nasa_score(actual, predicted):
    """
    Calculate the asymmetric NASA CMAPSS scoring function.

    Negative error: underprediction, denominator 13.
    Non-negative error: overprediction, denominator 10.

    Lower scores indicate better predictions.
    """

    actual, predicted = _validate_metric_arrays(
        actual,
        predicted,
    )

    errors = predicted - actual

    # Avoid evaluating both exponential branches through np.where.
    scores = np.empty_like(errors)

    underprediction = errors < 0
    overprediction = ~underprediction

    scores[underprediction] = (
        np.exp(-errors[underprediction] / 13.0) - 1.0
    )

    scores[overprediction] = (
        np.exp(errors[overprediction] / 10.0) - 1.0
    )

    if not np.isfinite(scores).all():
        raise ValueError(
            "NASA scoring produced non-finite values."
        )

    return {
        "sample_count": int(len(scores)),
        "total_score": float(np.sum(scores)),
        "mean_score": float(np.mean(scores)),
    }


# ============================================================
# SINGLE DATASET EVALUATION
# ============================================================

def evaluate_subset(subset):
    """Evaluate one frozen selected model on official test data."""

    logger.info(
        "Evaluating %s",
        subset,
    )

    # Load official test observations.
    dataframe = main.load_dataset(subset)

    final_rows, features = (
        extract_final_engine_observations(
            dataframe,
            subset,
        )
    )

    engine_ids = final_rows[
        "unit_id"
    ].astype(int).tolist()

    # Load official labels.
    official_labels, label_path = (
        load_official_rul_labels(
            subset,
            engine_ids,
        )
    )

    # Official labels represent RUL at the final observed cycle.
    final_cycles = final_rows[
        "cycle"
    ].to_numpy(dtype=float)

    actual_rul = official_labels.copy()

    # Strict loading: never recover or retrain during evaluation.
    predictor = main.load_selected_predictor_strict(subset)

    identity = predictor.get_model_identity()

    if (
        not identity
        or not identity.get("name")
        or not identity.get("slug")
    ):
        raise ValueError(
            f"{subset} selected model has invalid identity metadata."
        )

    model_path, algorithm_slug = (
        main.discover_selected_model(subset)
    )

    if identity["slug"] != algorithm_slug:
        raise ValueError(
            f"{subset} model identity does not match its filename."
        )

    # Batch prediction: one final observation per engine.
    raw_predictions = np.asarray(
        predictor.predict(features),
        dtype=float,
    ).reshape(-1)

    if len(raw_predictions) != len(engine_ids):
        raise ValueError(
            f"{subset} prediction count mismatch."
        )

    if not np.isfinite(raw_predictions).all():
        raise ValueError(
            f"{subset} model generated non-finite predictions."
        )

    # Match the production application's RUL post-processing.
    predictions = np.clip(
        raw_predictions,
        0.0,
        MAX_RUL,
    )

    # Standard regression metrics.
    metrics = calculate_metrics(
        actual_rul,
        predictions,
    )

    # Asymmetric NASA CMAPSS benchmark score.
    nasa_metrics = calculate_nasa_score(
        actual_rul,
        predictions,
    )

    # One record per engine.
    records = []

    for index, engine_id in enumerate(engine_ids):
        error = float(
            predictions[index] - actual_rul[index]
        )

        records.append({
            "dataset": subset,
            "engine_id": int(engine_id),
            "model_name": identity["name"],
            "model_slug": identity["slug"],
            "last_observed_cycle": int(
                final_cycles[index]
            ),
            "official_rul_label": int(
                official_labels[index]
            ),
            "actual_rul": float(
                actual_rul[index]
            ),
            "raw_predicted_rul": float(
                raw_predictions[index]
            ),
            "predicted_rul": float(
                predictions[index]
            ),
            "error": error,
            "absolute_error": abs(error),
        })

    result = {
        "dataset": subset,
        "model_name": identity["name"],
        "model_slug": identity["slug"],
        "model_artifact": model_path.name,
        "model_artifact_sha256": calculate_sha256(
            model_path
        ),
        "test_dataset": f"test_{subset}.txt",
        "test_dataset_sha256": calculate_sha256(
            DATASET_DIR / f"test_{subset}.txt"
        ),
        "official_rul_file": label_path.name,
        "official_rul_sha256": calculate_sha256(
            label_path
        ),
        "metrics": metrics,
        "nasa_score": nasa_metrics,
    }

    logger.info(
        "%s | %s | Engines: %d | MAE: %.4f | "
        "RMSE: %.4f | NASA Score: %.4f",
        subset,
        identity["name"],
        metrics["sample_count"],
        metrics["mae"],
        metrics["rmse"],
        nasa_metrics["total_score"],
    )

    return result, records


# ============================================================
# COMPLETE OFFICIAL TEST EVALUATION
# ============================================================

def evaluate_all():
    """Evaluate all four CMAPSS subsets."""

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    evaluation_timestamp = (
        datetime.now(timezone.utc).isoformat()
    )

    dataset_results = []
    all_records = []

    for subset in main.subsets:
        result, records = evaluate_subset(subset)

        dataset_results.append(result)
        all_records.extend(records)

    if not all_records:
        raise RuntimeError(
            "Official test evaluation produced no engine predictions."
        )

    # Overall micro metrics: every test engine has equal weight.
    actual_all = [
        record["actual_rul"]
        for record in all_records
    ]

    predicted_all = [
        record["predicted_rul"]
        for record in all_records
    ]

    overall_metrics = calculate_metrics(
        actual_all,
        predicted_all,
    )

    overall_nasa_metrics = calculate_nasa_score(
        actual_all,
        predicted_all,
    )

    # Macro metrics: each dataset receives equal weight.
    macro_metrics = {
        "dataset_count": len(dataset_results),
        "macro_mae": float(
            np.mean([
                result["metrics"]["mae"]
                for result in dataset_results
            ])
        ),
        "macro_rmse": float(
            np.mean([
                result["metrics"]["rmse"]
                for result in dataset_results
            ])
        ),
    }

    # Per-engine results.
    predictions_path = (
        OUTPUT_DIR / "official_test_predictions.csv"
    )

    pd.DataFrame(
        all_records
    ).to_csv(
        predictions_path,
        index=False,
    )

    # Evaluation summary.
    summary = {
        "evaluation_timestamp_utc": evaluation_timestamp,
        "evaluation_type": "Independent official CMAPSS test-set evaluation",
        "evaluation_method": {
            "engine_selection": "Final observed cycle per test engine",
            "actual_rul_formula": (
                "Official RUL label at the final observed test cycle"
            ),
            "actual_rul_capped": False,
            "predicted_rul_clipping": [
                0.0,
                MAX_RUL,
            ],
            "prediction_postprocessing": (
                "Predictions clipped to [0, MAX_RUL], matching main.predict_engine"
            ),
            "feature_columns": main.feature_columns,
            "feature_count": main.EXPECTED_FEATURE_COUNT,
            "test_data_used_for_training": False,
            "test_data_used_for_model_selection": False,
            "model_retraining_during_evaluation": False,
            "model_loading": "Strict selected-artifact loading; recovery disabled",
        },
        "overall_micro_metrics": overall_metrics,
        "overall_nasa_score": overall_nasa_metrics,
        "overall_macro_metrics": macro_metrics,
        "datasets": dataset_results,
        "predictions_csv": predictions_path.name,
    }

    summary_path = (
        OUTPUT_DIR / "official_test_metrics.json"
    )

    with summary_path.open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            summary,
            file,
            indent=4,
            allow_nan=False,
        )

    # ========================================================
    # FINAL CONSOLE REPORT
    # ========================================================

    print("\n" + "=" * 72)
    print("OFFICIAL CMAPSS TEST-SET EVALUATION")
    print("=" * 72)

    for result in dataset_results:
        metrics = result["metrics"]
        nasa = result["nasa_score"]

        print(
            f"\n{result['dataset']} | "
            f"{result['model_name']}"
        )

        print(
            f"Engines: {metrics['sample_count']}"
        )

        print(
            f"MAE: {metrics['mae']:.4f}"
        )

        print(
            f"RMSE: {metrics['rmse']:.4f}"
        )

        print(
            f"Median absolute error: "
            f"{metrics['median_absolute_error']:.4f}"
        )

        print(
            f"Maximum absolute error: "
            f"{metrics['max_absolute_error']:.4f}"
        )

        print(
            f"NASA Score: {nasa['total_score']:.4f}"
        )

        print(
            f"NASA Mean Score: {nasa['mean_score']:.4f}"
        )

    print("\n" + "-" * 72)
    print("OVERALL MICRO METRICS")
    print("-" * 72)

    print(
        f"Total engines: "
        f"{overall_metrics['sample_count']}"
    )

    print(
        f"MAE: {overall_metrics['mae']:.4f}"
    )

    print(
        f"RMSE: {overall_metrics['rmse']:.4f}"
    )

    print("\nOVERALL NASA CMAPSS SCORE")

    print(
        f"Total Score: "
        f"{overall_nasa_metrics['total_score']:.4f}"
    )

    print(
        f"Mean Score: "
        f"{overall_nasa_metrics['mean_score']:.4f}"
    )

    print("\nOVERALL MACRO METRICS")

    print(
        f"Macro MAE: {macro_metrics['macro_mae']:.4f}"
    )

    print(
        f"Macro RMSE: {macro_metrics['macro_rmse']:.4f}"
    )

    print("\nGenerated reports:")

    print(predictions_path)
    print(summary_path)

    print("=" * 72)

    return summary


if __name__ == "__main__":
    evaluate_all()
