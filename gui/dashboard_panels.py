
import math

from PySide6.QtCore import (
    Qt, QDateTime, QTimer, Signal, QPointF, QRectF
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QPainterPath, QFont,
    QLinearGradient
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QGridLayout, QPlainTextEdit, QSizePolicy, QPushButton,
    QToolTip
)

from gui.workspace_panels import GlassPanel, apply_glass_combo_style
from gui.dropdown_menu import apply_dropdown_popup_style
from gui.custom_icons import svg_icon
from gui.engine_3d_panel import Engine3DPanel


TREND_COLORS = {
    "increasing": QColor("#F59E0B"),
    "decreasing": QColor("#EF4444"),
    "stable": QColor("#22C995"),
    "unavailable": QColor("#AAB9C8"),
}

SENSOR_LABELS = {
    "sensor_1": "T1", "sensor_2": "T2",
    "sensor_3": "T3", "sensor_4": "T4",
    "sensor_5": "P1", "sensor_6": "P2",
    "sensor_7": "P3", "sensor_11": "P4",
    "sensor_8": "S1", "sensor_9": "S2",
    "sensor_13": "S3", "sensor_14": "S4",
    "sensor_18": "S5", "sensor_19": "S6",
}

SENSOR_COLORS = [
    "#55D9FF", "#FF8A72", "#8FE36B", "#C49BFF",
    "#FFC857", "#FF6FAE", "#55C7A5", "#9AABFF",
    "#E6A15A", "#63B5FF", "#D78BFF", "#B6D957",
    "#FF9B9B", "#56D6D0", "#C5A3FF", "#E5C36B",
    "#7ED6A8", "#F08FBF", "#83A9E8", "#D3A17B",
    "#A9D6E5",
]

SENSOR_COLOR_MAP = {
    f"sensor_{i}": QColor(SENSOR_COLORS[i - 1])
    for i in range(1, 22)
}


def make_panel_heading(text):
    layout = QHBoxLayout()
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)

    icon = QLabel()
    icon.setFixedSize(27, 27)
    icon.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("background:transparent;border:none;")

    heading = QLabel(text)
    heading.setStyleSheet("""
        color:white;
        font-size:14px;
        font-weight:800;
        letter-spacing:0.8px;
        background:transparent;
        border:none;
    """)

    layout.addWidget(icon)
    layout.addWidget(heading, 1)
    return layout


def sensor_display_name(sensor_key):
    return SENSOR_LABELS.get(sensor_key, sensor_key)


def _is_finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _valid_sensor_points(history, sensor_name):
    points = []

    for row in history or []:
        try:
            cycle = float(row["cycle"])
            value = float(row[sensor_name])

            if math.isfinite(cycle) and math.isfinite(value):
                points.append((cycle, value))
        except (KeyError, TypeError, ValueError):
            continue

    points.sort(key=lambda point: point[0])
    return points


def _linear_rate(points):
    if len(points) < 2:
        return None

    x_mean = sum(x for x, _ in points) / len(points)
    y_mean = sum(y for _, y in points) / len(points)

    denominator = sum(
        (x - x_mean) ** 2 for x, _ in points
    )

    if denominator <= 1e-12:
        return None

    return sum(
        (x - x_mean) * (y - y_mean)
        for x, y in points
    ) / denominator


def classify_sensor_trend(history, sensor_name):
    points = _valid_sensor_points(history, sensor_name)

    if len(points) < 3:
        return "unavailable"

    slope = _linear_rate(points)

    if slope is None:
        return "unavailable"

    total_change = slope * (points[-1][0] - points[0][0])
    scale = max(
        sum(abs(y) for _, y in points) / len(points),
        1e-12,
    )
    threshold = scale * 0.0001

    if total_change > threshold:
        return "increasing"

    if total_change < -threshold:
        return "decreasing"

    return "stable"


