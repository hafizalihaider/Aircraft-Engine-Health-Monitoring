
import math
from numbers import Real

class EngineCycle:
    def __init__(self, cycle_number, operating_settings, sensor_data):
        if isinstance(cycle_number, bool) or not isinstance(cycle_number, int):
            raise TypeError("Cycle number must be an integer.")

        if cycle_number <= 0:
            raise ValueError("Cycle number must be positive.")

        try:
            operating_settings = tuple(operating_settings)
            sensor_data = tuple(sensor_data)
        except TypeError as error:
            raise TypeError("Operating settings and sensor data must be iterable.") from error

        if len(operating_settings) != 3:
            raise ValueError("Exactly 3 operating settings are required.")

        if len(sensor_data) != 21:
            raise ValueError("Exactly 21 sensor values are required.")

        values = operating_settings + sensor_data

        for value in values:
            if isinstance(value, bool) or not isinstance(value, Real):
                raise TypeError("All settings and sensor values must be numeric.")

            try:
                is_finite = math.isfinite(value)
            except OverflowError as error:
                raise ValueError(
                    "Settings and sensor values must be finite."
                ) from error

            if not is_finite:
                raise ValueError("Settings and sensor values must be finite.")

        self._cycle_number = cycle_number
        self._operating_settings = operating_settings
        self._sensor_data = sensor_data

    @property
    def cycle_number(self):
        return self._cycle_number

    @property
    def operating_settings(self):
        return self._operating_settings

    @property
    def sensor_data(self):
        return self._sensor_data

    def get_sensor_data(self, sensor_index=None):
        if sensor_index is None:
            return self._sensor_data

        if isinstance(sensor_index, bool) or not isinstance(sensor_index, int):
            raise TypeError("Sensor index must be an integer.")

        if not 0 <= sensor_index < 21:
            raise IndexError("Sensor index must be between 0 and 20.")

        return self._sensor_data[sensor_index]

    def __str__(self):
        return f"EngineCycle(cycle={self._cycle_number})"