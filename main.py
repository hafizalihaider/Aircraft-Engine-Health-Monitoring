import pandas as pd
from src.engine import Engine
from src.engine_cycle import EngineCycle
from sklearn.model_selection import GroupShuffleSplit

columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1,4)] + [f"sensor_{i}" for i in range(1, 22)]
sensor_columns = columns[5:]
setting_columns = columns[2:5]

def load_engines(df):
    engines = {}

    for unit_id, engine_data in df.groupby("unit_id"):
        engine = Engine(int(unit_id))

        for _, row in engine_data.iterrows():
            operating_settings = row[setting_columns].tolist()
            sensor_data = row[sensor_columns].tolist()
            cycle = EngineCycle(int(row['cycle']), operating_settings, sensor_data)
            engine.add_cycle(cycle)

        engines[int(unit_id)] = engine
    return engines

datasets = {}

for fd in ['FD001', 'FD002', 'FD003', 'FD004']:
    train_df = pd.read_csv(f"dataset/CMAPSSData/train_{fd}.txt", sep= r'\s+', header= None, names= columns)
    test_df = pd.read_csv(f"dataset/CMAPSSData/test_{fd}.txt", sep= r'\s+', header= None, names= columns)
    rul_df = pd.read_csv(f"dataset/CMAPSSData/RUL_{fd}.txt", sep= r'\s+', header= None)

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

train_df = datasets["FD001"]["train_df"]
X = train_df[["cycle"] + setting_columns + sensor_columns]
y = train_df["RUL"]

print("\nFD001 ML Data")
print("Feature shape:", X.shape)
print("Target shape:", y.shape)
print(X.head())
print(y.head())