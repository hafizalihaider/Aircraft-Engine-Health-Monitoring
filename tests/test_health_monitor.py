
import sys
import pytest
from pathlib import Path

# Add the project root to Python's import path.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.health_monitor import HealthMonitor


def test_health_monitor_chronological_trend_analysis():
    engine = Engine(1)

    engine.add_cycle(
        EngineCycle(1, [1.0, 1.0, 1.0], [1.0] * 21)
    )
    engine.add_cycle(
        EngineCycle(3, [1.0, 1.0, 1.0], [2.0] * 21)
    )

    monitor = HealthMonitor(engine)

    trends = monitor.get_sensor_trends()
    status = monitor.get_health_status()

    assert len(trends) == 21
    assert trends["sensor_1"]["initial"] == 1.0
    assert trends["sensor_1"]["final"] == 2.0
    assert trends["sensor_1"]["change"] == 1.0

    assert status["increasing_sensors"] == 21
    assert status["decreasing_sensors"] == 0
    assert status["stable_sensors"] == 0




def test_health_monitor_empty_engine():
    monitor = HealthMonitor(Engine(1))

    assert monitor.get_sensor_measurements() == {}
    assert monitor.get_sensor_trends() == {}
    assert monitor.get_health_status() == "Insufficient data"


def test_health_monitor_mixed_sensor_trends():
    engine = Engine(1)

    initial = [100.0] * 21
    final = (
        [110.0] * 7
        + [90.0] * 6
        + [100.0] * 8
    )

    engine.add_cycle(EngineCycle(1, [1.0] * 3, initial))
    engine.add_cycle(EngineCycle(2, [1.0] * 3, final))

    status = HealthMonitor(engine).get_health_status()

    assert status == {
        "increasing_sensors": 7,
        "decreasing_sensors": 6,
        "stable_sensors": 8,
    }

if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
