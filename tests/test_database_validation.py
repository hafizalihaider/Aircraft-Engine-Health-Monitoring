
import math
from src.database import Database

db = Database("database/test_validation.db")

# Valid record
record_id = db.save_prediction(
    "FD001", 1, 192, 12.5,
    "Critical", "Immediate inspection"
)
assert record_id > 0
print("Valid prediction storage: PASS")

# Invalid records
invalid_records = [
    ("FD005", 1, 192, 12.5, "Critical", "Inspect"),
    ("FD001", -1, 192, 12.5, "Critical", "Inspect"),
    ("FD001", 1, 0, 12.5, "Critical", "Inspect"),
    ("FD001", 1, 192, -1, "Critical", "Inspect"),
    ("FD001", 1, 192, 126, "Critical", "Inspect"),
    ("FD001", 1, 192, math.nan, "Critical", "Inspect"),
    ("FD001", 1, 192, 12.5, "Unknown", "Inspect"),
    ("FD001", 1, 192, 12.5, "Critical", "")
]

for record in invalid_records:
    try:
        db.save_prediction(*record)
        raise AssertionError(f"Invalid record accepted: {record}")
    except (ValueError, TypeError):
        pass

print("Invalid prediction rejection: PASS")

# History retrieval validation
try:
    db.get_prediction_history(0)
    raise AssertionError("Invalid history limit accepted")
except ValueError:
    print("History limit validation: PASS")

history = db.get_prediction_history()
assert len(history) >= 1
print("Database history retrieval: PASS")

print("\nAll database validation tests passed.")


edge_cases = [
    ("FD001", True, 192, 12.5, "Critical", "Inspect"),
    ("FD001", 1.5, 192, 12.5, "Critical", "Inspect"),
    ("FD001", 1, True, 12.5, "Critical", "Inspect"),
    ("FD001", 1, 192, True, "Critical", "Inspect"),
    ("FD001", 1, 192, math.inf, "Critical", "Inspect"),
    ("FD001", 1, 192, 12.5, "Critical", "   ")
]

for record in edge_cases:
    try:
        db.save_prediction(*record)
        raise AssertionError(f"Edge case accepted: {record}")
    except (ValueError, TypeError):
        pass

for limit in [True, 1.5, "10"]:
    try:
        db.get_prediction_history(limit)
        raise AssertionError(f"Invalid limit accepted: {limit}")
    except (ValueError, TypeError):
        pass

print("Database edge-case tests: PASS")