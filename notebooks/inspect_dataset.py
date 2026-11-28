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

print("\nMISSING VALUES")
print("Training:", train.isnull().sum().sum())
print("Testing:", test.isnull().sum().sum())
print("RUL:", rul.isnull().sum().sum())

print("\nDUPLICATE ROWS:")
print("Training:", train.duplicated().sum())
print("Testing:", test.duplicated().sum())
print("RUL:", rul.duplicated().sum())

print("\nCHECK ENGINE-CYCLE CONSISTENCY")
print("Training:", train["unit_id"].nunique())
print("Testing:", test["unit_id"].nunique())  #The output of 100 for both datasets means that each contains 100 distinct engine IDs.

print("\nREPEATED ENGINE-CYCLE COMBINATION")
print("Training:", train.duplicated(subset = ['unit_id', 'cycle']).sum())
print("Testing:", test.duplicated(subset = ['unit_id', 'cycle']).sum())

print("\nMAXIMUM / MINIMUM CYCLES")
print("\nTraining")  
print("Maximum Cycle:")
print(train.groupby("unit_id")['cycle'].max())
print("\nMinimum Cycle:")
print(train.groupby("unit_id")['cycle'].min())

print("\nTesting")  
print("Maximum Cycle:")
print(test.groupby("unit_id")['cycle'].max())
print("\nMinimum Cycle:")
print(test.groupby("unit_id")['cycle'].min())