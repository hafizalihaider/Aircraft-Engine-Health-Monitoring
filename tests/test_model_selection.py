import pytest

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


def test_load_predictor_does_not_recover_when_loading_succeeds(monkeypatch):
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
def test_load_predictor_recovers_after_loading_failure(
    monkeypatch,
    loading_error,
):
    predictor = object()
    attempts = {"count": 0}
    recovery_calls = []

    def mocked_loader(subset):
        attempts["count"] += 1

        if attempts["count"] == 1:
            raise loading_error

        return predictor

    monkeypatch.setattr(main, "_load_selected_predictor", mocked_loader)
    monkeypatch.setattr(
        main,
        "_recover_selected_model",
        lambda subset: recovery_calls.append(subset),
    )

    result = main.load_predictor("FD001")

    assert result is predictor
    assert attempts["count"] == 2
    assert recovery_calls == ["FD001"]


def test_load_predictor_reports_recovery_failure(monkeypatch):
    original_error = FileNotFoundError("Selected artifact is missing")
    recovery_error = RuntimeError("Candidate comparison failed")

    monkeypatch.setattr(
        main,
        "_load_selected_predictor",
        lambda subset: (_ for _ in ()).throw(original_error),
    )

    monkeypatch.setattr(
        main,
        "_recover_selected_model",
        lambda subset: (_ for _ in ()).throw(recovery_error),
    )

    with pytest.raises(RuntimeError) as exc_info:
        main.load_predictor("FD001")

    assert exc_info.value.__cause__ is recovery_error
