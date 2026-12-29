
import joblib
import numpy as np
import pandas as pd
import pytest

from pathlib import Path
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

DATASET_DIRECTORY = Path("dataset/CMAPSSData")
MODEL_DIRECTORY = Path("models")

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


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
