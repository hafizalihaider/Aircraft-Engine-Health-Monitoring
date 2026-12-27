
"""Automatically compare registered and trained model families."""

import json
import time

from src.models import MODEL_BUILDERS, create_model
from src.rul_predictor import RULPredictor

from train_models.common import (
    MODEL_DIR,
    SUBSETS,
    load_dataset,
    prepare_data,
    evaluate_model,
)


def get_artifact_path(family, fd):
    filename = f"{fd}_capped125_{family}.joblib"

    family_path = MODEL_DIR / family / filename

    if family_path.is_file():
        return family_path

    # Backward compatibility with root-level artifacts.
    legacy_path = MODEL_DIR / filename

    if legacy_path.is_file():
        return legacy_path

    return None


def compare_models_for_subset(fd):
    train_df, _, _ = load_dataset(fd)
    X_train, X_val, y_train, y_val = prepare_data(train_df)

    results = {}

    for family in MODEL_BUILDERS:
        artifact_path = get_artifact_path(family, fd)

        if not artifact_path.is_file():
            print(f"\nSkipping {family}: trained artifact not found.")
            continue

        display_name = family.replace("_", " ").title()

        print(f"\nEvaluating {display_name}...")

        start_time = time.perf_counter()

        predictor = RULPredictor(create_model(family))
        predictor.train(X_train, y_train)

        scores = evaluate_model(predictor, X_val, y_val)
        elapsed = time.perf_counter() - start_time

        results[family] = {
            "mae": float(scores["mae"]),
            "rmse": float(scores["rmse"]),
            "training_time": float(elapsed),
        }

        print(
            f"{display_name} | "
            f"MAE: {scores['mae']:.4f} | "
            f"RMSE: {scores['rmse']:.4f} | "
            f"Time: {elapsed:.2f}s"
        )

    if not results:
        raise RuntimeError(
            f"No trained model artifacts available for {fd}."
        )

    winner = min(
        results,
        key=lambda family: (
            results[family]["mae"],
            results[family]["rmse"],
        ),
    )

    return results, winner


def main():
    print("\nAUTOMATIC C-MAPSS MODEL SELECTION")
    print("=" * 65)

    print("Registered model families:")
    for family in MODEL_BUILDERS:
        print(f"  - {family}")

    selection = {
        "selection_method": "Lowest validation MAE; RMSE breaks ties.",
        "datasets": {},
    }

    for fd in SUBSETS:
        print(f"\n{'=' * 65}")
        print(f"DATASET: {fd}")
        print("=" * 65)

        results, winner = compare_models_for_subset(fd)

        selection["datasets"][fd] = {
            "family": winner,
            "validation_mae": results[winner]["mae"],
            "validation_rmse": results[winner]["rmse"],
        }

        print(f"\nSelected model: {winner}")
        print(f"Validation MAE: {results[winner]['mae']:.4f}")
        print(f"Validation RMSE: {results[winner]['rmse']:.4f}")

    selection_path = MODEL_DIR / "model_selection.json"
    selection_path.parent.mkdir(parents=True, exist_ok=True)

    with selection_path.open("w", encoding="utf-8") as file:
        json.dump(selection, file, indent=4)

    print(f"\n{'=' * 65}")
    print("MODEL SELECTION SUMMARY")
    print("=" * 65)

    for fd, result in selection["datasets"].items():
        print(
            f"{fd}: {result['family']} | "
            f"MAE: {result['validation_mae']:.4f} | "
            f"RMSE: {result['validation_rmse']:.4f}"
        )

    print(f"\nSelection saved: {selection_path}")


if __name__ == "__main__":
    main()
