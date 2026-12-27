"""Scalable RBF Support Vector Regression model configuration."""

from sklearn.kernel_approximation import Nystroem
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVR


def build_model():
    """Construct an approximate RBF Support Vector Regression pipeline."""
    return Pipeline([
        ("scaler", StandardScaler()),
        ("kernel_approximation", Nystroem(
            kernel="rbf",
            n_components=300,
            random_state=42,
        )),
        ("regressor", LinearSVR(
            C=10.0,
            epsilon=0.1,
            max_iter=20000,
            random_state=42,
            dual="auto",
        )),
    ])