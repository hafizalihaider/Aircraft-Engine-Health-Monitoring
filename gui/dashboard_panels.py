import math

from PySide6.QtCore import Qt, QPointF, QDateTime, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QFont, QPainterPath
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QPlainTextEdit,
    QFrame, QGridLayout
)

from gui.workspace_panels import GlassPanel
from gui.custom_icons import icon_pixmap


# Direction colors describe movement only; they are not health classifications.
TREND_COLORS = {
    "increasing": QColor("#55C8FF"),
    "decreasing": QColor("#F0B85A"),
    "stable": QColor("#B7C7D8"),
    "unavailable": QColor("#8294A8"),
}

TREND_SYMBOLS = {
    "increasing": "↑",
    "decreasing": "↓",
    "stable": "→",
    "unavailable": "—",
}

TREND_WINDOW_CYCLES = 10
TREND_STABLE_TOLERANCE = 0.01


def _sensor_points(history, sensor_name):
    """Return finite, unique-cycle measurements ordered by engine cycle."""
    by_cycle = {}
    for item in history or []:
        try:
            cycle = float(item["cycle"])
            value = float(item[sensor_name])
            if math.isfinite(cycle) and math.isfinite(value):
                by_cycle[cycle] = value
        except (KeyError, TypeError, ValueError):
            continue
    return sorted(by_cycle.items())


