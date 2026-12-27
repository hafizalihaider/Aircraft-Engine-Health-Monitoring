import sys
import traceback
from PySide6.QtCore import (
    Qt, QTimer, QThread, Signal, QObject, QEvent
)
from PySide6.QtWidgets import (
    QMainWindow,
    QVBoxLayout,
    QGridLayout,
    QWidget,
    QStackedWidget,
    QSizePolicy,
    QApplication,
    QMainWindow
)
import ctypes
from ctypes import wintypes
from gui.engine_3d_panel import Engine3DPanel
from gui.background import BackgroundWidget
from gui.header_panel import HeaderPanel
from gui.engine_cycle_panel import EngineCyclePanel
from gui.rotary_cycle_panel import RotaryCyclePanel
from gui.workspace_panels import (
    EngineSelectionPanel,
    show_glass_notification,
)
from gui.prediction_history_panel import PredictionHistoryPanel
from gui.dashboard_panels import (
    DashboardPanel,
    SensorValuesPanel,
    SensorTrendPanel,
    PythonConsolePanel,
)
from gui.custom_title_bar import CustomTitleBar
from main import (
    initialize_runtime,
    load_dataset,
    predict_engine,
    get_prediction_history,
    import_prediction_records,
    delete_prediction_records,
    delete_all_prediction_records,
    drain_startup_issues,
)


# =============================================================
# BACKGROUND STARTUP / REFRESH WORKER
# =============================================================

class ErrorNotificationBridge(QObject):
    notification_requested = Signal(str, str, str)

class StartupHealthWorker(QThread):
    """
    Performs actual subsystem checks outside the GUI thread.

    Dataset:
        Loads and validates all required datasets.

    Analysis:
        Loads each model and executes sample inference.

    History:
        Initializes the database and executes a real history query.
    """

    completed = Signal(object, object, object, object)

    def run(self):
        report = {}
        issues = []
        history_records = None
        history_error = None

        try:
            report = initialize_runtime()

            issues = drain_startup_issues() or []

            if report.get("history") is True:
                try:
                    history_records = get_prediction_history(
                        limit=100
                    )
                except Exception as exc:
                    history_error = str(exc)
                    report["history"] = False
                    report["online"] = False

                    issues.append({
                        "component": "History",
                        "message": (
                            "The history query failed while retrieving "
                            f"records: {exc}"
                        ),
                    })

        except Exception as exc:
            try:
                issues = drain_startup_issues() or []
            except Exception:
                issues = []

            issues.append({
                "component": "Application startup",
                "message": str(exc),
            })

            report = {
                "database": False,
                "datasets": False,
                "models": False,
                "analysis": False,
                "history": False,
                "history_error": str(exc),
                "online": False,
                "datasets_by_subset": {},
                "models_by_subset": {},
                "analysis_by_subset": {},
            }

            history_error = str(exc)

        self.completed.emit(
            report,
            issues,
            history_records,
            history_error,
        )


