class Engine:
    def __init__(self, unit_id):
        self.unit_id = unit_id
        self.sensors = []
        self.cycles = []

    def add_sensor(self, sensor):
        self.sensors.append(sensor)

    def add_cycle(self, cycle):
        self.cycles.append(cycle)

    def get_sensor(self, sensor_type):
        for sensor in self.sensors:
            if isinstance(sensor, sensor_type):
                return sensor
            
    def get_cycle(self, cycle_number):
        for cycle in self.cycles:
            if cycle.cycle_number == cycle_number:
                return cycle
        return None
            
    def __str__(self):
        return f"Engine ID: {self.unit_id}"