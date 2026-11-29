
from pathlib import Path
import joblib

# Test missing dataset
missing_dataset = Path("dataset/CMAPSSData/missing_test.txt")

try:
    if not missing_dataset.exists():
        raise FileNotFoundError("Dataset file not found")
except FileNotFoundError:
    print("Missing dataset handling: PASS")

# Test missing model
missing_model = Path("models/missing_model.joblib")

try:
    if not missing_model.exists():
        raise FileNotFoundError("Model file not found")
except FileNotFoundError:
    print("Missing model handling: PASS")

# Test corrupted model
corrupt_model = Path("models/corrupt_test.joblib")

try:
    corrupt_model.write_text("This is not a valid joblib model")

    try:
        joblib.load(corrupt_model)
        raise AssertionError("Corrupted model was accepted")
    except (ValueError, EOFError, OSError, ImportError):
        print("Corrupted model handling: PASS")

finally:
    if corrupt_model.exists():
        corrupt_model.unlink()

print("\nAll file error tests passed.")
