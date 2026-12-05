
import math

from PySide6.QtCore import Qt, QPointF, QDateTime, QTimer, Signal, QEvent
from PySide6.QtGui import (
    QColor, QPainter, QPen, QFont, QPainterPath, QBrush
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox, QGridLayout,
    QTableWidget, QTableWidgetItem, QHeaderView, QPlainTextEdit,
    QSizePolicy
)

from gui.workspace_panels import GlassPanel, apply_glass_combo_style
from gui.dropdown_menu import (
    apply_dropdown_popup_style,
    inspect_dropdown_popup
)
from PySide6.QtCore import QByteArray
from PySide6.QtSvg import QSvgRenderer


TREND_COLORS = {
    "increasing": QColor("#4DBBFF"),
    "decreasing": QColor("#FF687A"),
    "stable": QColor("#68D6A4"),
    "unavailable": QColor("#AAB9C8"),
}


def make_heading_icon():
    icon = QLabel("◈")
    icon.setFixedWidth(23)
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("""
        color: #69D9FF;
        font-size: 20px;
        font-weight: 700;
        background: transparent;
    """)
    return icon


def make_panel_heading(text):
    row = QHBoxLayout()
    row.setSpacing(7)

    heading = QLabel(text)
    heading.setStyleSheet("""
        color: white;
        font-size: 14px;
        font-weight: 800;
        letter-spacing: 0.8px;
        background: transparent;
    """)

    row.addWidget(make_heading_icon())
    row.addWidget(heading)
    return row


def classify_sensor_trend(history, sensor_name):
    """Determine sensor direction using least-squares linear regression."""
    points = []

    for item in history or []:
        try:
            cycle = float(item["cycle"])
            value = float(item[sensor_name])

            if math.isfinite(cycle) and math.isfinite(value):
                points.append((cycle, value))

        except (KeyError, TypeError, ValueError):
            continue

    if len(points) < 3:
        return "unavailable"

    points.sort(key=lambda point: point[0])

    x = [point[0] for point in points]
    y = [point[1] for point in points]

    x_mean = sum(x) / len(x)
    y_mean = sum(y) / len(y)

    denominator = sum(
        (value - x_mean) ** 2 for value in x
    )

    if denominator <= 1e-12:
        return "unavailable"

    slope = sum(
        (x_value - x_mean) * (y_value - y_mean)
        for x_value, y_value in zip(x, y)
    ) / denominator

    fitted_change = slope * (x[-1] - x[0])
    mean_magnitude = sum(abs(value) for value in y) / len(y)
    threshold = max(mean_magnitude * 0.0001, 1e-12)

    if fitted_change > threshold:
        return "increasing"

    if fitted_change < -threshold:
        return "decreasing"

    return "stable"


class SensorTrendWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.history = []
        self.sensor_name = None
        self.trend = "unavailable"
        self.visible_count = 0
        self.points = []

        # Increased chart height to use the enlarged trend panel.
        self.setMinimumHeight(175)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(
            self._advance_animation
        )

    def set_data(self, history, sensor_name):
        self.history = history or []
        self.sensor_name = sensor_name

        self.trend = (
            classify_sensor_trend(self.history, sensor_name)
            if sensor_name else "unavailable"
        )

        self.points = self._extract_points()
        self.visible_count = 1 if self.points else 0

        if len(self.points) > 1:
            self.animation_timer.start(18)
        else:
            self.animation_timer.stop()

        self.update()

    def _extract_points(self):
        values = []

        if not self.sensor_name:
            return values

        for item in self.history:
            try:
                cycle = float(item["cycle"])
                value = float(item[self.sensor_name])

                if math.isfinite(cycle) and math.isfinite(value):
                    values.append((cycle, value))

            except (KeyError, TypeError, ValueError):
                continue

        return sorted(values, key=lambda point: point[0])

    def _advance_animation(self):
        if self.visible_count >= len(self.points):
            self.animation_timer.stop()
            return

        self.visible_count = min(
            len(self.points),
            self.visible_count + max(1, len(self.points) // 90)
        )

        self.update()

    @staticmethod
    def _build_smooth_path(points):
        """Create a cubic curve passing through the measured points."""
        path = QPainterPath()

        if not points:
            return path

        path.moveTo(points[0])

        if len(points) == 1:
            return path

        for index in range(len(points) - 1):
            p0 = points[max(0, index - 1)]
            p1 = points[index]
            p2 = points[index + 1]
            p3 = points[min(len(points) - 1, index + 2)]

            control1 = QPointF(
                p1.x() + (p2.x() - p0.x()) / 6.0,
                p1.y() + (p2.y() - p0.y()) / 6.0
            )

            control2 = QPointF(
                p2.x() - (p3.x() - p1.x()) / 6.0,
                p2.y() - (p3.y() - p1.y()) / 6.0
            )

            path.cubicTo(control1, control2, p2)

        return path

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        rect = self.rect().adjusted(43, 22, -12, -25)
        trend_color = TREND_COLORS[self.trend]

        painter.setPen(QColor(210, 235, 255, 210))
        painter.setFont(
            QFont("Segoe UI", 9, QFont.Weight.DemiBold)
        )

        title = self.sensor_name or "Sensor"
        painter.drawText(7, 14, f"{title} trend")

        painter.setPen(QPen(trend_color, 1.5))
        painter.drawText(
            self.width() - 112,
            14,
            self.trend.upper()
            if self.trend != "unavailable"
            else "NO DATA"
        )

        if len(self.points) < 2:
            painter.setPen(QColor(190, 215, 235, 150))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                "Sensor history unavailable"
            )
            painter.end()
            return

        x_min = self.points[0][0]
        x_max = self.points[-1][0]

        y_min = min(value for _, value in self.points)
        y_max = max(value for _, value in self.points)

        if x_max == x_min:
            x_max = x_min + 1

        if y_max == y_min:
            padding = max(abs(y_max) * 0.02, 0.01)
        else:
            padding = (y_max - y_min) * 0.08

        y_min -= padding
        y_max += padding

        painter.setPen(
            QPen(QColor(200, 225, 245, 38), 1)
        )

        for index in range(4):
            y = rect.top() + rect.height() * index / 3
            painter.drawLine(
                QPointF(rect.left(), y),
                QPointF(rect.right(), y)
            )

        for index in range(5):
            x = rect.left() + rect.width() * index / 4
            painter.drawLine(
                QPointF(x, rect.top()),
                QPointF(x, rect.bottom())
            )

        visible = self.points[:self.visible_count]
        screen_points = []

        for cycle, value in visible:
            x = rect.left() + (
                (cycle - x_min) / (x_max - x_min)
            ) * rect.width()

            y = rect.bottom() - (
                (value - y_min) / (y_max - y_min)
            ) * rect.height()

            screen_points.append(QPointF(x, y))

        if len(screen_points) >= 2:
            path = self._build_smooth_path(screen_points)

            pen = QPen(trend_color, 2.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        if screen_points:
            last_point = screen_points[-1]
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(trend_color)
            painter.drawEllipse(last_point, 3.8, 3.8)

        painter.setPen(QColor(205, 230, 250, 190))
        painter.setFont(QFont("Segoe UI", 7))

        painter.drawText(
            3, int(rect.top() + 4), f"{y_max:.2f}"
        )
        painter.drawText(
            3, int(rect.bottom()), f"{y_min:.2f}"
        )
        painter.drawText(
            int(rect.left()),
            self.height() - 5,
            f"Cycle {int(x_min)}"
        )
        painter.drawText(
            int(rect.right()) - 55,
            self.height() - 5,
            f"Cycle {int(x_max)}"
        )

        painter.end()


class SensorTrendPanel(GlassPanel):
    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 9)
        layout.setSpacing(6)

        top = QHBoxLayout()
        top.setSpacing(7)

        heading = QLabel("SENSOR TREND ANALYSIS")
        heading.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: 800;
            letter-spacing: 0.8px;
            background: transparent;
        """)

        top.addWidget(make_heading_icon())
        top.addWidget(heading)
        top.addStretch()

        self.sensor_combo = QComboBox()
        self.sensor_combo.setMinimumWidth(105)
        self.sensor_combo.setMaximumWidth(125)

        apply_glass_combo_style(self.sensor_combo)
        apply_dropdown_popup_style(self.sensor_combo)

        top.addWidget(self.sensor_combo)
        layout.addLayout(top)

        self.chart = SensorTrendWidget()
        layout.addWidget(self.chart, 1)

        legend = QHBoxLayout()
        legend.setSpacing(12)

        for label, trend in (
            ("Increasing", "increasing"),
            ("Decreasing", "decreasing"),
            ("Stable", "stable"),
        ):
            marker = QLabel("●")
            marker.setStyleSheet(
                f"color: {TREND_COLORS[trend].name()}; "
                "background: transparent;"
            )

            text_label = QLabel(label)
            text_label.setStyleSheet("""
                color: rgba(220, 235, 248, 190);
                font-size: 9px;
                background: transparent;
            """)

            legend.addWidget(marker)
            legend.addWidget(text_label)

        legend.addStretch()
        layout.addLayout(legend)

        self.history = []

        # Increased from 205 to provide more chart area.
        self.setMinimumHeight(255)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.sensor_combo.currentTextChanged.connect(
            self.update_chart
        )

    def showEvent(self, event):
        super().showEvent(event)
        self.sensor_combo.view().window().installEventFilter(self)

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Show:
            print("\nSENSOR DROPDOWN POPUP OPENED")
            inspect_dropdown_popup(self.sensor_combo)

        return super().eventFilter(watched, event)

    def set_history(self, history):
        self.history = history or []

        sensors = sorted(
            [
                key
                for key in (
                    self.history[0].keys()
                    if self.history else []
                )
                if key.startswith("sensor_")
            ],
            key=lambda name: int(name.split("_")[1])
        )

        self.sensor_combo.blockSignals(True)
        self.sensor_combo.clear()
        self.sensor_combo.addItems(sensors)
        self.sensor_combo.blockSignals(False)

        if sensors:
            self.update_chart(sensors[0])
        else:
            self.chart.set_data([], None)

    def update_chart(self, sensor_name):
        self.chart.set_data(self.history, sensor_name)




class SensorCategoryIcon(QWidget):
    """Draw compact category icons using Qt vector graphics."""

    def __init__(self, category, color, parent=None):
        super().__init__(parent)
        self.category = category
        self.color = QColor(color)
        self.setFixedSize(25, 25)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.color, 2.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.category == "temperature":
            painter.drawRoundedRect(10, 3, 7, 14, 3, 3)
            painter.drawLine(13.5, 8, 13.5, 18)
            painter.drawEllipse(8, 15, 11, 11)
            painter.drawLine(13.5, 10, 13.5, 19)

        elif self.category == "pressure":
            painter.drawArc(3, 4, 19, 19, 0, 180 * 16)
            painter.drawLine(12, 13, 18, 8)
            painter.drawEllipse(10, 11, 4, 4)
            painter.drawLine(4, 15, 20, 15)

        elif self.category == "speed":
            painter.drawArc(3, 4, 19, 19, 0, 180 * 16)
            painter.drawLine(12, 14, 18, 8)
            painter.drawEllipse(10, 12, 4, 4)
            painter.drawLine(4, 15, 7, 15)
            painter.drawLine(17, 15, 20, 15)

        painter.end()



class SensorCategoryIcon(QWidget):
    """Realistic SVG-style instrument icons."""

    ICONS = {
        "temperature": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
                <g fill="none" stroke="#B9D3E5" stroke-width="2.3"
                   stroke-linecap="round" stroke-linejoin="round">
                    <path d="M19 28V9a5 5 0 0 1 10 0v19"/>
                    <circle cx="24" cy="34" r="9"/>
                    <path d="M24 34V13"/>
                    <path d="M32 12h4M32 19h3M32 26h4"/>
                    <path d="M24 25v9"/>
                </g>
            </svg>
        """,
        "pressure": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
                <g fill="none" stroke="#B9D3E5" stroke-width="2.3"
                   stroke-linecap="round" stroke-linejoin="round">
                    <circle cx="24" cy="24" r="18"/>
                    <path d="M11 29a14 14 0 0 1 26 0"/>
                    <path d="M13 17l3 3M24 10v5M35 17l-3 3"/>
                    <path d="M24 25l9-10"/>
                    <circle cx="24" cy="25" r="2.5"/>
                    <path d="M14 34h20"/>
                </g>
            </svg>
        """,
        "speed": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
                <g fill="none" stroke="#B9D3E5" stroke-width="2.3"
                   stroke-linecap="round" stroke-linejoin="round">
                    <path d="M7 35a19 19 0 1 1 34 0"/>
                    <path d="M11 25l4 1M15 15l4 3M24 10v5M33 15l-4 3M37 25l-4 1"/>
                    <path d="M24 29l12-12"/>
                    <circle cx="24" cy="29" r="3"/>
                    <path d="M13 38h22"/>
                </g>
            </svg>
        """,
    }

    def __init__(self, category, parent=None):
        super().__init__(parent)
        self.renderer = QSvgRenderer(
            QByteArray(self.ICONS[category].encode("utf-8"))
        )
        self.setFixedSize(28, 28)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.renderer.render(painter, self.rect())
        painter.end()

