class HealthMonitor:
    def __init__(self, engine):
        self.engine = engine

    def get_sensor_measurements(self):
        measurements = []
        for sensor in self.engine.sensors:
            measurements.append(sensor.get_measurement())
        return measurements

    def get_health_status(self):
        pass
    