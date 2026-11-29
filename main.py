from src.engine import Engine
from src.engine_sensor import TemperatureSensor, PressureSensor, SpeedSensor
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor

engine_1 = Engine(1)

cycle = EngineCycle(
    10,
    [-0.0007, -0.0004, 100.0],
    [
        518.67, 641.82, 1589.70, 1400.60, 14.62, 21.61, 554.36,
        2388.06, 9046.19, 1.30, 47.47, 521.66, 2388.02, 8138.62,
        8.4195, 0.03, 392, 2388, 100.00, 39.06, 23.4190
    ]
)

engine_1.add_cycle(cycle)

sensor_data = cycle.get_sensor_data()

temperature_data = sensor_data[0:7]
pressure_data = sensor_data[7:14]
speed_data = sensor_data[14:21]

temperature = TemperatureSensor(1, temperature_data)
pressure = PressureSensor(2, pressure_data)
speed = SpeedSensor(3, speed_data)

engine_1.add_sensor(temperature)
engine_1.add_sensor(pressure)
engine_1.add_sensor(speed)

monitor = HealthMonitor(engine_1)

print(engine_1)
print(cycle)
print("Temperature Sensor Data:", temperature.get_measurement())
print("Pressure Sensor Data:", pressure.get_measurement())
print("Speed Sensor Data:", speed.get_measurement())
print("All Sensor Measurements:", monitor.get_sensor_measurements())