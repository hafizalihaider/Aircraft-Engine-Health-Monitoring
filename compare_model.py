"""
Compare tuned candidate models and select one model per CMAPSS subset.

Candidates are evaluated on a deterministic engine-disjoint validation set.
The winning candidate's tuned hyperparameters are then used to refit that
algorithm on the complete training subset.

Run:
    python compare_model.py
"""

import hashlib
import json
import re
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
)

from sklearn.model_selection import GroupShuffleSplit

from src.rul_predictor import RULPredictor

from train_model import (
    EXPECTED_SUBSETS,
    FEATURE_COLUMNS,
    MAX_RUL,
    MODEL_DIR,
    RANDOM_STATE,
    VALIDATION_SIZE,
    discover_datasets,
    discover_models,
    get_candidate_path,
    model_slug,
    save_predictor,
)


# ============================================================
# CONFIGURATION
# ============================================================

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

SELECTED_FILENAME_PATTERN = re.compile(
    r"^(FD00[1-4])_([a-z0-9_]+)\.joblib$"
)


# ============================================================
# LOAD AND VALIDATE DATASET
# ============================================================

def load_subset_dataframe(subset, dataset_path):
    """Load one CMAPSS training subset and calculate capped RUL."""

    dataframe = pd.read_csv(
        dataset_path,
        sep=r"\s+",
        header=None,
        names=COLUMNS,
        dtype=float,
    )

    if dataframe.empty:
        raise ValueError(
            f"{subset} training dataset is empty."
        )

    if not np.isfinite(
        dataframe.to_numpy(dtype=float)
    ).all():
        raise ValueError(
            f"{subset} contains missing or non-finite values."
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

    return dataframe


# ============================================================
# CREATE ENGINE-DISJOINT VALIDATION SPLIT
# ============================================================

def create_validation_split(dataframe):
    """
    Recreate the deterministic holdout split used during candidate tuning.
    """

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
# LOAD AND VALIDATE CANDIDATE
# ============================================================

def load_candidate_model(path):
    """
    Load a candidate and validate its identity, features,
    and hyperparameter-tuning metadata.
    """

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Candidate model not found: {path}"
        )

    if path.stat().st_size == 0:
        raise ValueError(
            f"Candidate model is empty: {path}"
        )

    predictor = joblib.load(path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            f"Expected RULPredictor, received "
            f"{type(predictor).__name__}."
        )

    if getattr(predictor, "_is_trained", False) is not True:
        raise ValueError(
            "Candidate predictor is not trained."
        )

    if predictor._feature_count != len(FEATURE_COLUMNS):
        raise ValueError(
            "Candidate model has an incorrect feature count."
        )

    if predictor.feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Candidate model feature names or ordering are incorrect."
        )

    identity = predictor.get_model_identity()

    if not isinstance(identity, dict):
        raise ValueError(
            f"Model identity metadata missing or invalid: {path}"
        )

    model_name = identity.get("name")
    algorithm_slug = identity.get("slug")

    if (
        not isinstance(model_name, str)
        or not model_name.strip()
        or not isinstance(algorithm_slug, str)
        or not algorithm_slug.strip()
        or algorithm_slug != model_slug(model_name)
    ):
        raise ValueError(
            f"Invalid model identity metadata: {path}"
        )

    tuning = getattr(
        predictor,
        "_tuning_metadata",
        None,
    )

    if not isinstance(tuning, dict):
        raise ValueError(
            f"Candidate lacks tuning metadata and must be retrained: {path}"
        )

    best_params = tuning.get("best_params")

    if not isinstance(best_params, dict):
        raise ValueError(
            f"Candidate has invalid best_params metadata: {path}"
        )

    best_cv_mae = tuning.get("best_cv_mae")

    if (
        not isinstance(best_cv_mae, (int, float))
        or not np.isfinite(best_cv_mae)
    ):
        raise ValueError(
            f"Candidate has invalid CV score metadata: {path}"
        )

    cv_folds = tuning.get("cv_folds")

    if (
        not isinstance(cv_folds, int)
        or cv_folds < 2
    ):
        raise ValueError(
            f"Candidate has invalid CV fold metadata: {path}"
        )

    if tuning.get("method") != "GridSearchCV":
        raise ValueError(
            f"Unsupported tuning method in candidate: {path}"
        )

    if tuning.get("cv") != "GroupKFold":
        raise ValueError(
            f"Candidate was not tuned using GroupKFold: {path}"
        )

    return predictor


