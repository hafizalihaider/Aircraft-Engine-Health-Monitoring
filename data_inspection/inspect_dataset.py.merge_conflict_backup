
from pathlib import Path
import pandas as pd

# ==========================================
# 1. DATASET CONFIGURATION
# ==========================================

DATA_PATH = Path(__file__).resolve().parent.parent / "dataset" / "CMAPSSData"

columns = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

sensor_columns = columns[5:]


# ==========================================
# 2. INSPECT ALL FOUR DATASETS
# ==========================================

for dataset_id in range(1, 5):

    print("\n" + "=" * 60)
    print(f"DATASET FD00{dataset_id}")
    print("=" * 60)

    # --------------------------------------
    # Load train, test and RUL files
    # --------------------------------------

    train = pd.read_csv(DATA_PATH / f"train_FD00{dataset_id}.txt", sep=r"\s+", header=None)

    test = pd.read_csv(DATA_PATH / f"test_FD00{dataset_id}.txt", sep=r"\s+", header=None)

    rul = pd.read_csv(DATA_PATH / f"RUL_FD00{dataset_id}.txt", header=None)

    train.columns = columns
    test.columns = columns
    rul.columns = ["RUL"]

    # --------------------------------------
    # Basic dataset information
    # --------------------------------------

    print("\nTRAINING DATA")
    print("Shape:", train.shape)
    print("Number of Engines:", train["unit_id"].nunique())
    print("Missing Values:", train.isnull().sum().sum())
    print("Duplicate Rows:", train.duplicated().sum())
    print("Cycle Range:", train["cycle"].min(), "-", train["cycle"].max())
    print(train.head())

    print("\nTESTING DATA")
    print("Shape:", test.shape)
    print("Number of Engines:", test["unit_id"].nunique())
    print("Missing Values:", test.isnull().sum().sum())
    print("Duplicate Rows:", test.duplicated().sum())
    print("Cycle Range:", test["cycle"].min(), "-", test["cycle"].max())
    print(test.head())

    print("\nRUL DATA")
    print("Shape:", rul.shape)
    print("Missing Values:", rul.isnull().sum().sum())
    print("Duplicate Rows:", rul.duplicated().sum())
    print("RUL Statistics:")
    print(rul.describe().T)
    print(rul.head())

    # --------------------------------------
    # Sensor statistics
    # --------------------------------------

    print("\nTRAINING SENSOR STATISTICS")
    print(train[sensor_columns].describe().T)

    print("\nCONSTANT SENSORS")
    constant_sensors = train[sensor_columns].nunique()
    print(constant_sensors[constant_sensors == 1])

    # --------------------------------------
    # RUL calculation for training data
    # --------------------------------------

    train_failure_cycles = train.groupby("unit_id")["cycle"].max()

    train["failure_cycle"] = train["unit_id"].map(train_failure_cycles)

    train["rul"] = train["failure_cycle"] - train["cycle"]

    print("\nTRAINING RUL SAMPLE")
    print(train[["unit_id", "cycle", "failure_cycle", "rul"]].head())

    # --------------------------------------
    # RUL calculation for testing data
    # --------------------------------------

    test_last_cycles = test.groupby("unit_id")["cycle"].max()

    test_actual_failure_cycles = test_last_cycles + pd.Series(rul["RUL"].values, index=test_last_cycles.index)

    test["failure_cycle"] = test["unit_id"].map(test_actual_failure_cycles)

    test["rul"] = test["failure_cycle"] - test["cycle"]

    print("\nTESTING RUL SAMPLE")
    print(test[["unit_id", "cycle", "failure_cycle", "rul"]].head())

<<<<<<< HEAD
    print("\nRUL CALCULATION COMPLETED")
=======
    print("\nRUL CALCULATION COMPLETED")
>>>>>>> fdf1a30a5d4c4f9699afef2f8bea3fb83d8a0b6a
