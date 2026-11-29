from src.engine import Engine

class HealthMonitor:
    def __init__(self, engine):
        if not isinstance(engine, Engine):
            raise TypeError("HealthMonitor requires an Engine object")

        self._engine = engine

    @property
    def engine(self):
        return self._engine

    def get_sensor_measurements(self):
        measurements = {}
        for cycle in self.engine.cycles:
            measurements[cycle.cycle_number] = cycle.get_sensor_data()
        return measurements

    def get_sensor_trends(self):
        measurements = self.get_sensor_measurements()

        if len(measurements) < 2:
            return {}

        first_cycle = min(measurements)
        last_cycle = max(measurements)
        first_values = measurements[first_cycle]
        last_values = measurements[last_cycle]

        trends = {}

        for i in range(len(first_values)):
            initial = first_values[i]
            final = last_values[i]

            trends[f"sensor_{i + 1}"] = {
                "initial": initial,
                "final": final,
                "change": final - initial
            }

        return trends

    def get_health_status(self):
        trends = self.get_sensor_trends()

        if not trends:
            return "Insufficient data"

        increasing = sum(1 for trend in trends.values() if trend["change"] > 0)
        decreasing = sum(1 for trend in trends.values() if trend["change"] < 0)
        stable = len(trends) - increasing - decreasing

        return {
            "increasing_sensors": increasing,
            "decreasing_sensors": decreasing,
            "stable_sensors": stable
        }