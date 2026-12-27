
import joblib
import numpy as np
import pandas as pd
import shutil
from pathlib import Path
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GroupShuffleSplit

from src.models import create_model
from src.rul_predictor import RULPredictor


PROJECT_DIR = Path(__file__).resolve().parent
DATASET_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

MODEL_DIR.mkdir(parents=True, exist_ok=True)

columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

setting_columns = columns[2:5]
sensor_columns = columns[5:]

feature_columns = ["cycle"] + setting_columns + sensor_columns

subsets = ["FD001", "FD002", "FD003", "FD004"]


MODEL_CONFIGS = {
    "Linear Regression": "linear_regression",
    "Random Forest": "random_forest",
    "XGBoost": "xgboost",
    "SVR": "svr",
}

def archive_competing_models(subset, selected_family):
    """Archive other family artifacts after the new winner passes evaluation."""

    archive_root = MODEL_DIR / "archive"

    for family in MODEL_CONFIGS.values():
        if family == selected_family:
            continue

        active_path = (
            MODEL_DIR / family
            / f"{subset}_capped125_{family}.joblib"
        )

        if not active_path.is_file():
            continue

        archive_dir = archive_root / family
        archive_dir.mkdir(parents=True, exist_ok=True)

        destination = archive_dir / active_path.name
        version = 1

        while destination.exists():
            destination = archive_dir / (
                f"{active_path.stem}_{version}{active_path.suffix}"
            )
            version += 1

        shutil.move(str(active_path), str(destination))

        print(f"Archived previous model: {destination}")

def create_models():
    return {
        name: create_model(model_key)
        for name, model_key in MODEL_CONFIGS.items()
    }


def load_dataset(fd):
    if fd not in subsets:
        raise ValueError(f"Unsupported C-MAPSS subset: {fd}")

    train_path = DATASET_DIR / f"train_{fd}.txt"
    test_path = DATASET_DIR / f"test_{fd}.txt"
    rul_path = DATASET_DIR / f"RUL_{fd}.txt"

    for path in (train_path, test_path, rul_path):
        if not path.is_file():
            raise FileNotFoundError(f"Dataset file not found: {path}")

    train_df = pd.read_csv(
        train_path, sep=r"\s+", header=None, names=columns
    )
    test_df = pd.read_csv(
        test_path, sep=r"\s+", header=None, names=columns
    )
    rul_df = pd.read_csv(
        rul_path, sep=r"\s+", header=None
    )

    if train_df.empty or test_df.empty or rul_df.empty:
        raise ValueError(f"Empty dataset file detected in {fd}")

    if rul_df.shape[1] != 1:
        raise ValueError(f"Unexpected RUL file format in {fd}")

    for name, df in (
        ("training", train_df),
        ("test", test_df),
        ("RUL", rul_df),
    ):
        if df.isna().any().any():
            raise ValueError(f"Missing values in {name} data for {fd}")

        numeric_data = df.select_dtypes(include=np.number)

        if not np.isfinite(numeric_data).all().all():
            raise ValueError(f"Non-finite values in {name} data for {fd}")

    for name, df in (
        ("training", train_df),
        ("test", test_df),
    ):
        if (df["unit_id"] <= 0).any() or (df["cycle"] <= 0).any():
            raise ValueError(
                f"Invalid engine ID or cycle in {name} data for {fd}"
            )

        if df.duplicated(["unit_id", "cycle"]).any():
            raise ValueError(
                f"Duplicate engine-cycle records in {name} data for {fd}"
            )

    if (rul_df.iloc[:, 0] < 0).any():
        raise ValueError(f"Negative test RUL detected in {fd}")

    train_df["RUL"] = (
        train_df.groupby("unit_id")["cycle"].transform("max")
        - train_df["cycle"]
    ).clip(upper=125)

    test_unit_ids = sorted(test_df["unit_id"].unique().tolist())
    expected_ids = list(range(1, len(test_unit_ids) + 1))

    if test_unit_ids != expected_ids:
        raise ValueError(f"Unexpected test engine IDs/order in {fd}")

    if len(test_unit_ids) != len(rul_df):
        raise ValueError(f"Test engine and RUL count mismatch in {fd}")

    rul_values = rul_df.iloc[:, 0].to_numpy(dtype=float)

    if not np.equal(rul_values, np.floor(rul_values)).all():
        raise ValueError(f"Non-integer reference RUL values detected in {fd}")

    test_rul = dict(zip(test_unit_ids, rul_values.astype(int)))

    return train_df, test_df, test_rul


