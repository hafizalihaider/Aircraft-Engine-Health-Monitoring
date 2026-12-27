
"""Shared dataset preparation and evaluation utilities."""

from pathlib import Path

import numpy as np
import pandas as pd

from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import GroupShuffleSplit

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = PROJECT_DIR / "dataset" / "CMAPSSData"
MODEL_DIR = PROJECT_DIR / "models"

SUBSETS = ["FD001", "FD002", "FD003", "FD004"]

COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

FEATURE_COLUMNS = COLUMNS[1:]


def load_dataset(fd):
    if fd not in SUBSETS:
        raise ValueError(f"Unsupported C-MAPSS subset: {fd}")

    paths = [
        DATASET_DIR / f"train_{fd}.txt",
        DATASET_DIR / f"test_{fd}.txt",
        DATASET_DIR / f"RUL_{fd}.txt",
    ]

    for path in paths:
        if not path.is_file():
            raise FileNotFoundError(path)

    train_df = pd.read_csv(paths[0], sep=r"\s+", header=None, names=COLUMNS)
    test_df = pd.read_csv(paths[1], sep=r"\s+", header=None, names=COLUMNS)
    rul_df = pd.read_csv(paths[2], sep=r"\s+", header=None)

    if train_df.empty or test_df.empty or rul_df.empty:
        raise ValueError(f"Empty dataset detected: {fd}")

    if rul_df.shape[1] != 1:
        raise ValueError(f"Invalid RUL file format: {fd}")

    for name, df in (
        ("training", train_df),
        ("test", test_df),
        ("RUL", rul_df),
    ):
        if df.isna().any().any():
            raise ValueError(f"Missing values in {name} data: {fd}")

        numeric = df.select_dtypes(include=np.number)
        if not np.isfinite(numeric).all().all():
            raise ValueError(f"Non-finite values in {name} data: {fd}")

    for name, df in (("training", train_df), ("test", test_df)):
        if (df["unit_id"] <= 0).any() or (df["cycle"] <= 0).any():
            raise ValueError(f"Invalid engine ID or cycle in {name}: {fd}")

        if df.duplicated(["unit_id", "cycle"]).any():
            raise ValueError(f"Duplicate engine-cycle records in {name}: {fd}")

    if (rul_df.iloc[:, 0] < 0).any():
        raise ValueError(f"Negative reference RUL: {fd}")

    train_df["RUL"] = (
        train_df.groupby("unit_id")["cycle"].transform("max")
        - train_df["cycle"]
    ).clip(upper=125)

    test_ids = sorted(test_df["unit_id"].unique().tolist())

    if test_ids != list(range(1, len(test_ids) + 1)):
        raise ValueError(f"Unexpected test engine IDs: {fd}")

    if len(test_ids) != len(rul_df):
        raise ValueError(f"Test engine/RUL count mismatch: {fd}")

    rul_values = rul_df.iloc[:, 0].to_numpy(dtype=float)

    if not np.equal(rul_values, np.floor(rul_values)).all():
        raise ValueError(f"Non-integer reference RUL: {fd}")

    test_rul = dict(zip(test_ids, rul_values.astype(int)))

    return train_df, test_df, test_rul


def prepare_data(train_df):
    X = train_df[FEATURE_COLUMNS]
    y = train_df["RUL"]
    groups = train_df["unit_id"]

    splitter = GroupShuffleSplit(
        n_splits=1,
        test_size=0.2,
        random_state=42,
    )

    train_idx, val_idx = next(splitter.split(X, y, groups=groups))

    X_train, X_val = X.iloc[train_idx], X.iloc[val_idx]
    y_train, y_val = y.iloc[train_idx], y.iloc[val_idx]

    if set(groups.iloc[train_idx]) & set(groups.iloc[val_idx]):
        raise ValueError("Engine leakage detected")

    return X_train, X_val, y_train, y_val


def evaluate_model(predictor, X, y):
    predictions = np.asarray(predictor.predict(X)).reshape(-1)
    actual = np.asarray(y).reshape(-1)

    if len(predictions) != len(actual):
        raise ValueError("Prediction/target length mismatch")

    if not np.isfinite(predictions).all() or not np.isfinite(actual).all():
        raise ValueError("Non-finite prediction or target")

    return {
        "mae": mean_absolute_error(actual, predictions),
        "rmse": root_mean_squared_error(actual, predictions),
    }


def evaluate_test_set(predictor, test_df, test_rul):
    test_last = (
        test_df.sort_values(["unit_id", "cycle"])
        .groupby("unit_id")
        .tail(1)
        .sort_values("unit_id")
    )

    X_test = test_last[FEATURE_COLUMNS]
    y_test = test_last["unit_id"].map(test_rul)

    if y_test.isna().any():
        raise ValueError("Missing reference RUL for test engines")

    original_scores = evaluate_model(predictor, X_test, y_test)
    capped_scores = evaluate_model(
        predictor, X_test, y_test.clip(upper=125)
    )

    return {
        "mae": original_scores["mae"],
        "rmse": original_scores["rmse"],
        "capped_mae": capped_scores["mae"],
        "capped_rmse": capped_scores["rmse"],
    }


def evaluate_test_set(predictor, test_df, test_rul):
    test_last = (
        test_df.sort_values(["unit_id", "cycle"])
        .groupby("unit_id")
        .tail(1)
        .sort_values("unit_id")
    )

    X_test = test_last[FEATURE_COLUMNS]
    y_test = test_last["unit_id"].map(test_rul)

    if y_test.isna().any():
        raise ValueError("Missing reference RUL for test engines")

    original_scores = evaluate_model(predictor, X_test, y_test)

    capped_scores = evaluate_model(
        predictor, X_test, y_test.clip(upper=125)
    )

    return {
        "mae": original_scores["mae"],
        "rmse": original_scores["rmse"],
        "capped_mae": capped_scores["mae"],
        "capped_rmse": capped_scores["rmse"],
    }