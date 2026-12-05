from PySide6.QtWidgets import (
    QMainWindow,
    QVBoxLayout,
    QGridLayout,
    QWidget,
    QStackedWidget,
    QSizePolicy
)

from gui.background import BackgroundWidget
from gui.header_panel import HeaderPanel
from gui.engine_cycle_panel import EngineCyclePanel
from gui.engine_status_panel import EngineStatusPanel

from gui.workspace_panels import (
    EngineSelectionPanel,
    PredictionHistoryPanel,
    show_glass_notification
)

from gui.dashboard_panels import (
    DashboardPanel,
    SensorValuesPanel,
    SensorTrendPanel,
    PythonConsolePanel
)

from main import (
    load_dataset,
    predict_engine,
    get_prediction_history
)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Aircraft Health Monitoring System")
        self.resize(1440, 900)
        self.setMinimumSize(1180, 760)

        self.engine_ids = set()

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

        # Allocate more vertical space to the lower dashboard row.
        content_grid.setRowStretch(0, 7)
        content_grid.setRowStretch(1, 3)

        # LEFT COLUMN: Engine Selection + Engine Health Intelligence
        self.left_column = QWidget()
        self.left_column.setStyleSheet("background: transparent;")
        self.left_column.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        left_layout = QVBoxLayout(self.left_column)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(8)

        self.selection_panel = EngineSelectionPanel()
        self.selection_panel.setMinimumWidth(250)
        self.selection_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )

        self.engine_status_panel = EngineStatusPanel()
        self.engine_status_panel.setMinimumWidth(250)
        self.engine_status_panel.setMinimumHeight(300)
        self.engine_status_panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        left_layout.addWidget(self.selection_panel, 0)
        left_layout.addWidget(self.engine_status_panel, 1)

        content_grid.addWidget(self.left_column, 0, 0)

        # CENTER COLUMN: Dashboard and Prediction History
        self.workspace = QStackedWidget()
        self.workspace.setMinimumWidth(360)
        self.workspace.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.dashboard = DashboardPanel()
        self.history_panel = PredictionHistoryPanel()

        self.workspace.addWidget(self.dashboard)
        self.workspace.addWidget(self.history_panel)

        content_grid.addWidget(self.workspace, 0, 1)

        # RIGHT COLUMN: Lifecycle and Latest Sensor Measurements
        self.right_column = QWidget()
        self.right_column.setStyleSheet("background: transparent;")

        right_layout = QVBoxLayout(self.right_column)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)

        self.engine_cycle_panel = EngineCyclePanel()
        self.sensor_values_panel = SensorValuesPanel()

        right_layout.addWidget(self.engine_cycle_panel, 5)
        right_layout.addWidget(self.sensor_values_panel, 6)

        content_grid.addWidget(self.right_column, 0, 2)

        # BOTTOM ROW: Sensor Trends and Application Event Log
        self.trend_panel = SensorTrendPanel()
        self.trend_panel.setMinimumHeight(255)
        self.trend_panel.chart.setMinimumHeight(175)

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

        self.dashboard.message_logged.connect(
            self.console_panel.append_output
        )

        self.dashboard.log_message(
            "Aircraft Health Monitoring System initialized."
        )

        self.load_engine_catalog("FD001")

    def load_engine_catalog(self, subset):
        self.header.set_selected_engine("")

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
                "ERROR"
            )

            self.header.set_system_status(False)

            show_glass_notification(
                self,
                "Dataset Loading Error",
                f"Could not load {subset}:\n{error}",
                "error"
            )

    def analyze_engine(self, subset, engine_id_text):
        if not engine_id_text:
            show_glass_notification(
                self,
                "Engine Not Selected",
                "Select an engine ID from the dropdown "
                "or enter an engine ID.",
                "warning"
            )
            return

        try:
            unit_id = int(engine_id_text)

        except ValueError:
            show_glass_notification(
                self,
                "Invalid Engine ID",
                "Engine ID must be a whole number.",
                "warning"
            )
            return

        if unit_id <= 0:
            show_glass_notification(
                self,
                "Invalid Engine ID",
                "Engine ID must be a positive integer.",
                "warning"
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
                "warning"
            )
            return

        try:
            self.dashboard.log_message(
                f"Starting analysis for {subset}, engine {unit_id}..."
            )

            result = predict_engine(subset, unit_id)

            self.dashboard.set_result(result)

            history = result.get("sensor_history", [])

            self.sensor_values_panel.set_values(
                result.get("sensor_values", {}),
                history
            )

            self.trend_panel.set_history(history)

            self.engine_cycle_panel.set_prediction(
                result["cycle"],
                result["predicted_rul"]
            )

            self.engine_status_panel.set_status(
                result.get("maintenance_status"),
                result
            )

            self.workspace.setCurrentWidget(self.dashboard)
            self.header.set_system_status(True)

            self.dashboard.log_message(
                f"Analysis completed for {subset}, engine {unit_id}."
            )

        except Exception as error:
            self.dashboard.log_message(
                f"Analysis failed: {error}",
                "ERROR"
            )

            self.header.set_system_status(False)

            show_glass_notification(
                self,
                "Analysis Failed",
                str(error),
                "error"
            )

    def reset_selection(self):
        self.selection_panel.reset_panel()

        self.header.set_selected_engine("")
        self.dashboard.clear()

        self.sensor_values_panel.set_values({}, [])
        self.trend_panel.set_history([])
        self.engine_cycle_panel.set_cycles(None, None)
        self.engine_status_panel.reset_status()

        self.workspace.setCurrentWidget(self.dashboard)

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
            "Returned to engine overview."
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
                "ERROR"
            )

            show_glass_notification(
                self,
                "History Loading Error",
                str(error),
                "error"
            )
