"""
Verify every saved .joblib artifact directly inside models/.

Run:
    python verify_model.py
"""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from src.rul_predictor import RULPredictor


PROJECT_DIR = Path(__file__).resolve().parent
MODEL_DIR = PROJECT_DIR / "models"


def verify_artifact(path):
    predictor = joblib.load(path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(
            f"Expected RULPredictor, received {type(predictor).__name__}"
        )

    feature_count = getattr(predictor, "_feature_count", None)
    if not isinstance(feature_count, int) or feature_count <= 0:
        raise ValueError("Artifact has no valid trained feature count")

    feature_names = predictor.feature_names
    if feature_names is not None:
        if len(feature_names) != feature_count:
            raise ValueError("Stored feature names do not match feature count")
        sample = pd.DataFrame(
            np.zeros((1, feature_count), dtype=float),
            columns=feature_names,
        )
    else:
        sample = np.zeros((1, feature_count), dtype=float)

    prediction = np.asarray(predictor.predict(sample), dtype=float).reshape(-1)

    if prediction.shape != (1,):
        raise ValueError(f"Expected one prediction, received shape {prediction.shape}")
    if not np.isfinite(prediction).all():
        raise ValueError("Model produced a non-finite sample prediction")

    return float(prediction[0])


def main():
    if not MODEL_DIR.is_dir():
        raise FileNotFoundError(f"Model directory not found: {MODEL_DIR}")

    artifacts = sorted(MODEL_DIR.glob("*.joblib"))
    if not artifacts:
        print(f"No .joblib model files found in {MODEL_DIR}")
        raise SystemExit(1)

    passed = []
    failed = []

    print("=" * 72)
    print("VERIFY SAVED MODEL ARTIFACTS")
    print("=" * 72)

    for path in artifacts:
        try:
            sample_prediction = verify_artifact(path)
            passed.append(path.name)
            print(f"[PASS] {path.name} | sample prediction: {sample_prediction:.4f}")
        except Exception as exc:
            failed.append((path.name, f"{type(exc).__name__}: {exc}"))
            print(f"[FAIL] {path.name} | {type(exc).__name__}: {exc}")

    print("\nVERIFICATION SUMMARY")
    print(f"Passed: {len(passed)}")
    print(f"Failed: {len(failed)}")
    print(f"Total:  {len(artifacts)}")

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
