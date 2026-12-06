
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
    PredictionHistoryPanel,
    show_glass_notification,
)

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
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Aircraft Health Monitoring System")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 700)

        self.engine_ids = set()
        self.current_subset = "FD001"
        self.current_unit_id = None
        self.current_result = None

        self.background = BackgroundWidget()
        self.setCentralWidget(self.background)

        main_layout = QVBoxLayout(self.background)
        main_layout.setContentsMargins(16, 12, 16, 14)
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

        # Allocate more vertical space to Sensor Trend Analysis.
        content_grid.setRowStretch(0, 6)
        content_grid.setRowStretch(1, 4)

        # LEFT COLUMN: Engine Selection + Engine Lifecycle
        self.left_column = QWidget()
        self.left_column.setStyleSheet("background: transparent;")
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

        content_grid.addWidget(self.left_column, 0, 0)

        # CENTER COLUMN: 3D Engine Model + Prediction History
        self.workspace = QStackedWidget()
        self.workspace.setMinimumWidth(360)
        self.workspace.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.dashboard = DashboardPanel()
        self.history_panel = PredictionHistoryPanel()

        self.workspace.addWidget(self.dashboard)
        self.workspace.addWidget(self.history_panel)
        self.workspace.setCurrentWidget(self.dashboard)

        content_grid.addWidget(self.workspace, 0, 1)

        # RIGHT COLUMN: Rotary Cycle Selector + Sensor Measurements
        self.right_column = QWidget()
        self.right_column.setStyleSheet("background: transparent;")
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

        content_grid.addWidget(self.right_column, 0, 2)

        # BOTTOM ROW: Sensor Trends + Python Console
        self.trend_panel = SensorTrendPanel()
        self.trend_panel.setMinimumHeight(230)
        self.trend_panel.chart.setMinimumHeight(110)

        self.console_panel = PythonConsolePanel()

        content_grid.addWidget(self.trend_panel, 1, 0, 1, 2)
        content_grid.addWidget(self.console_panel, 1, 2)

        main_layout.addLayout(content_grid, 1)

        # CONNECT INTERFACE EVENTS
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

        self.rotary_cycle_panel.cycle_changed.connect(
            self.change_engine_cycle
        )

        self.dashboard.message_logged.connect(
            self.console_panel.append_output
        )

        self.dashboard.log_message(
            "Aircraft Health Monitoring System initialized."
        )

        self.load_engine_catalog("FD001")

    def _clear_analysis(self):
        self.current_unit_id = None
        self.current_result = None

        self.dashboard.clear()

        self.sensor_values_panel.set_values({}, [])
        self.trend_panel.set_history([])

        self.engine_cycle_panel.set_cycles(None, None)
        self.rotary_cycle_panel.reset()

        self.workspace.setCurrentWidget(self.dashboard)

    def _apply_result(self, result):
        self.current_result = result

        history = result.get("sensor_history", [])

        self.dashboard.set_result(result)

        self.sensor_values_panel.set_values(
            result.get("sensor_values", {}),
            history,
        )

        self.trend_panel.set_history(history)

        self.engine_cycle_panel.set_prediction(result)

        maximum_cycle = result.get("max_cycle")

        if maximum_cycle is None:
            maximum_cycle = result["cycle"]

        self.rotary_cycle_panel.set_range(
            1,
            int(maximum_cycle),
            int(result["cycle"]),
        )

    def load_engine_catalog(self, subset):
        self.current_subset = subset
        self.header.set_selected_engine("")

        self._clear_analysis()

        try:
            dataframe = load_dataset(subset)

            engine_ids = sorted(
                int(value)
                for value in dataframe["unit_id"].unique()
            )

            self.engine_ids = set(engine_ids)
            self.selection_panel.set_engine_ids(engine_ids)

            self.dashboard.log_message(
                f"Loaded dataset {subset}: "
                f"{len(engine_ids)} engines available."
            )

            self.header.set_system_status(True)

        except Exception as error:
            self.engine_ids.clear()
            self.selection_panel.set_engine_ids([])

            self.dashboard.log_message(
                f"Dataset {subset} could not be loaded: {error}",
                "ERROR",
            )

            self.header.set_system_status(False)

            show_glass_notification(
                self,
                "Dataset Loading Error",
                f"Could not load {subset}:\n{error}",
                "error",
            )

    def analyze_engine(self, subset, engine_id_text):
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

        except ValueError:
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
                if available else "none"
            )

            show_glass_notification(
                self,
                "Engine ID Not Available",
                f"Engine {unit_id} is not available in {subset}.\n"
                f"Available engine ID range: {valid_range}.",
                "warning",
            )
            return

        try:
            self.dashboard.log_message(
                f"Starting analysis for {subset}, engine {unit_id}..."
            )

            result = predict_engine(subset, unit_id)

            self.current_subset = subset
            self.current_unit_id = unit_id

            self._apply_result(result)

            self.workspace.setCurrentWidget(self.dashboard)
            self.header.set_system_status(True)

            self.dashboard.log_message(
                f"Analysis completed for {subset}, engine {unit_id}."
            )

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

    def change_engine_cycle(self, cycle):
        if self.current_unit_id is None:
            return

        if self.current_result is None:
            return

        try:
            result = predict_engine(
                self.current_subset,
                self.current_unit_id,
                selected_cycle=cycle,
                save=False,
            )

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

            # Restore the dial to the last successfully analyzed cycle.
            if self.current_result is not None:
                self.rotary_cycle_panel.set_cycle(
                    int(self.current_result["cycle"]),
                    emit=False,
                )

    def reset_selection(self):
        self.selection_panel.reset_panel()
        self.header.set_selected_engine("")

        self._clear_analysis()

        self.dashboard.log_message(
            "Engine selection and displayed measurements reset."
        )

    def open_history(self):
        self.workspace.setCurrentWidget(self.history_panel)

        self.dashboard.log_message(
            "Opened prediction history."
        )

        self.refresh_history()

    def open_dashboard(self):
        self.workspace.setCurrentWidget(self.dashboard)

        self.dashboard.log_message(
            "Returned to 3D engine model."
        )

    def refresh_history(self):
        try:
            records = get_prediction_history(limit=100)

            self.history_panel.set_records(records)

            self.dashboard.log_message(
                f"Prediction history refreshed: {len(records)} records."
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