# =============================================================
# MAIN WINDOW
# =============================================================

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self._error_notification_bridge = ErrorNotificationBridge(self)

        self._error_notification_bridge.notification_requested.connect(
            self._show_notification
        )

        from src.error_handler import get_error_handler

        self._error_handler = get_error_handler()

        self._error_handler.set_notification_callback(
            self._error_notification_bridge.notification_requested.emit
        )

        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowType.FramelessWindowHint
        )

        self.setWindowTitle(
            "Aircraft Health Monitoring System"
        )
        self.resize(1440, 900)
        self.setMinimumSize(1180, 700)

        # -----------------------------------------------------
        # GLOBAL HEALTH STATES
        # -----------------------------------------------------

        self.dataset_state = "checking"
        self.analysis_state = "checking"
        self.history_state = "checking"

        self.runtime_health = {}
        self.startup_issues = []

        self._startup_worker = None
        self._refresh_pending = False
        self._closing = False

        self._failed_notifications_shown = False
        self._history_error_notified = False

        # -----------------------------------------------------
        # CURRENT ENGINE ANALYSIS
        # -----------------------------------------------------

        self.engine_ids = set()
        self.current_subset = ""
        self.current_unit_id = None
        self.current_result = None

        # Last prediction explicitly applied by the user.
        self.applied_result = None
        self.pending_cycle = None

        # -----------------------------------------------------
        # BUILD GUI BEFORE STARTING EXPENSIVE CHECKS
        # -----------------------------------------------------

        self._build_application()
        self._connect_signals()

        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

        self.header.set_system_checking()

        self._apply_system_control_policy(
            checking=True
        )

        self.dashboard.log_message(
            "Application interface initialized. "
            "System health checks are pending."
        )

        # Allow the first frame to render CHECKING before
        # loading datasets and deserializing machine-learning models.
        QTimer.singleShot(
            150,
            self._start_startup_checks
        )

    # =========================================================
    # BACKGROUND HEALTH CHECK MANAGEMENT
    # =========================================================

    def _start_startup_checks(self):
        """Start the initial health check or a requested refresh."""

        if self._closing:
            return

        if (
            self._startup_worker is not None
            and self._startup_worker.isRunning()
        ):
            self._refresh_pending = True
            return

        self._set_all_components_checking()

        worker = StartupHealthWorker(self)
        self._startup_worker = worker

        worker.completed.connect(
            self._on_startup_checks_completed
        )

        worker.finished.connect(
            self._on_startup_worker_finished
        )

        worker.finished.connect(
            worker.deleteLater
        )

        worker.start()

        self.dashboard.log_message(
            "System health checks started."
        )

    def refresh_system(self):
        """
        Refresh all three subsystems.

        If a check is already running, queue one additional
        complete check instead of creating overlapping workers.
        """

        if self._closing:
            return

        if (
            self._startup_worker is not None
            and self._startup_worker.isRunning()
        ):
            self._refresh_pending = True

            self._show_notification(
                "System Check Already Running",
                "Another system check has been requested. "
                "It will run after the current check finishes.",
                "info",
            )
            return

        self._failed_notifications_shown = False
        self._history_error_notified = False

        self.dashboard.log_message(
            "Manual system health refresh requested."
        )

        self._start_startup_checks()

    def _set_all_components_checking(self):
        """Set all indicators to CHECKING before real validation."""

        self.dataset_state = "checking"
        self.analysis_state = "checking"
        self.history_state = "checking"

        self.header.set_system_checking()

        self._apply_system_control_policy(
            checking=True
        )

    def _on_startup_checks_completed(
        self,
        report,
        issues,
        history_records,
        history_error,
    ):
        """Apply actual background-check results to the GUI."""

        self.runtime_health = (
            report if isinstance(report, dict) else {}
        )

        self.startup_issues = (
            issues if isinstance(issues, list) else []
        )

        self.dataset_state = (
            "ready"
            if self.runtime_health.get("datasets") is True
            else "error"
        )

        self.analysis_state = (
            "ready"
            if self.runtime_health.get("analysis") is True
            else "error"
        )

        self.history_state = (
            "ready"
            if self.runtime_health.get("history") is True
            else "error"
        )

        # Update the header only from actual startup/refresh results.
        self.header.set_component_status(
            "dataset",
            self.dataset_state,
        )

        self.header.set_component_status(
            "analysis",
            self.analysis_state,
        )

        self.header.set_component_status(
            "history",
            self.history_state,
        )

        if history_records is not None:
            self.history_panel.set_records(
                history_records
            )

        elif self.history_state == "error":
            self.history_panel.set_records([])

        # A failed Dataset check invalidates an existing selection.
        if self.dataset_state != "ready":
            self.selection_panel.reset_panel()

            self.current_subset = ""
            self.engine_ids.clear()

            self.header.clear_context()
            self._clear_analysis()

        # A failed Analysis check invalidates existing predictions.
        if self.analysis_state != "ready":
            self._clear_analysis()

        self._apply_system_control_policy(
            checking=False
        )

        self._log_startup_report()

        self._display_subsystem_failures(
            history_error
        )

    def _on_startup_worker_finished(self):
        """Release the finished worker and process a queued refresh."""

        self._startup_worker = None

        if self._closing:
            return

        if self._refresh_pending:
            self._refresh_pending = False

            QTimer.singleShot(
                150,
                self._start_startup_checks
            )

    # =========================================================
    # SYSTEM CONTROL POLICY
    # =========================================================


    def _apply_system_control_policy(
        self,
        checking=False,
    ):
        """
        Centralized availability policy for application controls.

        History and Refresh remain independently accessible.
        Analysis-dependent panels remain disabled until a valid
        engine prediction is available.
        """

        dataset_ready = (
            self.dataset_state == "ready"
        )

        analysis_ready = (
            self.analysis_state == "ready"
        )

        history_ready = (
            self.history_state == "ready"
        )

        self.selection_panel.set_system_availability(
            dataset_ready=dataset_ready,
            analysis_ready=analysis_ready,
            history_ready=history_ready,
            checking=checking,
        )

        analysis_available = (
            not checking
            and dataset_ready
            and analysis_ready
            and self.current_result is not None
        )

        # Engine lifecycle and cycle selection require
        # a successfully generated prediction.
        self.engine_cycle_panel.setEnabled(
            analysis_available
        )

        self.rotary_cycle_panel.setEnabled(
            analysis_available
        )

        # Sensor Trend Analysis must not be interactive
        # until an analysis provides usable sensor history.
        self.trend_panel.setEnabled(
            analysis_available
        )

        # History remains accessible independently of engine
        # selection, provided its subsystem is operational.
        self.history_panel.setEnabled(
            not checking and history_ready
        )


    # =========================================================
    # STARTUP REPORT AND NOTIFICATIONS
    # =========================================================

    def _log_startup_report(self):
        """Log the final independent subsystem states."""

        self.dashboard.log_message(
            f"Dataset subsystem: {self.dataset_state.upper()}",
            "ERROR" if self.dataset_state == "error" else "INFO",
        )

        self.dashboard.log_message(
            f"Analysis subsystem: {self.analysis_state.upper()}",
            "ERROR" if self.analysis_state == "error" else "INFO",
        )

        self.dashboard.log_message(
            f"History subsystem: {self.history_state.upper()}",
            "ERROR" if self.history_state == "error" else "INFO",
        )

        if (
            self.dataset_state == "ready"
            and self.analysis_state == "ready"
            and self.history_state == "ready"
        ):
            self.dashboard.log_message(
                "All system health checks passed. SYSTEM ONLINE."
            )

        elif (
            self.dataset_state == "error"
            and self.analysis_state == "error"
            and self.history_state == "error"
        ):
            self.dashboard.log_message(
                "All three subsystems failed. "
                "Only system refresh is available.",
                "ERROR",
            )

        else:
            self.dashboard.log_message(
                "One or more subsystems are unavailable. "
                "SYSTEM DEGRADED.",
                "WARNING",
            )

    def _get_failure_details(self, component):
        """Collect relevant diagnostic messages for one subsystem."""

        messages = []

        for issue in self.startup_issues:
            if not isinstance(issue, dict):
                continue

            issue_component = str(
                issue.get("component", "")
            ).lower()

            message = str(
                issue.get("message", "")
            ).strip()

            if not message:
                continue

            if component == "dataset":
                if (
                    "dataset" in issue_component
                    or "fd00" in issue_component
                ):
                    messages.append(message)

            elif component == "analysis":
                if (
                    "model" in issue_component
                    or "analysis" in issue_component
                ):
                    messages.append(message)

            elif component == "history":
                if "history" in issue_component:
                    messages.append(message)

        return messages

    def _display_subsystem_failures(
        self,
        history_error=None,
    ):
        """Show one clear notification for each failed subsystem."""

        if self._failed_notifications_shown:
            return

        self._failed_notifications_shown = True

        if self.dataset_state == "error":
            details = self._get_failure_details("dataset")

            message = (
                "One or more required CMAPSS datasets failed "
                "startup validation. Dataset selection, engine "
                "selection, and dependent analysis controls "
                "have been disabled."
            )

            if details:
                message += "\n\n" + "\n".join(
                    f"• {item}" for item in details[:4]
                )

            self._show_notification(
                "Dataset Subsystem Unavailable",
                message,
                "error",
            )

        if self.analysis_state == "error":
            details = self._get_failure_details("analysis")

            message = (
                "The model loading or sample inference checks "
                "failed. Engine analysis has been disabled."
            )

            if details:
                message += "\n\n" + "\n".join(
                    f"• {item}" for item in details[:4]
                )

            self._show_notification(
                "Analysis Subsystem Unavailable",
                message,
                "error",
            )

        if self.history_state == "error":
            details = self._get_failure_details("history")

            message = (
                "The prediction-history database initialization "
                "or actual history query failed. The History "
                "button has been disabled."
            )

            if history_error:
                message += f"\n\n{history_error}"

            elif details:
                message += "\n\n" + "\n".join(
                    f"• {item}" for item in details[:3]
                )

            self._show_notification(
                "History Subsystem Unavailable",
                message,
                "error",
            )

    # =========================================================
    # COMPONENT STATUS HELPERS
    # =========================================================

    def _set_component_health(
        self,
        component,
        state,
        detail=None,
    ):
        """
        Update a global subsystem indicator.

        This method is intentionally restricted to startup/refresh
        state transitions. Ordinary user operations must not call it.
        """

        state = str(state).lower()

        if component == "dataset":
            self.dataset_state = state

        elif component == "analysis":
            self.analysis_state = state

        elif component == "history":
            self.history_state = state

        else:
            raise ValueError(
                f"Unknown health component: {component}"
            )

        self.header.set_component_status(
            component,
            state,
            detail,
        )

        self._apply_system_control_policy(
            checking=(
                self.dataset_state == "checking"
                or self.analysis_state == "checking"
                or self.history_state == "checking"
            )
        )

    # =========================================================
    # NOTIFICATIONS
    # =========================================================

    def _show_notification(
        self,
        title,
        message,
        notification_type="warning",
    ):
        show_glass_notification(
            self,
            title,
            str(message),
            notification_type,
        )

    # =========================================================
    # APPLICATION ROOT AND SHARED BACKGROUND
    # =========================================================

    def _build_application(self):
        self.background_widget = BackgroundWidget()
        self.setCentralWidget(self.background_widget)

        background_layout = QVBoxLayout(
            self.background_widget
        )
        background_layout.setContentsMargins(0, 0, 0, 0)
        background_layout.setSpacing(0)

        self.custom_title_bar = CustomTitleBar(self)

        background_layout.addWidget(
            self.custom_title_bar
        )

        self.application_stack = QStackedWidget()
        self.application_stack.setObjectName(
            "applicationStack"
        )
        self.application_stack.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.application_stack.setAutoFillBackground(False)
        self.application_stack.setStyleSheet("""
            QStackedWidget#applicationStack {
                background: transparent;
                border: none;
            }
        """)

        background_layout.addWidget(
            self.application_stack
        )

        self._build_dashboard_page()

        self.history_panel = PredictionHistoryPanel()
        self.history_panel.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.history_panel.setAutoFillBackground(False)
        self.history_panel.setStyleSheet("""
            PredictionHistoryPanel {
                background: transparent;
                border: none;
            }
        """)

        self.application_stack.addWidget(
            self.history_panel
        )

    # =========================================================
    # DASHBOARD PAGE
    # =========================================================

    def _build_dashboard_page(self):
        self.dashboard_page = QWidget()
        self.dashboard_page.setObjectName(
            "dashboardPage"
        )
        self.dashboard_page.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.dashboard_page.setAutoFillBackground(False)
        self.dashboard_page.setStyleSheet("""
            QWidget#dashboardPage {
                background: transparent;
                border: none;
            }
        """)

        main_layout = QVBoxLayout(
            self.dashboard_page
        )
        main_layout.setContentsMargins(
            16, 12, 16, 14
        )
        main_layout.setSpacing(9)

        self.header = HeaderPanel()
        main_layout.addWidget(self.header)

        content_grid = QGridLayout()
        content_grid.setContentsMargins(0, 0, 0, 0)
        content_grid.setHorizontalSpacing(6)
        content_grid.setVerticalSpacing(9)

        content_grid.setColumnStretch(0, 4)
        content_grid.setColumnStretch(1, 5)
        content_grid.setColumnStretch(2, 4)

        content_grid.setRowStretch(0, 6)
        content_grid.setRowStretch(1, 4)

        # LEFT COLUMN
        self.left_column = QWidget()
        self.left_column.setStyleSheet(
            "background: transparent;"
        )
        self.left_column.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        left_layout = QVBoxLayout(self.left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        self.selection_panel = EngineSelectionPanel()
        self.selection_panel.setMinimumWidth(250)
        self.selection_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self.engine_cycle_panel = EngineCyclePanel()
        self.engine_cycle_panel.setMinimumWidth(250)
        self.engine_cycle_panel.setMaximumHeight(390)
        self.engine_cycle_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        left_layout.addWidget(self.selection_panel, 0)
        left_layout.addWidget(self.engine_cycle_panel, 1)

        content_grid.addWidget(
            self.left_column,
            0,
            0,
        )

        # CENTER COLUMN
        self.dashboard = DashboardPanel()
        self.dashboard.setMinimumWidth(360)
        self.dashboard.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        content_grid.addWidget(
            self.dashboard,
            0,
            1,
        )

        # RIGHT COLUMN
        self.right_column = QWidget()
        self.right_column.setStyleSheet(
            "background: transparent;"
        )
        self.right_column.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        right_layout = QVBoxLayout(self.right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.rotary_cycle_panel = RotaryCyclePanel()
        self.sensor_values_panel = SensorValuesPanel()

        right_layout.addWidget(self.rotary_cycle_panel, 5)
        right_layout.addWidget(self.sensor_values_panel, 6)

        content_grid.addWidget(
            self.right_column,
            0,
            2,
        )

        # BOTTOM PANELS
        self.trend_panel = SensorTrendPanel()
        self.trend_panel.setMinimumHeight(230)
        self.trend_panel.chart.setMinimumHeight(110)

        self.console_panel = PythonConsolePanel()

        content_grid.addWidget(
            self.trend_panel,
            1,
            0,
            1,
            2,
        )

        content_grid.addWidget(
            self.console_panel,
            1,
            2,
        )

        main_layout.addLayout(content_grid, 1)

        self.application_stack.addWidget(
            self.dashboard_page
        )

        print("\n========== HEADER RUNTIME DIAGNOSTIC ==========")

        print(
            "Header instances:",
            len(self.findChildren(HeaderPanel))
        )

        print(
            "Header object:",
            self.header,
            "Visible:",
            self.header.isVisible(),
            "Parent:",
            self.header.parent()
        )

        print(
            "Dashboard page:",
            self.dashboard_page,
            "Visible:",
            self.dashboard_page.isVisible()
        )

        print(
            "Stack pages:",
            self.application_stack.count()
        )

        for index in range(self.application_stack.count()):
            page = self.application_stack.widget(index)

            print(
                f"Page {index}:",
                page.metaObject().className(),
                page.objectName(),
                "Visible:",
                page.isVisible()
            )

        print("===============================================\n")

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):
        self.selection_panel.subset_changed.connect(
            self.load_engine_catalog
        )

        self.selection_panel.analyze_requested.connect(
            self.analyze_engine,
            Qt.ConnectionType.UniqueConnection
        )

        # The former Reset button now performs a complete refresh.
        self.selection_panel.reset_requested.connect(
            self.refresh_system
        )

        self.selection_panel.history_requested.connect(
            self.open_history
        )

        self.selection_panel.engine_combo.lineEdit().textChanged.connect(
            self.header.set_selected_engine
        )

        self.history_panel.refresh_requested.connect(
            self.refresh_history
        )

        self.history_panel.back_requested.connect(
            self.open_dashboard
        )

        self.history_panel.export_notification_requested.connect(
            self._show_history_export_notification
        )

        self.history_panel.import_records_requested.connect(
            self._import_history_records
        )

        self.history_panel.delete_records_requested.connect(
            self._delete_history_records
        )

        self.history_panel.delete_all_requested.connect(
            self._delete_all_history_records
        )

        self.rotary_cycle_panel.cycle_changed.connect(
            self.change_engine_cycle
        )

        self.rotary_cycle_panel.apply_requested.connect(
            self.apply_engine_cycle
        )

        self.rotary_cycle_panel.cancel_requested.connect(
            self.cancel_engine_cycle
        )

        self.dashboard.message_logged.connect(
            self.console_panel.append_output
        )

    # =========================================================
    # HISTORY NOTIFICATIONS
    # =========================================================

    def _show_history_export_notification(
        self,
        title,
        message,
        notification_type,
    ):
        self._show_notification(
            title,
            message,
            notification_type,
        )

    # =========================================================
    # ANALYSIS DISPLAY
    # =========================================================

    def _clear_analysis(self):
        self.current_unit_id = None
        self.current_result = None
        self.applied_result = None
        self.pending_cycle = None
        self.dashboard.clear()

        self.sensor_values_panel.set_values(
            {},
            [],
        )

        self.trend_panel.set_history([])

        self.engine_cycle_panel.set_cycles(
            None,
            None,
        )

        self.rotary_cycle_panel.reset()

        self.header.set_selected_cycle(None)

        self._apply_system_control_policy(
            checking=(
                self.dataset_state == "checking"
                or self.analysis_state == "checking"
                or self.history_state == "checking"
            )
        )

    def _apply_result(self, result):
        self.current_result = result

        self.header.set_selected_dataset(
            self.current_subset
        )

        self.header.set_selected_cycle(
            result.get("cycle")
        )

        history = result.get(
            "sensor_history",
            [],
        )

        self.dashboard.set_result(result)

        self.sensor_values_panel.set_values(
            result.get("sensor_values", {}),
            history,
        )

        self.trend_panel.set_history(history)

        self.engine_cycle_panel.set_prediction(
            result
        )

        maximum_cycle = result.get("max_cycle")

        if maximum_cycle is None:
            maximum_cycle = result["cycle"]

        self.rotary_cycle_panel.set_range(
            1,
            int(maximum_cycle),
            int(result["cycle"]),
        )

        self._apply_system_control_policy()

    # =========================================================
    # DATASET LOADING
    # =========================================================

    def load_engine_catalog(self, subset):
        """
        Load the selected dataset.

        This is an operational dataset load, not a global health
        check. Its result must not rewrite the startup indicator.
        """

        if self.dataset_state != "ready":
            return

        self.current_subset = ""
        self.engine_ids.clear()

        self.header.set_selected_dataset(None)
        self.header.set_selected_engine(None)
        self.header.set_selected_cycle(None)

        self._clear_analysis()

        try:
            dataframe = load_dataset(subset)

            engine_ids = sorted(
                int(value)
                for value in dataframe["unit_id"].unique()
            )

            if not engine_ids:
                raise ValueError(
                    f"Dataset {subset} contains no available engine IDs."
                )

            self.engine_ids = set(engine_ids)
            self.current_subset = subset

            self.selection_panel.set_engine_ids(
                engine_ids
            )

            self.header.set_selected_dataset(subset)

            self.dashboard.log_message(
                f"Loaded dataset {subset}: "
                f"{len(engine_ids)} engines available."
            )

        except Exception as error:
            self.current_subset = ""
            self.engine_ids.clear()

            self.selection_panel._clear_dataset_selection()
            self.header.clear_context()

            self.dashboard.log_message(
                f"Dataset {subset} could not be loaded: {error}",
                "ERROR",
            )

            self._show_notification(
                "Dataset Loading Failed",
                str(error),
                "error",
            )

    # =========================================================
    # ENGINE ANALYSIS
    # =========================================================


    def analyze_engine(
        self,
        subset,
        engine_id_text,
    ):


        """
        Generate the initial engine prediction and immediately
        persist its complete snapshot before updating the UI.
        """

        print("\n========== ANALYZE CALL STACK ==========")
        traceback.print_stack(limit=12)
        print("========================================")

        print("\n========== ANALYZE CLICK DETECTED ==========")
        print("MainWindow instances:", len(
            QApplication.topLevelWidgets()
        ))
        print("DashboardPanel instances:", len(
            self.findChildren(DashboardPanel)
        ))
        print("Engine3DPanel instances:", len(
            self.findChildren(Engine3DPanel)
        ))
        print("============================================")

        if (
            self.dataset_state != "ready"
            or self.analysis_state != "ready"
            or self.history_state != "ready"
            or not self.current_subset
            or subset != self.current_subset
            or not self.engine_ids
            or not self.selection_panel.dataset_loaded
        ):
            self._show_notification(
                "Analysis Unavailable",
                "Dataset, Analysis, and History must all be READY "
                "before an engine can be analyzed and saved.",
                "warning",
            )
            return

        if not engine_id_text:
            self._show_notification(
                "Engine Not Selected",
                "Select an engine ID from the dropdown "
                "or enter an engine ID.",
                "warning",
            )
            return

        try:
            unit_id = int(engine_id_text)
        except (TypeError, ValueError):
            self._show_notification(
                "Invalid Engine ID",
                "Engine ID must be a whole number.",
                "warning",
            )
            return

        if unit_id <= 0 or unit_id not in self.engine_ids:
            self._show_notification(
                "Invalid Engine ID",
                f"Engine {unit_id} is not available in {subset}.",
                "warning",
            )
            return

        try:
            self.dashboard.log_message(
                f"Starting analysis for {subset}, "
                f"engine {unit_id}..."
            )

            result = predict_engine(
                subset,
                unit_id,
                save=True,
            )

            # Do not update the dashboard unless persistence succeeds.
            if result.get("persistence_error"):
                raise RuntimeError(
                    result["persistence_error"]
                )

            if result.get("record_id") is None:
                raise RuntimeError(
                    "Prediction was calculated, but no history "
                    "record ID was returned by the database."
                )

            self.current_subset = subset
            self.current_unit_id = unit_id

            # This is now the last successfully saved prediction.
            self.applied_result = result

            self._apply_result(result)

            # Initial analysis is already committed.
            # No pending cycle change exists yet.
            self.rotary_cycle_panel.set_action_buttons_enabled(
                False,
                False,
            )

            # Refresh the stored history data without navigating
            # away from the dashboard.
            self.refresh_history()

            self.application_stack.setCurrentWidget(
                self.dashboard_page
            )

            from PySide6.QtWidgets import QWidget
            from gui.glass_effect import GlassPanel

            print("\n========== VISIBLE PANEL AUDIT ==========")

            panels = self.findChildren(GlassPanel)

            print("GlassPanel instances:", len(panels))

            for index, panel in enumerate(panels):
                parent = panel.parent()

                print(
                    f"\nPanel {index}:",
                    type(panel).__name__,
                    "| Object:", panel.objectName(),
                    "| Visible:", panel.isVisible(),
                    "| Geometry:", panel.geometry(),
                    "| Parent:",
                    type(parent).__name__ if parent else None,
                    "| Parent object:",
                    parent.objectName() if parent else None,
                )

            print("\nVISIBLE DASHBOARD WIDGETS:")

            for widget in self.dashboard_page.findChildren(QWidget):
                if widget.isVisible():
                    print(
                        type(widget).__name__,
                        "|", widget.objectName(),
                        "|", widget.geometry(),
                    )

            print("\nSTACK PAGES:")

            for index in range(self.application_stack.count()):
                page = self.application_stack.widget(index)

                print(
                    index,
                    type(page).__name__,
                    page.objectName(),
                    page.isVisible(),
                )

            print("=========================================\n")
            self.dashboard.log_message(
                f"Analysis completed and saved for {subset}, "
                f"engine {unit_id}, cycle {result['cycle']}. "
                f"History record ID: {result['record_id']}."
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Analysis operation failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Analysis or History Save Failed",
                str(error),
                "error",
            )


    # =========================================================
    # ENGINE CYCLE UPDATE
    # =========================================================

    def change_engine_cycle(self, cycle):
        """
        Store the selected cycle without calculating a prediction,
        changing dashboard data, or writing to prediction history.
        """

        if (
            self.analysis_state != "ready"
            or self.current_unit_id is None
            or self.applied_result is None
            or not self.current_subset
        ):
            return

        try:
            selected_cycle = int(cycle)
            applied_cycle = int(
                self.applied_result["cycle"]
            )

            self.pending_cycle = (
                selected_cycle
                if selected_cycle != applied_cycle
                else None
            )

            has_pending_change = (
                self.pending_cycle is not None
            )

            self.rotary_cycle_panel.set_action_buttons_enabled(
                has_pending_change,
                has_pending_change,
            )

            self.dashboard.log_message(
                f"Cycle {selected_cycle} selected for "
                f"engine {self.current_unit_id}. "
                "Prediction display remains unchanged."
            )

        except (TypeError, ValueError, KeyError) as error:
            self.dashboard.log_message(
                f"Invalid cycle selection: {error}",
                "ERROR",
            )

    # =========================================================
    # APPLY SELECTED ENGINE CYCLE
    # =========================================================
    def apply_engine_cycle(self, cycle):
        """
        Calculate and save the pending cycle.
        Update the dashboard only after successful persistence.
        """

        if (
            self.current_unit_id is None
            or not self.current_subset
            or self.applied_result is None
            or self.pending_cycle is None
        ):
            return

        try:
            selected_cycle = int(cycle)

            if selected_cycle != self.pending_cycle:
                return

            result = predict_engine(
                self.current_subset,
                self.current_unit_id,
                selected_cycle=selected_cycle,
                save=True,
            )

            record_id = result.get("record_id")

            if record_id is None:
                raise RuntimeError(
                    result.get("persistence_error")
                    or "The prediction could not be saved."
                )

            # Commit only after the database confirms the save.
            self.applied_result = result
            self.pending_cycle = None

            self._apply_result(result)

            self.rotary_cycle_panel.set_action_buttons_enabled(
                False,
                False,
            )

            self.refresh_history()

            self.dashboard.log_message(
                f"Prediction at cycle {selected_cycle} "
                f"saved successfully. Record ID: {record_id}."
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Could not save cycle {cycle}: {error}",
                "ERROR",
            )

            self._show_notification(
                "Prediction Not Saved",
                str(error),
                "error",
            )

    # =========================================================
    # CANCEL CYCLE PREVIEW
    # =========================================================

    def cancel_engine_cycle(self):
        """
        Discard the pending cycle and restore the last
        successfully applied cycle without recalculating anything.
        """

        if self.applied_result is None:
            return

        applied_cycle = int(
            self.applied_result["cycle"]
        )

        self.pending_cycle = None

        self.rotary_cycle_panel.set_cycle(
            applied_cycle,
            emit=False,
            animate=True,
        )

        self.rotary_cycle_panel.set_action_buttons_enabled(
            False,
            False,
        )

        self.dashboard.log_message(
            f"Cycle selection cancelled. "
            f"Restored cycle {applied_cycle}."
        )

    # =========================================================
    # LEGACY RESET HANDLER
    # =========================================================

    def reset_selection(self):
        """
        Compatibility handler.

        Reset now means refresh system health. It no longer clears
        the current selection or prediction history.
        """

        self.refresh_system()

    # =========================================================
    # PAGE NAVIGATION
    # =========================================================

    def open_history(self):
        if self.history_state != "ready":
            self._show_notification(
                "History Unavailable",
                "Prediction history cannot be opened because "
                "its startup health check failed.",
                "error",
            )
            return

        self.application_stack.setCurrentWidget(
            self.history_panel
        )

        self.refresh_history()

    def open_dashboard(self):
        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

        self.dashboard.log_message(
            "Returned to dashboard."
        )

    # =========================================================
    # PREDICTION HISTORY
    # =========================================================

    def refresh_history(self):
        """
        Refresh history records.

        This operation does not redefine the global History
        subsystem indicator. Only startup/refresh tests do that.
        """

        if self.history_state != "ready":
            self.history_panel.stop_refresh_animation()
            return

        try:
            records = get_prediction_history(
                limit=100
            )

            self.history_panel.set_records(
                records or []
            )

            self._history_error_notified = False

        except Exception as error:
            self.dashboard.log_message(
                f"History refresh operation failed: {error}",
                "ERROR",
            )

            if not self._history_error_notified:
                self._history_error_notified = True

                self._show_notification(
                    "History Refresh Failed",
                    str(error),
                    "error",
                )

        finally:
            self.history_panel.stop_refresh_animation()

    # =========================================================
    # IMPORT PREDICTION HISTORY
    # =========================================================

    def _import_history_records(self, records):
        if self.history_state != "ready":
            return

        try:
            imported_count = import_prediction_records(
                records
            )

            self.refresh_history()

            self.dashboard.log_message(
                f"Imported {imported_count} prediction "
                "history record(s) into the database."
            )

            self._show_notification(
                "Import Complete",
                f"Successfully imported {imported_count} "
                "prediction record(s) into the database.",
                "success",
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Prediction history import failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Import Failed",
                str(error),
                "error",
            )

    # =========================================================
    # DELETE SELECTED HISTORY RECORDS
    # =========================================================

    def _delete_history_records(self, record_ids):
        if self.history_state != "ready":
            return

        try:
            deleted_count = delete_prediction_records(
                record_ids
            )

            self.refresh_history()

            if deleted_count:
                self.dashboard.log_message(
                    f"Deleted {deleted_count} "
                    "prediction history record(s)."
                )

                self._show_notification(
                    "Records Deleted",
                    f"Successfully deleted {deleted_count} "
                    "selected record(s).",
                    "success",
                )

            else:
                self._show_notification(
                    "No Records Deleted",
                    "The selected records no longer exist "
                    "in the database.",
                    "warning",
                )

        except Exception as error:
            self.dashboard.log_message(
                f"Prediction history deletion failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Deletion Failed",
                str(error),
                "error",
            )

    # =========================================================
    # DELETE ALL HISTORY RECORDS
    # =========================================================

    def _delete_all_history_records(self):
        if self.history_state != "ready":
            return

        try:
            deleted_count = delete_all_prediction_records()

            self.refresh_history()

            self.dashboard.log_message(
                f"Deleted all prediction history records "
                f"({deleted_count})."
            )

            self._show_notification(
                "Records Deleted Successfully",
                f"Successfully deleted all {deleted_count} "
                "prediction record(s).",
                "success",
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Deleting all prediction history failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Deletion Failed",
                str(error),
                "error",
            )

    # =========================================================
    # SAFE THREAD SHUTDOWN
    # =========================================================

    def changeEvent(self, event):
        if event.type() == QEvent.Type.WindowStateChange:
            if hasattr(self, "custom_title_bar"):
                self.custom_title_bar.update_maximize_button()

        super().changeEvent(event)


    def showEvent(self, event):
        super().showEvent(event)

        if sys.platform == "win32":
            self._enable_windows_native_resize()

    def _enable_windows_native_resize(self):
        """
        Restore native Windows resizing while retaining
        the application's custom frameless title bar.
        """
        if sys.platform != "win32":
            return

        user32 = ctypes.WinDLL("user32", use_last_error=True)

        hwnd = wintypes.HWND(int(self.winId()))

        GWL_STYLE = -16

        WS_THICKFRAME = 0x00040000
        WS_MINIMIZEBOX = 0x00020000
        WS_MAXIMIZEBOX = 0x00010000
        WS_SYSMENU = 0x00080000

        if ctypes.sizeof(ctypes.c_void_p) == 8:
            get_window_long = user32.GetWindowLongPtrW
            set_window_long = user32.SetWindowLongPtrW
        else:
            get_window_long = user32.GetWindowLongW
            set_window_long = user32.SetWindowLongW

        get_window_long.argtypes = (
            wintypes.HWND,
            ctypes.c_int,
        )
        get_window_long.restype = ctypes.c_ssize_t

        set_window_long.argtypes = (
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_ssize_t,
        )
        set_window_long.restype = ctypes.c_ssize_t

        style = get_window_long(hwnd, GWL_STYLE)

        required_styles = (
            WS_THICKFRAME
            | WS_MINIMIZEBOX
            | WS_MAXIMIZEBOX
            | WS_SYSMENU
        )

        updated_style = style | required_styles

        if updated_style != style:
            set_window_long(
                hwnd,
                GWL_STYLE,
                updated_style,
            )

        # Tell Windows to recalculate the non-client frame.
        set_window_pos = user32.SetWindowPos

        set_window_pos.argtypes = (
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        )
        set_window_pos.restype = wintypes.BOOL

        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOZORDER = 0x0004
        SWP_NOACTIVATE = 0x0010
        SWP_FRAMECHANGED = 0x0020

        set_window_pos(
            hwnd,
            None,
            0,
            0,
            0,
            0,
            (
                SWP_NOMOVE
                | SWP_NOSIZE
                | SWP_NOZORDER
                | SWP_NOACTIVATE
                | SWP_FRAMECHANGED
            ),
        )


    def nativeEvent(self, eventType, message):
        if sys.platform != "win32":
            return super().nativeEvent(eventType, message)

        try:
            msg = wintypes.MSG.from_address(int(message))
        except (TypeError, ValueError, OSError):
            return super().nativeEvent(eventType, message)

        WM_NCCALCSIZE = 0x0083
        WM_NCHITTEST = 0x0084

        # Remove the visible native Windows frame.
        # The native resize functionality remains enabled.
        if msg.message == WM_NCCALCSIZE:
            return True, 0

        if msg.message != WM_NCHITTEST:
            return super().nativeEvent(eventType, message)

        if self.isMaximized() or self.isFullScreen():
            return super().nativeEvent(eventType, message)

        user32 = ctypes.WinDLL("user32", use_last_error=True)

        hwnd = wintypes.HWND(int(self.winId()))

        # Declare correct 64-bit-safe Windows API signatures.
        get_window_rect = user32.GetWindowRect
        get_window_rect.argtypes = (
            wintypes.HWND,
            ctypes.POINTER(wintypes.RECT),
        )
        get_window_rect.restype = wintypes.BOOL

        get_cursor_pos = user32.GetCursorPos
        get_cursor_pos.argtypes = (
            ctypes.POINTER(wintypes.POINT),
        )
        get_cursor_pos.restype = wintypes.BOOL

        rect = wintypes.RECT()
        point = wintypes.POINT()

        if not get_window_rect(
            hwnd,
            ctypes.byref(rect),
        ):
            return super().nativeEvent(eventType, message)

        if not get_cursor_pos(ctypes.byref(point)):
            return super().nativeEvent(eventType, message)

        # Scale the resize area for the current display DPI.
        edge = max(
            8,
            round(10 * self.devicePixelRatioF()),
        )

        left = point.x < rect.left + edge
        right = point.x >= rect.right - edge

        top = point.y < rect.top + edge
        bottom = point.y >= rect.bottom - edge

        # Windows native hit-test constants.
        HTLEFT = 10
        HTRIGHT = 11
        HTTOP = 12
        HTTOPLEFT = 13
        HTTOPRIGHT = 14
        HTBOTTOM = 15
        HTBOTTOMLEFT = 16
        HTBOTTOMRIGHT = 17

        # Four corners.
        if top and left:
            return True, HTTOPLEFT

        if top and right:
            return True, HTTOPRIGHT

        if bottom and left:
            return True, HTBOTTOMLEFT

        if bottom and right:
            return True, HTBOTTOMRIGHT

        # Four edges.
        if left:
            return True, HTLEFT

        if right:
            return True, HTRIGHT

        if top:
            return True, HTTOP

        if bottom:
            return True, HTBOTTOM

        return super().nativeEvent(eventType, message)

    
    def closeEvent(self, event):
        """
        Do not destroy the window while its health worker is active.
        """

        self._closing = True
        self._refresh_pending = False

        worker = self._startup_worker

        if worker is not None and worker.isRunning():
            worker.quit()
            worker.wait()

        super().closeEvent(event)
