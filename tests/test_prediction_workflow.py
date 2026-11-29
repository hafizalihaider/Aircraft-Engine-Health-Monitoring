
import joblib
import numpy as np
from pathlib import Path
from train_model import load_dataset, feature_columns, subsets
from src.rul_predictor import RULPredictor
from src.maintenance_manager import MaintenanceManager

model_dir = Path("models")
manager = MaintenanceManager()

for fd in subsets:
    model_path = model_dir / f"{fd}_capped125_random_forest.joblib"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    predictor = joblib.load(model_path)

    if not isinstance(predictor, RULPredictor):
        raise TypeError(f"{fd}: Invalid predictor object")

    train_df, test_df, test_rul = load_dataset(fd)

    test_last = test_df.sort_values(["unit_id", "cycle"]).groupby("unit_id").tail(1)
    test_last = test_last.sort_values("unit_id")

    engine_id = int(test_last.iloc[0]["unit_id"])
    engine_data = test_last.iloc[[0]][feature_columns]

    prediction = predictor.predict(engine_data)
    predicted_rul = float(prediction[0])

    if not np.isfinite(predicted_rul) or not 0 <= predicted_rul <= 125:
        raise ValueError(f"{fd}: Invalid predicted RUL: {predicted_rul}")

    result = manager.get_recommendation(predicted_rul)

    if not isinstance(result, dict):
        raise TypeError(f"{fd}: Invalid recommendation result")

    if not {"status", "recommendation"}.issubset(result):
        raise ValueError(f"{fd}: Missing recommendation fields")

    print(f"{fd}: Engine {engine_id}")
    print(f"Predicted RUL: {predicted_rul:.2f} cycles")
    print(f"Status: {result['status']}")
    print(f"Recommendation: {result['recommendation']}")
    print("Prediction workflow: PASS\n")

print("All four prediction workflows passed.")
