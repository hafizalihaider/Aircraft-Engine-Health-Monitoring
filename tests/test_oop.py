
from src.engine import Engine
from src.engine_cycle import EngineCycle
from src.engine_sensor import EngineSensor, TemperatureSensor, PressureSensor, SpeedSensor
from src.health_monitor import HealthMonitor
from src.rul_predictor import RULPredictor
from sklearn.linear_model import LinearRegression
from sklearn.base import RegressorMixin
import pandas as pd
import joblib
import numpy as np
from pathlib import Path


def test_engine():
    engine = Engine(1)
    cycle = EngineCycle(1, [0.1, 0.2, 0.3], [100.0] * 21)

    engine.add_cycle(cycle)

    assert engine.unit_id == 1
    assert engine.get_cycle(1) is cycle
    assert len(engine.cycles) == 1

    print("Engine and EngineCycle: PASS")


def test_sensor_inheritance():
    assert issubclass(TemperatureSensor, EngineSensor)
    assert issubclass(PressureSensor, EngineSensor)
    assert issubclass(SpeedSensor, EngineSensor)

    try:
        EngineSensor(1, 100.0)
    except TypeError:
        pass
    else:
        raise AssertionError("Abstract EngineSensor was instantiated")

    temperature = TemperatureSensor(1, 100.0)
    pressure = PressureSensor(2, 200.0)
    speed = SpeedSensor(3, 300.0)

    assert temperature.get_measurement() == 212.0
    assert abs(pressure.get_measurement() - 29.00754) < 0.0001
    assert abs(speed.get_measurement() - 31.41593) < 0.0001

    print("Inheritance, abstraction and polymorphism: PASS")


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

    print("HealthMonitor integration: PASS")


def test_engine_cycle_validation():
    valid_settings = [1.0, 2.0, 3.0]
    valid_sensors = [float(i) for i in range(21)]

    invalid_cases = [
        (0, valid_settings, valid_sensors),
        (-1, valid_settings, valid_sensors),
        (1, [1.0, 2.0], valid_sensors),
        (1, valid_settings, valid_sensors[:20]),
        (1, valid_settings, [float("nan")] + valid_sensors[1:])
    ]

    for cycle_number, settings, sensors in invalid_cases:
        try:
            EngineCycle(cycle_number, settings, sensors)
        except ValueError:
            continue
        else:
            raise AssertionError(f"Invalid cycle accepted: {cycle_number}")

    print("EngineCycle input validation: PASS")


def test_engine_validation():
    invalid_ids = [0, -1, 1.5, True, "1"]

    for unit_id in invalid_ids:
        try:
            Engine(unit_id)
        except ValueError:
            continue
        else:
            raise AssertionError(f"Invalid engine ID accepted: {unit_id}")

    engine = Engine(1)

    try:
        engine.cycles.append("invalid")
    except AttributeError:
        pass
    else:
        raise AssertionError("External modification of cycles was allowed")

    try:
        engine.sensors.append("invalid")
    except AttributeError:
        pass
    else:
        raise AssertionError("External modification of sensors was allowed")

    print("Engine encapsulation and validation: PASS")


def test_sensor_validation():
    invalid_cases = [
        (0, 100.0),
        (-1, 100.0),
        (1.5, 100.0),
        (True, 100.0),
        (1, float("nan")),
        (1, float("inf")),
        (1, "100")
    ]

    for sensor_id, measurement in invalid_cases:
        try:
            TemperatureSensor(sensor_id, measurement)
        except ValueError:
            continue
        else:
            raise AssertionError(
                f"Invalid sensor data accepted: ID={sensor_id}, measurement={measurement}"
            )

    sensor = TemperatureSensor(1, 100.0)

    assert sensor.sensor_id == 1
    assert sensor.measurements == 100.0
    assert sensor.get_measurement() == 212.0

    print("Sensor encapsulation and validation: PASS")


def test_health_monitor_validation():
    invalid_objects = [None, "engine", 123, []]

    for obj in invalid_objects:
        try:
            HealthMonitor(obj)
        except TypeError:
            continue
        else:
            raise AssertionError(f"Invalid engine accepted: {obj}")

    engine = Engine(1)
    monitor = HealthMonitor(engine)

    assert monitor.engine is engine

    print("HealthMonitor encapsulation and validation: PASS")


