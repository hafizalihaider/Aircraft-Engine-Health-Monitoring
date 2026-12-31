import math
from abc import ABC, abstractmethod
from numbers import Real

class EngineSensor(ABC):
    def __init__(self, sensor_id, measurements):
        if isinstance(sensor_id, bool) or not isinstance(sensor_id, int):
            raise TypeError("Sensor ID must be an integer.")

        if sensor_id <= 0:
            raise ValueError("Sensor ID must be positive.")

        if isinstance(measurements, bool) or not isinstance(measurements, Real):
            raise TypeError("Measurement must be a real number.")

        try:
            finite_measurement = math.isfinite(measurements)
        except OverflowError:
            finite_measurement = False

        if not finite_measurement:
            raise ValueError("Measurement must be finite.")

        self._sensor_id = sensor_id
        self._measurements = measurements

    @property
    def sensor_id(self):
        return self._sensor_id

    @property
    def measurements(self):
        return self._measurements

    @abstractmethod
    def get_measurement(self):
        pass

class TemperatureSensor(EngineSensor):
    def get_measurement(self):
        return (self.measurements * 9/5) + 32

class PressureSensor(EngineSensor):
    def get_measurement(self):
        return self.measurements * 0.1450377

class SpeedSensor(EngineSensor):
    def get_measurement(self):
        return self.measurements * (2 * math.pi / 60)