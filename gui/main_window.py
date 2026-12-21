
from PySide6.QtCore import Qt, QTimer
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
from gui.dashboard_panels import (
    DashboardPanel,
    SensorValuesPanel,
    SensorTrendPanel,
    PythonConsolePanel,
)

from main import (
    load_dataset,
    predict_engine,
    get_prediction_history,
    import_prediction_records,
    delete_prediction_records,
    delete_all_prediction_records,
    drain_startup_issues,
    is_database_available,
    get_database_error,
    get_runtime_health_report,
)


class MainWindow(QMainWindow):
    """
    Main application window.

    Dataset, analysis, and prediction history are monitored
    independently. A failure in one subsystem does not
    automatically mark the other subsystems as failed.
    """

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Aircraft Health Monitoring System")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 700)

        # -----------------------------------------------------
        # APPLICATION HEALTH
        # -----------------------------------------------------

        self.startup_issues = []
        self._history_error_notified = False
        self._database_error_notified = False

        try:
            self.startup_issues = drain_startup_issues() or []

        except Exception as error:
            self.startup_issues.append({
                "component": "Startup diagnostics",
                "message": str(error),
            })

        try:
            self.runtime_health = get_runtime_health_report()

        except Exception as error:
            self.runtime_health = {
                "database": False,
                "datasets": None,
                "models": False,
                "analysis": None,
                "history": False,
                "online": False,
                "datasets_by_subset": {},
                "models_by_subset": {},
                "analysis_by_subset": {},
            }

            self.startup_issues.append({
                "component": "Runtime health",
                "message": str(error),
            })

        try:
            self.database_available = bool(
                is_database_available()
            )

        except Exception:
            self.database_available = False

        # -----------------------------------------------------
        # APPLY REAL STARTUP CHECK RESULTS
        # -----------------------------------------------------

        dataset_result = self.runtime_health.get("datasets")

        if dataset_result is True:
            self.dataset_state = "ready"
        elif dataset_result is False:
            self.dataset_state = "error"
        else:
            self.dataset_state = "checking"

        analysis_result = self.runtime_health.get("analysis")

        if analysis_result is True:
            self.analysis_state = "ready"
        elif analysis_result is False:
            self.analysis_state = "error"
        else:
            self.analysis_state = "checking"

        # Database health_check() alone does not prove that
        # prediction history can actually be queried.
        self.history_state = "checking"

        # -----------------------------------------------------
        # ANALYSIS STATE
        # -----------------------------------------------------

        self.engine_ids = set()
        self.current_subset = ""
        self.current_unit_id = None
        self.current_result = None

        # -----------------------------------------------------
        # BUILD APPLICATION
        # -----------------------------------------------------

        self._build_application()
        self._connect_signals()

        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

        self._synchronize_header_health()

        self.dashboard.log_message(
            "Aircraft Health Monitoring System initialized. "
            "Select a dataset to begin."
        )

        # Test history using an actual database query.
        QTimer.singleShot(
            0,
            self.refresh_history,
        )

        QTimer.singleShot(
            0,
            self._display_startup_notifications,
        )


    # =========================================================
    # HEALTH MANAGEMENT
    # =========================================================

    def _set_component_health(
        self,
        component,
        state,
        detail=None,
    ):
        """Update one component and recalculate overall status."""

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

        self._update_overall_system_status()

    def _update_overall_system_status(self):
        """
        Overall status is calculated from the three independent
        subsystem states by HeaderPanel.
        """

        self.header.set_system_status()

    def _synchronize_header_health(self):
        """Apply the initial runtime health report to the header."""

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

        self._update_overall_system_status()

    def _get_subset_health(self, component, subset):
        """Read the actual startup result for a specific subset."""

        mapping_key = {
            "dataset": "datasets_by_subset",
            "analysis": "analysis_by_subset",
        }.get(component)

        if mapping_key is None:
            return None

        results = self.runtime_health.get(
            mapping_key,
            {},
        )

        return results.get(subset)

    # =========================================================
    # STARTUP DIAGNOSTICS
    # =========================================================

    def _display_startup_notifications(self):
        """Display startup issues after the GUI event loop starts."""

        for issue in self.startup_issues:
            if isinstance(issue, dict):
                component = issue.get(
                    "component",
                    "Startup",
                )
                detail = issue.get(
                    "message",
                    str(issue),
                )
                message = f"{component}: {detail}"
            else:
                message = str(issue)

            message = message.strip()

            if not message:
                continue

            self.dashboard.log_message(
                f"Startup issue: {message}",
                "ERROR",
            )

            show_glass_notification(
                self,
                "Startup Warning",
                message,
                "error",
            )

        if not self.database_available:
            self._notify_database_unavailable()

    def _notify_database_unavailable(self):
        """Report database unavailability without creating a new DB."""

        if self._database_error_notified:
            return

        self._database_error_notified = True

        try:
            detail = get_database_error()
        except Exception:
            detail = None

        message = (
            str(detail)
            if detail
            else "Prediction history is unavailable because "
                 "the database could not be initialized."
        )

        show_glass_notification(
            self,
            "Database Offline",
            message,
            "error",
        )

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

        # -----------------------------------------------------
        # LEFT COLUMN
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # CENTER COLUMN
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # RIGHT COLUMN
        # -----------------------------------------------------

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

        # -----------------------------------------------------
        # BOTTOM PANELS
        # -----------------------------------------------------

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

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):
        self.selection_panel.subset_changed.connect(
            self.load_engine_catalog
        )

        self.selection_panel.analyze_requested.connect(
            self.analyze_engine
        )

        self.selection_panel.reset_requested.connect(
            self.reset_selection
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
        show_glass_notification(
            self,
            title,
            message,
            notification_type,
        )

    # =========================================================
    # ANALYSIS STATE
    # =========================================================

    def _clear_analysis(self):
        self.current_unit_id = None
        self.current_result = None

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

        self.application_stack.setCurrentWidget(
            self.dashboard_page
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

    # =========================================================
    # DATASET LOADING
    # =========================================================

    def load_engine_catalog(self, subset):
        """
        Load and validate the selected dataset.

        Dataset, Analysis, and History maintain independent states.
        A dataset failure does not mean an analysis failure when
        inference was never attempted.
        """

        self.current_subset = ""
        self.engine_ids.clear()

        self.header.set_selected_dataset(None)
        self.header.set_selected_engine(None)
        self.header.set_selected_cycle(None)

        self._clear_analysis()

        self._set_component_health(
            "dataset",
            "checking",
            f"Validating {subset} dataset.",
        )

        self._set_component_health(
            "analysis",
            "checking",
            "Analysis has not been run for the selected dataset.",
        )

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

            self._set_component_health(
                "dataset",
                "ready",
                f"{subset}: {len(engine_ids)} engines loaded.",
            )

            # Use the actual startup inference validation result
            # for the selected dataset only.
            analysis_ready = self._get_subset_health(
                "analysis",
                subset,
            )

            if analysis_ready is True:
                self._set_component_health(
                    "analysis",
                    "ready",
                    f"{subset} model passed startup inference validation.",
                )

            elif analysis_ready is False:
                self._set_component_health(
                    "analysis",
                    "error",
                    f"{subset} model failed startup inference validation.",
                )

            else:
                self._set_component_health(
                    "analysis",
                    "checking",
                    "Analysis validation has not been completed.",
                )

            self.dashboard.log_message(
                f"Loaded dataset {subset}: "
                f"{len(engine_ids)} engines available."
            )

        except Exception as error:
            self.current_subset = ""
            self.engine_ids.clear()

            self.selection_panel.current_subset = ""

            self.selection_panel.set_dataset_error(
                f"Could not load {subset}:\n{error}"
            )

            self.header.clear_context()

            self._set_component_health(
                "dataset",
                "error",
                str(error),
            )

            # Analysis was not attempted. Do not falsely report
            # an analysis/model failure because the dataset failed.
            self._set_component_health(
                "analysis",
                "checking",
                "Analysis was not attempted because the selected dataset failed to load.",
            )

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
        Run engine prediction and update analysis health.

        History persistence is evaluated independently.
        """

        if (
            not self.current_subset
            or subset != self.current_subset
            or not self.engine_ids
            or not self.selection_panel.dataset_loaded
        ):
            self._show_notification(
                "Dataset Not Loaded",
                "Load a valid dataset before analyzing an engine.",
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

        if unit_id <= 0:
            self._show_notification(
                "Invalid Engine ID",
                "Engine ID must be a positive integer.",
                "warning",
            )
            return

        if unit_id not in self.engine_ids:
            available = sorted(self.engine_ids)

            valid_range = (
                f"{available[0]}–{available[-1]}"
                if available
                else "none"
            )

            self._show_notification(
                "Engine ID Not Available",
                f"Engine {unit_id} is not available in {subset}.\n"
                f"Available engine ID range: {valid_range}.",
                "warning",
            )
            return

        self._set_component_health(
            "analysis",
            "checking",
            f"Running prediction for engine {unit_id}.",
        )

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

            self.current_subset = subset
            self.current_unit_id = unit_id

            self._apply_result(result)

            self.application_stack.setCurrentWidget(
                self.dashboard_page
            )

            self._set_component_health(
                "analysis",
                "ready",
                f"Prediction completed for engine {unit_id}.",
            )

            self.dashboard.log_message(
                f"Analysis completed for {subset}, "
                f"engine {unit_id}."
            )

            record_id = result.get("record_id")
            persistence_error = result.get(
                "persistence_error"
            )

            if record_id is not None:
                self.dashboard.log_message(
                    f"Prediction record #{record_id} "
                    "automatically saved to the database."
                )

                self.refresh_history()

            elif persistence_error:
                self._set_component_health(
                    "history",
                    "error",
                    persistence_error,
                )

                self.dashboard.log_message(
                    "Prediction generated successfully, "
                    f"but history could not be saved: {persistence_error}",
                    "ERROR",
                )

                self._show_notification(
                    "Prediction Not Saved",
                    "The prediction was generated and displayed, "
                    "but its history record could not be saved.\n\n"
                    f"{persistence_error}",
                    "warning",
                )

            else:
                self.refresh_history()

        except Exception as error:
            self._set_component_health(
                "analysis",
                "error",
                str(error),
            )

            self.dashboard.log_message(
                f"Analysis failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Analysis Failed",
                str(error),
                "error",
            )

    # =========================================================
    # ENGINE CYCLE UPDATE
    # =========================================================

    def change_engine_cycle(self, cycle):
        """
        Recalculate the current engine at a different cycle.

        Cycle updates do not create new history records.
        """

        if (
            self.current_unit_id is None
            or self.current_result is None
            or not self.current_subset
        ):
            return

        self._set_component_health(
            "analysis",
            "checking",
            f"Recalculating prediction at cycle {cycle}.",
        )

        try:
            result = predict_engine(
                self.current_subset,
                self.current_unit_id,
                selected_cycle=cycle,
                save=False,
            )

            self._apply_result(result)

            self._set_component_health(
                "analysis",
                "ready",
                f"Prediction updated at cycle {cycle}.",
            )

            self.dashboard.log_message(
                f"Updated engine {self.current_unit_id} "
                f"to cycle {cycle}."
            )

        except Exception as error:
            self._set_component_health(
                "analysis",
                "error",
                str(error),
            )

            self.dashboard.log_message(
                f"Cycle update failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Cycle Update Failed",
                str(error),
                "error",
            )

            if self.current_result is not None:
                self.rotary_cycle_panel.set_cycle(
                    int(self.current_result["cycle"]),
                    emit=False,
                )

                self.header.set_selected_cycle(
                    self.current_result.get("cycle")
                )

    # =========================================================
    # RESET ENGINE SELECTION
    # =========================================================

    def reset_selection(self):
        """
        Reset selected dataset and analysis.

        Prediction history is not deleted.
        """

        self.selection_panel.reset_panel()

        self.current_subset = ""
        self.engine_ids.clear()

        self.header.clear_context()

        self._clear_analysis()

        self._set_component_health(
            "dataset",
            "idle",
            "No dataset is currently selected.",
        )

        self._set_component_health(
            "analysis",
            "idle",
            "No engine analysis is currently active.",
        )

        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

        self.dashboard.log_message(
            "Dataset selection, engine ID, and analysis results reset. "
            "Select a dataset to begin."
        )

    # =========================================================
    # PAGE NAVIGATION
    # =========================================================

    def open_history(self):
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
    # PREDICTION HISTORY DATABASE
    # =========================================================

    def refresh_history(self):
        """
        Query prediction history and update history health.

        A successful database health check alone is not enough:
        the actual history query must also succeed.
        """

        try:
            self.database_available = bool(
                is_database_available()
            )

            if not self.database_available:
                raise RuntimeError(
                    "The prediction history database is unavailable."
                )

            records = get_prediction_history(limit=100)

            self.history_panel.set_records(
                records or []
            )

            self._history_error_notified = False
            self._database_error_notified = False

            self._set_component_health(
                "history",
                "ready",
                "Prediction history query completed successfully.",
            )

        except Exception as error:
            self.database_available = False

            self.history_panel.set_records([])

            self._set_component_health(
                "history",
                "error",
                str(error),
            )

            self.dashboard.log_message(
                f"History loading failed: {error}",
                "ERROR",
            )

            if not self._history_error_notified:
                self._history_error_notified = True

                self._show_notification(
                    "History Loading Error",
                    str(error),
                    "error",
                )

        finally:
            self.history_panel.stop_refresh_animation()

    # =========================================================
    # IMPORT PREDICTION HISTORY
    # =========================================================

    def _import_history_records(self, records):
        try:
            if not is_database_available():
                raise RuntimeError(
                    "Prediction history database is unavailable."
                )

            imported_count = import_prediction_records(
                records
            )

            self.database_available = True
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
            self.database_available = False

            self._set_component_health(
                "history",
                "error",
                str(error),
            )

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
        try:
            if not is_database_available():
                raise RuntimeError(
                    "Prediction history database is unavailable."
                )

            deleted_count = delete_prediction_records(
                record_ids
            )

            self.database_available = True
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
            self.database_available = False

            self._set_component_health(
                "history",
                "error",
                str(error),
            )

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
        try:
            if not is_database_available():
                raise RuntimeError(
                    "Prediction history database is unavailable."
                )

            deleted_count = delete_all_prediction_records()

            self.database_available = True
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
            self.database_available = False

            self._set_component_health(
                "history",
                "error",
                str(error),
            )

            self.dashboard.log_message(
                f"Deleting all prediction history failed: {error}",
                "ERROR",
            )

            self._show_notification(
                "Deletion Failed",
                str(error),
                "error",
            )
