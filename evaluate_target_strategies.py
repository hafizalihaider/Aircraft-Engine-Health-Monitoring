
"""
Test-like CMAPSS RUL target-strategy experiment.

Compares capped and uncapped training targets using one
simulated truncated observation per validation engine.

Cutoff cycles are sampled deterministically from the observed
final-cycle distribution of the corresponding official test file.
Official test RUL labels are never read or used.

Only the currently selected production algorithms are tested.
Production model artifacts are never modified.
"""

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

import train_model
import main

from src.rul_predictor import RULPredictor


PROJECT_DIR = Path(__file__).resolve().parent
OUTPUT_DIR = (
    PROJECT_DIR
    / "evaluation_reports"
    / "pseudotest_target_strategy"
)

SEEDS = [42, 21, 7, 13, 99]

RESULTS_PATH = OUTPUT_DIR / "five_seed_validation_results.csv"
METADATA_PATH = OUTPUT_DIR / "five_seed_experiment_metadata.json"

MAX_RUL = float(train_model.MAX_RUL)
VALIDATION_SIZE = train_model.VALIDATION_SIZE

FEATURES = train_model.FEATURE_COLUMNS
SUBSETS = train_model.EXPECTED_SUBSETS
REGISTRY = train_model.discover_models()



def macro_engine_metrics(actual, predicted, engine_ids):
    """Calculate engine-level errors and retain individual results."""

    evaluation = pd.DataFrame({
        "actual": np.asarray(actual, dtype=float),
        "predicted": np.asarray(predicted, dtype=float),
        "engine_id": np.asarray(engine_ids, dtype=int),
    })

    evaluation["absolute_error"] = (
        evaluation["actual"] - evaluation["predicted"]
    ).abs()

    per_engine = evaluation.groupby("engine_id").agg(
        mae=("absolute_error", "mean"),
    )

    # Exactly one observation is evaluated per engine.
    # Therefore each engine's RMSE equals its MAE.
    macro_mae = float(per_engine["mae"].mean())

    return {
        "macro_mae": macro_mae,
        "macro_rmse": macro_mae,
        "per_engine": per_engine.reset_index(),
    }


def get_selected_production_algorithm(subset):
    """Read the selected algorithm identity from its production artifact."""

    predictor = main.load_predictor(subset)
    identity = predictor.get_model_identity()

    if not isinstance(identity, dict):
        raise RuntimeError(
            f"{subset}: invalid production model identity."
        )

    model_name = identity.get("name")

    if model_name not in REGISTRY:
        raise RuntimeError(
            f"{subset}: selected model {model_name!r} "
            "does not exist in the training registry."
        )

    return model_name, REGISTRY[model_name]


def prepare_split(subset, seed):
    """Create an engine-disjoint split and simulated test-like observations."""

    path = main.dataset_dir / f"train_{subset}.txt"

    dataframe = train_model.load_training_data(path, subset)

    maximum_cycles = (
        dataframe.groupby("unit_id")["cycle"]
        .transform("max")
    )

    raw_rul = maximum_cycles - dataframe["cycle"]
    capped_rul = raw_rul.clip(upper=MAX_RUL)

    X = dataframe[FEATURES]
    groups = dataframe["unit_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=VALIDATION_SIZE,
        random_state=seed,
    )

    train_indices, validation_indices = next(
        splitter.split(X, capped_rul, groups)
    )

    train_engines = set(
        groups.iloc[train_indices].astype(int)
    )

    validation_engines = sorted(
        groups.iloc[validation_indices].astype(int).unique()
    )

    if train_engines.intersection(validation_engines):
        raise RuntimeError(
            f"{subset}: engine leakage detected."
        )

    # Use only observable test-file cycle numbers.
    # Do not read official RUL labels.
    test_dataframe = main.load_dataset(subset)

    test_final_cycles = (
        test_dataframe.groupby("unit_id")["cycle"]
        .max()
        .sort_values()
        .to_numpy(dtype=int)
    )

    if len(test_final_cycles) == 0:
        raise RuntimeError(
            f"{subset}: no test final-cycle observations found."
        )

    if not validation_engines:
        raise RuntimeError(
            f"{subset}: validation split contains no engines."
        )

    if np.any(test_final_cycles < 1):
        raise RuntimeError(
            f"{subset}: invalid test final-cycle values."
        )

    # Deterministically map validation engines across the
    # empirical test final-cycle distribution.
    quantile_indices = np.rint(
        np.linspace(
            0,
            len(test_final_cycles) - 1,
            len(validation_engines),
        )
    ).astype(int)

    sampled_cutoffs = test_final_cycles[quantile_indices]

    validation_rows = []
    actual_values = []
    validation_ids = []
    cutoff_records = []

    for engine_id, sampled_cutoff in zip(
        validation_engines,
        sampled_cutoffs,
    ):
        engine_rows = dataframe[
            dataframe["unit_id"] == engine_id
        ]

        engine_max_cycle = int(
            engine_rows["cycle"].max()
        )

        if engine_max_cycle < 2:
            raise RuntimeError(
                f"{subset}, engine {engine_id}: "
                "at least two cycles are required."
            )

        # Keep the simulated observation before failure.
        cutoff = min(
            max(int(sampled_cutoff), 1),
            engine_max_cycle - 1,
        )

        matching_rows = engine_rows[
            engine_rows["cycle"] == cutoff
        ]

        if len(matching_rows) != 1:
            raise RuntimeError(
                f"{subset}, engine {engine_id}: "
                f"expected one row at cycle {cutoff}, "
                f"found {len(matching_rows)}."
            )

        validation_rows.append(
            matching_rows.iloc[0][FEATURES]
        )

        actual_values.append(
            float(engine_max_cycle - cutoff)
        )

        validation_ids.append(engine_id)

        cutoff_records.append({
            "engine_id": int(engine_id),
            "sampled_test_cutoff": int(sampled_cutoff),
            "actual_cutoff": int(cutoff),
            "simulated_actual_rul": int(
                engine_max_cycle - cutoff
            ),
        })

    X_pseudotest = pd.DataFrame(
        validation_rows,
        columns=FEATURES,
    )

    return {
        "X_train": X.iloc[train_indices],
        "capped_train": capped_rul.iloc[train_indices],
        "uncapped_train": raw_rul.iloc[train_indices],
        "X_validation": X_pseudotest,
        "actual_validation": np.asarray(
            actual_values,
            dtype=float,
        ),
        "validation_engines": np.asarray(validation_ids),
        "train_engine_ids": sorted(train_engines),
        "validation_engine_ids": validation_engines,
        "cutoff_records": cutoff_records,
    }