class SensorTrendIcon(QWidget):
    """Small SVG indicator for sensor trend direction."""

    ICONS = {
        "increasing": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                <path d="M4 17L17 4M8 4h9v9"
                      fill="none" stroke="#4DBBFF"
                      stroke-width="2.4" stroke-linecap="round"
                      stroke-linejoin="round"/>
            </svg>
        """,
        "decreasing": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                <path d="M4 7l13 13M8 20h9v-9"
                      fill="none" stroke="#FF687A"
                      stroke-width="2.4" stroke-linecap="round"
                      stroke-linejoin="round"/>
            </svg>
        """,
        "stable": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                <path d="M4 12h16"
                      fill="none" stroke="#68D6A4"
                      stroke-width="2.6" stroke-linecap="round"/>
            </svg>
        """,
        "unavailable": """
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                <circle cx="12" cy="12" r="8.5"
                        fill="none" stroke="#AAB9C8" stroke-width="2"/>
                <path d="M9.5 9a2.6 2.6 0 0 1 5 1
                         c0 1.8-2.5 2-2.5 4"
                      fill="none" stroke="#AAB9C8"
                      stroke-width="2" stroke-linecap="round"/>
                <circle cx="12" cy="17.5" r="1"
                        fill="#AAB9C8"/>
            </svg>
        """,
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.renderer = QSvgRenderer()
        self.setFixedSize(16, 16)
        self.set_trend("unavailable")

    def set_trend(self, trend):
        svg = self.ICONS.get(
            trend,
            self.ICONS["unavailable"]
        )
        self.renderer.load(
            QByteArray(svg.encode("utf-8"))
        )
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )
        self.renderer.render(painter, self.rect())
        painter.end()

class SensorValuesPanel(GlassPanel):
    SENSOR_GROUPS = {
        "TEMPERATURE": {
            "icon": "temperature",
            "sensors": {
                "T1": "sensor_1",
                "T2": "sensor_2",
                "T3": "sensor_3",
                "T4": "sensor_4",
            },
            "columns": 2,
        },
        "PRESSURE": {
            "icon": "pressure",
            "sensors": {
                "P1": "sensor_5",
                "P2": "sensor_6",
                "P3": "sensor_7",
                "P4": "sensor_11",
            },
            "columns": 2,
        },
        "SPEED": {
            "icon": "speed",
            "sensors": {
                "S1": "sensor_8",
                "S2": "sensor_9",
                "S3": "sensor_13",
                "S4": "sensor_14",
                "S5": "sensor_18",
                "S6": "sensor_19",
            },
            "columns": 3,
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.value_labels = {}
        self.sensor_labels = {}
        self.trend_icons = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(9)

        layout.addLayout(
            make_panel_heading("SENSOR MONITORING")
        )

        top_row = QHBoxLayout()
        top_row.setSpacing(10)

        self.temperature_panel = self._create_group_panel(
            "TEMPERATURE",
            self.SENSOR_GROUPS["TEMPERATURE"]
        )

        self.pressure_panel = self._create_group_panel(
            "PRESSURE",
            self.SENSOR_GROUPS["PRESSURE"]
        )

        top_row.addWidget(self.temperature_panel, 1)
        top_row.addWidget(self.pressure_panel, 1)
        layout.addLayout(top_row, 1)

        self.speed_panel = self._create_group_panel(
            "SPEED",
            self.SENSOR_GROUPS["SPEED"]
        )

        layout.addWidget(self.speed_panel, 1)

        self.setMinimumHeight(300)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

    def _create_group_panel(self, title, config):
        panel = QWidget()
        panel.setObjectName("sensorGroupPanel")

        panel.setStyleSheet("""
            QWidget#sensorGroupPanel {
                background: rgba(255, 255, 255, 5);
                border: 1px solid rgba(150, 195, 225, 55);
                border-radius: 10px;
            }
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 9, 12, 9)
        layout.setSpacing(9)

        heading = QHBoxLayout()
        heading.setSpacing(8)

        icon = SensorCategoryIcon(config["icon"])

        name = QLabel(title)
        name.setStyleSheet("""
            color: white;
            font-size: 13px;
            font-weight: 800;
            letter-spacing: 0.8px;
            background: transparent;
            border: none;
        """)

        heading.addWidget(icon)
        heading.addWidget(name)
        heading.addStretch()

        layout.addLayout(heading)

        sensors_layout = QGridLayout()
        sensors_layout.setContentsMargins(3, 4, 3, 3)
        sensors_layout.setHorizontalSpacing(14)
        sensors_layout.setVerticalSpacing(13)

        columns = config["columns"]

        for index, (label, sensor_key) in enumerate(
            config["sensors"].items()
        ):
            entry = QWidget()
            entry.setStyleSheet("""
                background: transparent;
                border: none;
            """)

            entry_layout = QHBoxLayout(entry)
            entry_layout.setContentsMargins(3, 3, 3, 3)
            entry_layout.setSpacing(0)

            trend_icon = SensorTrendIcon()

            sensor_name = QLabel(label)
            sensor_name.setStyleSheet("""
                color: #E5EDF5;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            """)

            value = QLabel("--")
            value.setMinimumWidth(48)
            value.setStyleSheet("""
                color: #FFFFFF;
                font-size: 16px;
                font-weight: 800;
                background: transparent;
                border: none;
            """)

            entry_layout.addWidget(trend_icon)
            entry_layout.addSpacing(7)
            entry_layout.addWidget(sensor_name)
            entry_layout.addSpacing(20)
            entry_layout.addWidget(value)
            entry_layout.addStretch()

            row = index // columns
            column = index % columns

            sensors_layout.addWidget(entry, row, column)

            self.trend_icons[sensor_key] = trend_icon
            self.sensor_labels[sensor_key] = sensor_name
            self.value_labels[sensor_key] = value

        layout.addLayout(sensors_layout)
        layout.addStretch(1)

        return panel

    def set_values(self, sensor_values, history=None):
        sensor_values = sensor_values or {}
        history = history or []

        for sensor_key, value_label in self.value_labels.items():
            trend = classify_sensor_trend(
                history,
                sensor_key
            )

            # Update only the SVG indicator.
            self.trend_icons[sensor_key].set_trend(trend)

            # Keep sensor labels and readings neutral.
            self.sensor_labels[sensor_key].setStyleSheet("""
                color: #E5EDF5;
                font-size: 12px;
                font-weight: 700;
                background: transparent;
                border: none;
            """)

            value_label.setStyleSheet("""
                color: #FFFFFF;
                font-size: 16px;
                font-weight: 800;
                background: transparent;
                border: none;
            """)

            value = sensor_values.get(sensor_key)

            if value is None:
                value_label.setText("--")
                continue

            try:
                numeric_value = float(value)

                if not math.isfinite(numeric_value):
                    raise ValueError("Invalid sensor value")

                value_label.setText(
                    f"{numeric_value:.2f}"
                )

            except (TypeError, ValueError):
                value_label.setText("--")