class CycleRangeSlider(QWidget):
    """Custom dual-handle cycle interval selector."""

    rangeChanged = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.minimum = 0
        self.maximum = 0
        self.low = 0
        self.high = 0
        self.active_handle = "low"

        self.setFixedHeight(25)
        self.setMinimumWidth(100)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_range(self, minimum, maximum):
        self.minimum = int(minimum)
        self.maximum = max(self.minimum, int(maximum))

        self.low = self.minimum
        self.high = self.maximum
        self.update()

    def _x(self, value):
        left = 10
        right = max(left + 1, self.width() - 10)

        ratio = (
            (value - self.minimum)
            / max(1, self.maximum - self.minimum)
        )

        return left + ratio * (right - left)

    def _value(self, x):
        left = 10
        right = max(left + 1, self.width() - 10)

        ratio = max(
            0.0,
            min(1.0, (x - left) / max(1, right - left)),
        )

        return round(
            self.minimum
            + ratio * (self.maximum - self.minimum)
        )

    def set_values(self, low, high, emit=True):
        low = max(self.minimum, min(self.maximum, int(low)))
        high = max(self.minimum, min(self.maximum, int(high)))

        if low > high:
            low, high = high, low

        changed = (low, high) != (self.low, self.high)

        self.low = low
        self.high = high
        self.update()

        if changed and emit:
            self.rangeChanged.emit(low, high)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cy = self.height() / 2
        left = 10
        right = max(left + 1, self.width() - 10)

        x1 = self._x(self.low)
        x2 = self._x(self.high)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(130, 175, 205, 55))
        painter.drawRoundedRect(
            QRectF(left, cy - 2, right - left, 4), 2, 2
        )

        gradient = QLinearGradient(x1, 0, x2 if x2 > x1 else x1 + 1, 0)
        gradient.setColorAt(0, QColor("#287FA0"))
        gradient.setColorAt(1, QColor("#55D9FF"))

        painter.setBrush(gradient)
        painter.drawRoundedRect(
            QRectF(x1, cy - 2, max(1, x2 - x1), 4), 2, 2
        )

        for x in (x1, x2):
            painter.setBrush(QColor("#D9F8FF"))
            painter.setPen(QPen(QColor("#55D9FF"), 2))
            painter.drawEllipse(QPointF(x, cy), 5.2, 5.2)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        x = event.position().x()

        self.active_handle = (
            "low"
            if abs(x - self._x(self.low))
            <= abs(x - self._x(self.high))
            else "high"
        )

        self._move_handle(x)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._move_handle(event.position().x())

    def _move_handle(self, x):
        value = self._value(x)

        if self.active_handle == "low":
            self.set_values(min(value, self.high), self.high)
        else:
            self.set_values(self.low, max(value, self.low))


