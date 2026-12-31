import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import LinearRegression

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.rul_predictor import RULPredictor


def test_feature_names_cannot_be_mutated_externally():
    predictor = RULPredictor(LinearRegression())

    X = pd.DataFrame({
        "sensor_1": [1.0, 2.0, 3.0],
        "sensor_2": [4.0, 5.0, 6.0],
    })
    y = [10.0, 20.0, 30.0]

    predictor.train(X, y)

    exposed_names = predictor.feature_names
    exposed_names[0] = "corrupted_feature"

    assert predictor.feature_names == ["sensor_1", "sensor_2"]

class FailingRetrainingModel:
    def __init__(self):
        self.fail = False
        self.value = 0

    def fit(self, X, y):
        self.value += 1
        if self.fail:
            raise RuntimeError("Simulated retraining failure")
        return self

    def predict(self, X):
        return np.full(len(X), self.value, dtype=float)


def test_failed_retraining_invalidates_predictor_state():
    model = FailingRetrainingModel()
    predictor = RULPredictor(model)

    X = pd.DataFrame({
        "sensor_1": [1.0, 2.0],
        "sensor_2": [3.0, 4.0],
    })
    y = [10.0, 20.0]

    predictor.train(X, y)

    model.fail = True

    with pytest.raises(RuntimeError, match="Simulated retraining failure"):
        predictor.train(X, y)

    assert predictor.feature_names is None

    with pytest.raises(RuntimeError, match="trained"):
        predictor.predict(X)


def test_model_identity_is_normalized_and_persisted():
    predictor = RULPredictor(LinearRegression())

    predictor.set_model_identity("  Random Forest  ")

    assert predictor.model_name == "Random Forest"
    assert predictor.model_slug == "random_forest"
    assert predictor.get_model_identity() == {
        "name": "Random Forest",
        "slug": "random_forest",
    }


def test_model_identity_update_replaces_previous_identity():
    predictor = RULPredictor(LinearRegression())

    predictor.set_model_identity("SVR")
    predictor.set_model_identity("XGBoost")

    assert predictor.get_model_identity() == {
        "name": "XGBoost",
        "slug": "xgboost",
    }


def test_invalid_model_identity_does_not_overwrite_existing_identity():
    predictor = RULPredictor(LinearRegression())
    predictor.set_model_identity("Random Forest")

    with pytest.raises(ValueError):
        predictor.set_model_identity(" !!! ")

    assert predictor.get_model_identity() == {
        "name": "Random Forest",
        "slug": "random_forest",
    }

class MatrixOutputModel:
    def fit(self, X, y):
        return self

    def predict(self, X):
        return np.ones((len(X) // 2, 2), dtype=float)


def test_predict_rejects_multidimensional_model_output():
    predictor = RULPredictor(MatrixOutputModel())
    X = pd.DataFrame({
        "sensor_1": [1.0, 2.0, 3.0, 4.0],
        "sensor_2": [5.0, 6.0, 7.0, 8.0],
    })

    predictor.train(X, [10.0, 20.0, 30.0, 40.0])

    with pytest.raises(ValueError, match="invalid predictions"):
        predictor.predict(X)

if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