def prepare_data(train_df):
    X = train_df[feature_columns]
    y = train_df["RUL"]
    groups = train_df["unit_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.2,
        random_state=42,
    )

    train_idx, val_idx = next(
        splitter.split(X, y, groups=groups)
    )

    X_train = X.iloc[train_idx]
    X_val = X.iloc[val_idx]

    y_train = y.iloc[train_idx]
    y_val = y.iloc[val_idx]

    train_engine_ids = set(groups.iloc[train_idx])
    val_engine_ids = set(groups.iloc[val_idx])

    if train_engine_ids & val_engine_ids:
        raise ValueError(
            "Engine leakage detected between training and validation data"
        )

    return X_train, X_val, y_train, y_val


def evaluate_model(predictor, X, y):
    predictions = np.asarray(predictor.predict(X)).reshape(-1)
    actual = np.asarray(y).reshape(-1)

    if len(predictions) != len(actual):
        raise ValueError("Prediction and target lengths do not match")

    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite predictions detected")

    if not np.isfinite(actual).all():
        raise ValueError("Non-finite target values detected")

    mae = mean_absolute_error(actual, predictions)
    rmse = root_mean_squared_error(actual, predictions)

    return mae, rmse


def compare_models(X_train, X_val, y_train, y_val):
    results = {}

    for name, model in create_models().items():
        predictor = RULPredictor(model)
        predictor.train(X_train, y_train)

        mae, rmse = evaluate_model(predictor, X_val, y_val)

        results[name] = {
            "mae": mae,
            "rmse": rmse,
        }

    best_model = min(
        results,
        key=lambda name: (
            results[name]["mae"],
            results[name]["rmse"],
        ),
    )

    return results, best_model


def train_final_model(model_name, X_train, y_train):
    if model_name not in MODEL_CONFIGS:
        raise ValueError(f"Unknown model: {model_name}")

    model = create_model(MODEL_CONFIGS[model_name])

    predictor = RULPredictor(model)
    predictor.train(X_train, y_train)

    return predictor


def evaluate_test_set(predictor, test_df, test_rul):
    test_last = (
        test_df.sort_values(["unit_id", "cycle"])
        .groupby("unit_id")
        .tail(1)
        .sort_values("unit_id")
    )

    X_test = test_last[feature_columns]
    y_test = test_last["unit_id"].map(test_rul)

    if y_test.isna().any():
        raise ValueError(
            "Missing reference RUL for one or more test engines"
        )

    original_mae, original_rmse = evaluate_model(
        predictor, X_test, y_test
    )

    capped_targets = y_test.clip(upper=125)

    capped_mae, capped_rmse = evaluate_model(
        predictor, X_test, capped_targets
    )

    return (
        original_mae,
        original_rmse,
        capped_mae,
        capped_rmse,
        X_test,
    )


if __name__ == "__main__":
    for fd in subsets:
        print(f"\n{'=' * 45}\nProcessing {fd}\n{'=' * 45}")

        train_df, test_df, test_rul = load_dataset(fd)

        X_train, X_val, y_train, y_val = prepare_data(train_df)

        results, best_model_name = compare_models(
            X_train,
            X_val,
            y_train,
            y_val,
        )

        print("\nValidation comparison:")

        for name, scores in results.items():
            print(
                f"{name}: "
                f"MAE={scores['mae']:.2f}, "
                f"RMSE={scores['rmse']:.2f}"
            )

        print(f"\nSelected model: {best_model_name}")

        X_full = train_df[feature_columns]
        y_full = train_df["RUL"]

        final_predictor = train_final_model(
            best_model_name,
            X_full,
            y_full,
        )

        model_slug = MODEL_CONFIGS[best_model_name]

        model_folder = MODEL_DIR / model_slug
        model_folder.mkdir(parents=True, exist_ok=True)

        model_path = (
            model_folder / f"{fd}_capped125_{model_slug}.joblib"
        )

        joblib.dump(final_predictor, model_path)

        loaded_predictor = joblib.load(model_path)

        (
            original_mae,
            original_rmse,
            capped_mae,
            capped_rmse,
            X_test,
        ) = evaluate_test_set(
            loaded_predictor,
            test_df,
            test_rul,
        )

        archive_competing_models(fd, model_slug)
        
        print("\nOfficial NASA test-set evaluation:")
        print(f"Original RUL MAE: {original_mae:.2f}")
        print(f"Original RUL RMSE: {original_rmse:.2f}")
        print(f"Capped RUL MAE: {capped_mae:.2f}")
        print(f"Capped RUL RMSE: {capped_rmse:.2f}")
        print(f"Saved model: {model_path}")
