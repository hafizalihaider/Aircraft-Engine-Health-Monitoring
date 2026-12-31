
"""
Centralized application error handling.

Responsibilities:
    1. Configure application logging.
    2. Capture uncaught Python exceptions.
    3. Capture uncaught background-thread exceptions.
    4. Provide a common interface for reporting application errors.
    5. Forward user-friendly error notifications to the GUI callback.

The module deliberately avoids importing PySide6 so that importing the
error handler does not depend on the GUI runtime.
"""

from __future__ import annotations

import logging
import os
import sys
import tempfile
import threading

from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import Callable, Optional, Type


# ============================================================
# APPLICATION CONFIGURATION
# ============================================================

PROJECT_DIR = Path(__file__).resolve().parent.parent

LOG_DIRECTORY = PROJECT_DIR / "logs"
LOG_FILE = LOG_DIRECTORY / "application.log"

LOGGER_NAME = "AircraftEngineHealthMonitoring"

MAX_LOG_SIZE = 5 * 1024 * 1024
BACKUP_COUNT = 5

NotificationCallback = Callable[[str, str, str], None]


# ============================================================
# CENTRAL ERROR HANDLER
# ============================================================

class ErrorHandler:
    """
    Central application error handler.

    User-facing notifications are forwarded through a registered callback.

    Callback signature:

        callback(title, message, level)

    Supported notification levels:

        error
        warning
        info
    """

    def __init__(
        self,
        project_directory: Optional[Path] = None,
    ):

        self.project_directory = Path(
            project_directory or PROJECT_DIR
        ).resolve()

        self.log_directory = (
            self.project_directory / "logs"
        )

        self.log_file = (
            self.log_directory / "application.log"
        )

        self.logger = logging.getLogger(LOGGER_NAME)

        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False

        self._notification_callback = None
        self._callback_lock = threading.RLock()

        self._logging_initialized = False

        self._original_sys_excepthook = sys.excepthook

        self._original_threading_excepthook = getattr(
            threading,
            "excepthook",
            None,
        )

        self._original_unraisablehook = getattr(
            sys,
            "unraisablehook",
            None,
        )

        self._exception_hooks_installed = False

        self.initialize_logging()

    # ========================================================
    # LOGGING INITIALIZATION
    # ========================================================

    def initialize_logging(self) -> bool:
        """
        Initialize rotating file logging.

        If the project log directory is unavailable, attempt to use
        the operating system's temporary directory.

        Logging failure must never prevent application startup.
        """

        if self._logging_initialized:
            return True

        formatter = logging.Formatter(
            fmt=(
                "%(asctime)s | "
                "%(levelname)-8s | "
                "%(threadName)s | "
                "%(name)s | "
                "%(message)s"
            ),
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        # Preserve unrelated handlers while ensuring file logging exists.
        file_handlers = [
            handler
            for handler in self.logger.handlers
            if isinstance(handler, RotatingFileHandler)
        ]

        if not file_handlers:

            handler = self._create_file_handler()

            if handler is None:
                self._logging_initialized = False
                return False

            handler.setFormatter(formatter)
            self.logger.addHandler(handler)

        self._logging_initialized = any(
            isinstance(handler, RotatingFileHandler)
            for handler in self.logger.handlers
        )

        if not self._logging_initialized:
            return False

        self.logger.info(
            "Application error handler initialized."
        )

        return True

    def _create_file_handler(self):
        """
        Create the rotating log file handler.

        Fall back to the temporary directory if the project
        directory cannot be written.
        """

        directories = [
            self.log_directory,
            Path(tempfile.gettempdir())
            / "AircraftEngineHealthMonitoring"
            / "logs",
        ]

        for directory in directories:

            try:

                directory.mkdir(
                    parents=True,
                    exist_ok=True,
                )

                log_path = (
                    directory / "application.log"
                )

                handler = RotatingFileHandler(
                    filename=str(log_path),
                    maxBytes=MAX_LOG_SIZE,
                    backupCount=BACKUP_COUNT,
                    encoding="utf-8",
                    delay=False,
                )

                self.log_file = log_path

                return handler

            except (OSError, PermissionError):

                continue

        return None

    # ========================================================
    # GUI NOTIFICATION CALLBACK
    # ========================================================

    def set_notification_callback(
        self,
        callback: Optional[NotificationCallback],
    ) -> None:
        """
        Register or remove the GUI notification callback.

        The GUI will register a callback that displays the
        existing GlassNotification component.
        """

        with self._callback_lock:

            if callback is not None and not callable(callback):

                raise TypeError(
                    "Notification callback must be callable."
                )

            self._notification_callback = callback

    def _notify_gui(
        self,
        title: str,
        message: str,
        level: str,
    ) -> bool:
        """
        Forward a notification to the registered GUI callback.

        Callback failures are logged without recursively invoking
        the callback.
        """

        with self._callback_lock:

            callback = self._notification_callback

        if callback is None:
            return False

        try:

            callback(
                str(title),
                str(message),
                str(level).lower(),
            )

            return True

        except Exception:

            self.logger.exception(
                "The GUI error notification callback failed."
            )

            return False

    # ========================================================
    # GENERAL ERROR REPORTING
    # ========================================================

    def report_error(
        self,
        title: str,
        message: str,
        level: str = "error",
        exception: Optional[BaseException] = None,
        show_notification: bool = True,
    ) -> bool:
        """
        Report an application error.

        Args:
            title:
                Short user-facing notification title.

            message:
                Readable explanation of the problem.

            level:
                error, warning, or info.

            exception:
                Optional underlying exception for technical logging.

            show_notification:
                Whether to forward the message to the GUI.

        Returns:
            True if the GUI notification was delivered.
            False if no callback is registered or notification failed.
        """

        title = str(title).strip() or "Application Error"

        message = (
            str(message).strip()
            or "An unexpected application error occurred."
        )

        level = str(level).lower().strip()

        if level not in ("error", "warning", "info"):

            level = "error"

        log_message = f"{title}: {message}"

        if exception is not None:

            self.logger.error(
                log_message,
                exc_info=(
                    type(exception),
                    exception,
                    exception.__traceback__,
                ),
            )

        elif level == "warning":

            self.logger.warning(log_message)

        elif level == "info":

            self.logger.info(log_message)

        else:

            self.logger.error(log_message)

        if not show_notification:
            return False

        return self._notify_gui(
            title,
            message,
            level,
        )

    # ========================================================
    # EXCEPTION REPORTING
    # ========================================================

    def report_exception(
        self,
        exception: BaseException,
        title: str = "Unexpected Application Error",
        message: Optional[str] = None,
        source: str = "Application",
        show_notification: bool = True,
    ) -> bool:
        """
        Report an exception with its complete traceback.

        The traceback is written to the log file.

        The GUI receives only the readable message.
        """

        if not isinstance(exception, BaseException):

            raise TypeError(
                "exception must be an exception instance."
            )

        readable_message = (
            message
            or (
                f"An unexpected error occurred in {source}. "
                "The technical details have been recorded "
                "in the application log."
            )
        )

        self.logger.error(
            "Unhandled exception in %s: %s",
            source,
            exception,
            exc_info=(
                type(exception),
                exception,
                exception.__traceback__,
            ),
        )

        if not show_notification:
            return False

        return self._notify_gui(
            title,
            readable_message,
            "error",
        )

    # ========================================================
    # GLOBAL PYTHON EXCEPTION HOOK
    # ========================================================

    def install_exception_hooks(self) -> None:
        """
        Install handlers for uncaught Python exceptions.

        This must be called after the application error handler
        has been initialized.
        """

        if self._exception_hooks_installed:
            return

        sys.excepthook = self._handle_uncaught_exception

        if hasattr(threading, "excepthook"):

            threading.excepthook = (
                self._handle_thread_exception
            )

        if hasattr(sys, "unraisablehook"):

            sys.unraisablehook = (
                self._handle_unraisable_exception
            )

        self._exception_hooks_installed = True

        self.logger.info(
            "Global Python exception hooks installed."
        )

    def _handle_uncaught_exception(
        self,
        exception_type: Type[BaseException],
        exception: BaseException,
        traceback: Optional[TracebackType],
    ) -> None:
        """
        Handle uncaught exceptions on the main Python thread.
        """

        if issubclass(exception_type, KeyboardInterrupt):

            self._original_sys_excepthook(
                exception_type,
                exception,
                traceback,
            )

            return

        self.logger.critical(
            "Uncaught main-thread exception.",
            exc_info=(
                exception_type,
                exception,
                traceback,
            ),
        )

        self._notify_gui(
            "Application Error",
            (
                "An unexpected application error occurred. "
                "Technical details have been recorded in "
                "the application log."
            ),
            "error",
        )

        self._original_sys_excepthook(
            exception_type,
            exception,
            traceback,
        )

    # ========================================================
    # BACKGROUND THREAD EXCEPTION HOOK
    # ========================================================

    def _handle_thread_exception(self, args) -> None:
        """
        Handle uncaught exceptions from Python background threads.
        """

        thread_name = (
            args.thread.name
            if args.thread is not None
            else "Unknown thread"
        )

        self.logger.critical(
            "Uncaught exception in background thread: %s",
            thread_name,
            exc_info=(
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
            ),
        )

        self._notify_gui(
            "Background Operation Failed",
            (
                f"The background operation '{thread_name}' "
                "encountered an unexpected error. "
                "Technical details have been recorded."
            ),
            "error",
        )

        if callable(self._original_threading_excepthook):
            self._original_threading_excepthook(args)

    # ========================================================
    # UNRAISABLE EXCEPTION HOOK
    # ========================================================

    def _handle_unraisable_exception(self, args) -> None:
        """
        Handle exceptions that Python cannot propagate normally.
        """

        self.logger.error(
            "Unraisable exception occurred: %s",
            args.err_msg or "Unknown error",
            exc_info=(
                args.exc_type,
                args.exc_value,
                args.exc_traceback,
            ),
        )

        self._notify_gui(
            "Internal Application Error",
            (
                "An internal operation failed unexpectedly. "
                "Technical details have been recorded."
            ),
            "error",
        )

        if callable(self._original_unraisablehook):
            self._original_unraisablehook(args)


# ============================================================
# SHARED APPLICATION ERROR HANDLER
# ============================================================

_error_handler: Optional[ErrorHandler] = None

_error_handler_lock = threading.RLock()


def initialize_error_handler(
    project_directory: Optional[Path] = None,
) -> ErrorHandler:
    """
    Initialize and return the shared application error handler.

    Safe to call multiple times.
    """

    global _error_handler

    with _error_handler_lock:

        if _error_handler is None:

            _error_handler = ErrorHandler(
                project_directory=project_directory,
            )

        return _error_handler


def get_error_handler() -> ErrorHandler:
    """
    Return the shared error handler.

    Initialize it automatically if necessary.
    """

    return initialize_error_handler()


def report_error(
    title: str,
    message: str,
    level: str = "error",
    exception: Optional[BaseException] = None,
    show_notification: bool = True,
) -> bool:
    """
    Shared application-level error reporting function.
    """

    return get_error_handler().report_error(
        title=title,
        message=message,
        level=level,
        exception=exception,
        show_notification=show_notification,
    )


def report_exception(
    exception: BaseException,
    title: str = "Unexpected Application Error",
    message: Optional[str] = None,
    source: str = "Application",
    show_notification: bool = True,
) -> bool:
    """
    Shared application-level exception reporting function.
    """

    return get_error_handler().report_exception(
        exception=exception,
        title=title,
        message=message,
        source=source,
        show_notification=show_notification,
    )


def install_global_exception_handlers() -> ErrorHandler:
    """
    Initialize the error handler and install global exception hooks.
    """

    handler = initialize_error_handler()

    handler.install_exception_hooks()

    return handler
