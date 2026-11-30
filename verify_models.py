
import joblib
import pandas as pd
import numpy as np
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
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


def verify_model(subset):
    model_path = MODEL_DIR / f"{subset}_capped125_random_forest.joblib"
    test_path = DATASET_DIR / f"test_{subset}.txt"

    if not model_path.is_file():
        raise FileNotFoundError(f"Model not found: {model_path}")

    if not test_path.is_file():
        raise FileNotFoundError(f"Test dataset not found: {test_path}")

    predictor = joblib.load(model_path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError("Saved object is not an RULPredictor instance")

    model = predictor.model

    if not isinstance(model, RandomForestRegressor):
        raise TypeError("Expected a RandomForestRegressor")

    if not predictor._is_trained:
        raise RuntimeError("RULPredictor training state is incorrect")

    if predictor._feature_count != len(feature_columns):
        raise ValueError("RULPredictor feature count is incorrect")

    if predictor.feature_names != feature_columns:
        raise ValueError("Saved feature names or feature order do not match")

    if not hasattr(model, "n_features_in_"):
        raise AttributeError("Model does not contain trained feature count")

    if model.n_features_in_ != len(feature_columns):
        raise ValueError("Random Forest feature count is incorrect")

    if not hasattr(model, "feature_names_in_"):
        raise AttributeError("Random Forest does not contain trained feature names")

    if list(model.feature_names_in_) != feature_columns:
        raise ValueError("Random Forest feature names or order do not match")

    test_df = pd.read_csv(test_path, sep=r"\s+", header=None, names=columns)

    if test_df.empty:
        raise ValueError("Test dataset is empty")

    engine_id = int(test_df["unit_id"].iloc[0])
    engine_data = test_df[test_df["unit_id"] == engine_id].sort_values("cycle")

    X_test = engine_data[feature_columns].tail(1)
    prediction = predictor.predict(X_test)

    if len(prediction) != 1 or not np.isfinite(prediction[0]):
        raise ValueError("Test prediction is invalid")

    print(
        f"{subset}: PASS | 25 feature names and order verified | "
        f"Engine: {engine_id} | Predicted RUL: {prediction[0]:.2f}"
    )


if __name__ == "__main__":
    try:
        for subset in subsets:
            verify_model(subset)

        print("\nAll four saved models passed verification.")

    except Exception as error:
        print(f"\nVERIFICATION FAILED: {error}")
        raise
