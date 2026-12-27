
"""
Verify all trained candidate models and selected final models.

Candidate artifacts:
    models/linear_regression/FD001.joblib
    models/random_forest/FD001.joblib
    models/svr/FD001.joblib
    models/xgboost/FD001.joblib

Selected artifacts:
    models/FD001_random_forest.joblib
    models/FD002_xgboost.joblib
    ...

Run:
    python verify_model.py

This script does not train, modify, or delete model artifacts.
"""

import re
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.rul_predictor import RULPredictor

from train_model import (
    EXPECTED_SUBSETS,
    FEATURE_COLUMNS,
    MODEL_DIR,
    discover_models,
    get_candidate_path,
    model_slug,
)


# ============================================================
# CONFIGURATION
# ============================================================

EXPECTED_FEATURE_COUNT = len(FEATURE_COLUMNS)

SELECTED_FILENAME_PATTERN = re.compile(
    r"^(FD00[1-4])_([a-z0-9_]+)\.joblib$"
)


# ============================================================
# VALIDATE ONE MODEL ARTIFACT
# ============================================================

def validate_model_artifact(path):
    """Deserialize and structurally validate one predictor."""

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(
            f"Model artifact not found: {path}"
        )

    if path.stat().st_size == 0:
        raise ValueError(
            f"Model artifact is empty: {path}"
        )

    predictor = joblib.load(path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            f"Expected RULPredictor, received "
            f"{type(predictor).__name__}."
        )

    if getattr(predictor, "_is_trained", False) is not True:
        raise ValueError(
            "Predictor is not marked as trained."
        )

    if predictor._feature_count != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Incorrect feature count. Expected "
            f"{EXPECTED_FEATURE_COUNT}, received "
            f"{predictor._feature_count}."
        )

    if predictor.feature_names != FEATURE_COLUMNS:
        raise ValueError(
            "Feature names or feature ordering do not match."
        )

    sample = pd.DataFrame(
        np.zeros(
            (2, EXPECTED_FEATURE_COUNT),
            dtype=float,
        ),
        columns=FEATURE_COLUMNS,
    )

    predictions = np.asarray(
        predictor.predict(sample),
        dtype=float,
    ).reshape(-1)

    if predictions.shape != (2,):
        raise ValueError(
            "Model returned an incorrect number of predictions."
        )

    if not np.isfinite(predictions).all():
        raise ValueError(
            "Model returned non-finite predictions."
        )

    return predictor


# ============================================================
# DISCOVER CANDIDATE ARTIFACTS
# ============================================================

def discover_candidate_artifacts(registry):
    """
    Discover candidates only inside registered algorithm folders.

    Root-level selected artifacts are not included.
    """

    artifacts = {}

    for model_name in registry:
        slug = model_slug(model_name)
        algorithm_directory = MODEL_DIR / slug

        if not algorithm_directory.is_dir():
            artifacts[model_name] = {}

            continue

        subset_artifacts = {}

        for path in algorithm_directory.glob("*.joblib"):
            if path.stem not in EXPECTED_SUBSETS:
                raise ValueError(
                    f"Unexpected candidate artifact name: {path}"
                )

            subset_artifacts[path.stem] = path

        artifacts[model_name] = subset_artifacts

    return artifacts


# ============================================================
# VERIFY CANDIDATE MODELS
# ============================================================

def verify_candidate_models(registry):
    """Verify every registered candidate for every subset."""

    print("\n" + "=" * 72)
    print("CANDIDATE MODEL VERIFICATION")
    print("=" * 72)

    artifacts = discover_candidate_artifacts(
        registry
    )

    verified = 0
    failed = 0
    missing = 0

    for model_name in registry:
        print(f"\nAlgorithm: {model_name}")

        subset_artifacts = artifacts[model_name]

        for subset in EXPECTED_SUBSETS:
            path = subset_artifacts.get(subset)

            if path is None:
                missing += 1

                print(
                    f"  [MISSING] {subset}"
                )

                continue

            try:
                validate_model_artifact(path)

                verified += 1

                print(
                    f"  [VERIFIED] {subset}.joblib"
                )

            except Exception as exc:
                failed += 1

                print(
                    f"  [FAILED] {path}: "
                    f"{type(exc).__name__}: {exc}"
                )

    return {
        "verified": verified,
        "failed": failed,
        "missing": missing,
    }


# ============================================================
# DISCOVER SELECTED MODELS
# ============================================================

