class EngineCycle:
    def __init__(self, cycle_number, operating_settings, sensor_data):
        self.cycle_number = cycle_number
        self.operating_settings = operating_settings
        self.sensor_data = sensor_data

    def get_sensor_data(self):
        return self.sensor_data

    def __str__(self):
        return f"Engine Cycle: {self.cycle_number}"