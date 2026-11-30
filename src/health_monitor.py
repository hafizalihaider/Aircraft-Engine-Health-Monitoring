
from src.engine import Engine


class HealthMonitor:
    def __init__(self, engine):
        if not isinstance(engine, Engine):
            raise TypeError("HealthMonitor requires an Engine object.")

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

        cycle_numbers = sorted(measurements)
        first_values = measurements[cycle_numbers[0]]
        last_values = measurements[cycle_numbers[-1]]

        trends = {}

        for i, (initial, final) in enumerate(zip(first_values, last_values), start=1):
            trends[f"sensor_{i}"] = {
                "initial": initial,
                "final": final,
                "change": final - initial
            }

        return trends

    def get_health_status(self):
        trends = self.get_sensor_trends()

        if not trends:
            return "Insufficient data"

        increasing = sum(trend["change"] > 0 for trend in trends.values())
        decreasing = sum(trend["change"] < 0 for trend in trends.values())
        stable = len(trends) - increasing - decreasing

        return {
            "increasing_sensors": increasing,
            "decreasing_sensors": decreasing,
            "stable_sensors": stable
        }
