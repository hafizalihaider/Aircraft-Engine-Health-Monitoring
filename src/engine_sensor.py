import math
from abc import ABC, abstractmethod
from numbers import Real

class EngineSensor(ABC):
    def __init__(self, sensor_id, measurements):
        if not isinstance(sensor_id, int) or isinstance(sensor_id, bool) or sensor_id <= 0:
            raise ValueError("Sensor ID must be a positive integer")

        if not isinstance(measurements, Real) or not math.isfinite(measurements):
            raise ValueError("Measurement must be a finite number")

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