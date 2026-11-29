from abc import ABC, abstractmethod

class EngineSensor(ABC):
    def __init__(self, sensor_id, measurement):
        self.sensor_id = sensor_id
        self.measurement = measurement

    @abstractmethod
    def get_measurement(self):
        pass

class TemperatureSensor(EngineSensor):
    def get_measurement(self):
        return self.measurement

class PressureSensor(EngineSensor):
    def get_measurement(self):
        return self.measurement

class SpeedSensor(EngineSensor):
    def get_measurement(self):
        return self.measurement