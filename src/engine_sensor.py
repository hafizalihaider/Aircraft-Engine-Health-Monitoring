from abc import ABC, abstractmethod

class EngineSensor(ABC):
    def __init__(self, sensor_id, measurements):
        self.sensor_id = sensor_id
        self.measurements = measurements

    @abstractmethod
    def get_measurement(self):
        pass

class TemperatureSensor(EngineSensor):
    def get_measurement(self):
        return self.measurements

class PressureSensor(EngineSensor):
    def get_measurement(self):
        return self.measurements

class SpeedSensor(EngineSensor):
    def get_measurement(self):
        return self.measurements