import sys
from pathlib import Path

import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import compare_model
import main


def test_select_best_model_uses_lowest_mae():
    results = [
        {"model_name": "Random Forest", "slug": "random_forest", "mae": 12.0, "rmse": 15.0},
        {"model_name": "SVR", "slug": "svr", "mae": 9.0, "rmse": 13.0},
        {"model_name": "XGBoost", "slug": "xgboost", "mae": 11.0, "rmse": 14.0},
    ]

    selected = compare_model.select_best_model(results)

    assert selected["model_name"] == "SVR"


def test_select_best_model_uses_rmse_as_first_tiebreaker():
    results = [
        {"model_name": "Random Forest", "slug": "random_forest", "mae": 9.0, "rmse": 12.0},
        {"model_name": "SVR", "slug": "svr", "mae": 9.0, "rmse": 10.0},
    ]

    selected = compare_model.select_best_model(results)

    assert selected["model_name"] == "SVR"


def test_select_best_model_uses_slug_as_final_tiebreaker():
    results = [
        {"model_name": "XGBoost", "slug": "xgboost", "mae": 9.0, "rmse": 10.0},
        {"model_name": "Random Forest", "slug": "random_forest", "mae": 9.0, "rmse": 10.0},
    ]

    selected = compare_model.select_best_model(results)

    assert selected["slug"] == "random_forest"


def test_select_best_model_rejects_empty_results():
    with pytest.raises(RuntimeError, match="No candidate models"):
        compare_model.select_best_model([])


def test_load_predictor_returns_selected_predictor(monkeypatch):
    predictor = object()
    recovery_called = False

    monkeypatch.setattr(
        main,
        "_load_selected_predictor",
        lambda subset: predictor,
    )

    def unexpected_recovery(subset):
        nonlocal recovery_called
        recovery_called = True

    monkeypatch.setattr(main, "_recover_selected_model", unexpected_recovery)

    assert main.load_predictor("FD001") is predictor
    assert recovery_called is False


@pytest.mark.parametrize(
    "loading_error",
    [
        FileNotFoundError("Selected artifact is missing"),
        ValueError("Selected artifact is invalid"),
    ],
)
def test_load_predictor_propagates_loading_failure(
    monkeypatch,
    loading_error,
):
    recovery_calls = []

    monkeypatch.setattr(
        main,
        "_load_selected_predictor",
        lambda subset: (_ for _ in ()).throw(loading_error),
    )

    monkeypatch.setattr(
        main,
        "_recover_selected_model",
        lambda subset: recovery_calls.append(subset),
    )

    with pytest.raises(type(loading_error)) as exc_info:
        main.load_predictor("FD001")

    assert exc_info.value is loading_error
    assert recovery_calls == []


def test_load_predictor_does_not_retry_after_failure(monkeypatch):
    attempts = {"count": 0}

    def failing_loader(subset):
        attempts["count"] += 1
        raise FileNotFoundError("Selected artifact is missing")

    monkeypatch.setattr(main, "_load_selected_predictor", failing_loader)

    with pytest.raises(FileNotFoundError):
        main.load_predictor("FD001")

    assert attempts["count"] == 1

if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
