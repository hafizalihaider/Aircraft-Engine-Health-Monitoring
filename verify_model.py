
"""
Verify candidate artifacts and approved production models.

Candidate artifacts:
    models/<algorithm_slug>/<subset>_<algorithm_slug>.joblib

Approved production artifacts:
    models/FD001_svr.joblib
    models/FD002_xgboost.joblib
    models/FD003_xgboost.joblib
    models/FD004_random_forest.joblib

Run:
    python verify_model.py

This script validates artifacts without training, modifying,
deleting, or automatically replacing model files.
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
    get_model_directory,
    model_slug,
)


# ============================================================
# CONFIGURATION
# ============================================================

EXPECTED_FEATURE_COUNT = len(FEATURE_COLUMNS)

SELECTED_FILENAME_PATTERN = re.compile(
    r"^(FD00[1-4])_([a-z0-9_]+)\.joblib$"
)

# Immutable production assignments. Experimental winners cannot change these.
PRODUCTION_MODEL_MAPPING = {
    "FD001": "svr",
    "FD002": "xgboost",
    "FD003": "xgboost",
    "FD004": "random_forest",
}


# ============================================================
# VALIDATE ONE MODEL ARTIFACT
# ============================================================

def validate_model_artifact(path, expected_model_name):
    """Validate artifact structure and expected algorithm identity."""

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
        raise ValueError("Predictor is not marked as trained.")

    feature_count = getattr(
        predictor,
        "_feature_count",
        None,
    )

    if feature_count != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Incorrect feature count. Expected "
            f"{EXPECTED_FEATURE_COUNT}, received {feature_count}."
        )

    if predictor.feature_names is None:
        raise ValueError("Predictor feature metadata is missing.")

    if list(predictor.feature_names) != FEATURE_COLUMNS:
        raise ValueError(
            "Feature names or feature ordering do not match."
        )

    identity = predictor.get_model_identity()

    if not isinstance(identity, dict):
        raise ValueError(
            "Model identity metadata is missing or invalid."
        )

    actual_name = identity.get("name")
    actual_slug = identity.get("slug")

    expected_slug = re.sub(
        r"[^a-z0-9]+",
        "_",
        expected_model_name.lower(),
    ).strip("_")

    if actual_name != expected_model_name:
        raise ValueError(
            f"Algorithm identity mismatch. Expected "
            f"'{expected_model_name}', received '{actual_name}'."
        )

    if actual_slug != expected_slug:
        raise ValueError(
            f"Algorithm slug mismatch. Expected "
            f"'{expected_slug}', received '{actual_slug}'."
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
    Discover candidate artifacts using the exact expected paths.

    Expected candidate filename:
        FD001_random_forest.joblib

    Expected candidate directory:
        models/random_forest/
    """

    artifacts = {}
    unexpected = []

    for model_name in registry:
        slug = model_slug(model_name)
        algorithm_directory = get_model_directory(model_name)

        artifacts[model_name] = {}

        if not algorithm_directory.is_dir():
            continue

        expected_paths = {
            subset: get_candidate_path(model_name, subset)
            for subset in EXPECTED_SUBSETS
        }

        expected_names = {
            path.name
            for path in expected_paths.values()
        }

        # Detect incorrectly named or obsolete model files.
        for path in algorithm_directory.glob("*.joblib"):
            if path.name not in expected_names:
                unexpected.append(path)

        # Register only exact expected paths.
        for subset, path in expected_paths.items():
            if path.is_file():
                artifacts[model_name][subset] = path

    return artifacts, unexpected


# ============================================================
# VERIFY CANDIDATE MODELS
# ============================================================

