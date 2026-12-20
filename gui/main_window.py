
from PySide6.QtCore import Qt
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
)


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle(
            "Aircraft Health Monitoring System"
        )
        self.resize(1440, 900)
        self.setMinimumSize(1180, 700)

        # Dataset and analysis state.
        self.engine_ids = set()
        self.current_subset = ""
        self.current_unit_id = None
        self.current_result = None

        self._build_application()
        self._connect_signals()

        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

        self.dashboard.log_message(
            "Aircraft Health Monitoring System initialized. "
            "Select a dataset to begin."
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
        background_layout.setContentsMargins(
            0, 0, 0, 0
        )
        background_layout.setSpacing(0)

        self.application_stack = QStackedWidget()
        self.application_stack.setObjectName(
            "applicationStack"
        )
        self.application_stack.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.application_stack.setAutoFillBackground(
            False
        )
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
        self.history_panel.setAutoFillBackground(
            False
        )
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
        self.dashboard_page.setAutoFillBackground(
            False
        )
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
        content_grid.setContentsMargins(
            0, 0, 0, 0
        )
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

        left_layout = QVBoxLayout(
            self.left_column
        )
        left_layout.setContentsMargins(
            0, 0, 0, 0
        )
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

        left_layout.addWidget(
            self.selection_panel,
            0,
        )
        left_layout.addWidget(
            self.engine_cycle_panel,
            1,
        )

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

        right_layout = QVBoxLayout(
            self.right_column
        )
        right_layout.setContentsMargins(
            0, 0, 0, 0
        )
        right_layout.setSpacing(8)

        self.rotary_cycle_panel = RotaryCyclePanel()
        self.sensor_values_panel = SensorValuesPanel()

        right_layout.addWidget(
            self.rotary_cycle_panel,
            5,
        )
        right_layout.addWidget(
            self.sensor_values_panel,
            6,
        )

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

        main_layout.addLayout(
            content_grid,
            1,
        )

        self.application_stack.addWidget(
            self.dashboard_page
        )

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):

        # Dataset and engine selection.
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

        # Engine indicator updates as the user types or selects.
        self.selection_panel.engine_combo.lineEdit().textChanged.connect(
            self.header.set_selected_engine
        )

        # Prediction history.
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

        # Engine visualization.
        self.rotary_cycle_panel.cycle_changed.connect(
            self.change_engine_cycle
        )

        # Console output.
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
        """Display a shared application notification."""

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
        """Clear the currently displayed engine analysis."""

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

        # The cycle indicator must not retain an old value.
        self.header.set_selected_cycle(None)

        self.application_stack.setCurrentWidget(
            self.dashboard_page
        )

    def _apply_result(self, result):
        """Update dashboard visualizations and header context."""

        self.current_result = result

        # Synchronize the header with the active dataset and cycle.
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
        Load the selected dataset and populate its engine catalog.

        Previous dataset state is invalidated before loading so a
        failed load cannot leave an older dataset available for
        analysis or displayed in the header.
        """

        self.current_subset = ""
        self.engine_ids.clear()

        # Clear previous header context before loading.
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

            # Commit the new dataset state only after successful loading.
            self.engine_ids = set(engine_ids)
            self.current_subset = subset

            self.selection_panel.set_engine_ids(
                engine_ids
            )

            # Update the dataset indicator after successful loading.
            self.header.set_selected_dataset(subset)

            self.dashboard.log_message(
                f"Loaded dataset {subset}: "
                f"{len(engine_ids)} engines available."
            )

            self.header.set_system_status(True)

        except Exception as error:

            # Keep MainWindow and selection-panel state synchronized.
            self.current_subset = ""
            self.engine_ids.clear()

            self.selection_panel.current_subset = ""

            self.selection_panel.set_dataset_error(
                f"Could not load {subset}:\n{error}"
            )

            # Ensure failed loading leaves no stale context.
            self.header.clear_context()
            self.header.set_system_status(False)

            self.dashboard.log_message(
                f"Dataset {subset} could not be loaded: {error}",
                "ERROR",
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
        Validate the requested engine and run its prediction.

        Dataset validation is performed here as well as in the UI.
        This prevents stale or mismatched selection state from
        reaching the prediction function.
        """

        # -----------------------------------------------------
        # DATASET STATE VALIDATION
        # -----------------------------------------------------

        if (
            not self.current_subset
            or subset != self.current_subset
            or not self.engine_ids
            or not self.selection_panel.dataset_loaded
        ):
            show_glass_notification(
                self,
                "Dataset Not Loaded",
                "Load a valid dataset before analyzing an engine.",
                "warning",
            )
            return

        # -----------------------------------------------------
        # ENGINE ID VALIDATION
        # -----------------------------------------------------

        if not engine_id_text:
            show_glass_notification(
                self,
                "Engine Not Selected",
                "Select an engine ID from the dropdown "
                "or enter an engine ID.",
                "warning",
            )
            return

        try:
            unit_id = int(engine_id_text)

        except (TypeError, ValueError):
            show_glass_notification(
                self,
                "Invalid Engine ID",
                "Engine ID must be a whole number.",
                "warning",
            )
            return

        if unit_id <= 0:
            show_glass_notification(
                self,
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

            show_glass_notification(
                self,
                "Engine ID Not Available",
                f"Engine {unit_id} is not available in {subset}.\n"
                f"Available engine ID range: {valid_range}.",
                "warning",
            )
            return

        # -----------------------------------------------------
        # RUN PREDICTION
        # -----------------------------------------------------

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

            self.header.set_system_status(True)

            self.dashboard.log_message(
                f"Analysis completed for {subset}, "
                f"engine {unit_id}."
            )

            record_id = result.get("record_id")

            if record_id is not None:
                self.dashboard.log_message(
                    f"Prediction record #{record_id} "
                    "automatically saved to the database."
                )

            self.refresh_history()

        except Exception as error:

            self.dashboard.log_message(
                f"Analysis failed: {error}",
                "ERROR",
            )

            self.header.set_system_status(False)

            show_glass_notification(
                self,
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

        Cycle updates do not create new prediction-history records.
        """

        if (
            self.current_unit_id is None
            or self.current_result is None
            or not self.current_subset
        ):
            return

        try:
            result = predict_engine(
                self.current_subset,
                self.current_unit_id,
                selected_cycle=cycle,
                save=False,
            )

            # _apply_result also updates the header cycle indicator.
            self._apply_result(result)

            self.dashboard.log_message(
                f"Updated engine {self.current_unit_id} "
                f"to cycle {cycle}."
            )

        except Exception as error:

            self.dashboard.log_message(
                f"Cycle update failed: {error}",
                "ERROR",
            )

            show_glass_notification(
                self,
                "Cycle Update Failed",
                str(error),
                "error",
            )

            if self.current_result is not None:
                self.rotary_cycle_panel.set_cycle(
                    int(self.current_result["cycle"]),
                    emit=False,
                )

                # Restore the header to the last valid cycle.
                self.header.set_selected_cycle(
                    self.current_result.get("cycle")
                )

    # =========================================================
    # RESET ENGINE SELECTION
    # =========================================================

    def reset_selection(self):
        """
        Reset dataset selection, engine selection, and analysis state.

        This does not delete prediction history from the database.
        """

        # Reset the selection panel.
        self.selection_panel.reset_panel()

        # Reset MainWindow dataset state.
        self.current_subset = ""
        self.engine_ids.clear()

        # Clear all three header indicators.
        self.header.clear_context()

        # Clear all analysis and measurement data.
        self._clear_analysis()

        # Return to the dashboard.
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
        Reload prediction history without a screen flash.

        The history panel controls its own refresh animation.
        """

        try:
            records = get_prediction_history(
                limit=100
            )

            self.history_panel.set_records(
                records or []
            )

        except Exception as error:

            self.dashboard.log_message(
                f"History loading failed: {error}",
                "ERROR",
            )

            show_glass_notification(
                self,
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
            imported_count = import_prediction_records(
                records
            )

            self.refresh_history()

            self.dashboard.log_message(
                f"Imported {imported_count} prediction "
                "history record(s) into the database."
            )

            show_glass_notification(
                self,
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

            show_glass_notification(
                self,
                "Import Failed",
                str(error),
                "error",
            )

    # =========================================================
    # DELETE SELECTED HISTORY RECORDS
    # =========================================================

    def _delete_history_records(self, record_ids):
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

                show_glass_notification(
                    self,
                    "Records Deleted",
                    f"Successfully deleted {deleted_count} "
                    "selected record(s).",
                    "success",
                )

            else:

                show_glass_notification(
                    self,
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

            show_glass_notification(
                self,
                "Deletion Failed",
                str(error),
                "error",
            )

    # =========================================================
    # DELETE ALL HISTORY RECORDS
    # =========================================================

    def _delete_all_history_records(self):
        try:
            deleted_count = delete_all_prediction_records()

            self.refresh_history()

            self.dashboard.log_message(
                f"Deleted all prediction history records "
                f"({deleted_count})."
            )

            show_glass_notification(
                self,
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

            show_glass_notification(
                self,
                "Deletion Failed",
                str(error),
                "error",
            )
