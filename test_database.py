
from src.database import Database

db = Database("database/test_history.db")

record_id = db.save_prediction(
    "FD001", 1, 192, 12.5,
    "Critical", "Immediate inspection"
)

assert isinstance(record_id, int)
assert record_id > 0

print(f"Prediction saved successfully. Record ID: {record_id}")

history = db.get_prediction_history()

assert len(history) >= 1
assert history[0][1] == "FD001"

print("Prediction history retrieved successfully.")
print("Latest record:", history[0])