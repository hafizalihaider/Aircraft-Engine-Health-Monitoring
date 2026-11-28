from pathlib import Path
import pandas as pd

DATA_PATH = Path(__file__).resolve().parent.parent / "dataset" / "CMAPSSData"

columns = ["unit_id", "cycle"] + [f"setting_{i}" for i in range(1, 4)] + [f"sensor_{i}" for i in range(1, 22)]

train = pd.read_csv(DATA_PATH / "train_FD001.txt", sep=r"\s+", header=None)
test = pd.read_csv(DATA_PATH / "test_FD001.txt", sep=r"\s+", header=None)
rul = pd.read_csv(DATA_PATH / "RUL_FD001.txt", header=None)

train.columns = columns
test.columns = columns

print("TRAIN DATA")
print("Shape:", train.shape)
print(train.head())

print("\nTEST DATA")
print("Shape:", test.shape)
print(test.head())

print("\nRUL DATA")
print("Shape:", rul.shape)
print(rul.head())

print("\nTRAINING ENGINES:", train["unit_id"].nunique())
print("TEST ENGINES:", test["unit_id"].nunique())