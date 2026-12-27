"""Linear Regression model configuration."""

from sklearn.linear_model import LinearRegression


def build_model():
    """Construct an untrained Linear Regression estimator."""
    return LinearRegression()