class SensorTrendWidget(QWidget):
    """Recorded sensor graph with drag-to-zoom and animated drawing."""

    pointHovered = Signal(str, float, float)
    rangeSelected = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.history = []
        self.sensor_name = None
        self.mode = "single"
        self.points = []
        self.series = {}

        self.range_low = None
        self.range_high = None

        self._plot_rect = QRectF()
        self._last_hover = None

        self._drag_start = None
        self._drag_current = None

        self._animation_progress = 1.0
        self._animation_timer = QTimer(self)
        self._animation_timer.setInterval(16)
        self._animation_timer.timeout.connect(
            self._advance_animation
        )

        self.setMinimumHeight(150)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.setMouseTracking(True)

    def set_view(
        self,
        history,
        sensor_name,
        mode,
        range_low,
        range_high,
    ):
        self.history = list(history or [])
        self.sensor_name = sensor_name
        self.mode = mode

        self.range_low = range_low
        self.range_high = range_high

        self.points = (
            _valid_sensor_points(self.history, sensor_name)
            if sensor_name else []
        )

        self.series = {}

        if mode == "all":
            for index in range(1, 22):
                key = f"sensor_{index}"

                raw_points = [
                    (x, y)
                    for x, y in _valid_sensor_points(
                        self.history, key
                    )
                    if (
                        range_low is None or x >= range_low
                    ) and (
                        range_high is None or x <= range_high
                    )
                ]

                if len(raw_points) < 2:
                    continue

                values = [y for _, y in raw_points]
                low = min(values)
                high = max(values)
                span = high - low

                normalized = [
                    (
                        x,
                        0.5 if abs(span) < 1e-12
                        else (y - low) / span,
                    )
                    for x, y in raw_points
                ]

                self.series[key] = (raw_points, normalized)

        self._start_animation()

    def _start_animation(self):
        self._animation_progress = 0.0
        self._animation_timer.start()
        self.update()

    def _advance_animation(self):
        self._animation_progress = min(
            1.0,
            self._animation_progress + 0.045,
        )

        self.update()

        if self._animation_progress >= 1.0:
            self._animation_timer.stop()

    def _map_point(
        self, x, y, xmin, xmax, ymin, ymax, rect
    ):
        px = rect.left() + (
            (x - xmin) / max(1e-12, xmax - xmin)
        ) * rect.width()

        py = rect.bottom() - (
            (y - ymin) / max(1e-12, ymax - ymin)
        ) * rect.height()

        return QPointF(px, py)

    def _draw_animated_path(self, painter, path):
        if self._animation_progress >= 1.0:
            painter.drawPath(path)
            return

        clip_width = (
            self._plot_rect.width()
            * self._animation_progress
        )

        clip = QRectF(
            self._plot_rect.left(),
            self._plot_rect.top() - 3,
            clip_width,
            self._plot_rect.height() + 6,
        )

        painter.save()
        painter.setClipRect(clip)
        painter.drawPath(path)
        painter.restore()

    def _single_points(self):
        return [
            (x, y)
            for x, y in self.points
            if (
                self.range_low is None or x >= self.range_low
            ) and (
                self.range_high is None or x <= self.range_high
            )
        ]

    def _all_points(self):
        return [
            point
            for raw, _ in self.series.values()
            for point in raw
        ]

    def _single_bounds(self, points):
        x_min = points[0][0]
        x_max = points[-1][0]

        values = [y for _, y in points]
        y_min = min(values)
        y_max = max(values)

        padding = (
            max(abs(y_max) * 0.02, 0.01)
            if abs(y_max - y_min) < 1e-12
            else (y_max - y_min) * 0.08
        )

        return x_min, x_max, y_min - padding, y_max + padding

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(43, 12, -14, -28)
        self._plot_rect = rect

        painter.setPen(
            QPen(
                QColor(120, 165, 195, 38),
                1,
                Qt.PenStyle.DashLine,
            )
        )

        for index in range(5):
            y = rect.top() + index * rect.height() / 4
            painter.drawLine(
                QPointF(rect.left(), y),
                QPointF(rect.right(), y),
            )

        if not self.history:
            painter.setPen(QColor("#91A9BC"))
            painter.drawText(
                rect,
                Qt.AlignmentFlag.AlignCenter,
                "Select an engine to load recorded sensor measurements",
            )
            painter.end()
            return

        if self.mode == "all":
            all_points = self._all_points()

            if not all_points:
                painter.setPen(QColor("#91A9BC"))
                painter.drawText(
                    rect,
                    Qt.AlignmentFlag.AlignCenter,
                    "No valid sensor observations in this cycle range",
                )
                painter.end()
                return

            x_min = min(x for x, _ in all_points)
            x_max = max(x for x, _ in all_points)

            for key, (raw, normalized) in self.series.items():
                if len(normalized) < 2:
                    continue

                path = QPainterPath()

                for index, (x, y) in enumerate(normalized):
                    point = self._map_point(
                        x, y, x_min, x_max, 0.0, 1.0, rect
                    )

                    if index == 0:
                        path.moveTo(point)
                    else:
                        path.lineTo(point)

                pen = QPen(SENSOR_COLOR_MAP[key], 1.5)
                pen.setCapStyle(Qt.PenCapStyle.RoundCap)
                pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

                painter.setPen(pen)
                self._draw_animated_path(painter, path)

            painter.setPen(QColor("#AFC4D5"))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(2, int(rect.top()) + 5, "1.0")
            painter.drawText(2, int(rect.bottom()), "0.0")

        else:
            points = self._single_points()

            if len(points) < 2:
                painter.setPen(QColor("#91A9BC"))
                painter.drawText(
                    rect,
                    Qt.AlignmentFlag.AlignCenter,
                    "Insufficient recorded observations for this sensor",
                )
                painter.end()
                return

            x_min, x_max, y_min, y_max = self._single_bounds(points)

            path = QPainterPath()

            for index, (x, y) in enumerate(points):
                point = self._map_point(
                    x, y, x_min, x_max, y_min, y_max, rect
                )

                if index == 0:
                    path.moveTo(point)
                else:
                    path.lineTo(point)

            trend = classify_sensor_trend(
                [
                    {"cycle": x, self.sensor_name: y}
                    for x, y in points
                ],
                self.sensor_name,
            )

            color = TREND_COLORS.get(
                trend, TREND_COLORS["unavailable"]
            )

            pen = QPen(color, 2.3)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)

            painter.setPen(pen)
            self._draw_animated_path(painter, path)

            if self._animation_progress >= 1.0:
                last = points[-1]
                last_point = self._map_point(
                    last[0], last[1],
                    x_min, x_max, y_min, y_max, rect,
                )

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(color)
                painter.drawEllipse(last_point, 4, 4)

            painter.setPen(QColor("#AFC4D5"))
            painter.setFont(QFont("Segoe UI", 8))
            painter.drawText(
                2, int(rect.top()) + 5, f"{y_max:.3g}"
            )
            painter.drawText(
                2, int(rect.bottom()), f"{y_min:.3g}"
            )

        x_low = (
            self.range_low
            if self.range_low is not None
            else (
                min(x for x, _ in self._all_points())
                if self.mode == "all" and self._all_points()
                else (self.points[0][0] if self.points else 0)
            )
        )

        x_high = (
            self.range_high
            if self.range_high is not None
            else (
                max(x for x, _ in self._all_points())
                if self.mode == "all" and self._all_points()
                else (self.points[-1][0] if self.points else 0)
            )
        )

        painter.setPen(QColor("#AFC4D5"))
        painter.setFont(QFont("Segoe UI", 8))
        painter.drawText(
            int(rect.left()),
            self.height() - 5,
            f"Cycle {int(x_low)}",
        )
        painter.drawText(
            int(rect.right()) - 65,
            self.height() - 5,
            f"Cycle {int(x_high)}",
        )

        if self._drag_start is not None and self._drag_current is not None:
            selection = QRectF(
                self._drag_start,
                self._drag_current,
            ).normalized().intersected(rect)

            painter.fillRect(
                selection,
                QColor(85, 217, 255, 35),
            )

            painter.setPen(QPen(QColor("#55D9FF"), 1.2))
            painter.drawRect(selection)

        painter.end()

    def _cycle_from_position(self, x):
        if self.mode == "all":
            points = self._all_points()
        else:
            points = self.points

        if not points:
            return None

        x_min = min(point[0] for point in points)
        x_max = max(point[0] for point in points)

        ratio = max(
            0.0,
            min(
                1.0,
                (x - self._plot_rect.left())
                / max(1, self._plot_rect.width()),
            ),
        )

        return x_min + ratio * (x_max - x_min)

    def mousePressEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._plot_rect.contains(event.position())
        ):
            self._drag_start = event.position()
            self._drag_current = event.position()
            self.update()
            return

    def mouseMoveEvent(self, event):
        if self._drag_start is not None:
            self._drag_current = event.position()
            self.update()
            return

        if not self._plot_rect.contains(event.position()):
            return

        candidates = []

        if self.mode == "all":
            all_points = self._all_points()

            if not all_points:
                return

            x_min = min(x for x, _ in all_points)
            x_max = max(x for x, _ in all_points)

            for key, (raw, normalized) in self.series.items():
                for (cycle, value), (_, scaled) in zip(
                    raw, normalized
                ):
                    point = self._map_point(
                        cycle, scaled,
                        x_min, x_max, 0.0, 1.0,
                        self._plot_rect,
                    )

                    distance = math.hypot(
                        point.x() - event.position().x(),
                        point.y() - event.position().y(),
                    )

                    candidates.append(
                        (distance, key, cycle, value)
                    )

        else:
            points = self._single_points()

            if len(points) < 2:
                return

            x_min, x_max, y_min, y_max = self._single_bounds(points)

            for cycle, value in points:
                point = self._map_point(
                    cycle, value,
                    x_min, x_max, y_min, y_max,
                    self._plot_rect,
                )

                distance = math.hypot(
                    point.x() - event.position().x(),
                    point.y() - event.position().y(),
                )

                candidates.append(
                    (distance, self.sensor_name, cycle, value)
                )

        if not candidates:
            return

        distance, key, cycle, value = min(
            candidates,
            key=lambda item: item[0],
        )

        if distance > 13:
            return

        QToolTip.showText(
            self.mapToGlobal(event.position().toPoint()),
            (
                f"{sensor_display_name(key)}  ·  "
                f"Cycle {cycle:g}  ·  Value {value:.6g}"
            ),
            self,
        )

        marker = (key, cycle, value)

        if marker != self._last_hover:
            self._last_hover = marker
            self.pointHovered.emit(key, cycle, value)

    def mouseReleaseEvent(self, event):
        if (
            event.button() != Qt.MouseButton.LeftButton
            or self._drag_start is None
        ):
            return

        start_x = self._drag_start.x()
        end_x = event.position().x()

        start_cycle = self._cycle_from_position(start_x)
        end_cycle = self._cycle_from_position(end_x)

        self._drag_start = None
        self._drag_current = None
        self.update()

        if start_cycle is None or end_cycle is None:
            return

        low = round(min(start_cycle, end_cycle))
        high = round(max(start_cycle, end_cycle))

        if high - low < 1:
            return

        self.rangeSelected.emit(low, high)

    def leaveEvent(self, event):
        self._last_hover = None

        if self._drag_start is None:
            QToolTip.hideText()