def run_experiment(
    subset,
    model_name,
    model_factory,
    split,
    strategy,
    seed,
):
    """Train one model and evaluate simulated truncated engines."""

    if strategy not in {"capped", "uncapped"}:
        raise ValueError(
            f"Unsupported target strategy: {strategy!r}"
        )

    target = (
        split["capped_train"]
        if strategy == "capped"
        else split["uncapped_train"]
    )

    predictor = RULPredictor(model_factory())
    predictor.set_model_identity(model_name)

    started = time.perf_counter()

    predictor.train(split["X_train"], target)

    raw_predictions = np.asarray(
        predictor.predict(split["X_validation"]),
        dtype=float,
    ).reshape(-1)

    elapsed = time.perf_counter() - started

    actual = split["actual_validation"]

    if raw_predictions.shape != actual.shape:
        raise ValueError("Prediction count mismatch.")

    if len(actual) == 0:
        raise ValueError("Validation set is empty.")

    if not np.isfinite(actual).all():
        raise ValueError("Non-finite validation targets detected.")

    if not np.isfinite(raw_predictions).all():
        raise ValueError("Non-finite predictions detected.")

    if len(split["validation_engines"]) != len(actual):
        raise ValueError("Validation engine ID count mismatch.")

    if len(np.unique(split["validation_engines"])) != len(actual):
        raise ValueError("Duplicate validation engine IDs detected.")

    clipped_predictions = np.clip(
        raw_predictions,
        0.0,
        MAX_RUL,
    )

    engine_errors = pd.DataFrame({
        "dataset": subset,
        "model_name": model_name,
        "strategy": strategy,
        "engine_id": split["validation_engines"],
        "actual_rul": actual,
        "raw_prediction": raw_predictions,
        "clipped_prediction": clipped_predictions,
    })

    engine_errors["absolute_error"] = np.abs(
        actual - clipped_predictions
    )

    engine_errors["signed_error"] = (
        clipped_predictions - actual
    )

    engine_errors.to_csv(
        OUTPUT_DIR / (
            f"{subset}_{strategy}_seed_{seed}_engine_errors.csv"
        ),
        index=False,
    )
    raw_metrics = macro_engine_metrics(
        actual,
        raw_predictions,
        split["validation_engines"],
    )

    clipped_metrics = macro_engine_metrics(
        actual,
        clipped_predictions,
        split["validation_engines"],
    )

    return {
        "dataset": subset,
        "model_name": model_name,
        "strategy": strategy,
        "training_records": len(split["X_train"]),
        "validation_engines": len(actual),
        "training_target_max": float(target.max()),
        "validation_actual_max": float(actual.max()),
        "raw_macro_mae": raw_metrics["macro_mae"],
        "raw_macro_rmse": raw_metrics["macro_rmse"],
        "clipped_macro_mae": clipped_metrics["macro_mae"],
        "clipped_macro_rmse": clipped_metrics["macro_rmse"],
        "predictions_above_125": int(
            (raw_predictions > MAX_RUL).sum()
        ),
        "predictions_below_0": int(
            (raw_predictions < 0).sum()
        ),
        "training_seconds": round(elapsed, 2),
        "status": "success",
        "seed": seed,
    }