def test_rul_predictor():
    invalid_models = [None, "model", 123, []]

    for model in invalid_models:
        try:
            RULPredictor(model)
        except TypeError:
            continue
        else:
            raise AssertionError(f"Invalid model accepted: {model}")

    model = LinearRegression()
    predictor = RULPredictor(model)

    X_train = [[1], [2], [3], [4], [5]]
    y_train = [100, 80, 60, 40, 20]

    predictor.train(X_train, y_train)
    predictions = predictor.predict([[6]])

    assert len(predictions) == 1
    assert predictions[0] < 20

    print("RULPredictor validation and prediction: PASS")


def test_saved_model_integration():
    feature_columns = (
        ["cycle"]
        + [f"setting_{i}" for i in range(1, 4)]
        + [f"sensor_{i}" for i in range(1, 22)]
    )

    columns = ["unit_id", "cycle"] + [
        f"setting_{i}" for i in range(1, 4)
    ] + [f"sensor_{i}" for i in range(1, 22)]

    for dataset in ["FD001", "FD002", "FD003", "FD004"]:
        model_path = Path("models") / f"{dataset}_capped125_random_forest.joblib"
        data_path = Path("dataset/CMAPSSData") / f"test_{dataset}.txt"

        predictor = joblib.load(model_path)

        assert isinstance(predictor, RULPredictor)
        assert isinstance(predictor.model, RegressorMixin)

        data = pd.read_csv(data_path, sep=r"\s+", header=None, names=columns)
        last_cycles = data.groupby("unit_id", sort=True).tail(1)

        X = last_cycles[feature_columns]
        predictions = predictor.predict(X)

        assert len(predictions) == last_cycles["unit_id"].nunique()
        assert np.isfinite(predictions).all()

        print(f"{dataset}: {len(predictions)} engine RUL predictions: PASS")


def test_real_dataset_integration(dataset_name):
    columns = ["unit_id", "cycle"] + [
        f"setting_{i}" for i in range(1, 4)
    ] + [f"sensor_{i}" for i in range(1, 22)]

    path = Path("dataset/CMAPSSData") / f"train_{dataset_name}.txt"
    df = pd.read_csv(path, sep=r"\s+", header=None, names=columns)

    unit_id = int(df["unit_id"].iloc[0])
    engine_data = df[df["unit_id"] == unit_id]

    engine = Engine(unit_id)

    for _, row in engine_data.iterrows():
        cycle = EngineCycle(
            int(row["cycle"]),
            row[["setting_1", "setting_2", "setting_3"]].tolist(),
            row[[f"sensor_{i}" for i in range(1, 22)]].tolist()
        )
        engine.add_cycle(cycle)

    monitor = HealthMonitor(engine)
    measurements = monitor.get_sensor_measurements()
    trends = monitor.get_sensor_trends()

    assert len(engine.cycles) == len(engine_data)
    assert len(measurements) == len(engine_data)
    assert all(len(values) == 21 for values in measurements.values())
    assert len(trends) == 21

    print(
        f"{dataset_name}: Engine {unit_id}, "
        f"{len(engine.cycles)} cycles, 21 sensors: PASS"
    )

def test_polymorphism():
    sensors = [
        TemperatureSensor(1, 100.0),
        PressureSensor(2, 200.0),
        SpeedSensor(3, 300.0)
    ]

    results = [sensor.get_measurement() for sensor in sensors]

    expected = [212.0, 29.00754, 31.4159265359]

    assert len(results) == 3

    for actual, target in zip(results, expected):
        assert abs(actual - target) < 0.0001

    print("Common-interface polymorphism: PASS")

if __name__ == "__main__":
    test_engine()
    test_sensor_inheritance()
    test_composition_and_monitor()
    test_engine_cycle_validation()
    test_engine_validation()
    test_sensor_validation()
    test_health_monitor_validation()
    test_rul_predictor()
    test_saved_model_integration()
    test_polymorphism()

    for dataset in ["FD001", "FD002", "FD003", "FD004"]:
        test_real_dataset_integration(dataset)

    print("\nAll OOP tests passed.")