# ============================================================
# EVALUATE ONE CANDIDATE
# ============================================================

def evaluate_candidate(
    model_name,
    subset,
    X_validation,
    y_validation,
    validation_groups,
):
    """
    Evaluate one candidate and retain its tuned parameter metadata.

    Selection metrics:
        Primary: macro engine MAE
        Secondary: macro engine RMSE
    """

    candidate_path = get_candidate_path(
        model_name,
        subset,
    )

    predictor = load_candidate_model(
        candidate_path
    )

    identity = predictor.get_model_identity()
    expected_slug = model_slug(model_name)

    if (
        identity["name"] != model_name
        or identity["slug"] != expected_slug
    ):
        raise ValueError(
            f"Candidate identity mismatch for {candidate_path}. "
            f"Expected '{model_name}' ({expected_slug}), "
            f"received '{identity['name']}' "
            f"({identity['slug']})."
        )

    predictions = np.asarray(
        predictor.predict(X_validation),
        dtype=float,
    ).reshape(-1)

    if predictions.shape != (len(y_validation),):
        raise ValueError(
            "Candidate returned an incorrect number of predictions."
        )

    if not np.isfinite(predictions).all():
        raise ValueError(
            "Candidate returned non-finite predictions."
        )

    evaluation = pd.DataFrame({
        "actual": np.asarray(
            y_validation,
            dtype=float,
        ),
        "predicted": predictions,
        "unit_id": np.asarray(
            validation_groups
        ),
    })

    evaluation["absolute_error"] = (
        evaluation["actual"] - evaluation["predicted"]
    ).abs()

    evaluation["squared_error"] = (
        evaluation["actual"] - evaluation["predicted"]
    ) ** 2

    per_engine = evaluation.groupby("unit_id").agg(
        mae=("absolute_error", "mean"),
        mse=("squared_error", "mean"),
    )

    per_engine["rmse"] = np.sqrt(
        per_engine["mse"]
    )

    # Each validation engine contributes equally.
    macro_mae = float(
        per_engine["mae"].mean()
    )

    macro_rmse = float(
        per_engine["rmse"].mean()
    )

    # Pooled metrics are retained for supplementary reporting.
    pooled_mae = float(
        mean_absolute_error(
            y_validation,
            predictions,
        )
    )

    pooled_rmse = float(
        np.sqrt(
            mean_squared_error(
                y_validation,
                predictions,
            )
        )
    )

    tuning = predictor._tuning_metadata

    return {
        "model_name": model_name,
        "slug": expected_slug,
        "mae": macro_mae,
        "rmse": macro_rmse,
        "pooled_mae": pooled_mae,
        "pooled_rmse": pooled_rmse,
        "engine_count": int(len(per_engine)),
        "candidate_path": str(candidate_path),
        "best_params": tuning["best_params"],
        "best_cv_mae": float(tuning["best_cv_mae"]),
        "cv_folds": int(tuning["cv_folds"]),
    }


# ============================================================
# SELECT THE BEST MODEL
# ============================================================

def select_best_model(results):
    """
    Select by lowest macro engine MAE.

    RMSE and algorithm name provide deterministic tie-breaking.
    """

    if not results:
        raise RuntimeError(
            "No candidate models were successfully evaluated."
        )

    return min(
        results,
        key=lambda result: (
            result["mae"],
            result["rmse"],
            result["slug"],
        ),
    )


# ============================================================
# SELECTED MODEL PATH
# ============================================================

def get_selected_model_path(subset, algorithm_slug):
    """Return the root-level selected model path."""

    return MODEL_DIR / (
        f"{subset}_{algorithm_slug}.joblib"
    )


# ============================================================
# REMOVE OBSOLETE SELECTED MODELS
# ============================================================

def remove_obsolete_selections(subset, selected_path):
    """
    Remove other selected artifacts for this subset.

    Called only after the newly selected artifact has been
    saved and successfully reloaded.
    """

    for path in MODEL_DIR.glob(
        f"{subset}_*.joblib"
    ):

        if path == selected_path:
            continue

        if SELECTED_FILENAME_PATTERN.fullmatch(
            path.name
        ):
            path.unlink()

            print(
                f"[REMOVED OBSOLETE SELECTION] {path.name}"
            )


