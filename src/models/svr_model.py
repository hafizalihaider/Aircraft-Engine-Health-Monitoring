"""Support Vector Regression model configuration."""

from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVR


def build_model():
    """Construct an RBF Support Vector Regression pipeline."""
    return Pipeline([
        ("scaler", StandardScaler()),
        ("regressor", SVR(
            kernel="rbf",
            C=10.0,
            epsilon=0.1,
            gamma="scale",
        )),
    ])