class PythonConsolePanel(GlassPanel):
    """Read-only application event log; not an interactive interpreter."""

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        layout.addLayout(
            make_panel_heading("PYTHON CONSOLE")
        )

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(150)
        self.output.setPlaceholderText(
            "Application events will appear here."
        )

        self.output.setStyleSheet("""
            QPlainTextEdit {
                color: #B9E7C8;
                background: rgba(2, 12, 23, 145);
                border: 1px solid rgba(130, 190, 220, 65);
                border-radius: 7px;
                padding: 7px;
                font-family: Consolas, 'Courier New', monospace;
                font-size: 10px;
            }
            QScrollBar:vertical {
                background: rgba(5, 25, 45, 75);
                width: 7px;
                margin: 1px;
                border-radius: 3px;
            }
            QScrollBar::handle:vertical {
                background: rgba(160, 205, 235, 110);
                border-radius: 3px;
                min-height: 22px;
            }
        """)

        layout.addWidget(self.output, 1)

        self.setMinimumHeight(190)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

    def append_output(self, message, level="INFO"):
        timestamp = QDateTime.currentDateTime().toString(
            "HH:mm:ss"
        )

        self.output.appendPlainText(
            f"[{timestamp}] [{level.upper()}] {message}"
        )


class DashboardPanel(QWidget):
    message_logged = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        from gui.engine_3d_panel import Engine3DPanel

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.engine_view = Engine3DPanel()
        layout.addWidget(self.engine_view, 1)

    def set_result(self, result):
        self.log_message(
            f"Analysis complete: "
            f"subset={result.get('subset')}, "
            f"engine={result.get('unit_id')}, "
            f"cycle={result.get('cycle')}, "
            f"predicted_RUL="
            f"{float(result.get('predicted_rul', 0)):.2f} cycles."
        )

    def clear(self):
        self.log_message(
            "Displayed engine selection and measurements reset."
        )

    def log_message(self, message, level="INFO"):
        self.message_logged.emit(str(message), str(level))
