
import joblib
import numpy as np
import pandas as pd

from pathlib import Path
from sklearn.base import is_regressor
from sklearn.utils.validation import check_is_fitted

from src.rul_predictor import RULPredictor


PROJECT_DIR = Path(__file__).resolve().parent
DATASET_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

feature_columns = columns[1:]
subsets = ["FD001", "FD002", "FD003", "FD004"]

MODEL_FAMILIES = [
    "linear_regression",
    "random_forest",
    "xgboost",
    "svr",
]


def find_model_artifacts(subset):
    artifacts = []

    for family in MODEL_FAMILIES:
        path = (
            MODEL_DIR
            / family
            / f"{subset}_capped125_{family}.joblib"
        )

        if path.is_file():
            artifacts.append(path)

    if not artifacts:
        for family in ("random_forest", "linear_regression"):
            path = MODEL_DIR / f"{subset}_capped125_{family}.joblib"

            if path.is_file():
                artifacts.append(path)

    return artifacts


def verify_model(subset, model_path):
    test_path = DATASET_DIR / f"test_{subset}.txt"

    if not test_path.is_file():
        raise FileNotFoundError(f"Test dataset not found: {test_path}")

    predictor = joblib.load(model_path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(f"Invalid predictor format: {model_path}")

    model = predictor.model

    if not is_regressor(model):
        raise TypeError(f"Model is not a recognized regressor: {model_path}")

    if not predictor._is_trained:
        raise RuntimeError("RULPredictor is not trained")

    if predictor._feature_count != len(feature_columns):
        raise ValueError("Incorrect predictor feature count")

    if predictor.feature_names != feature_columns:
        raise ValueError("Predictor feature names or order do not match")

    check_is_fitted(model)

    if not hasattr(model, "n_features_in_"):
        raise AttributeError("Model does not expose trained feature count")

    if model.n_features_in_ != len(feature_columns):
        raise ValueError("Incorrect model feature count")

    model_feature_names = getattr(model, "feature_names_in_", None)

    if model_feature_names is not None:
        if list(model_feature_names) != feature_columns:
            raise ValueError("Model feature names or order do not match")

    test_df = pd.read_csv(
        test_path,
        sep=r"\s+",
        header=None,
        names=columns,
    )

    if test_df.empty:
        raise ValueError("Test dataset is empty")

    engine_id = int(test_df["unit_id"].iloc[0])

    engine_data = (
        test_df[test_df["unit_id"] == engine_id]
        .sort_values("cycle")
    )

    X_test = engine_data[feature_columns].tail(1)
    prediction = predictor.predict(X_test)

    if len(prediction) != 1 or not np.isfinite(prediction[0]):
        raise ValueError("Invalid test prediction")

    print(
        f"{subset} | {model_path.parent.name} | PASS | "
        f"25 features verified | Engine {engine_id} | "
        f"Predicted RUL: {prediction[0]:.2f}"
    )


if __name__ == "__main__":
    verified = 0

    for subset in subsets:
        artifacts = find_model_artifacts(subset)

        if len(artifacts) != 1:
            raise RuntimeError(
                f"Expected exactly one active model for {subset}. "
                f"Found: {[str(path) for path in artifacts]}"
            )

        verify_model(subset, artifacts[0])
        verified += 1

    print(f"\nSUCCESS: {verified} active model artifacts verified.")