def main_experiment():
    results = []

    metadata = {
        "experiment": "Five-seed test-like RUL target comparison",
        "seeds": SEEDS,
        "validation_size": VALIDATION_SIZE,
        "production_prediction_limits": [0.0, MAX_RUL],
        "official_test_rul_labels_used": False,
        "production_artifacts_modified": False,
        "target_strategies": ["capped", "uncapped"],
        "validation_observations_per_engine": 1,
        "macro_rmse_equals_macro_mae": True,
        "splits": {},
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    def save_progress():
        metadata["successful_runs"] = sum(
            item["status"] == "success"
            for item in results
        )
        metadata["failed_runs"] = sum(
            item["status"] == "failed"
            for item in results
        )

        pd.DataFrame(results).to_csv(
            RESULTS_PATH,
            index=False,
        )

        METADATA_PATH.write_text(
            json.dumps(metadata, indent=4, default=int),
            encoding="utf-8",
        )

    save_progress()

    for seed in SEEDS:
        print("\n" + "#" * 75)
        print(f"VALIDATION SEED: {seed}")
        print("#" * 75)

        for subset in SUBSETS:
            print("\n" + "=" * 70)
            print(f"{subset} | SEED {seed}")
            print("=" * 70)

            try:
                model_name, model_factory = (
                    get_selected_production_algorithm(subset)
                )
                split = prepare_split(subset, seed)

            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                print(f"[SETUP FAILED] {error}")

                for strategy in ("capped", "uncapped"):
                    results.append({
                        "dataset": subset,
                        "model_name": None,
                        "strategy": strategy,
                        "seed": seed,
                        "status": "failed",
                        "error": f"Setup failed: {error}",
                    })

                save_progress()
                continue

            split_key = f"{subset}_seed_{seed}"

            metadata["splits"][split_key] = {
                "model_name": model_name,
                "training_engine_ids": split["train_engine_ids"],
                "validation_engine_ids": split["validation_engine_ids"],
                "cutoff_records": split["cutoff_records"],
            }

            print(f"Production algorithm: {model_name}")
            print(
                f"Training engines: {len(split['train_engine_ids'])} | "
                f"Validation engines: {len(split['validation_engine_ids'])}"
            )

            for strategy in ("capped", "uncapped"):
                print(
                    f"\n[TRAINING] {subset} | {strategy} | seed {seed}"
                )

                try:
                    result = run_experiment(
                        subset,
                        model_name,
                        model_factory,
                        split,
                        strategy,
                        seed,
                    )

                    results.append(result)

                    print(
                        f"[SUCCESS] Clipped MAE: "
                        f"{result['clipped_macro_mae']:.4f} | "
                        f"Raw MAE: {result['raw_macro_mae']:.4f} | "
                        f"{result['training_seconds']:.2f}s"
                    )

                except Exception as exc:
                    result = {
                        "dataset": subset,
                        "model_name": model_name,
                        "strategy": strategy,
                        "seed": seed,
                        "status": "failed",
                        "error": f"{type(exc).__name__}: {exc}",
                    }

                    results.append(result)
                    print(f"[FAILED] {result['error']}")

                save_progress()

    save_progress()

    print("\n" + "=" * 75)
    print("FIVE-SEED SUMMARY")
    print("=" * 75)

    successful = [
        item for item in results
        if item["status"] == "success"
    ]

    if successful:
        report = pd.DataFrame(successful)

        paired = report.pivot_table(
            index=["dataset", "seed"],
            columns="strategy",
            values="clipped_macro_mae",
        ).reset_index()

        paired["improvement"] = (
            paired["capped"] - paired["uncapped"]
        )

        paired = paired.dropna(subset=["improvement"])

        print("\n=== PAIRED RESULTS: POSITIVE FAVORS UNCAPPED ===")
        print(paired.to_string(index=False))

        print("\n=== SUMMARY BY DATASET ===")

        summary = paired.groupby("dataset").agg(
            seeds_completed=("improvement", "count"),
            mean_improvement=("improvement", "mean"),
            median_improvement=("improvement", "median"),
            seeds_favoring_uncapped=(
                "improvement",
                lambda values: int((values > 0).sum()),
            ),
            seeds_favoring_capped=(
                "improvement",
                lambda values: int((values < 0).sum()),
            ),
        ).round(4)

        print(summary.to_string())

    print(f"\nSuccessful runs: {metadata['successful_runs']}")
    print(f"Failed runs: {metadata['failed_runs']}")
    print(f"Expected runs: {len(SEEDS) * len(SUBSETS) * 2}")
    print(f"Results: {RESULTS_PATH}")
    print(f"Metadata: {METADATA_PATH}")

if __name__ == "__main__":
    main_experiment()
