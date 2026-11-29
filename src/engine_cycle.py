import math
from numbers import Real

class EngineCycle:
    def __init__(self, cycle_number, operating_settings, sensor_data):
        if not isinstance(cycle_number, int) or isinstance(cycle_number, bool) or cycle_number <= 0:
            raise ValueError("Cycle number must be a positive integer")

        if len(operating_settings) != 3:
            raise ValueError("Exactly 3 operating settings are required")

        if len(sensor_data) != 21:
            raise ValueError("Exactly 21 sensor measurements are required")

        if not all(isinstance(x, Real) and math.isfinite(x) for x in operating_settings + sensor_data):
            raise ValueError("Measurements must contain finite numerical values")

        self._cycle_number = cycle_number
        self._operating_settings = tuple(operating_settings)
        self._sensor_data = tuple(sensor_data)

    @property
    def cycle_number(self):
        return self._cycle_number

    @property
    def operating_settings(self):
        return self._operating_settings

    @property
    def sensor_data(self):
        return self._sensor_data

    def get_sensor_data(self):
        return self._sensor_data

    def __str__(self):
        return f"Engine Cycle: {self.cycle_number}"