def verify_candidate_models(registry):
    """Verify every registered candidate for every subset."""

    print("\n" + "=" * 72)
    print("CANDIDATE MODEL VERIFICATION")
    print("=" * 72)

    artifacts, unexpected = discover_candidate_artifacts(
        registry
    )

    verified = 0
    failed = 0
    missing = 0

    for model_name in registry:
        slug = model_slug(model_name)

        print(
            f"\nAlgorithm: {model_name} ({slug})"
        )

        subset_artifacts = artifacts[model_name]

        for subset in EXPECTED_SUBSETS:
            path = subset_artifacts.get(subset)

            expected_filename = (
                f"{subset}_{slug}.joblib"
            )

            if path is None:
                missing += 1

                print(
                    f"  [MISSING] {expected_filename}"
                )

                continue

            try:
                validate_model_artifact(path, model_name)

                verified += 1

                print(
                    f"  [VERIFIED] {expected_filename}"
                )

            except Exception as exc:
                failed += 1

                print(
                    f"  [FAILED] {expected_filename}: "
                    f"{type(exc).__name__}: {exc}"
                )

    for path in unexpected:
        failed += 1

        print(
            f"\n[UNEXPECTED] {path.relative_to(MODEL_DIR)}"
        )

        print(
            "  Candidate filename must include both "
            "dataset ID and algorithm name."
        )

    return {
        "verified": verified,
        "failed": failed,
        "missing": missing,
        "unexpected": len(unexpected),
    }


# ============================================================
# DISCOVER SELECTED MODELS
# ============================================================

def discover_selected_artifacts():
    """
    Discover selected artifacts in the root models directory.

    Expected filename:
        FD001_random_forest.joblib

    Candidate files inside algorithm subdirectories are excluded.
    """

    selected = {
        subset: []
        for subset in EXPECTED_SUBSETS
    }
    unexpected = []

    for path in MODEL_DIR.glob("*.joblib"):
        match = SELECTED_FILENAME_PATTERN.fullmatch(
            path.name
        )

        if match is None:
            unexpected.append(path)
            continue

        subset, algorithm_slug = match.groups()

        selected[subset].append(
            (algorithm_slug, path)
        )

    return selected, unexpected


# ============================================================
# VERIFY SELECTED MODELS
# ============================================================

def verify_selected_models(registry):
    """Verify one selected algorithm-named model per subset."""

    print("\n" + "=" * 72)
    print("SELECTED MODEL VERIFICATION")
    print("=" * 72)

    selected, unexpected = discover_selected_artifacts()

    for path in unexpected:
        print(
            f"[UNEXPECTED] Root-level artifact: {path.name}"
        )

    registered_models = {
        model_slug(name): name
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

        expected_slug = PRODUCTION_MODEL_MAPPING[subset]

        # Validate every artifact, including duplicates.
        for algorithm_slug, path in matches:
            if algorithm_slug != expected_slug:
                failed += 1

                print(
                    f"[FAILED] {path.name}: Production mapping requires "
                    f"'{expected_slug}' for {subset}, received "
                    f"'{algorithm_slug}'."
                )

                continue

            if algorithm_slug not in registered_models:
                failed += 1

                print(
                    f"[FAILED] {path.name}: "
                    "Algorithm is not registered in train_model.py."
                )

                continue

            try:
                validate_model_artifact(
                    path,
                    registered_models[algorithm_slug],
                )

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
        "unexpected": len(unexpected),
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
        f"  Verified:   {candidate_results['verified']}"
    )
    print(
        f"  Failed:     {candidate_results['failed']}"
    )
    print(
        f"  Missing:    {candidate_results['missing']}"
    )
    print(
        f"  Unexpected: {candidate_results['unexpected']}"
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
    print(
        f"  Unexpected: {selected_results['unexpected']}"
    )

    expected_candidate_count = (
        len(registry) * len(EXPECTED_SUBSETS)
    )

    all_checks_passed = (
        candidate_results["failed"] == 0
        and candidate_results["missing"] == 0
        and candidate_results["unexpected"] == 0
        and selected_results["failed"] == 0
        and selected_results["missing"] == 0
        and selected_results["duplicate"] == 0
        and selected_results["unexpected"] == 0
        and candidate_results["verified"]
        == expected_candidate_count
        and selected_results["verified"]
        == len(EXPECTED_SUBSETS)
    )

    print("\n" + "-" * 72)

    if all_checks_passed:
        print(
            "[SUCCESS] All candidate and selected models verified."
        )

        print(
            f"Model directory: {MODEL_DIR}"
        )

        return True

    print(
        "[FAILURE] Model artifact verification is incomplete."
    )

    print(
        "Restore missing or invalid artifacts from approved production backups. Do not retrain or change production assignments automatically."
    )

    return False


if __name__ == "__main__":
    success = main()

    if not success:
        raise SystemExit(1)
