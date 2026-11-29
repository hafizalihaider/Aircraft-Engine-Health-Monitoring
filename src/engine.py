class Engine:
    def __init__(self, unit_id):
        if not isinstance(unit_id, int) or isinstance(unit_id, bool) or unit_id <= 0:
            raise ValueError("Engine ID must be a positive integer")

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
        self._sensors.append(sensor)

    def add_cycle(self, cycle):
        self._cycles.append(cycle)

    def get_sensor(self, sensor_type):
        for sensor in self._sensors:
            if isinstance(sensor, sensor_type):
                return sensor
        return None

    def get_cycle(self, cycle_number):
        for cycle in self._cycles:
            if cycle.cycle_number == cycle_number:
                return cycle
        return None

    def __str__(self):
        return f"Engine ID: {self.unit_id}"