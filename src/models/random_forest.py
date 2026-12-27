"""Random Forest Regression model configuration."""

from sklearn.ensemble import RandomForestRegressor


def build_model():
    """Construct an untrained Random Forest estimator."""
    return RandomForestRegressor(
        n_estimators=100,
        random_state=42,
        n_jobs=-1,
    )