def classify_sensor_trend(history, sensor_name):
    """Classify one sensor from a 10-cycle least-squares trend.

    The fitted change across the window is normalized by the mean absolute
    measurement. Changes within 1% are treated as stable. This is a direction
    indicator only, not a health or maintenance judgement.
    """
    points = _sensor_points(history, sensor_name)[-TREND_WINDOW_CYCLES:]
    if len(points) < TREND_WINDOW_CYCLES:
        return "unavailable"

    xs = [cycle for cycle, _ in points]
    ys = [value for _, value in points]
    x_mean = sum(xs) / len(xs)
    y_mean = sum(ys) / len(ys)
    denominator = sum((x - x_mean) ** 2 for x in xs)
    if denominator <= 1e-12:
        return "unavailable"

    slope = sum((x - x_mean) * (y - y_mean) for x, y in points) / denominator
    fitted_change = slope * (xs[-1] - xs[0])
    mean_magnitude = sum(abs(value) for value in ys) / len(ys)
    if mean_magnitude <= 1e-12:
        return "stable" if abs(fitted_change) <= 1e-12 else "unavailable"

    normalized_change = fitted_change / mean_magnitude
    if normalized_change > TREND_STABLE_TOLERANCE:
        return "increasing"
    if normalized_change < -TREND_STABLE_TOLERANCE:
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
        self.setFixedHeight(105)

        self.animation_timer = QTimer(self)
        self.animation_timer.timeout.connect(self._advance_animation)

    def set_data(self, history, sensor_name):
        self.history = history or []
        self.sensor_name = sensor_name
        self.trend = classify_sensor_trend(self.history, sensor_name) if sensor_name else "unavailable"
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

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(43, 22, -12, -25)
        trend_color = TREND_COLORS[self.trend]

        painter.setPen(QColor(210, 235, 255, 190))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        title = self.sensor_name or "Sensor"
        painter.drawText(7, 14, f"{title} trend")

        painter.setPen(QPen(trend_color, 1.5))
        painter.drawText(
            self.width() - 112, 14,
            self.trend.upper() if self.trend != "unavailable" else "NO DATA"
        )

        if len(self.points) < 2:
            painter.setPen(QColor(190, 215, 235, 150))
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignCenter,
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

        painter.setPen(QPen(QColor(200, 225, 245, 32), 1))
        for index in range(4):
            y = rect.top() + rect.height() * index / 3
            painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))

        for index in range(5):
            x = rect.left() + rect.width() * index / 4
            painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))

        path = QPainterPath()
        visible = self.points[:self.visible_count]

        for index, (cycle, value) in enumerate(visible):
            x = rect.left() + ((cycle - x_min) / (x_max - x_min)) * rect.width()
            y = rect.bottom() - ((value - y_min) / (y_max - y_min)) * rect.height()
            point = QPointF(x, y)
            if index == 0:
                path.moveTo(point)
            else:
                path.lineTo(point)

        pen = QPen(trend_color, 2.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.drawPath(path)

        if visible:
            last_cycle, last_value = visible[-1]
            last_x = rect.left() + ((last_cycle - x_min) / (x_max - x_min)) * rect.width()
            last_y = rect.bottom() - ((last_value - y_min) / (y_max - y_min)) * rect.height()
            painter.setBrush(trend_color)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(QPointF(last_x, last_y), 3.5, 3.5)

        painter.setPen(QColor(205, 230, 250, 175))
        painter.setFont(QFont("Segoe UI", 7))
        painter.drawText(3, int(rect.top() + 4), f"{y_max:.2f}")
        painter.drawText(3, int(rect.bottom()), f"{y_min:.2f}")
        painter.drawText(int(rect.left()), self.height() - 5, f"Cycle {int(x_min)}")
        painter.drawText(int(rect.right()) - 55, self.height() - 5, f"Cycle {int(x_max)}")
        painter.end()


class SensorTrendPanel(GlassPanel):
    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 9, 12, 7)
        layout.setSpacing(4)

        top = QHBoxLayout()
        heading = QLabel("SENSOR TREND ANALYSIS")
        heading.setStyleSheet("""
            color: white;
            font-size: 10px;
            font-weight: 700;
            background: transparent;
        """)

        self.sensor_combo = QComboBox()
        self.sensor_combo.setMinimumWidth(105)
        self.sensor_combo.setMaximumWidth(125)
        self.sensor_combo.setStyleSheet("""
            QComboBox {
                color: white;
                background: rgba(8, 30, 55, 145);
                border: 1px solid rgba(205, 235, 255, 85);
                border-radius: 6px;
                padding: 3px 7px;
                font-size: 9px;
            }
            QComboBox QAbstractItemView {
                color: white;
                background: #102d49;
                selection-background-color: #24658a;
            }
        """)

        top.addWidget(heading)
        top.addStretch()
        top.addWidget(self.sensor_combo)
        layout.addLayout(top)

        self.chart = SensorTrendWidget()
        layout.addWidget(self.chart)

        legend = QHBoxLayout()
        legend.setSpacing(12)
        for label, trend in (
            ("Increasing", "increasing"),
            ("Decreasing", "decreasing"),
            ("Stable", "stable"),
        ):
            marker = QLabel("●")
            marker.setStyleSheet(
                f"color: {TREND_COLORS[trend].name()}; background: transparent;"
            )
            text_label = QLabel(label)
            text_label.setStyleSheet(
                "color: rgba(220, 235, 248, 190); font-size: 8px; background: transparent;"
            )
            legend.addWidget(marker)
            legend.addWidget(text_label)
        legend.addStretch()
        layout.addLayout(legend)

        self.history = []
        self.setFixedHeight(160)
        self.sensor_combo.currentTextChanged.connect(self.update_chart)

    def set_history(self, history):
        self.history = history or []

        sensors = sorted(
            [
                key for key in (self.history[0].keys() if self.history else [])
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


class SensorValuesPanel(GlassPanel):
    """Latest sensor readings grouped by type with independent 10-cycle trends."""

    SENSOR_GROUPS = {
        "TEMPERATURE": [
            ("sensor_1", "T2"),
            ("sensor_2", "T24"),
            ("sensor_3", "T30"),
            ("sensor_4", "T50"),
        ],
        "PRESSURE": [
            ("sensor_5", "P2"),
            ("sensor_6", "P15"),
            ("sensor_7", "P30"),
            ("sensor_11", "Ps30"),
        ],
        "SPEED": [
            ("sensor_8", "Nf"),
            ("sensor_9", "Nc"),
            ("sensor_13", "NRf"),
            ("sensor_14", "NRc"),
            ("sensor_18", "Nf_dmd"),
            ("sensor_19", "PCNfR_dmd"),
        ],
    }

    GROUP_ACCENTS = {
        "TEMPERATURE": "#FF806F",
        "PRESSURE": "#55D9FF",
        "SPEED": "#B99AFF",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.history = []
        self.value_labels = {}
        self.trend_labels = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 9, 11, 9)
        layout.setSpacing(7)

        heading_row = QHBoxLayout()
        heading = QLabel("SENSOR MONITORING")
        heading.setStyleSheet("""
            color: white;
            font-size: 11px;
            font-weight: 800;
            letter-spacing: .55px;
            background: transparent;
        """)
        self.cycle_label = QLabel("LATEST AVAILABLE CYCLE")
        self.cycle_label.setStyleSheet("""
            color: rgba(190, 215, 235, 175);
            font-size: 8px;
            font-weight: 700;
            background: transparent;
        """)
        heading_row.addWidget(heading)
        heading_row.addStretch()
        heading_row.addWidget(self.cycle_label)
        layout.addLayout(heading_row)

        top_row = QHBoxLayout()
        top_row.setSpacing(7)
        top_row.addWidget(self._build_group_card("TEMPERATURE", columns=2), 1)
        top_row.addWidget(self._build_group_card("PRESSURE", columns=2), 1)
        layout.addLayout(top_row, 1)

        layout.addWidget(self._build_group_card("SPEED", columns=3), 1)
        self.setFixedHeight(430)

    def _build_group_card(self, group_name, columns):
        card = QFrame()
        card.setObjectName("sensorGroupCard")
        card.setStyleSheet("""
            QFrame#sensorGroupCard {
                background: rgba(8, 30, 53, 105);
                border: 1px solid rgba(185, 220, 245, 48);
                border-radius: 9px;
            }
        """)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(9, 7, 9, 7)
        card_layout.setSpacing(5)

        title_row = QHBoxLayout()
        group_icon = QLabel()
        group_icon.setFixedSize(22, 22)
        icon_name = {
            "TEMPERATURE": "temperature",
            "PRESSURE": "pressure",
            "SPEED": "speed",
        }[group_name]
        group_icon.setPixmap(
            icon_pixmap(icon_name, self.GROUP_ACCENTS[group_name], 22)
        )
        group_icon.setStyleSheet("background:transparent;border:none;")
        title = QLabel(group_name)
        title.setStyleSheet("""
            color: rgba(218, 235, 249, 225);
            font-size: 9px;
            font-weight: 800;
            letter-spacing: .5px;
            background: transparent;
        """)
        title_row.addWidget(group_icon)
        title_row.addWidget(title)
        title_row.addStretch()
        card_layout.addLayout(title_row)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(6)
        grid.setVerticalSpacing(5)

        for index, (sensor_key, display_name) in enumerate(self.SENSOR_GROUPS[group_name]):
            entry = QFrame()
            entry.setStyleSheet("""
                QFrame {
                    background: rgba(3, 17, 32, 95);
                    border: 1px solid rgba(180, 215, 240, 28);
                    border-radius: 6px;
                }
            """)
            entry_layout = QVBoxLayout(entry)
            entry_layout.setContentsMargins(7, 5, 7, 5)
            entry_layout.setSpacing(2)

            top = QHBoxLayout()
            name_label = QLabel(display_name)
            name_label.setStyleSheet("color:rgba(185,210,232,190);font-size:8px;font-weight:700;background:transparent;border:none;")
            value_label = QLabel("--")
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value_label.setStyleSheet("color:#F0F6FC;font-size:13px;font-weight:800;background:transparent;border:none;")
            top.addWidget(name_label)
            top.addStretch()
            top.addWidget(value_label)

            trend_label = QLabel("—  TREND UNAVAILABLE")
            trend_label.setStyleSheet(
                f"color:{TREND_COLORS['unavailable'].name()};font-size:8px;font-weight:700;background:transparent;border:none;"
            )
            entry_layout.addLayout(top)
            entry_layout.addWidget(trend_label)
            grid.addWidget(entry, index // columns, index % columns)

            self.value_labels[sensor_key] = value_label
            self.trend_labels[sensor_key] = trend_label

        for column in range(columns):
            grid.setColumnStretch(column, 1)
        card_layout.addLayout(grid)
        return card

    @staticmethod
    def _format_value(value):
        try:
            numeric = float(value)
            if not math.isfinite(numeric):
                return "--"
            return f"{numeric:.3f}"
        except (TypeError, ValueError):
            return "--"

    def set_values(self, sensor_values, history=None):
        sensor_values = sensor_values or {}
        self.history = history or []

        if self.history:
            try:
                latest_cycle = max(int(float(row["cycle"])) for row in self.history)
                self.cycle_label.setText(f"LATEST AVAILABLE CYCLE  {latest_cycle}")
            except (KeyError, TypeError, ValueError):
                self.cycle_label.setText("LATEST AVAILABLE CYCLE")
        else:
            self.cycle_label.setText("LATEST AVAILABLE CYCLE  —")

        for sensor_key, value_label in self.value_labels.items():
            value_label.setText(self._format_value(sensor_values.get(sensor_key)))
            trend = classify_sensor_trend(self.history, sensor_key)
            color = TREND_COLORS[trend].name()
            symbol = TREND_SYMBOLS[trend]
            text = trend.upper() if trend != "unavailable" else "TREND UNAVAILABLE"
            self.trend_labels[sensor_key].setText(f"{symbol}  {text}")
            self.trend_labels[sensor_key].setStyleSheet(
                f"color:{color};font-size:8px;font-weight:700;background:transparent;border:none;"
            )


class PythonConsolePanel(GlassPanel):
    """Compact, read-only strip showing the latest application message."""
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(11, 5, 11, 5)
        layout.setSpacing(9)

        heading = QLabel("PYTHON CONSOLE")
        heading.setStyleSheet("""
            color: rgba(210, 232, 250, 210);
            font-size: 9px;
            font-weight: 700;
            background: transparent;
        """)
        heading.setFixedWidth(112)

        self.output = QLabel("Waiting for application output...")
        self.output.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self.output.setWordWrap(False)
        self.output.setStyleSheet("""
            color: #B9E7C8;
            background: rgba(2, 12, 23, 125);
            border: 1px solid rgba(130, 190, 220, 55);
            border-radius: 5px;
            padding: 5px 8px;
            font-family: Consolas, 'Courier New', monospace;
            font-size: 9px;
        """)

        layout.addWidget(heading)
        layout.addWidget(self.output, 1)
        self.setFixedHeight(48)

    def append_output(self, message, level="INFO"):
        timestamp = QDateTime.currentDateTime().toString("HH:mm:ss")
        self.output.setText(f"[{timestamp}] [{level.upper()}] {message}")


class DashboardPanel(QWidget):
    message_logged = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)

        heading = QLabel("ENGINE HEALTH OVERVIEW")
        heading.setStyleSheet("""
            color: white;
            font-size: 16px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
        """)
        layout.addWidget(heading)

        self.trend_panel = SensorTrendPanel()
        layout.addWidget(self.trend_panel, 0)

        self.console_panel = PythonConsolePanel()
        layout.addWidget(self.console_panel, 0)
        layout.addStretch(1)

    def set_result(self, result):
        self.trend_panel.set_history(result.get("sensor_history", []))
        self.log_message(
            f"Analysis complete: subset={result.get('subset')}, "
            f"engine={result.get('unit_id')}, cycle={result.get('cycle')}, "
            f"predicted_RUL={float(result.get('predicted_rul', 0)):.2f} cycles."
        )

    def clear(self):
        self.trend_panel.set_history([])
        self.log_message("Dashboard values cleared.")

    def log_message(self, message, level="INFO"):
        self.console_panel.append_output(message, level)
        self.message_logged.emit(str(message), str(level))
