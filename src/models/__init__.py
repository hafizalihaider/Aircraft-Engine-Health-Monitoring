"""Central registry for supported regression models."""

from src.models.linear_regression import build_model as build_linear_regression
from src.models.random_forest import build_model as build_random_forest
from src.models.xgboost_model import build_model as build_xgboost
from src.models.svr_model import build_model as build_svr


MODEL_BUILDERS = {
    "linear_regression": build_linear_regression,
    "random_forest": build_random_forest,
    "xgboost": build_xgboost,
    "svr": build_svr,
}


def create_model(model_name):
    """Create a fresh estimator using its registered model builder."""

    try:
        builder = MODEL_BUILDERS[model_name]
    except KeyError:
        raise ValueError(f"Unsupported model: {model_name}") from None

    return builder()