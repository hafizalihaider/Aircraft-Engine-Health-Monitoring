
from PySide6.QtCore import Qt, QTimer, QThread, Signal, QObject
from PySide6.QtWidgets import (
    QMainWindow,
    QVBoxLayout,
    QGridLayout,
    QWidget,
    QStackedWidget,
    QSizePolicy,
)
from gui.background import BackgroundWidget
from gui.header_panel import HeaderPanel
from gui.engine_cycle_panel import EngineCyclePanel
from gui.rotary_cycle_panel import RotaryCyclePanel
from gui.workspace_panels import (
    EngineSelectionPanel,
    show_glass_notification,
)
from gui.prediction_history_panel import PredictionHistoryPanel
from src.error_handler import get_error_handler
from src.voice_manager import VoiceManager
from gui.dashboard_panels import (
    DashboardPanel,
    SensorValuesPanel,
    SensorTrendPanel,
    PythonConsolePanel,
)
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

            except Exception as issue_error:
                get_error_handler().report_exception(
                    issue_error,
                    title="Startup Diagnostics Error",
                    message=(
                        "Startup diagnostics could not be retrieved. "
                        "See the application log for technical details."
                    ),
                    source="StartupHealthWorker.drain_startup_issues",
                    show_notification=False,
                )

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
                "model_identities_by_subset": {},
                "available_models_by_subset": {},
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

        self.voice_manager = VoiceManager(self)

        self._error_notification_bridge = ErrorNotificationBridge(self)

        self._error_notification_bridge.notification_requested.connect(
            self._show_notification
        )

        self._error_handler = get_error_handler()

        self._error_handler.set_notification_callback(
            lambda title, message, level:
                self._error_notification_bridge.notification_requested.emit(
                    title,
                    message,
                    level,
                )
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

        # Ignore signals from a worker that has been superseded.
        if self.sender() is not self._startup_worker:
            return

        self.runtime_health = (
            report if isinstance(report, dict) else {}
        )

        self.model_identities = self.runtime_health.get(
            "model_identities_by_subset", {}
        )
        self.available_models_by_subset = self.runtime_health.get(
            "available_models_by_subset", {}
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

        if all(
            state == "ready"
            for state in (
                self.dataset_state,
                self.analysis_state,
                self.history_state,
            )
        ):
            self.voice_manager.announce(
                "Aircraft health monitoring system is ready.",
                priority=4,
            )
        else:
            self.voice_manager.announce(
                "System initialization completed with errors. "
                "Please check subsystem status.",
                priority=8,
            )

        self._log_startup_report()

        self._display_subsystem_failures(
            history_error
        )

    def _on_startup_worker_finished(self):
        """Release the finished worker and process pending actions."""

        # Ignore signals from a worker that has been superseded.
        if self.sender() is not self._startup_worker:
            return

        self._startup_worker = None

        if self._closing:
            QTimer.singleShot(0, self.close)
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

        Keep panel headings visually active while restricting
        interactions through each panel's own availability logic.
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

        # Engine Lifecycle is display-only.
        # Keep its heading and icon visually enabled.

        # Rotary actions require all subsystems and a valid pending cycle.
        cycle_actions_available = (
            not checking
            and dataset_ready
            and analysis_ready
            and history_ready
            and self.applied_result is not None
            and self.pending_cycle is not None
        )

        self.rotary_cycle_panel.set_action_buttons_enabled(
            cycle_actions_available,
            cycle_actions_available,
        )

        # Restrict trend interactions without disabling its
        # parent panel or heading icon.
        self.trend_panel.set_interaction_enabled(
            analysis_available
        )

        # History remains independently accessible.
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

    def _on_voice_announcement_failed(self, message):
        self.dashboard.log_message(
            f"Voice announcement failed: {message}",
            "ERROR",
        )
        self._show_notification(
            "Voice Announcement Failed",
            str(message),
            "warning",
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

        self.console_panel = PythonConsolePanel(self.voice_manager)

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

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):
        self.voice_manager.announcementFailed.connect(
            self._on_voice_announcement_failed
        )

        self.selection_panel.subset_changed.connect(
            self.load_engine_catalog
        )

        self.selection_panel.analyze_requested.connect(
            self.analyze_engine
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

    def _apply_result(self, result, log=True):
        self.current_result = result

        self.header.set_selected_dataset(
            self.current_subset
        )

        self.header.set_selected_model(result.get("model_name"))
        self.header.set_selected_cycle(
            result.get("cycle")
        )

        history = result.get(
            "sensor_history",
            [],
        )

        self.dashboard.set_result(result, log=log)

        self.sensor_values_panel.set_values(
            result.get("sensor_values", {}),
            history,
            result.get("operating_settings", {}),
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

        # A dataset change invalidates the previous speech context.
        self._voice_selection_context = None
        self.voice_manager.cancel_pending()
        self.voice_manager.interrupt_current()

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
            selected_model = self.model_identities.get(
                subset, {}
            ).get("name")
            self.header.set_selected_model(selected_model)
            self.header.set_available_models(
                selected_model,
                self.available_models_by_subset.get(subset, {}),
            )

            self.dashboard.log_message(
                f"Loaded dataset {subset}: "
                f"{len(engine_ids)} engines available."
            )

            self.voice_manager.announce(
                f"Dataset {subset} loaded successfully. "
                f"{len(engine_ids)} engines are available.",
                priority=2,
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

            self.voice_manager.announce(
                f"Dataset {subset} could not be loaded. "
                "Please verify the selected dataset.",
                priority=8,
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

            # Remove obsolete routine announcements before this
            # analysis. Preserve queued failures and critical alerts.
            self.voice_manager.cancel_pending(
                prefixes=(
                    f"Dataset {subset} loaded successfully.",
                ),
                contains=(
                    " analysis completed. Cycle ",
                ),
            )
            self.voice_manager.interrupt_current(
                contains=" analysis completed. Cycle "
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

            self._apply_result(result, log=True)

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

            self.dashboard.log_message(
                f"Analysis completed and saved for {subset}, "
                f"engine {unit_id}, cycle {result['cycle']}. "
                f"History record ID: {result['record_id']}."
            )

            condition_alerts = {
                "critical": (
                    "Engine condition is critical. "
                    "Immediate maintenance assessment is required.",
                    10,
                ),
                "severe warning": (
                    "Engine condition is severe warning. Urgent maintenance assessment is required.",
                    8,
                ),
                "warning": (
                    "Engine condition is warning. Schedule maintenance and "
                    "increase condition monitoring.",
                    8,
                ),
                "caution": (
                    "Engine condition is caution. Continue enhanced condition monitoring.",
                    6,
                ),
                "normal": (
                    "Engine condition is normal. Continue routine monitoring.",
                    2,
                ),
            }

            maintenance_status = str(
                result.get("maintenance_status", "Unavailable")
            ).strip()

            condition_message, announcement_priority = (
                condition_alerts.get(
                    maintenance_status.casefold(),
                    (
                        "Maintenance status is unavailable. "
                        "Review the analysis result.",
                        8,
                    ),
                )
            )

            self.voice_manager.announce(
                f"Engine {unit_id} analysis completed. "
                f"Cycle {result['cycle']}. "
                f"Predicted remaining useful life: "
                f"{self._rul_speech_value(result['predicted_rul'])} "
                f"cycles. {condition_message}",
                priority=announcement_priority,
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Analysis operation failed: {error}",
                "ERROR",
            )

            self.voice_manager.announce(
                "Engine analysis could not be completed and saved. "
                "Please review the system error notification.",
                priority=8,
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
        """Register a pending cycle without applying any changes."""

        if (
            self.dataset_state != "ready"
            or self.analysis_state != "ready"
            or self.history_state != "ready"
            or self.current_unit_id is None
            or self.applied_result is None
            or not self.current_subset
        ):
            self.pending_cycle = None
            self.rotary_cycle_panel.set_action_buttons_enabled(
                False, False
            )
            return

        try:
            selected_cycle = int(cycle)
            applied_cycle = int(self.applied_result["cycle"])

            if selected_cycle == applied_cycle:
                self.pending_cycle = None
                self.rotary_cycle_panel.set_action_buttons_enabled(
                    False, False
                )
                return

            self.pending_cycle = selected_cycle

            self.rotary_cycle_panel.set_action_buttons_enabled(
                True, True
            )

        except (TypeError, ValueError, KeyError, RuntimeError) as error:
            self.dashboard.log_message(
                f"Cycle selection failed: {error}"
            )
    @staticmethod
    def _rul_speech_value(value):
        """Format predicted RUL to the same two-decimal precision as the UI."""
        from decimal import Decimal, InvalidOperation

        digit_words = {
            "0": "zero",
            "1": "one",
            "2": "two",
            "3": "three",
            "4": "four",
            "5": "five",
            "6": "six",
            "7": "seven",
            "8": "eight",
            "9": "nine",
        }

        try:
            number = Decimal(str(value))
        except (InvalidOperation, ValueError, TypeError):
            raise ValueError(
                f"Invalid predicted RUL value: {value!r}"
            )

        if not number.is_finite():
            raise ValueError("Predicted RUL must be finite.")

        rounded = number.quantize(Decimal("0.01"))
        integer, fractional = format(rounded, ".2f").split(".", 1)

        spoken_digits = " ".join(
            digit_words[digit] for digit in fractional
        )
        return f"{integer} point {spoken_digits}"

    def apply_engine_cycle(self, cycle):
        """
        Calculate and save the pending cycle.
        Update the dashboard only after successful persistence.
        """

        if (
            self.dataset_state != "ready"
            or self.analysis_state != "ready"
            or self.history_state != "ready"
            or self.current_unit_id is None
            or not self.current_subset
            or self.applied_result is None
            or self.pending_cycle is None
        ):
            self.pending_cycle = None
            self.rotary_cycle_panel.set_action_buttons_enabled(
                False, False
            )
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

            self._apply_result(result, log=False)

            self.rotary_cycle_panel.set_action_buttons_enabled(
                False,
                False,
            )

            self.refresh_history()

            self.dashboard.log_message(
                f"Prediction at cycle {selected_cycle} "
                f"saved successfully. Record ID: {record_id}."
            )

            condition_alerts = {
                "critical": ("Critical", 10),
                "severe warning": ("Severe Warning", 8),
                "warning": ("Warning", 8),
                "caution": ("Caution", 6),
                "normal": ("Normal", 2),
            }

            maintenance_status = str(
                result.get("maintenance_status", "Unavailable")
            ).strip()

            condition_label, announcement_priority = (
                condition_alerts.get(
                    maintenance_status.casefold(),
                    ("Unavailable", 8),
                )
            )

            self.voice_manager.announce(
                f"Engine {self.current_unit_id} updated. "
                f"Cycle {result['cycle']}. "
                f"Predicted remaining useful life: "
                f"{self._rul_speech_value(result['predicted_rul'])} "
                f"cycles. Engine condition is {condition_label}.",
                priority=announcement_priority,
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Could not save cycle {cycle}: {error}",
                "ERROR",
            )

            self.voice_manager.announce(
                "Prediction could not be saved.",
                priority=8,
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
        """Discard preview and restore the last applied prediction."""

        if self.applied_result is None:
            return

        applied_cycle = int(self.applied_result["cycle"])

        self.pending_cycle = None
        self._apply_result(self.applied_result, log=False)

        self.rotary_cycle_panel.set_cycle(
            applied_cycle,
            emit=False,
            animate=True,
        )

        self.rotary_cycle_panel.set_action_buttons_enabled(
            False,
            False,
        )

    # PAGE NAVIGATION
    # =========================================================

    def open_history(self):
        if self.history_state != "ready":
            self.voice_manager.announce(
                "Prediction history is currently unavailable.",
                priority=8,
            )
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

                self.voice_manager.announce(
                    "Prediction history refresh failed. "
                    "History data may be unavailable.",
                    priority=8,
                )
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

    def closeEvent(self, event):
        """Defer window closure until the startup worker finishes."""

        worker = self._startup_worker

        if worker is not None and worker.isRunning():
            self._closing = True
            self._refresh_pending = False
            event.ignore()
            return

        self._closing = True
        self._refresh_pending = False

        # Prevent the process-wide error handler from retaining
        # a callback to this window's Qt notification bridge.
        self._error_handler.set_notification_callback(None)

        self.voice_manager.shutdown()

        super().closeEvent(event)