# ============================================================
# REFIT AND SAVE SELECTED MODEL
# ============================================================

def train_and_save_selected_model(
    model_name,
    subset,
    dataframe,
    best_params,
    best_cv_mae,
    cv_folds,
):
    """
    Refit the winning algorithm with its tuned parameters
    on the complete training subset.
    """

    registry = discover_models()

    if model_name not in registry:
        raise KeyError(
            f"Selected algorithm is no longer registered: {model_name}"
        )

    if not isinstance(best_params, dict):
        raise TypeError(
            "Winning candidate's best_params must be a dictionary."
        )

    if (
        not isinstance(best_cv_mae, (int, float))
        or not np.isfinite(best_cv_mae)
    ):
        raise ValueError(
            "Winning candidate's CV MAE is invalid."
        )

    if (
        not isinstance(cv_folds, int)
        or cv_folds < 2
    ):
        raise ValueError(
            "Winning candidate's CV fold count is invalid."
        )

    # Create a fresh estimator from the registered factory.
    estimator = registry[model_name]()

    # Apply the exact hyperparameters selected during tuning.
    try:
        estimator.set_params(
            **best_params
        )

    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Could not apply tuned parameters for {model_name}: "
            f"{best_params}"
        ) from exc

    X = dataframe[FEATURE_COLUMNS]
    y = dataframe["RUL"]

    predictor = RULPredictor(
        estimator
    )

    predictor.set_model_identity(
        model_name
    )

    # Refit on every available training engine and row.
    predictor.train(
        X,
        y,
    )

    predictor._tuning_metadata = {
        "method": "GridSearchCV",
        "cv": "GroupKFold",
        "cv_folds": int(cv_folds),
        "scoring": "negative_mean_absolute_error",
        "best_cv_mae": float(best_cv_mae),
        "best_params": best_params,
        "refit_training_rows": int(len(X)),
        "refit_training_engines": int(
            dataframe["unit_id"].nunique()
        ),
        "refit_scope": "complete_training_subset",
    }

    algorithm_slug = model_slug(
        model_name
    )

    selected_path = get_selected_model_path(
        subset,
        algorithm_slug,
    )

    save_predictor(
        predictor,
        selected_path,
    )

    # Reload and validate the newly saved artifact.
    reloaded = load_candidate_model(
        selected_path
    )

    # Confirm that the selected artifact retained the exact parameters.
    saved_params = reloaded._tuning_metadata["best_params"]

    if saved_params != best_params:
        raise RuntimeError(
            "Selected artifact does not contain the winning "
            "candidate's tuned parameters."
        )

    # Confirm that the artifact can produce valid predictions.
    sample_predictions = np.asarray(
        reloaded.predict(
            X.iloc[:2]
        ),
        dtype=float,
    ).reshape(-1)

    if len(sample_predictions) != min(2, len(X)):
        raise ValueError(
            "Selected model failed its post-save prediction check."
        )

    if not np.isfinite(sample_predictions).all():
        raise ValueError(
            "Selected model produced non-finite post-save predictions."
        )

    # Remove obsolete selections only after successful validation.
    remove_obsolete_selections(
        subset,
        selected_path,
    )

    return selected_path


# ============================================================
# SAVE COMPARISON REPORT
# ============================================================

