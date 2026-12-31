
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sklearn.linear_model import LinearRegression

from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.engine_sensor import (
    EngineSensor,
    TemperatureSensor,
    PressureSensor,
    SpeedSensor,
)
from src.health_monitor import HealthMonitor
from src.rul_predictor import RULPredictor


DATASET_NAMES = ["FD001", "FD002", "FD003", "FD004"]

SELECTED_MODELS = {
    "FD001": "FD001_svr.joblib",
    "FD002": "FD002_xgboost.joblib",
    "FD003": "FD003_xgboost.joblib",
    "FD004": "FD004_random_forest.joblib",
}

DATASET_DIRECTORY = PROJECT_ROOT / "dataset" / "CMAPSSData"
MODEL_DIRECTORY = PROJECT_ROOT / "models"

FEATURE_COLUMNS = (
    ["cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)

DATASET_COLUMNS = (
    ["unit_id", "cycle"]
    + [f"setting_{i}" for i in range(1, 4)]
    + [f"sensor_{i}" for i in range(1, 22)]
)


def test_engine():
    engine = Engine(1)
    cycle = EngineCycle(1, [0.1, 0.2, 0.3], [100.0] * 21)

    engine.add_cycle(cycle)

    assert engine.unit_id == 1
    assert engine.get_cycle(1) is cycle
    assert len(engine.cycles) == 1


def test_sensor_inheritance():
    assert issubclass(TemperatureSensor, EngineSensor)
    assert issubclass(PressureSensor, EngineSensor)
    assert issubclass(SpeedSensor, EngineSensor)

    with pytest.raises(TypeError):
        EngineSensor(1, 100.0)

    temperature = TemperatureSensor(1, 100.0)
    pressure = PressureSensor(2, 200.0)
    speed = SpeedSensor(3, 300.0)

    assert temperature.get_measurement() == 212.0
    assert abs(pressure.get_measurement() - 29.00754) < 0.0001
    assert abs(speed.get_measurement() - 31.41593) < 0.0001


def test_composition_and_monitor():
    engine = Engine(1)
    cycle = EngineCycle(1, [0.1, 0.2, 0.3], [100.0] * 21)
    engine.add_cycle(cycle)

    monitor = HealthMonitor(engine)

    measurements = monitor.get_sensor_measurements()
    trends = monitor.get_sensor_trends()
    status = monitor.get_health_status()

    assert len(measurements) == 1
    assert len(measurements[1]) == 21
    assert trends == {}
    assert status == "Insufficient data"


def test_engine_cycle_validation():
    valid_settings = [1.0, 2.0, 3.0]
    valid_sensors = [float(i) for i in range(21)]

    invalid_cases = [
        (0, valid_settings, valid_sensors),
        (-1, valid_settings, valid_sensors),
        (1, [1.0, 2.0], valid_sensors),
        (1, valid_settings, valid_sensors[:20]),
        (1, valid_settings, [float("nan")] + valid_sensors[1:]),
    ]

    for cycle_number, settings, sensors in invalid_cases:
        with pytest.raises((TypeError, ValueError)):
            EngineCycle(cycle_number, settings, sensors)


def test_engine_validation():
    invalid_ids = [0, -1, 1.5, True, "1"]

    for unit_id in invalid_ids:
        with pytest.raises((TypeError, ValueError)):
            Engine(unit_id)

    engine = Engine(1)

    with pytest.raises(AttributeError):
        engine.cycles.append("invalid")

    with pytest.raises(AttributeError):
        engine.sensors.append("invalid")


def test_sensor_validation():
    invalid_cases = [
        (0, 100.0),
        (-1, 100.0),
        (1.5, 100.0),
        (True, 100.0),
        (1, float("nan")),
        (1, float("inf")),
        (1, "100"),
    ]

    for sensor_id, measurement in invalid_cases:
        with pytest.raises((TypeError, ValueError)):
            TemperatureSensor(sensor_id, measurement)

    sensor = TemperatureSensor(1, 100.0)

    assert sensor.sensor_id == 1
    assert sensor.measurements == 100.0
    assert sensor.get_measurement() == 212.0


def test_health_monitor_validation():
    invalid_objects = [None, "engine", 123, []]

    for obj in invalid_objects:
        with pytest.raises(TypeError):
            HealthMonitor(obj)

    engine = Engine(1)
    monitor = HealthMonitor(engine)

    assert monitor.engine is engine


def test_rul_predictor():
    invalid_models = [None, "model", 123, []]

    for model in invalid_models:
        with pytest.raises(TypeError):
            RULPredictor(model)

    predictor = RULPredictor(LinearRegression())

    X_train = [[1], [2], [3], [4], [5]]
    y_train = [100, 80, 60, 40, 20]

    predictor.train(X_train, y_train)
    predictions = predictor.predict([[6]])

    assert len(predictions) == 1
    assert predictions[0] < 20


def test_saved_model_integration():
    for dataset in DATASET_NAMES:
        model_path = MODEL_DIRECTORY / SELECTED_MODELS[dataset]
        data_path = DATASET_DIRECTORY / f"test_{dataset}.txt"

        assert model_path.is_file(), f"Missing selected model: {model_path}"
        assert data_path.is_file(), f"Missing test dataset: {data_path}"

        predictor = joblib.load(model_path)

        assert isinstance(predictor, RULPredictor)
        assert callable(getattr(predictor.model, "predict", None))

        data = pd.read_csv(
            data_path,
            sep=r"\s+",
            header=None,
            names=DATASET_COLUMNS,
        )

        last_cycles = data.groupby("unit_id", sort=True).tail(1)

        X = last_cycles[FEATURE_COLUMNS]
        predictions = predictor.predict(X)

        assert len(predictions) == last_cycles["unit_id"].nunique()
        assert np.isfinite(predictions).all()


@pytest.mark.parametrize("dataset_name", DATASET_NAMES)
def test_real_dataset_integration(dataset_name):
    path = DATASET_DIRECTORY / f"train_{dataset_name}.txt"

    assert path.is_file(), f"Missing training dataset: {path}"

    df = pd.read_csv(
        path,
        sep=r"\s+",
        header=None,
        names=DATASET_COLUMNS,
    )

    unit_id = int(df["unit_id"].iloc[0])
    engine_data = df[df["unit_id"] == unit_id]

    engine = Engine(unit_id)

    for _, row in engine_data.iterrows():
        cycle = EngineCycle(
            int(row["cycle"]),
            row[["setting_1", "setting_2", "setting_3"]].tolist(),
            row[[f"sensor_{i}" for i in range(1, 22)]].tolist(),
        )
        engine.add_cycle(cycle)

    monitor = HealthMonitor(engine)

    measurements = monitor.get_sensor_measurements()
    trends = monitor.get_sensor_trends()

    assert len(engine.cycles) == len(engine_data)
    assert len(measurements) == len(engine_data)
    assert all(len(values) == 21 for values in measurements.values())
    assert len(trends) == 21


def test_polymorphism():
    sensors = [
        TemperatureSensor(1, 100.0),
        PressureSensor(2, 200.0),
        SpeedSensor(3, 300.0),
    ]

    results = [sensor.get_measurement() for sensor in sensors]

    expected = [212.0, 29.00754, 31.4159265359]

    assert len(results) == 3

    for actual, target in zip(results, expected):
        assert abs(actual - target) < 0.0001





def test_engine_cycle_numeric_overflow():
    huge_integer = 10**1000

    with pytest.raises(ValueError, match="finite"):
        EngineCycle(1, [huge_integer, 2.0, 3.0], [1.0] * 21)

    with pytest.raises(ValueError, match="finite"):
        EngineCycle(1, [1.0, 2.0, 3.0], [huge_integer] + [1.0] * 20)


@pytest.mark.parametrize(
    "cycle_number",
    [True, False, 1.5, "1", None],
)
def test_engine_cycle_rejects_invalid_cycle_numbers(cycle_number):
    with pytest.raises(TypeError):
        EngineCycle(cycle_number, [1.0, 2.0, 3.0], [1.0] * 21)


@pytest.mark.parametrize(
    "settings,sensors",
    [
        (None, [1.0] * 21),
        ([1.0, 2.0, 3.0], None),
        ([1.0, 2.0, 3.0], [1.0] * 20),
        ([1.0, 2.0], [1.0] * 21),
    ],
)
def test_engine_cycle_rejects_invalid_dimensions(settings, sensors):
    with pytest.raises((TypeError, ValueError)):
        EngineCycle(1, settings, sensors)


@pytest.mark.parametrize("value", [True, "1", None, complex(1, 2)])
def test_engine_cycle_rejects_non_real_measurements(value):
    with pytest.raises(TypeError):
        EngineCycle(1, [value, 2.0, 3.0], [1.0] * 21)


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_engine_cycle_rejects_non_finite_measurements(value):
    with pytest.raises(ValueError, match="finite"):
        EngineCycle(1, [1.0, 2.0, 3.0], [value] + [1.0] * 20)


def test_engine_cycle_sensor_index_validation():
    cycle = EngineCycle(1, [1.0, 2.0, 3.0], [float(i) for i in range(21)])

    assert cycle.get_sensor_data() == tuple(float(i) for i in range(21))
    assert cycle.get_sensor_data(0) == 0.0
    assert cycle.get_sensor_data(20) == 20.0

    for index in (True, False, 1.5, "1", None):
        if index is None:
            continue
        with pytest.raises(TypeError):
            cycle.get_sensor_data(index)

    for index in (-1, 21):
        with pytest.raises(IndexError):
            cycle.get_sensor_data(index)


def test_engine_cycle_properties_are_read_only():
    cycle = EngineCycle(1, [1.0, 2.0, 3.0], [1.0] * 21)

    assert cycle.cycle_number == 1
    assert cycle.operating_settings == (1.0, 2.0, 3.0)
    assert cycle.sensor_data == (1.0,) * 21

    with pytest.raises(AttributeError):
        cycle.cycle_number = 2

    with pytest.raises(AttributeError):
        cycle.sensor_data = ()


@pytest.mark.parametrize("sensor_id", [True, False, 1.5, "1", None])
def test_engine_sensor_rejects_invalid_id_types(sensor_id):
    with pytest.raises(TypeError):
        TemperatureSensor(sensor_id, 100.0)


@pytest.mark.parametrize("sensor_id", [0, -1])
def test_engine_sensor_rejects_nonpositive_ids(sensor_id):
    with pytest.raises(ValueError):
        TemperatureSensor(sensor_id, 100.0)


@pytest.mark.parametrize("measurement", [True, False, "100", None, 1 + 2j])
def test_engine_sensor_rejects_invalid_measurement_types(measurement):
    with pytest.raises(TypeError):
        TemperatureSensor(1, measurement)


@pytest.mark.parametrize(
    "measurement",
    [
        pytest.param(float("nan"), id="nan"),
        pytest.param(float("inf"), id="positive-infinity"),
        pytest.param(float("-inf"), id="negative-infinity"),
        pytest.param(10**10000, id="oversized-integer"),
    ],
)
def test_engine_sensor_rejects_non_finite_measurements(measurement):
    with pytest.raises(ValueError):
        TemperatureSensor(1, measurement)


def test_engine_sensor_registration_validation():
    engine = Engine(1)
    temperature = TemperatureSensor(1, 100.0)

    engine.add_sensor(temperature)
    assert engine.sensors == (temperature,)

    with pytest.raises(TypeError):
        engine.add_sensor(None)

    with pytest.raises(TypeError):
        engine.add_sensor("invalid")

    with pytest.raises(ValueError):
        engine.add_sensor(TemperatureSensor(1, 200.0))


@pytest.mark.parametrize("sensor_type", [None, "TemperatureSensor", 123, object()])
def test_engine_get_sensor_rejects_invalid_types(sensor_type):
    with pytest.raises(TypeError):
        Engine(1).get_sensor(sensor_type)


def test_engine_get_sensor_accepts_sensor_base_and_subclass():
    engine = Engine(1)
    temperature = TemperatureSensor(1, 100.0)
    engine.add_sensor(temperature)

    assert engine.get_sensor(TemperatureSensor) is temperature
    assert engine.get_sensor(EngineSensor) is temperature
    assert engine.get_sensor(PressureSensor) is None


@pytest.mark.parametrize("cycle_number", [True, False, 1.5, "1", None])
def test_engine_get_cycle_rejects_invalid_types(cycle_number):
    with pytest.raises(TypeError):
        Engine(1).get_cycle(cycle_number)


@pytest.mark.parametrize("cycle_number", [0, -1])
def test_engine_get_cycle_rejects_nonpositive_numbers(cycle_number):
    with pytest.raises(ValueError):
        Engine(1).get_cycle(cycle_number)

if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
