import logging
import sys
import threading
from pathlib import Path

import pytest

PROJECT_DIR = Path(__file__).resolve().parents[1]

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))

from src.error_handler import ErrorHandler, LOGGER_NAME


@pytest.fixture(autouse=True)
def isolate_error_logger():
    logger = logging.getLogger(LOGGER_NAME)

    original_handlers = logger.handlers[:]
    original_level = logger.level
    original_propagate = logger.propagate
    original_disabled = logger.disabled

    for handler in original_handlers:
        logger.removeHandler(handler)

    yield

    for handler in logger.handlers[:]:
        logger.removeHandler(handler)

        if handler not in original_handlers:
            handler.close()

    for handler in original_handlers:
        logger.addHandler(handler)

    logger.setLevel(original_level)
    logger.propagate = original_propagate
    logger.disabled = original_disabled


def test_logging_falls_back_when_project_log_path_is_unusable(
    tmp_path,
    monkeypatch,
):
    project_directory = tmp_path / "project"
    log_directory = project_directory / "logs"
    log_directory.mkdir(parents=True)

    (log_directory / "application.log").mkdir()

    fallback_root = tmp_path / "fallback"

    monkeypatch.setattr(
        "src.error_handler.tempfile.gettempdir",
        lambda: str(fallback_root),
    )

    error_handler = ErrorHandler(project_directory)

    expected_log_path = (
        fallback_root
        / "AircraftEngineHealthMonitoring"
        / "logs"
        / "application.log"
    )

    assert error_handler.log_file == expected_log_path
    assert expected_log_path.is_file()
    assert error_handler._logging_initialized


def test_report_error_normalizes_and_delivers_notification(tmp_path):
    handler = ErrorHandler(tmp_path)
    notifications = []

    handler.set_notification_callback(
        lambda *args: notifications.append(args)
    )

    result = handler.report_error(
        "  ",
        "  Dataset unavailable  ",
        level="INVALID",
    )

    assert result is True
    assert notifications == [
        (
            "Application Error",
            "Dataset unavailable",
            "error",
        )
    ]


def test_notification_callback_failure_does_not_escape(tmp_path):
    handler = ErrorHandler(tmp_path)

    def failing_callback(*args):
        raise RuntimeError("GUI callback failure")

    handler.set_notification_callback(failing_callback)

    result = handler.report_error(
        "Test",
        "Notification failure",
    )

    assert result is False

    for log_handler in handler.logger.handlers:
        log_handler.flush()

    log_contents = handler.log_file.read_text(encoding="utf-8")

    assert "GUI error notification callback failed" in log_contents
    assert "GUI callback failure" in log_contents


def test_report_exception_records_traceback(tmp_path):
    handler = ErrorHandler(tmp_path)
    notifications = []

    handler.set_notification_callback(
        lambda *args: notifications.append(args)
    )

    try:
        raise ValueError("deliberate test exception")
    except ValueError as exc:
        result = handler.report_exception(
            exc,
            title="Test Failure",
            message="Readable failure message",
            source="RegressionTest",
        )

    assert result is True
    assert notifications == [
        (
            "Test Failure",
            "Readable failure message",
            "error",
        )
    ]

    for log_handler in handler.logger.handlers:
        log_handler.flush()

    log_contents = handler.log_file.read_text(encoding="utf-8")

    assert "Unhandled exception in RegressionTest" in log_contents
    assert "ValueError: deliberate test exception" in log_contents


def test_exception_hook_installation_is_idempotent(
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(
        threading,
        "excepthook",
        threading.excepthook,
    )
    monkeypatch.setattr(
        sys,
        "unraisablehook",
        sys.unraisablehook,
    )

    handler = ErrorHandler(tmp_path)

    handler.install_exception_hooks()

    installed_sys_hook = sys.excepthook
    installed_thread_hook = threading.excepthook
    installed_unraisable_hook = sys.unraisablehook

    assert installed_sys_hook == handler._handle_uncaught_exception
    assert installed_thread_hook == handler._handle_thread_exception
    assert installed_unraisable_hook == handler._handle_unraisable_exception

    handler.install_exception_hooks()

    assert sys.excepthook == installed_sys_hook
    assert threading.excepthook == installed_thread_hook
    assert sys.unraisablehook == installed_unraisable_hook


def test_keyboard_interrupt_is_delegated_to_original_hook(
    tmp_path,
    monkeypatch,
):
    calls = []

    def original_hook(exception_type, exception, traceback):
        calls.append((exception_type, exception, traceback))

    monkeypatch.setattr(sys, "excepthook", original_hook)

    handler = ErrorHandler(tmp_path)
    exception = KeyboardInterrupt()

    handler._handle_uncaught_exception(
        KeyboardInterrupt,
        exception,
        None,
    )

    assert calls == [
        (KeyboardInterrupt, exception, None)
    ]


def test_unrelated_logger_handler_does_not_suppress_file_logging(tmp_path):
    logger = logging.getLogger(LOGGER_NAME)
    logger.addHandler(logging.StreamHandler())

    handler = ErrorHandler(tmp_path)

    handler.logger.info("file handler verification")

    assert handler.log_file.is_file()

    for log_handler in handler.logger.handlers:
        log_handler.flush()

    assert "file handler verification" in (
        handler.log_file.read_text(encoding="utf-8")
    )


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-v"]))