def save_comparison_report(
    subset,
    results,
    winner,
    dataframe,
    X_train,
    X_validation,
    dataset_path,
):
    """Save metrics, selected parameters, and validation provenance."""

    report_directory = (
        MODEL_DIR / "comparison_reports"
    )

    report_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    train_engines = sorted(
        dataframe.loc[
            X_train.index,
            "unit_id",
        ]
        .astype(int)
        .unique()
        .tolist()
    )

    validation_engines = sorted(
        dataframe.loc[
            X_validation.index,
            "unit_id",
        ]
        .astype(int)
        .unique()
        .tolist()
    )

    overlap = (
        set(train_engines)
        & set(validation_engines)
    )

    if overlap:
        raise RuntimeError(
            f"Engine leakage detected: {sorted(overlap)}"
        )

    dataset_hash = hashlib.sha256(
        Path(dataset_path).read_bytes()
    ).hexdigest()

    report = {
        "dataset": subset,

        "dataset_sha256": dataset_hash,

        "methodology": {
            "candidate_tuning": "GridSearchCV",
            "tuning_cv": "GroupKFold",
            "tuning_objective": "negative_mean_absolute_error",
            "selection_splitter": "GroupShuffleSplit",
            "random_state": RANDOM_STATE,
            "validation_size": VALIDATION_SIZE,
            "target": "RUL",
            "max_rul": MAX_RUL,
            "selection_metric": "macro_engine_mae",
            "tie_breaking": [
                "macro_engine_rmse",
                "model_slug",
            ],
            "features": FEATURE_COLUMNS,
            "training_engine_count": len(train_engines),
            "validation_engine_count": len(validation_engines),
            "training_engines": train_engines,
            "validation_engines": validation_engines,
            "engine_overlap": [],
        },

        "selected_model": winner["model_name"],

        "selected_slug": winner["slug"],

        "selected_best_params": winner["best_params"],

        "selected_best_cv_mae": winner["best_cv_mae"],

        "candidate_count": len(results),

        "candidates": [
            {
                "model_name": result["model_name"],
                "model_slug": result["slug"],
                "macro_mae": result["mae"],
                "macro_rmse": result["rmse"],
                "pooled_mae": result["pooled_mae"],
                "pooled_rmse": result["pooled_rmse"],
                "engine_count": result["engine_count"],
                "best_params": result["best_params"],
                "best_cv_mae": result["best_cv_mae"],
                "cv_folds": result["cv_folds"],
            }
            for result in results
        ],
    }

    destination = (
        report_directory
        / f"{subset}_comparison.json"
    )

    temporary = destination.with_suffix(".tmp")

    try:
        with temporary.open(
            "w",
            encoding="utf-8",
        ) as file:

            json.dump(
                report,
                file,
                indent=4,
                allow_nan=False,
            )

        temporary.replace(
            destination
        )

    finally:
        if temporary.exists():
            temporary.unlink()

    print(
        f"[REPORT SAVED] {destination}"
    )

    return destination


# ============================================================
# COMPARE ALL MODELS FOR ONE SUBSET
# ============================================================

