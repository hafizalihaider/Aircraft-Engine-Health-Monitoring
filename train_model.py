
import pandas as pd
import joblib
from pathlib import Path
import numpy as np
from sklearn.model_selection import GroupShuffleSplit
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from src.rul_predictor import RULPredictor

columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1, 4)] + [f"sensor_{i}" for i in range(1, 22)]
setting_columns = columns[2:5]
sensor_columns = columns[5:]
feature_columns = ["cycle"] + setting_columns + sensor_columns
subsets = ["FD001", "FD002", "FD003", "FD004"]

dataset_dir = Path("dataset/CMAPSSData")
model_dir = Path("models")
model_dir.mkdir(exist_ok=True)


def load_dataset(fd):
    train_path = dataset_dir / f"train_{fd}.txt"
    test_path = dataset_dir / f"test_{fd}.txt"
    rul_path = dataset_dir / f"RUL_{fd}.txt"

    for path in [train_path, test_path, rul_path]:
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")

    train_df = pd.read_csv(train_path, sep=r"\s+", header=None, names=columns)
    test_df = pd.read_csv(test_path, sep=r"\s+", header=None, names=columns)
    rul_df = pd.read_csv(rul_path, sep=r"\s+", header=None)

    if train_df.empty or test_df.empty or rul_df.empty:
        raise ValueError(f"Empty dataset file detected in {fd}")

    if train_df.isna().any().any() or test_df.isna().any().any() or rul_df.isna().any().any():
        raise ValueError(f"Missing values detected in {fd}")

    if not np.isfinite(train_df.select_dtypes(include=np.number)).all().all():
        raise ValueError(f"Non-finite training values detected in {fd}")

    if not np.isfinite(test_df.select_dtypes(include=np.number)).all().all():
        raise ValueError(f"Non-finite test values detected in {fd}")

    if (train_df["cycle"] <= 0).any() or (test_df["cycle"] <= 0).any():
        raise ValueError(f"Invalid cycle values detected in {fd}")

    train_df["RUL"] = (train_df.groupby("unit_id")["cycle"].transform("max") - train_df["cycle"]).clip(upper=125)

    test_unit_ids = sorted(test_df["unit_id"].unique())

    if len(test_unit_ids) != len(rul_df):
        raise ValueError(f"Test engine and RUL count mismatch in {fd}")

    test_rul = dict(zip(test_unit_ids, rul_df.iloc[:, 0].astype(int)))

    if set(test_unit_ids) != set(test_rul):
        raise ValueError(f"Test RUL mapping mismatch in {fd}")

    if (rul_df.iloc[:, 0] < 0).any():
        raise ValueError(f"Negative test RUL detected in {fd}")

    return train_df, test_df, test_rul


def prepare_data(train_df):
    X = train_df[feature_columns]
    y = train_df["RUL"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, val_idx = next(splitter.split(X, y, groups=train_df["unit_id"]))

    X_train = X.iloc[train_idx]
    X_val = X.iloc[val_idx]
    y_train = y.iloc[train_idx]
    y_val = y.iloc[val_idx]

    train_engine_ids = set(train_df.iloc[train_idx]["unit_id"])
    val_engine_ids = set(train_df.iloc[val_idx]["unit_id"])

    if train_engine_ids & val_engine_ids:
        raise ValueError("Engine leakage detected between training and validation data")

    return X_train, X_val, y_train, y_val


def train_model(X_train, y_train):
    model = RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1)
    predictor = RULPredictor(model)
    predictor.train(X_train, y_train)
    return predictor


def evaluate_model(predictor, X, y):
    predictions = predictor.predict(X)
    mae = mean_absolute_error(y, predictions)
    rmse = root_mean_squared_error(y, predictions)
    return mae, rmse


if __name__ == "__main__":
    for fd in subsets:
        print(f"\nTraining {fd}...")

        train_df, test_df, test_rul = load_dataset(fd)
        X_train, X_val, y_train, y_val = prepare_data(train_df)

        # Train and evaluate on held-out training engines
        predictor = train_model(X_train, y_train)
        val_mae, val_rmse = evaluate_model(predictor, X_val, y_val)

        print(f"{fd} validation MAE: {val_mae:.2f}")
        print(f"{fd} validation RMSE: {val_rmse:.2f}")

        # Retrain using all available training engines
        X_full = train_df[feature_columns]
        y_full = train_df["RUL"]
        final_predictor = train_model(X_full, y_full)

        # Save and reload the final model
        model_path = model_dir / f"{fd}_capped125_random_forest.joblib"
        joblib.dump(final_predictor, model_path)
        loaded_predictor = joblib.load(model_path)

        # Verify saved model predictions
        original_predictions = final_predictor.predict(X_val)
        loaded_predictions = loaded_predictor.predict(X_val)

        if not np.allclose(original_predictions, loaded_predictions):
            raise ValueError(f"Saved model prediction mismatch in {fd}")

        print(f"{fd} model saved and verified: {model_path}")

        # Evaluate on the final observed cycle of each test engine
        test_last = test_df.sort_values(["unit_id", "cycle"]).groupby("unit_id").tail(1)
        test_last = test_last.sort_values("unit_id")

        X_test = test_last[feature_columns]
        y_test = test_last["unit_id"].map(test_rul)

        if y_test.isna().any():
            raise ValueError(f"Missing test RUL labels in {fd}")

        # Original NASA test RUL evaluation
        test_predictions = loaded_predictor.predict(X_test)
        test_mae = mean_absolute_error(y_test, test_predictions)
        test_rmse = root_mean_squared_error(y_test, test_predictions)

        # Evaluation against capped test RUL targets
        y_test_capped = y_test.clip(upper=125)
        capped_mae = mean_absolute_error(y_test_capped, test_predictions)
        capped_rmse = root_mean_squared_error(y_test_capped, test_predictions)

        print(f"{fd} official test MAE: {test_mae:.2f}")
        print(f"{fd} official test RMSE: {test_rmse:.2f}")
        print(f"{fd} capped test MAE: {capped_mae:.2f}")
        print(f"{fd} capped test RMSE: {capped_rmse:.2f}")