class SensorTrendPanel(GlassPanel):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.history = []
        self.mode = "single"
        self.sensor_keys = list(SENSOR_LABELS.keys())
        self.available_sensor_keys = set()

        self.cycle_min = 0
        self.cycle_max = 0
        self.range_low = 0
        self.range_high = 0

        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 9)
        layout.setSpacing(7)

        # Header
        top = QHBoxLayout()
        top.setSpacing(7)

        icon = QLabel()
        icon.setFixedSize(25, 25)
        icon.setPixmap(
            svg_icon("intelligence", "#69D9FF", 23).pixmap(23, 23)
        )
        icon.setStyleSheet("background:transparent;border:none;")

        heading = QLabel("SENSOR TREND ANALYSIS")
        heading.setStyleSheet("""
            color:#F1F7FC;
            font-size:12px;
            font-weight:900;
            letter-spacing:.8px;
            background:transparent;
            border:none;
        """)

        top.addWidget(icon)
        top.addWidget(heading)
        top.addStretch()

        layout.addLayout(top)

        # Glass control surface
        controls = QWidget()
        controls.setObjectName("trendControls")
        controls.setStyleSheet("""
            QWidget#trendControls {
                background:rgba(255,255,255,9);
                border:1px solid rgba(180,220,245,45);
                border-radius:10px;
            }
        """)

        controls_layout = QVBoxLayout(controls)
        controls_layout.setContentsMargins(10, 8, 10, 7)
        controls_layout.setSpacing(5)

        control_row = QHBoxLayout()
        control_row.setSpacing(8)

        range_group = QVBoxLayout()
        range_group.setSpacing(1)

        range_caption = QLabel("CYCLE RANGE")
        range_caption.setStyleSheet("""
            color:#9DB9CC;
            font-size:8px;
            font-weight:800;
            background:transparent;
            border:none;
        """)

        self.range_readout = QLabel("—  –  —")
        self.range_readout.setStyleSheet("""
            color:#F1F7FC;
            font-size:13px;
            font-weight:800;
            background:transparent;
            border:none;
        """)

        range_group.addWidget(range_caption)
        range_group.addWidget(self.range_readout)

        control_row.addLayout(range_group)
        control_row.addStretch()

        sensor_group = QVBoxLayout()
        sensor_group.setSpacing(2)

        sensor_caption = QLabel("SELECT SENSOR")
        sensor_caption.setAlignment(Qt.AlignmentFlag.AlignRight)
        sensor_caption.setStyleSheet("""
            color:#9DB9CC;
            font-size:8px;
            font-weight:800;
            background:transparent;
            border:none;
        """)

        self.mode_combo = QComboBox()
        self.mode_combo.setFixedWidth(112)
        self.mode_combo.setFixedHeight(29)

        apply_glass_combo_style(self.mode_combo)
        apply_dropdown_popup_style(self.mode_combo)

        self.mode_combo.currentIndexChanged.connect(
            self._selection_changed
        )

        sensor_group.addWidget(sensor_caption)
        sensor_group.addWidget(self.mode_combo)

        control_row.addLayout(sensor_group)
        controls_layout.addLayout(control_row)

        self.range_slider = CycleRangeSlider()
        self.range_slider.rangeChanged.connect(
            self._range_changed
        )

        controls_layout.addWidget(self.range_slider)

        slider_hint = QLabel(
            "Drag either handle or zoom directly on the graph"
        )
        slider_hint.setStyleSheet("""
            color:#91A9BC;
            font-size:8px;
            background:transparent;
            border:none;
        """)

        controls_layout.addWidget(slider_hint)
        layout.addWidget(controls)

        # Graph heading and reset control
        graph_header = QHBoxLayout()
        graph_header.setSpacing(5)

        graph_title = QLabel("RECORDED SENSOR MEASUREMENTS")
        graph_title.setStyleSheet("""
            color:#DCEAF4;
            font-size:9px;
            font-weight:900;
            letter-spacing:.5px;
            background:transparent;
            border:none;
        """)

        graph_header.addWidget(graph_title)
        graph_header.addStretch()

        self.reset_button = QPushButton("↻  Reset zoom")
        self.reset_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.reset_button.setFixedHeight(23)
        self.reset_button.setStyleSheet("""
            QPushButton {
                color:#9CC8DC;
                background:rgba(85,217,255,12);
                border:1px solid rgba(85,217,255,45);
                border-radius:6px;
                padding:2px 8px;
                font-size:8px;
                font-weight:700;
            }
            QPushButton:hover {
                color:white;
                background:rgba(85,217,255,27);
                border:1px solid rgba(85,217,255,90);
            }
            QPushButton:pressed {
                background:rgba(85,217,255,40);
            }
        """)
        self.reset_button.clicked.connect(self._reset_zoom)

        graph_header.addWidget(self.reset_button)
        layout.addLayout(graph_header)

        # Graph
        self.chart = SensorTrendWidget()
        self.chart.pointHovered.connect(self._point_hovered)
        self.chart.rangeSelected.connect(self._graph_range_selected)

        layout.addWidget(self.chart, 1)

        # Metrics footer
        footer = QHBoxLayout()
        footer.setSpacing(5)

        self.metric_labels = {}

        for key, title in (
            ("current", "CURRENT"),
            ("average", "AVERAGE"),
            ("rate", "RATE / CYCLE"),
        ):
            card = QWidget()
            card.setObjectName("trendMetricCard")
            card.setStyleSheet("""
                QWidget#trendMetricCard {
                    background:rgba(255,255,255,7);
                    border:1px solid rgba(150,195,225,38);
                    border-radius:7px;
                }
            """)

            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(7, 4, 7, 4)
            card_layout.setSpacing(1)

            caption = QLabel(title)
            caption.setStyleSheet("""
                color:#8FAFC4;
                font-size:7px;
                font-weight:800;
                background:transparent;
                border:none;
            """)

            value = QLabel("—")
            value.setStyleSheet("""
                color:#F1F7FC;
                font-size:10px;
                font-weight:800;
                background:transparent;
                border:none;
            """)

            card_layout.addWidget(caption)
            card_layout.addWidget(value)

            footer.addWidget(card, 1)
            self.metric_labels[key] = value

        self.trend_label = QLabel("TREND  —")
        self.trend_label.setMinimumWidth(100)
        self.trend_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.trend_label.setStyleSheet("""
            color:#AFC4D5;
            font-size:8px;
            font-weight:800;
            background:rgba(255,255,255,7);
            border:1px solid rgba(150,195,225,38);
            border-radius:7px;
            padding:5px;
        """)

        footer.addWidget(self.trend_label)
        layout.addLayout(footer)

        self.setMinimumHeight(270)

    def set_history(self, history):
        self.history = list(history or [])

        self.available_sensor_keys = {
            f"sensor_{index}"
            for index in range(1, 22)
            if any(
                f"sensor_{index}" in row
                for row in self.history
            )
        }

        cycles = sorted({
            float(row["cycle"])
            for row in self.history
            if (
                "cycle" in row
                and _is_finite(row.get("cycle"))
            )
        })

        self.cycle_min = int(cycles[0]) if cycles else 0
        self.cycle_max = int(cycles[-1]) if cycles else 0

        self.range_low = self.cycle_min
        self.range_high = self.cycle_max

        self.mode_combo.blockSignals(True)
        self.mode_combo.clear()

        for key in self.sensor_keys:
            self.mode_combo.addItem(
                sensor_display_name(key),
                key,
            )

        self.mode_combo.addItem("All Sensors", "__all__")
        self.mode_combo.setCurrentIndex(0)
        self.mode_combo.blockSignals(False)

        self.range_slider.set_range(
            self.cycle_min,
            self.cycle_max,
        )
        self.range_slider.set_values(
            self.range_low,
            self.range_high,
            emit=False,
        )

        if self.history and self.available_sensor_keys:
            self._refresh_chart()
            self._update_metrics()
        else:
            self.chart.set_view(
                [], None, "single", None, None
            )
            self._set_empty_metrics()

        self._update_readouts()

    def _selection_changed(self, index):
        data = self.mode_combo.itemData(index)

        self.mode = (
            "all" if data == "__all__" else "single"
        )

        self._refresh_chart()
        self._update_metrics()

    def _refresh_chart(self):
        key = (
            self.mode_combo.currentData()
            if self.mode_combo.count()
            else None
        )

        sensor = (
            key
            if key and key != "__all__"
            else None
        )

        self.chart.set_view(
            self.history,
            sensor,
            self.mode,
            self.range_low,
            self.range_high,
        )

    def _range_changed(self, low, high):
        self.range_low = int(low)
        self.range_high = int(high)

        self._update_readouts()
        self._refresh_chart()
        self._update_metrics()

    def _graph_range_selected(self, low, high):
        low = max(self.cycle_min, min(self.cycle_max, low))
        high = max(self.cycle_min, min(self.cycle_max, high))

        if high - low < 1:
            return

        self.range_slider.set_values(low, high)

    def _reset_zoom(self):
        self.range_slider.set_values(
            self.cycle_min,
            self.cycle_max,
        )

    def _update_readouts(self):
        self.range_readout.setText(
            f"{self.range_low}  –  {self.range_high}"
        )

    def _metrics_for(self, key):
        points = [
            (x, y)
            for x, y in _valid_sensor_points(
                self.history, key
            )
            if self.range_low <= x <= self.range_high
        ]

        if not points:
            return None, None, None, "unavailable"

        average = sum(y for _, y in points) / len(points)
        rate = _linear_rate(points)
        current = points[-1][1]

        trend = classify_sensor_trend(
            [
                {"cycle": x, key: y}
                for x, y in points
            ],
            key,
        )

        return current, average, rate, trend

    def _point_hovered(self, key, cycle, value):
        self._update_metrics(key)

    def _update_metrics(self, key=None):
        if key is None:
            data = (
                self.mode_combo.currentData()
                if self.mode_combo.count()
                else None
            )

            key = (
                data
                if data and data != "__all__"
                else None
            )

        if key is None:
            self._set_empty_metrics()
            self.trend_label.setText(
                "TREND  MULTI-SENSOR VIEW"
            )
            return

        current, average, rate, trend = self._metrics_for(key)

        self.metric_labels["current"].setText(
            "—" if current is None else f"{current:.4g}"
        )
        self.metric_labels["average"].setText(
            "—" if average is None else f"{average:.4g}"
        )
        self.metric_labels["rate"].setText(
            "—" if rate is None else f"{rate:+.3g}"
        )

        color = TREND_COLORS.get(
            trend, TREND_COLORS["unavailable"]
        ).name()

        label = (
            trend.upper()
            if trend != "unavailable"
            else "INSUFFICIENT DATA"
        )

        self.trend_label.setText(
            f"{sensor_display_name(key)}  ·  {label}"
        )

        self.trend_label.setStyleSheet(
            f"""
            color:{color};
            font-size:8px;
            font-weight:800;
            background:rgba(255,255,255,7);
            border:1px solid rgba(150,195,225,38);
            border-radius:7px;
            padding:5px;
            """
        )

    def _set_empty_metrics(self):
        for label in self.metric_labels.values():
            label.setText("—")

        self.trend_label.setText("TREND  —")
        self.trend_label.setStyleSheet("""
            color:#AFC4D5;
            font-size:8px;
            font-weight:800;
            background:rgba(255,255,255,7);
            border:1px solid rgba(150,195,225,38);
            border-radius:7px;
            padding:5px;
        """)


