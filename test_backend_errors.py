
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.maintenance_manager import MaintenanceManager
from src.database import Database

def expect_error(function, error_type):
    try:
        function()
    except error_type:
        return
    raise AssertionError(f"Expected {error_type.__name__}")

# Engine validation
expect_error(lambda: Engine(0), ValueError)
expect_error(lambda: Engine(True), ValueError)

# EngineCycle validation
expect_error(
    lambda: EngineCycle(0, [1.0, 2.0, 3.0], [1.0] * 21),
    ValueError
)
expect_error(
    lambda: EngineCycle(1, [1.0, 2.0], [1.0] * 21),
    ValueError
)

# MaintenanceManager validation
manager = MaintenanceManager()
expect_error(lambda: manager.get_recommendation(-1), ValueError)
expect_error(lambda: manager.get_recommendation(126), ValueError)
expect_error(lambda: manager.get_recommendation(True), TypeError)

# Database validation
db = Database("database/error_test.db")
expect_error(
    lambda: db.save_prediction(
        "FD005", 1, 100, 20, "Warning", "Inspect"
    ),
    ValueError
)

print("Engine validation: PASS")
print("EngineCycle validation: PASS")
print("MaintenanceManager validation: PASS")
print("Database validation: PASS")
print("\nAll backend exception tests passed.")
