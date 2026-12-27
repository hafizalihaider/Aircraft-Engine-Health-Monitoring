
"""
Verify all saved RUL model artifacts.

Scans:
    models/*.joblib

Run:
    python verify_model.py
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.rul_predictor import RULPredictor


# ============================================================
# PATHS
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent
MODEL_DIR = PROJECT_DIR / "models"


# ============================================================
# VERIFY ONE MODEL
# ============================================================

def verify_artifact(path):
    """Load and validate one saved model artifact."""

    predictor = joblib.load(path)

    # Check artifact type.
    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            f"Expected RULPredictor, received "
            f"{type(predictor).__name__}"
        )

    # Check trained state.
    if not getattr(predictor, "_is_trained", False):
        raise ValueError(
            "Predictor is not marked as trained."
        )

    # Check feature count.
    feature_count = getattr(
        predictor,
        "_feature_count",
        None,
    )

    if (
        not isinstance(feature_count, (int, np.integer))
        or feature_count <= 0
    ):
        raise ValueError(
            "Artifact has an invalid feature count."
        )

    # Check feature names.
    feature_names = predictor.feature_names

    if feature_names is not None:

        if len(feature_names) != feature_count:
            raise ValueError(
                "Feature-name count does not match feature count."
            )

        if len(set(feature_names)) != len(feature_names):
            raise ValueError(
                "Duplicate feature names detected."
            )

        sample = pd.DataFrame(
            np.zeros(
                (1, feature_count),
                dtype=float,
            ),
            columns=feature_names,
        )

    else:

        sample = np.zeros(
            (1, feature_count),
            dtype=float,
        )

    # Test prediction.
    prediction = np.asarray(
        predictor.predict(sample),
        dtype=float,
    ).reshape(-1)

    if prediction.shape != (1,):
        raise ValueError(
            f"Expected one prediction, received "
            f"shape {prediction.shape}."
        )

    if not np.isfinite(prediction).all():
        raise ValueError(
            "Model produced a non-finite prediction."
        )

    return float(prediction[0])


# ============================================================
# VERIFY ALL ARTIFACTS
# ============================================================

def main():

    if not MODEL_DIR.is_dir():
        raise FileNotFoundError(
            f"Model directory not found: {MODEL_DIR}"
        )

    artifacts = sorted(
        MODEL_DIR.glob("*.joblib")
    )

    if not artifacts:
        print(
            f"No .joblib artifacts found in {MODEL_DIR}"
        )
        raise SystemExit(1)

    passed = []
    failed = []

    print("=" * 72)
    print("AIRCRAFT ENGINE HEALTH MONITORING")
    print("MODEL ARTIFACT VERIFICATION")
    print("=" * 72)

    print(f"\nModel directory: {MODEL_DIR}")
    print(f"Artifacts found: {len(artifacts)}\n")

    for path in artifacts:

        try:

            prediction = verify_artifact(path)

            passed.append(path.name)

            print(
                f"[PASS] {path.name}"
            )

            print(
                f"       Sample prediction: {prediction:.4f}"
            )

        except Exception as exc:

            failed.append(
                (
                    path.name,
                    f"{type(exc).__name__}: {exc}",
                )
            )

            print(
                f"[FAIL] {path.name}"
            )

            print(
                f"       {type(exc).__name__}: {exc}"
            )

    # ========================================================
    # SUMMARY
    # ========================================================

    print("\n" + "=" * 72)
    print("VERIFICATION SUMMARY")
    print("=" * 72)

    print(f"Total artifacts: {len(artifacts)}")
    print(f"Passed:          {len(passed)}")
    print(f"Failed:          {len(failed)}")

    if failed:

        print("\nFAILED ARTIFACTS")

        for filename, error in failed:
            print(f"- {filename}: {error}")

        raise SystemExit(1)

    print("\nAll model artifacts passed verification.")


if __name__ == "__main__":
    main()