class SensorCategoryIcon(QWidget):
    def __init__(self, category, color=None, parent=None):
        super().__init__(parent)

        self.category = category
        self.color = QColor(color or "#59D5F2")
        self.setFixedSize(25, 25)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(self.color, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        if self.category == "temperature":
            painter.drawRoundedRect(10, 2, 6, 15, 3, 3)
            painter.drawEllipse(7, 15, 12, 12)
            painter.drawLine(13, 8, 13, 20)

        elif self.category == "pressure":
            painter.drawArc(3, 4, 19, 19, 0, 180 * 16)
            painter.drawLine(12, 14, 19, 7)
            painter.drawLine(4, 16, 21, 16)

        else:
            painter.drawArc(3, 4, 19, 19, 0, 180 * 16)
            painter.drawLine(12, 14, 20, 7)
            painter.drawEllipse(10, 12, 4, 4)

        painter.end()


class SensorTrendIcon(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.trend = "unavailable"
        self.setFixedSize(16, 16)

    def set_trend(self, trend):
        self.trend = trend
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        color = TREND_COLORS.get(
            self.trend, TREND_COLORS["unavailable"]
        )

        painter.setPen(
            QPen(
                color, 2.2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap,
            )
        )

        if self.trend == "increasing":
            painter.drawLine(3, 12, 12, 3)
            painter.drawLine(7, 3, 12, 3)
            painter.drawLine(12, 3, 12, 8)

        elif self.trend == "decreasing":
            painter.drawLine(3, 4, 12, 13)
            painter.drawLine(7, 13, 12, 13)
            painter.drawLine(12, 8, 12, 13)

        else:
            painter.drawLine(2, 8, 14, 8)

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
        layout.setSpacing(8)

        layout.addLayout(
            make_panel_heading("SENSOR MONITORING")
        )

        top = QHBoxLayout()
        top.setSpacing(8)

        self.temperature_panel = self._create_group_panel(
            "TEMPERATURE", self.SENSOR_GROUPS["TEMPERATURE"]
        )

        self.pressure_panel = self._create_group_panel(
            "PRESSURE", self.SENSOR_GROUPS["PRESSURE"]
        )

        top.addWidget(self.temperature_panel, 1)
        top.addWidget(self.pressure_panel, 1)
        layout.addLayout(top, 1)

        self.speed_panel = self._create_group_panel(
            "SPEED", self.SENSOR_GROUPS["SPEED"]
        )

        layout.addWidget(self.speed_panel, 1)
        self.setMinimumHeight(280)

    def _create_group_panel(self, title, config):
        panel = QWidget()
        panel.setObjectName("sensorGroupPanel")
        panel.setStyleSheet("""
            QWidget#sensorGroupPanel {
                background:rgba(255,255,255,7);
                border:1px solid rgba(150,195,225,55);
                border-radius:9px;
            }
        """)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(9, 7, 9, 7)
        layout.setSpacing(5)

        head = QHBoxLayout()
        icon = SensorCategoryIcon(config["icon"])

        label = QLabel(title)
        label.setStyleSheet("""
            color:#E8F4FC;
            font-size:10px;
            font-weight:900;
            background:transparent;
            border:0;
        """)

        head.addWidget(icon)
        head.addWidget(label)
        head.addStretch()
        layout.addLayout(head)

        grid = QGridLayout()
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        for index, (short, key) in enumerate(
            config["sensors"].items()
        ):
            cell = QWidget()
            cell.setStyleSheet(
                "background:transparent;border:0;"
            )

            row = QHBoxLayout(cell)
            row.setContentsMargins(1, 1, 1, 1)
            row.setSpacing(4)

            trend = SensorTrendIcon()
            name = QLabel(short)
            value = QLabel("--")

            name.setStyleSheet("""
                color:#D9E8F2;
                font-size:10px;
                font-weight:700;
                background:transparent;
            """)

            value.setStyleSheet("""
                color:white;
                font-size:12px;
                font-weight:900;
                background:transparent;
            """)

            row.addWidget(trend)
            row.addWidget(name)
            row.addStretch()
            row.addWidget(value)

            grid.addWidget(
                cell,
                index // config["columns"],
                index % config["columns"],
            )

            self.trend_icons[key] = trend
            self.sensor_labels[key] = name
            self.value_labels[key] = value

        layout.addLayout(grid)
        layout.addStretch()

        return panel

    def set_values(self, sensor_values, history=None):
        sensor_values = sensor_values or {}
        history = history or []

        for key, label in self.value_labels.items():
            self.trend_icons[key].set_trend(
                classify_sensor_trend(history, key)
            )

            try:
                value = float(sensor_values[key])

                label.setText(
                    f"{value:.2f}"
                    if math.isfinite(value)
                    else "--"
                )

            except (KeyError, TypeError, ValueError):
                label.setText("--")


class PythonConsolePanel(GlassPanel):
    """Read-only diagnostic event log, not a Python REPL."""

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        layout.addLayout(
            make_panel_heading("SYSTEM EVENT LOG")
        )

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(180)
        self.output.setPlaceholderText(
            "System events appear here."
        )

        self.output.setStyleSheet("""
            QPlainTextEdit {
                color:#B9E7C8;
                background:rgba(2,12,23,170);
                border:1px solid rgba(130,190,220,65);
                border-radius:7px;
                padding:7px;
                font:10px Consolas;
            }
        """)

        layout.addWidget(self.output, 1)
        self.setMinimumHeight(170)

    def append_output(self, message, level="INFO"):
        stamp = QDateTime.currentDateTime().toString("HH:mm:ss")

        self.output.appendPlainText(
            f"[{stamp}] [{str(level).upper()}] {message}"
        )


class DashboardPanel(QWidget):
    message_logged = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.engine_view = Engine3DPanel()
        layout.addWidget(self.engine_view, 1)

    def set_result(self, result):
        self.log_message(
            f"Analysis complete: {result.get('subset')} / "
            f"Engine {result.get('unit_id')} / "
            f"Cycle {result.get('cycle')} / "
            f"Predicted RUL "
            f"{float(result.get('predicted_rul', 0)):.2f}"
        )

    def clear(self):
        self.log_message(
            "Displayed engine selection and measurements reset."
        )

    def log_message(self, message, level="INFO"):
        self.message_logged.emit(str(message), str(level))
