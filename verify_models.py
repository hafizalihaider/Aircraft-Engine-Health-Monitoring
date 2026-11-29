import joblib
from pathlib import Path
from train_model import feature_columns, subsets


import joblib
from pathlib import Path
from train_model import feature_columns, subsets

model_dir = Path("models")

for fd in subsets:
    model_path = model_dir / f"{fd}_capped125_random_forest.joblib"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    predictor = joblib.load(model_path)
    model = predictor.model

    if model.n_features_in_ != len(feature_columns):
        raise ValueError(f"{fd}: Expected {len(feature_columns)} features, got {model.n_features_in_}")

    if list(model.feature_names_in_) != feature_columns:
        raise ValueError(f"{fd}: Feature names or order mismatch")

    print(f"{fd}: 25 features and feature order verified: PASS")

print("\nAll saved models passed verification.")
