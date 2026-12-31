
from src.engine_cycle import EngineCycle
from src.engine_sensor import EngineSensor

class Engine:
    def __init__(self, unit_id):
        if isinstance(unit_id, bool) or not isinstance(unit_id, int):
            raise TypeError("Engine unit ID must be an integer.")

        if unit_id <= 0:
            raise ValueError("Engine unit ID must be positive.")

        self._unit_id = unit_id
        self._sensors = []
        self._cycles = []

    @property
    def unit_id(self):
        return self._unit_id

    @property
    def sensors(self):
        return tuple(self._sensors)

    @property
    def cycles(self):
        return tuple(self._cycles)

    def add_sensor(self, sensor):
        if not isinstance(sensor, EngineSensor):
            raise TypeError("Only EngineSensor objects can be added.")

        if any(existing.sensor_id == sensor.sensor_id for existing in self._sensors):
            raise ValueError("Duplicate sensor ID.")

        self._sensors.append(sensor)

    def add_cycle(self, cycle):
        if not isinstance(cycle, EngineCycle):
            raise TypeError("Only EngineCycle objects can be added.")

        if self._cycles:
            last_cycle = self._cycles[-1].cycle_number

            if cycle.cycle_number == last_cycle:
                raise ValueError("Duplicate cycle number.")

            if cycle.cycle_number < last_cycle:
                raise ValueError("Cycles must be added in increasing order.")

        self._cycles.append(cycle)

    def get_sensor(self, sensor_type):
        if (
            not isinstance(sensor_type, type)
            or not issubclass(sensor_type, EngineSensor)
        ):
            raise TypeError("Sensor type must be an EngineSensor subclass.")

        for sensor in self._sensors:
            if isinstance(sensor, sensor_type):
                return sensor

        return None

    def get_cycle(self, cycle_number):
        if isinstance(cycle_number, bool) or not isinstance(cycle_number, int):
            raise TypeError("Cycle number must be an integer.")

        if cycle_number <= 0:
            raise ValueError("Cycle number must be positive.")

        for cycle in self._cycles:
            if cycle.cycle_number == cycle_number:
                return cycle

        return None

    def __str__(self):
        return (
            f"Engine(unit_id={self._unit_id}, "
            f"sensors={len(self._sensors)}, "
            f"cycles={len(self._cycles)})"
        )