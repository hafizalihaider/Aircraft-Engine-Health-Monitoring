import pandas as pd
from sklearn.model_selection import GroupShuffleSplit
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.rul_predictor import RULPredictor

columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1, 4)] + [f"sensor_{i}" for i in range(1, 22)]
sensor_columns = columns[5:]
setting_columns = columns[2:5]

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

for fd in ["FD001", "FD002", "FD003", "FD004"]:
    train_df = pd.read_csv(f"dataset/CMAPSSData/train_{fd}.txt", sep=r"\s+", header=None, names=columns)
    test_df = pd.read_csv(f"dataset/CMAPSSData/test_{fd}.txt", sep=r"\s+", header=None, names=columns)
    rul_df = pd.read_csv(f"dataset/CMAPSSData/RUL_{fd}.txt", sep=r"\s+", header=None)

    train_df["RUL"] = train_df.groupby("unit_id")["cycle"].transform("max") - train_df["cycle"]

    train_engines = load_engines(train_df)
    test_engines = load_engines(test_df)
    test_rul = {i + 1: int(value) for i, value in enumerate(rul_df.iloc[:, 0])}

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

for fd in ["FD001", "FD002", "FD003", "FD004"]:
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
    test_rul = datasets[fd]["test_rul"]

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
        "test_rul": test_rul
    }

    print(f"\n{fd} ML Data")
    print("Training features:", X_train.shape)
    print("Validation features:", X_val.shape)
    print("Test features:", X_test.shape)
    print("Training engines:", len(train_engine_ids))
    print("Validation engines:", len(val_engine_ids))
    print("Test engines:", len(datasets[fd]["test_engines"]))
    print("Test RUL values:", len(test_rul))
    print("Overlapping train/validation engines:", len(train_engine_ids & val_engine_ids))

predictors = {}

predictors = {}

for fd in ["FD001", "FD002", "FD003", "FD004"]:
    predictor = RULPredictor(LinearRegression())
    predictor.train(ml_data[fd]["X_train"], ml_data[fd]["y_train"])
    predictors[fd] = predictor

for fd in predictors:
    print(f"{fd} predictor:", type(predictors[fd]).__name__)

for fd in predictors:
    predictor = predictors[fd]
    X_val = ml_data[fd]["X_val"]
    y_val = ml_data[fd]["y_val"]

    predictions = predictor.predict(X_val)

    mae = mean_absolute_error(y_val, predictions)
    rmse = root_mean_squared_error(y_val, predictions)

    print(f"\n{fd}")
    print("MAE:", mae)
    print("RMSE:", rmse)


rf_predictors = {}

for fd in ["FD001", "FD002", "FD003", "FD004"]:
    predictor = RULPredictor(RandomForestRegressor(n_estimators=100, random_state=42))
    predictor.train(ml_data[fd]["X_train"], ml_data[fd]["y_train"])
    rf_predictors[fd] = predictor

for fd in rf_predictors:
    predictor = rf_predictors[fd]
    X_val = ml_data[fd]["X_val"]
    y_val = ml_data[fd]["y_val"]

    predictions = predictor.predict(X_val)

    mae = mean_absolute_error(y_val, predictions)
    rmse = root_mean_squared_error(y_val, predictions)

    print(f"\n{fd} Random Forest")
    print("MAE:", mae)
    print("RMSE:", rmse)



results = {}

for fd in ["FD001", "FD002", "FD003", "FD004"]:
    linear_predictions = predictors[fd].predict(ml_data[fd]["X_val"])
    rf_predictions = rf_predictors[fd].predict(ml_data[fd]["X_val"])

    results[fd] = {
        "Linear Regression MAE": mean_absolute_error(ml_data[fd]["y_val"], linear_predictions),
        "Linear Regression RMSE": root_mean_squared_error(ml_data[fd]["y_val"], linear_predictions),
        "Random Forest MAE": mean_absolute_error(ml_data[fd]["y_val"], rf_predictions),
        "Random Forest RMSE": root_mean_squared_error(ml_data[fd]["y_val"], rf_predictions)
    }

for fd in results:
    print(f"\n{fd}")
    for metric, value in results[fd].items():
        print(f"{metric}: {value:.2f}")


test_results = {}

for fd in ["FD001", "FD002", "FD003", "FD004"]:
    test_df = datasets[fd]["test_df"]
    last_cycles = test_df.groupby("unit_id").tail(1).sort_values("unit_id")

    X_test = last_cycles[["cycle"] + setting_columns + sensor_columns]
    y_test = pd.Series([datasets[fd]["test_rul"][unit_id] for unit_id in last_cycles["unit_id"]])

    predictions = rf_predictors[fd].predict(X_test)

    mae = mean_absolute_error(y_test, predictions)
    rmse = root_mean_squared_error(y_test, predictions)

    test_results[fd] = {"MAE": mae, "RMSE": rmse}

    print(f"\n{fd} Test Evaluation")
    print("MAE:", mae)
    print("RMSE:", rmse)