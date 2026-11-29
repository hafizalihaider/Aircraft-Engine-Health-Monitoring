from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor

engine = Engine(1)

# Add cycles out of chronological order
engine.add_cycle(EngineCycle(3, [1.0, 1.0, 1.0], [2.0] * 21))
engine.add_cycle(EngineCycle(1, [1.0, 1.0, 1.0], [1.0] * 21))

monitor = HealthMonitor(engine)

trends = monitor.get_sensor_trends()
status = monitor.get_health_status()

assert len(trends) == 21
assert trends["sensor_1"]["initial"] == 1.0
assert trends["sensor_1"]["final"] == 2.0
assert trends["sensor_1"]["change"] == 1.0

assert status["increasing_sensors"] == 21
assert status["decreasing_sensors"] == 0
assert status["stable_sensors"] == 0

print("HealthMonitor chronological trend analysis: PASS")
print("HealthMonitor sensor counts: PASS")