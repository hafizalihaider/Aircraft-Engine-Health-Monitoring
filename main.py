
import pandas as pd
import joblib
from pathlib import Path
from sklearn.model_selection import GroupShuffleSplit
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.rul_predictor import RULPredictor
from src.health_monitor import HealthMonitor

columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1, 4)] + [f"sensor_{i}" for i in range(1, 22)]
sensor_columns = columns[5:]
setting_columns = columns[2:5]
subsets = ["FD001", "FD002", "FD003", "FD004"]

dataset_dir = Path("dataset/CMAPSSData")
model_dir = Path("models")


def load_engines(df):
    engines = {}
    for unit_id, engine_data in df.groupby("unit_id"):
        engine = Engine(int(unit_id))
        for _, row in engine_data.iterrows():
            operating_settings = row[setting_columns].tolist()
            sensor_data = row[sensor_columns].tolist()
            cycle = EngineCycle(int(row["cycle"]), operating_settings, sensor_data)
            engine.add_cycle(cycle)
        engines[int(unit_id)] = engine
    return engines


datasets = {}

for fd in subsets:
    train_df = pd.read_csv(dataset_dir / f"train_{fd}.txt", sep=r"\s+", header=None, names=columns)
    test_df = pd.read_csv(dataset_dir / f"test_{fd}.txt", sep=r"\s+", header=None, names=columns)
    rul_df = pd.read_csv(dataset_dir / f"RUL_{fd}.txt", sep=r"\s+", header=None)

    train_df["RUL"] = (train_df.groupby("unit_id")["cycle"].transform("max") - train_df["cycle"]).clip(upper=125)

    train_engines = load_engines(train_df)
    test_engines = load_engines(test_df)

    test_unit_ids = sorted(test_df["unit_id"].unique())
    test_rul = dict(zip(test_unit_ids, rul_df.iloc[:, 0].astype(int)))

    if len(test_engines) != len(test_rul):
        raise ValueError(f"Test engine and RUL count mismatch in {fd}")

    datasets[fd] = {
        "train_df": train_df,
        "test_df": test_df,
        "train_engines": train_engines,
        "test_engines": test_engines,
        "test_rul": test_rul
    }

    print(f"\n{fd}")
    print("Training engines:", len(train_engines))
    print("Testing engines:", len(test_engines))
    print("Training rows:", len(train_df))
    print("Testing rows:", len(test_df))
    print("RUL values:", len(test_rul))

ml_data = {}

for fd in subsets:
    train_df = datasets[fd]["train_df"]
    test_df = datasets[fd]["test_df"]

    X = train_df[["cycle"] + setting_columns + sensor_columns]
    y = train_df["RUL"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
    train_idx, val_idx = next(splitter.split(X, y, groups=train_df["unit_id"]))

    X_train = X.iloc[train_idx]
    X_val = X.iloc[val_idx]
    y_train = y.iloc[train_idx]
    y_val = y.iloc[val_idx]

    X_test = test_df[["cycle"] + setting_columns + sensor_columns]

    train_engine_ids = set(train_df.iloc[train_idx]["unit_id"])
    val_engine_ids = set(train_df.iloc[val_idx]["unit_id"])

    if train_engine_ids & val_engine_ids:
        raise ValueError(f"Engine leakage detected in {fd}")

    ml_data[fd] = {
        "X_train": X_train,
        "X_val": X_val,
        "y_train": y_train,
        "y_val": y_val,
        "X_test": X_test,
        "test_rul": datasets[fd]["test_rul"]
    }

    print(f"\n{fd} ML Data")
    print("Training features:", X_train.shape)
    print("Validation features:", X_val.shape)
    print("Test features:", X_test.shape)
    print("Training engines:", len(train_engine_ids))
    print("Validation engines:", len(val_engine_ids))
    print("Test engines:", len(datasets[fd]["test_engines"]))
    print("Test RUL values:", len(datasets[fd]["test_rul"]))
    print("Overlapping train/validation engines:", len(train_engine_ids & val_engine_ids))


predictors = {}

for fd in subsets:
    model_path = model_dir / f"{fd}_capped125_random_forest.joblib"

    if not model_path.exists():
        raise FileNotFoundError(f"Model not found: {model_path}")

    predictors[fd] = joblib.load(model_path)

    print(fd, "model loaded:", type(predictors[fd]).__name__)


if __name__ == "__main__":
    print("\nDataset, OOP objects, ML data and trained models loaded successfully.")