def discover_selected_artifacts():
    """
    Discover selected artifacts in the root models directory.

    Expected filename:
        FD001_random_forest.joblib
    """

    selected = {
        subset: []
        for subset in EXPECTED_SUBSETS
    }

    for path in MODEL_DIR.glob("*.joblib"):
        match = SELECTED_FILENAME_PATTERN.fullmatch(
            path.name
        )

        if match is None:
            raise ValueError(
                f"Unexpected root-level model artifact: "
                f"{path.name}. Selected models must use "
                "FD00x_algorithm_name.joblib naming."
            )

        subset, algorithm_slug = match.groups()

        selected[subset].append(
            (algorithm_slug, path)
        )

    return selected


# ============================================================
# VERIFY SELECTED MODELS
# ============================================================

def verify_selected_models(registry):
    """Verify one selected algorithm-named model per subset."""

    print("\n" + "=" * 72)
    print("SELECTED MODEL VERIFICATION")
    print("=" * 72)

    selected = discover_selected_artifacts()

    registered_slugs = {
        model_slug(name)
        for name in registry
    }

    verified = 0
    failed = 0
    missing = 0
    duplicate = 0

    for subset in EXPECTED_SUBSETS:
        matches = selected[subset]

        if not matches:
            missing += 1

            print(
                f"[MISSING] No selected model for {subset}"
            )

            continue

        if len(matches) > 1:
            duplicate += 1

            filenames = ", ".join(
                path.name
                for _, path in matches
            )

            print(
                f"[DUPLICATE] {subset}: {filenames}"
            )

            continue

        algorithm_slug, path = matches[0]

        if algorithm_slug not in registered_slugs:
            failed += 1

            print(
                f"[FAILED] {path.name}: "
                "Algorithm is not registered in train_model.py."
            )

            continue

        try:
            validate_model_artifact(path)

            verified += 1

            print(
                f"[VERIFIED] {subset} | "
                f"{algorithm_slug} | {path.name}"
            )

        except Exception as exc:
            failed += 1

            print(
                f"[FAILED] {path.name}: "
                f"{type(exc).__name__}: {exc}"
            )

    return {
        "verified": verified,
        "failed": failed,
        "missing": missing,
        "duplicate": duplicate,
    }


# ============================================================
# MAIN VERIFICATION
# ============================================================

def main():
    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("MODEL ARTIFACT VERIFICATION")
    print("=" * 72)

    if not MODEL_DIR.is_dir():
        raise FileNotFoundError(
            f"Model directory not found: {MODEL_DIR}"
        )

    registry = discover_models()

    if not registry:
        raise RuntimeError(
            "No registered models were discovered."
        )

    print("\nRegistered algorithms:")

    for name in registry:
        print(
            f"  - {name} ({model_slug(name)})"
        )

    candidate_results = verify_candidate_models(
        registry
    )

    selected_results = verify_selected_models(
        registry
    )

    print("\n" + "=" * 72)
    print("VERIFICATION SUMMARY")
    print("=" * 72)

    print("\nCandidate models:")
    print(
        f"  Verified: {candidate_results['verified']}"
    )
    print(
        f"  Failed:   {candidate_results['failed']}"
    )
    print(
        f"  Missing:  {candidate_results['missing']}"
    )

    print("\nSelected models:")
    print(
        f"  Verified:  {selected_results['verified']}"
    )
    print(
        f"  Failed:    {selected_results['failed']}"
    )
    print(
        f"  Missing:   {selected_results['missing']}"
    )
    print(
        f"  Duplicate: {selected_results['duplicate']}"
    )

    all_checks_passed = (
        candidate_results["failed"] == 0
        and candidate_results["missing"] == 0
        and selected_results["failed"] == 0
        and selected_results["missing"] == 0
        and selected_results["duplicate"] == 0
        and candidate_results["verified"]
        == len(registry) * len(EXPECTED_SUBSETS)
        and selected_results["verified"]
        == len(EXPECTED_SUBSETS)
    )

    print("\n" + "-" * 72)

    if all_checks_passed:
        print("[SUCCESS] All candidate and selected models verified.")
        print(f"Model directory: {MODEL_DIR}")
        return True

    print("[FAILURE] Model artifact verification is incomplete.")
    print("Run train_model.py and compare_model.py as required.")
    return False


if __name__ == "__main__":
    success = main()

    if not success:
        raise SystemExit(1)