def compare_subset(
    subset,
    dataset_path,
    registry,
):
    """Evaluate every tuned candidate, select a winner, and refit it."""

    print("\n" + "=" * 76)
    print(f"MODEL COMPARISON: {subset}")
    print("=" * 76)

    dataframe = load_subset_dataframe(
        subset,
        dataset_path,
    )

    (
        X_train,
        X_validation,
        y_train,
        y_validation,
    ) = create_validation_split(
        dataframe
    )

    print(
        f"Training records:   {len(X_train)}"
    )

    print(
        f"Validation records: {len(X_validation)}"
    )

    print(
        f"Training engines:   "
        f"{dataframe.loc[X_train.index, 'unit_id'].nunique()}"
    )

    print(
        f"Validation engines: "
        f"{dataframe.loc[X_validation.index, 'unit_id'].nunique()}"
    )

    validation_groups = dataframe.loc[
        X_validation.index,
        "unit_id",
    ]

    results = []
    evaluation_failures = []

    for model_name in registry:

        started = time.perf_counter()

        try:
            result = evaluate_candidate(
                model_name,
                subset,
                X_validation,
                y_validation,
                validation_groups,
            )

            results.append(result)

            elapsed = (
                time.perf_counter() - started
            )

            print(
                f"[EVALUATED] {model_name:<22} "
                f"Macro MAE: {result['mae']:.4f} | "
                f"Macro RMSE: {result['rmse']:.4f} | "
                f"CV MAE: {result['best_cv_mae']:.4f} | "
                f"{elapsed:.2f}s"
            )

        except Exception as exc:
            evaluation_failures.append(
                (model_name, exc)
            )

            print(
                f"[FAILED] {model_name}: "
                f"{type(exc).__name__}: {exc}"
            )

    if evaluation_failures:

        details = "\n".join(
            f"{name}: {type(exc).__name__}: {exc}"
            for name, exc in evaluation_failures
        )

        raise RuntimeError(
            f"Candidate evaluation incomplete for {subset}. "
            "Selection is prohibited.\n"
            + details
        )

    if len(results) != len(registry):
        raise RuntimeError(
            f"Expected {len(registry)} evaluated candidates, "
            f"received {len(results)}."
        )

    winner = select_best_model(
        results
    )

    report_path = save_comparison_report(
        subset,
        results,
        winner,
        dataframe,
        X_train,
        X_validation,
        dataset_path,
    )

    print("\nSelected candidate:")

    print(
        f"  Algorithm: {winner['model_name']}"
    )

    print(
        f"  Validation macro MAE: {winner['mae']:.4f}"
    )

    print(
        f"  Validation macro RMSE: {winner['rmse']:.4f}"
    )

    print(
        f"  Best grouped-CV MAE: {winner['best_cv_mae']:.4f}"
    )

    print(
        f"  Tuned parameters: {winner['best_params']}"
    )

    selected_path = train_and_save_selected_model(
        winner["model_name"],
        subset,
        dataframe,
        winner["best_params"],
        winner["best_cv_mae"],
        winner["cv_folds"],
    )

    print("\nFinal selected model:")

    print(
        f"  {selected_path}"
    )

    return {
        "subset": subset,
        "model_name": winner["model_name"],
        "slug": winner["slug"],
        "mae": winner["mae"],
        "rmse": winner["rmse"],
        "best_params": winner["best_params"],
        "best_cv_mae": winner["best_cv_mae"],
        "selected_path": selected_path,
        "evaluated_candidates": len(results),
        "comparison_report": report_path,
    }


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 76)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("TUNED MODEL COMPARISON AND SELECTION")
    print("=" * 76)

    MODEL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    registry = discover_models()

    if not registry:
        raise RuntimeError(
            "No registered models were discovered."
        )

    slugs = [
        model_slug(name)
        for name in registry
    ]

    if len(slugs) != len(set(slugs)):
        raise ValueError(
            "Duplicate model filename detected in model registry."
        )

    datasets = discover_datasets()

    missing_subsets = (
        set(EXPECTED_SUBSETS)
        - set(datasets)
    )

    if missing_subsets:
        raise FileNotFoundError(
            "Missing required datasets: "
            + ", ".join(sorted(missing_subsets))
        )

    print("\nRegistered algorithms:")

    for name in registry:
        print(
            f"  - {name} ({model_slug(name)})"
        )

    print(
        "\nStarting independent subset comparisons..."
    )

    summary = {}
    failed_subsets = []

    for subset in EXPECTED_SUBSETS:

        started = time.perf_counter()

        try:
            result = compare_subset(
                subset,
                datasets[subset],
                registry,
            )

            summary[subset] = result

            elapsed = (
                time.perf_counter() - started
            )

            print(
                f"\n[COMPLETED] {subset} "
                f"({elapsed:.2f}s)"
            )

        except Exception as exc:
            failed_subsets.append(
                subset
            )

            print(
                f"\n[SUBSET FAILED] {subset}: "
                f"{type(exc).__name__}: {exc}"
            )

    # ========================================================
    # FINAL REPORT
    # ========================================================

    print("\n")
    print("=" * 76)
    print("FINAL MODEL SELECTION REPORT")
    print("=" * 76)

    if summary:

        print(
            f"\n{'SUBSET':<10}"
            f"{'SELECTED MODEL':<24}"
            f"{'MAE':>12}"
            f"{'RMSE':>12}"
        )

        print("-" * 58)

        for subset in EXPECTED_SUBSETS:

            result = summary.get(subset)

            if result is None:
                print(
                    f"{subset:<10}FAILED"
                )
                continue

            print(
                f"{subset:<10}"
                f"{result['model_name']:<24}"
                f"{result['mae']:>12.4f}"
                f"{result['rmse']:>12.4f}"
            )

    print(
        "\nSelected artifact directory:"
    )

    print(
        MODEL_DIR
    )

    print(
        f"\nSuccessful subsets: "
        f"{len(summary)}/{len(EXPECTED_SUBSETS)}"
    )

    if failed_subsets:
        print(
            "Failed subsets: "
            + ", ".join(failed_subsets)
        )

    if len(summary) != len(EXPECTED_SUBSETS):
        raise RuntimeError(
            "Model selection did not complete for every required subset."
        )

    print(
        "\n[SUCCESS] Selected models saved for all four subsets."
    )


if __name__ == "__main__":
    main()