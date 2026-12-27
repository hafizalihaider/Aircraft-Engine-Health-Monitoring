"""Shared verification utilities for trained C-MAPSS models."""

import joblib
import numpy as np

from sklearn.base import is_regressor
from sklearn.utils.validation import check_is_fitted

from src.rul_predictor import RULPredictor
from train_models.common import MODEL_DIR, SUBSETS, load_dataset


EXPECTED_FEATURE_COUNT = 25


def verify_model(family, fd):
    artifact = (
        MODEL_DIR
        / family
        / f"{fd}_capped125_{family}.joblib"
    )

    if not artifact.is_file():
        raise FileNotFoundError(f"Model artifact not found: {artifact}")

    predictor = joblib.load(artifact)

    if not isinstance(predictor, RULPredictor):
        raise TypeError("Artifact is not a valid RULPredictor.")

    model = predictor.model

    if not is_regressor(model):
        raise TypeError("Loaded estimator is not a regression model.")

    check_is_fitted(model)

    feature_names = predictor.feature_names

    if not feature_names or len(feature_names) != EXPECTED_FEATURE_COUNT:
        raise ValueError(
            f"Expected {EXPECTED_FEATURE_COUNT} features; "
            f"found {len(feature_names) if feature_names else 0}."
        )

    if getattr(model, "n_features_in_", None) != EXPECTED_FEATURE_COUNT:
        raise ValueError("Estimator feature count does not match 25.")

    train_df, test_df, test_rul = load_dataset(fd)

    if test_df.empty:
        raise ValueError(f"{fd} test dataset is empty.")

    # Select the final available cycle of the first test engine.
    engine_id = test_df["unit_id"].iloc[0]
    engine_data = test_df[test_df["unit_id"] == engine_id]
    sample = engine_data.loc[
        engine_data["cycle"].idxmax(), feature_names
    ]

    prediction = np.asarray(
        predictor.predict(sample.to_frame().T)
    ).reshape(-1)

    if prediction.size != 1 or not np.isfinite(prediction[0]):
        raise ValueError("Prediction is missing or non-finite.")

    return {
        "family": family,
        "subset": fd,
        "features": len(feature_names),
        "engine": int(engine_id),
        "prediction": float(prediction[0]),
        "artifact": str(artifact),
    }


def verify_family(family):
    print(f"\nVERIFYING {family.upper()}")
    print("=" * 60)

    failures = []

    for fd in SUBSETS:
        try:
            result = verify_model(family, fd)

            print(
                f"{fd} | PASS | "
                f"{result['features']} features | "
                f"Engine {result['engine']} | "
                f"Predicted RUL: {result['prediction']:.2f}"
            )

        except Exception as error:
            failures.append((fd, str(error)))
            print(f"{fd} | FAIL | {error}")

    print("\n" + "=" * 60)

    if failures:
        print(f"FAILED: {len(failures)} subset(s) need attention.")
        raise RuntimeError(
            f"{family} verification failed for: "
            + ", ".join(fd for fd, _ in failures)
        )

    print(f"SUCCESS: All {len(SUBSETS)} {family} artifacts verified.")