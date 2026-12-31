
import math

from PySide6.QtCore import (
    Qt, QSize, QDateTime, QTimer, Signal, QPointF, QRectF,
    QPropertyAnimation, QEasingCurve, QVariantAnimation
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QPainterPath, QFont, QTextCharFormat, QTextCursor
)
from PySide6.QtWidgets import (
    QWidget, QFrame, QVBoxLayout, QHBoxLayout, QLabel, QGridLayout,
    QPlainTextEdit, QSizePolicy, QPushButton, QScrollArea,
    QGraphicsOpacityEffect, QGraphicsDropShadowEffect, QToolButton
)
from gui.glass_effect import GlassPanel
from gui.custom_icons import svg_icon
from gui.engine_3d_panel import Engine3DPanel


TREND_COLORS = {
    "increasing": QColor("#F0A34A"),
    "decreasing": QColor("#59D6A5"),
    "stable": QColor("#9CAFC0"),
    "unavailable": QColor("#AAB9C8"),
}

SENSOR_LABELS = {
    **{f"sensor_{i}": f"T{i}" for i in range(1, 8)},
    **{f"sensor_{i + 7}": f"P{i}" for i in range(1, 8)},
    **{f"sensor_{i + 14}": f"S{i}" for i in range(1, 8)},
}

SENSOR_COLORS = [
    "#55D9FF", "#FF8A72", "#8FE36B", "#C49BFF", "#FFC857",
    "#FF6FAE", "#55C7A5", "#9AABFF", "#E6A15A", "#63B5FF",
    "#D78BFF", "#B6D957", "#FF9B9B", "#56D6D0", "#C5A3FF",
    "#E5C36B", "#7ED6A8", "#F08FBF", "#83A9E8", "#D3A17B",
    "#A9D6E5",
]

SENSOR_COLOR_MAP = {
    f"sensor_{i}": QColor(SENSOR_COLORS[i - 1])
    for i in range(1, 22)
}


def sensor_display_name(sensor_key):
    """Return the user-facing alias; never expose an internal sensor_N key."""
    return SENSOR_LABELS.get(sensor_key, "")


def _is_finite(value):
    try:
        return math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _valid_sensor_points(history, sensor_name):
    by_cycle = {}

    for row in history or []:
        try:
            cycle = float(row["cycle"])
            value = float(row[sensor_name])

            if math.isfinite(cycle) and math.isfinite(value):
                by_cycle[cycle] = value

        except (KeyError, TypeError, ValueError):
            continue

    return sorted(by_cycle.items())


def classify_sensor_trend(history, sensor_name):
    points = _valid_sensor_points(history, sensor_name)

    if len(points) < 3:
        return "unavailable"

    x_mean = sum(x for x, _ in points) / len(points)
    y_mean = sum(y for _, y in points) / len(points)

    denominator = sum(
        (x - x_mean) ** 2 for x, _ in points
    )

    if denominator <= 1e-12:
        return "unavailable"

    slope = sum(
        (x - x_mean) * (y - y_mean)
        for x, y in points
    ) / denominator

    total_change = slope * (points[-1][0] - points[0][0])
    scale = max(
        sum(abs(y) for _, y in points) / len(points),
        1e-12
    )

    threshold = scale * 0.0001

    if total_change > threshold:
        return "increasing"

    if total_change < -threshold:
        return "decreasing"

    return "stable"


def make_panel_heading(title, subtitle):
    """
    Shared two-line glass-dashboard heading.

    Uses the intelligence SVG icon and the same title/subtitle
    hierarchy across the dashboard panels.
    """
    heading_layout = QVBoxLayout()
    heading_layout.setContentsMargins(0, 0, 0, 0)
    heading_layout.setSpacing(2)

    title_row = QHBoxLayout()
    title_row.setContentsMargins(0, 0, 0, 0)
    title_row.setSpacing(8)

    icon_label = QLabel()
    icon_label.setFixedSize(27, 27)
    icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon_label.setStyleSheet(
        "background:transparent;"
        "border:0;"
        "padding:0;"
    )
    icon_label.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )

    text_column = QVBoxLayout()
    text_column.setContentsMargins(0, 0, 0, 0)
    text_column.setSpacing(2)

    title_label = QLabel(title.upper())
    title_label.setStyleSheet(
        "color:#F1F7FC;"
        "font-size:14px;"
        "font-weight:800;"
        "letter-spacing:.65px;"
        "background:transparent;"
        "border:0;"
    )

    subtitle_label = QLabel(subtitle.upper())
    subtitle_label.setStyleSheet(
        "color:#91AFC2;"
        "font-size:8px;"
        "font-weight:700;"
        "letter-spacing:1px;"
        "background:transparent;"
        "border:0;"
    )

    text_column.addWidget(title_label)
    text_column.addWidget(subtitle_label)

    title_row.addWidget(icon_label)
    title_row.addLayout(text_column)
    title_row.addStretch(1)

    heading_layout.addLayout(title_row)

    return heading_layout


def _sensor_sort_key(key):
    try:
        return int(key.rsplit("_", 1)[1])
    except (ValueError, IndexError):
        return 999


class CycleRangeSlider(QWidget):
    """Compact dual-handle slider; emits the visible engine-cycle interval."""

    rangeChanged = Signal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.minimum = 0
        self.maximum = 0
        self.low = 0
        self.high = 0
        self.active_handle = "low"

        self.setFixedHeight(24)
        self.setMinimumWidth(96)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def set_range(self, minimum, maximum):
        self.minimum = int(minimum)
        self.maximum = max(self.minimum, int(maximum))
        self.set_values(self.minimum, self.maximum, emit=False)

    def _track(self):
        return 8.0, max(9.0, self.width() - 8.0)

    def _x(self, value):
        left, right = self._track()
        ratio = (
            (value - self.minimum)
            / max(1, self.maximum - self.minimum)
        )
        return left + ratio * (right - left)

    def _value(self, x):
        left, right = self._track()
        ratio = max(
            0.0,
            min(1.0, (x - left) / max(1.0, right - left))
        )
        return round(
            self.minimum + ratio * (self.maximum - self.minimum)
        )

    def set_values(self, low, high, emit=True):
        low = max(self.minimum, min(self.maximum, int(low)))
        high = max(self.minimum, min(self.maximum, int(high)))

        if low > high:
            low, high = high, low

        if self.maximum > self.minimum and high == low:
            if low < self.maximum:
                high = low + 1
            else:
                low = high - 1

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
        left, right = self._track()

        x1 = self._x(self.low)
        x2 = self._x(self.high)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(130, 175, 205, 48))
        painter.drawRoundedRect(
            QRectF(left, cy - 2, right - left, 4), 2, 2
        )

        painter.setBrush(QColor("#278EAA"))
        painter.drawRoundedRect(
            QRectF(x1, cy - 2, max(0, x2 - x1), 4), 2, 2
        )

        for x in (x1, x2):
            painter.setBrush(QColor("#D9F8FF"))
            painter.setPen(QPen(QColor("#55D9FF"), 2))
            painter.drawEllipse(QPointF(x, cy), 5.0, 5.0)

        painter.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return

        x = event.position().x()
        self.active_handle = (
            "low"
            if abs(x - self._x(self.low)) <= abs(x - self._x(self.high))
            else "high"
        )
        self._move_handle(x)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._move_handle(event.position().x())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._move_handle(event.position().x())

    def _move_handle(self, x):
        value = self._value(x)

        if self.active_handle == "low":
            self.set_values(min(value, self.high), self.high)
        else:
            self.set_values(self.low, max(value, self.low))


class SensorSelectionPanel(QFrame):
    """Compact sensor page selector with animated next/previous navigation."""

    selectionApplied = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.available_sensors = []
        self.applied_selection = []
        self.pending_selection = set()
        self.sensor_buttons = {}

        self.page_index = 0
        self.batch_size = 10

        self._page_animation = None
        self._pending_page = None

        self.setObjectName("sensorSelectionCard")
        self.setStyleSheet(
            "QFrame#sensorSelectionCard{"
            "background:rgba(7,29,47,105);"
            "border:1px solid rgba(135,190,220,58);"
            "border-radius:9px;"
            "}"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 5, 8, 5)
        layout.setSpacing(3)

        heading_row = QHBoxLayout()
        heading_row.setSpacing(4)

        heading = QLabel("SENSOR SELECTION")
        heading.setStyleSheet(
            "color:#C6DCEB;"
            "font-size:10px;"
            "font-weight:900;"
            "letter-spacing:.5px;"
            "background:transparent;"
            "border:0;"
        )

        self.count_label = QLabel("0 selected")
        self.count_label.setStyleSheet(
            "color:#91B5C9;"
            "font-size:8px;"
            "font-weight:700;"
            "background:transparent;"
            "border:0;"
        )

        heading_row.addWidget(heading)
        heading_row.addStretch(1)

        self.select_all_button = QPushButton("SELECT ALL")
        self.select_all_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.select_all_button.setFixedHeight(18)
        self.select_all_button.setStyleSheet(
            "QPushButton{"
            "color:#7DDDF3;"
            "background:rgba(25,94,119,55);"
            "border:1px solid rgba(90,190,220,75);"
            "border-radius:4px;"
            "padding:0px 6px;"
            "font-size:8px;"
            "font-weight:900;"
            "}"
            "QPushButton:hover{"
            "background:rgba(36,123,150,100);"
            "}"
        )
        self.select_all_button.clicked.connect(
            self._toggle_select_all
        )

        heading_row.addWidget(self.select_all_button)
        heading_row.addWidget(self.count_label)
        layout.addLayout(heading_row)

        self.button_host = QWidget()
        self.button_host.setStyleSheet("background:transparent;")

        self.button_grid = QGridLayout(self.button_host)
        self.button_grid.setContentsMargins(1, 0, 1, 0)
        self.button_grid.setHorizontalSpacing(5)
        self.button_grid.setVerticalSpacing(3)

        layout.addWidget(self.button_host)

        action_row = QHBoxLayout()
        action_row.setSpacing(4)

        self.previous_button = QPushButton("← PREVIOUS")
        self.next_button = QPushButton("LOAD MORE →")

        for button in (self.previous_button, self.next_button):
            button.setFixedHeight(20)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setStyleSheet(
                "QPushButton{"
                "color:#7DDDF3;"
                "background:rgba(25,94,119,65);"
                "border:1px solid rgba(90,190,220,90);"
                "border-radius:5px;"
                "padding:1px 7px;"
                "font-size:9px;"
                "font-weight:900;"
                "}"
                "QPushButton:hover{"
                "background:rgba(36,123,150,100);"
                "}"
                "QPushButton:disabled{"
                "color:#71899A;"
                "border-color:rgba(120,150,170,35);"
                "}"
            )

        self.previous_button.clicked.connect(self._show_previous_page)
        self.next_button.clicked.connect(self._show_next_page)

        action_row.addWidget(self.previous_button)
        action_row.addWidget(self.next_button)
        action_row.addStretch(1)

        self.status_label = QLabel("Select sensors, then Apply")
        self.status_label.setStyleSheet(
            "color:#8DAABC;"
            "font-size:7px;"
            "background:transparent;"
            "border:0;"
        )
        action_row.addWidget(self.status_label)

        self.cancel_button = QPushButton("Cancel")
        self.apply_button = QPushButton("Apply")

        for button in (self.cancel_button, self.apply_button):
            button.setFixedSize(52, 20)
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.cancel_button.setStyleSheet(
            "QPushButton{"
            "color:#B7CCDB;"
            "background:rgba(30,55,74,105);"
            "border:1px solid rgba(145,180,205,65);"
            "border-radius:5px;"
            "font-size:9px;"
            "font-weight:900;"
            "}"
            "QPushButton:hover{"
            "background:rgba(50,83,105,140);"
            "}"
        )

        self.apply_button.setStyleSheet(
            "QPushButton{"
            "color:#F2FBFF;"
            "background:rgba(25,118,151,190);"
            "border:1px solid rgba(91,211,239,175);"
            "border-radius:5px;"
            "font-size:9px;"
            "font-weight:900;"
            "}"
            "QPushButton:hover{"
            "background:rgba(34,145,178,220);"
            "}"
            "QPushButton:disabled{"
            "color:#728B9C;"
            "background:rgba(35,60,78,80);"
            "border-color:rgba(120,150,170,35);"
            "}"
        )

        self.cancel_button.clicked.connect(self.cancel_changes)
        self.apply_button.clicked.connect(self.apply_changes)

        action_row.addWidget(self.cancel_button)
        action_row.addWidget(self.apply_button)
        layout.addLayout(action_row)

        self._opacity = QGraphicsOpacityEffect(self.button_host)
        self.button_host.setGraphicsEffect(self._opacity)
        self._opacity.setOpacity(1.0)

        self._refresh_navigation()

    def set_sensors(self, sensor_keys, selected_keys=None):
        self.available_sensors = sorted(
            set(sensor_keys or []), key=_sensor_sort_key
        )
        self.applied_selection = list(selected_keys or [])
        self.pending_selection = set(self.applied_selection)
        self.page_index = 0

        self._render_page(animate=False)
        self._refresh_state()

    def _page_count(self):
        return max(1, math.ceil(
            len(self.available_sensors) / self.batch_size
        ))

    def _page_keys(self, page):
        start = page * self.batch_size
        return self.available_sensors[start:start + self.batch_size]

    def _clear_buttons(self):
        while self.button_grid.count():
            item = self.button_grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.sensor_buttons.clear()

    def _render_page(self, animate=False):
        self._clear_buttons()
        keys = self._page_keys(self.page_index)

        for column, key in enumerate(keys):
            button = QPushButton(sensor_display_name(key))
            button.setCheckable(True)
            button.setFixedHeight(21)
            button.setMinimumWidth(35)
            button.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setChecked(key in self.pending_selection)
            button.toggled.connect(
                lambda checked, sensor_key=key:
                self._toggle_sensor(sensor_key, checked)
            )

            self.sensor_buttons[key] = button
            self.button_grid.addWidget(button, 0, column)
            self._style_sensor_button(key)

        for column in range(len(keys), self.batch_size):
            spacer = QWidget(self.button_host)
            spacer.setFixedHeight(21)
            spacer.setMinimumWidth(35)
            spacer.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            spacer.setStyleSheet("background:transparent;border:0;")
            self.button_grid.addWidget(spacer, 0, column)

        self.button_host.setMinimumHeight(23)
        self._refresh_navigation()

        if animate:
            self._opacity.setOpacity(0.0)
            self._page_animation = QPropertyAnimation(
                self._opacity, b"opacity", self
            )
            self._page_animation.setDuration(260)
            self._page_animation.setStartValue(0.0)
            self._page_animation.setEndValue(1.0)
            self._page_animation.setEasingCurve(
                QEasingCurve.Type.OutCubic
            )
            self._page_animation.start()
        else:
            self._opacity.setOpacity(1.0)

    def _animate_to_page(self, target_page):
        if (
            self._page_animation
            and self._page_animation.state()
            == QPropertyAnimation.State.Running
        ):
            return

        target_page = max(
            0, min(self._page_count() - 1, target_page)
        )

        if target_page == self.page_index:
            return

        self._page_animation = QPropertyAnimation(
            self._opacity, b"opacity", self
        )
        self._page_animation.setDuration(130)
        self._page_animation.setStartValue(1.0)
        self._page_animation.setEndValue(0.0)
        self._page_animation.setEasingCurve(
            QEasingCurve.Type.InCubic
        )

        self._pending_page = target_page
        self._page_animation.finished.connect(
            self._finish_page_transition
        )
        self._page_animation.start()

    def _finish_page_transition(self):
        if self._pending_page is None:
            return

        self.page_index = self._pending_page
        self._pending_page = None
        self._render_page(animate=False)

        self._page_animation = QPropertyAnimation(
            self._opacity, b"opacity", self
        )
        self._page_animation.setDuration(230)
        self._page_animation.setStartValue(0.0)
        self._page_animation.setEndValue(1.0)
        self._page_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._page_animation.start()

    def _show_next_page(self):
        if self.page_index < self._page_count() - 1:
            self._animate_to_page(self.page_index + 1)

    def _show_previous_page(self):
        if self.page_index > 0:
            self._animate_to_page(self.page_index - 1)

    def _refresh_navigation(self):
        self.previous_button.setVisible(self.page_index > 0)
        self.next_button.setVisible(
            self.page_index < self._page_count() - 1
        )

    def _toggle_select_all(self):
        if (
            self.available_sensors
            and len(self.pending_selection) == len(self.available_sensors)
        ):
            self.pending_selection.clear()
        else:
            self.pending_selection = set(self.available_sensors)

        for key, button in self.sensor_buttons.items():
            button.blockSignals(True)
            button.setChecked(key in self.pending_selection)
            button.blockSignals(False)
            self._style_sensor_button(key)

        self._refresh_state()

    def _toggle_sensor(self, key, checked):
        if checked:
            self.pending_selection.add(key)
        else:
            self.pending_selection.discard(key)

        self._style_sensor_button(key)
        self._refresh_state()

    def _style_sensor_button(self, key):
        button = self.sensor_buttons.get(key)
        if button is None:
            return

        color = SENSOR_COLOR_MAP.get(key, QColor("#55D9FF"))
        r, g, b, _ = color.getRgb()
        selected = key in self.pending_selection

        background = (
            f"rgba({r},{g},{b},48)"
            if selected else "rgba(18,43,62,125)"
        )
        border = (
            f"rgba({r},{g},{b},220)"
            if selected else "rgba(135,175,200,60)"
        )
        text = color.name() if selected else "#B6C9D8"

        button.setStyleSheet(
            f"QPushButton{{"
            f"color:{text};"
            f"background:{background};"
            f"border:1px solid {border};"
            "border-radius:5px;"
            "padding:0px 3px;"
            "font-size:9px;"
            "font-weight:900;"
            "}"
            f"QPushButton:hover{{border-color:{color.name()};}}"
        )

    def _refresh_state(self):
        self.count_label.setText(
            f"{len(self.pending_selection)} selected"
        )

        all_selected = (
            bool(self.available_sensors)
            and len(self.pending_selection) == len(self.available_sensors)
        )
        self.select_all_button.setText(
            "DESELECT ALL" if all_selected else "SELECT ALL"
        )
        self.apply_button.setEnabled(bool(self.pending_selection))

        if not self.available_sensors:
            self.status_label.setText(
                "No sensor measurements available"
            )
        elif not self.pending_selection:
            self.status_label.setText(
                "Select at least one sensor"
            )
        else:
            self.status_label.setText(
                f"Page {self.page_index + 1} of {self._page_count()}"
            )

        self._refresh_navigation()

    def cancel_changes(self):
        self.pending_selection = set(self.applied_selection)

        for key, button in self.sensor_buttons.items():
            button.blockSignals(True)
            button.setChecked(key in self.pending_selection)
            button.blockSignals(False)
            self._style_sensor_button(key)

        self._refresh_state()

    def apply_changes(self):
        if not self.pending_selection:
            self.status_label.setText("Select at least one sensor")
            return

        selected = sorted(
            self.pending_selection, key=_sensor_sort_key
        )
        self.applied_selection = selected
        self.selectionApplied.emit(selected)
        self._refresh_state()


class SensorTrendWidget(QWidget):
    """Animated multi-sensor plot with mouse-based interactions."""

    pointHovered = Signal(str, float, float)
    rangeZoomRequested = Signal(int, int)

    AXIS_COLOR = QColor("#8FAFC4")

    def __init__(self, parent=None):
        super().__init__(parent)

        self.history = []
        self.sensor_keys = []
        self.range_low = 0
        self.range_high = 0
        self.full_minimum = 0
        self.full_maximum = 0

        self.multi_sensor = False
        self.series = {}

        self.animation_progress = 1.0
        self.transition_progress = 1.0
        self.hovered_point = None

        self._plot_rect = QRectF()
        self._plot_cache = []
        self._axis_state = None

        self._drag_start = None
        self._drag_current = None

        self.setMinimumHeight(150)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )
        self.setMouseTracking(True)

        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(16)
        self.animation_timer.timeout.connect(self._advance_animation)

    def set_view(
        self, history, sensor_keys, range_low, range_high,
        full_range=None, animate=False
    ):
        previous_series = self.series

        self.history = list(history or [])
        self.sensor_keys = list(sensor_keys or [])
        self.range_low = int(range_low)
        self.range_high = int(range_high)

        if full_range:
            self.full_minimum, self.full_maximum = map(int, full_range)

        self.multi_sensor = len(self.sensor_keys) > 1
        self.series = {}

        for key in self.sensor_keys:
            points = [
                (cycle, value)
                for cycle, value in _valid_sensor_points(self.history, key)
                if self.range_low <= cycle <= self.range_high
            ]

            if len(points) >= 2:
                values = [value for _, value in points]
                low = min(values)
                high = max(values)
                span = high - low

                plotted = (
                    [
                        (
                            cycle,
                            0.5 if abs(span) < 1e-12
                            else (value - low) / span
                        )
                        for cycle, value in points
                    ]
                    if self.multi_sensor else points
                )

                self.series[key] = {
                    "raw": points,
                    "plotted": plotted,
                    "minimum": low,
                    "maximum": high,
                    "transition_from": None,
                }

        has_value_transition = False

        for key, target_item in self.series.items():
            old_item = previous_series.get(key)

            if not old_item or len(old_item.get("plotted", [])) < 2:
                continue

            old_points = old_item["plotted"]
            old_x = [point[0] for point in old_points]
            old_y = [point[1] for point in old_points]
            transition_from = []

            for cycle, _ in target_item["plotted"]:
                if cycle <= old_x[0]:
                    old_value = old_y[0]
                elif cycle >= old_x[-1]:
                    old_value = old_y[-1]
                else:
                    right = next(
                        i for i, x in enumerate(old_x) if x >= cycle
                    )
                    left = right - 1
                    fraction = (
                        (cycle - old_x[left])
                        / max(1e-12, old_x[right] - old_x[left])
                    )
                    old_value = (
                        old_y[left]
                        + (old_y[right] - old_y[left]) * fraction
                    )

                transition_from.append((cycle, old_value))

            target_item["transition_from"] = transition_from
            has_value_transition = True

        self.hovered_point = None
        self.animation_timer.stop()

        self.transition_progress = (
            0.0 if animate and has_value_transition else 1.0
        )

        has_new_series = any(
            item["transition_from"] is None
            for item in self.series.values()
        )
        self.animation_progress = (
            0.0 if animate and has_new_series else 1.0
        )

        if (
            self.transition_progress < 1.0
            or self.animation_progress < 1.0
        ):
            self.animation_timer.start()

        self.update()

    def _advance_animation(self):
        if self.transition_progress < 1.0:
            self.transition_progress = min(
                1.0, self.transition_progress + 0.025
            )

        if self.animation_progress < 1.0:
            self.animation_progress = min(
                1.0, self.animation_progress + 0.0045
            )

        self.update()

        if (
            self.transition_progress >= 1.0
            and self.animation_progress >= 1.0
        ):
            self.animation_timer.stop()

    def _transition_points(self, item):
        start = item.get("transition_from")
        target = item["plotted"]

        if start is None or self.transition_progress >= 1.0:
            return target

        progress = self.transition_progress
        progress = progress * progress * (3.0 - 2.0 * progress)

        return [
            (
                target_point[0],
                start_point[1]
                + (target_point[1] - start_point[1]) * progress
            )
            for start_point, target_point in zip(start, target)
        ]

    def _plot_bounds(self):
        return QRectF(self.rect()).adjusted(77, 28, -12, -34)

    def _map_point(
        self, cycle, value, x_min, x_max, y_min, y_max, rect
    ):
        px = (
            rect.left()
            + (cycle - x_min)
            / max(1e-12, x_max - x_min)
            * rect.width()
        )
        py = (
            rect.bottom()
            - (value - y_min)
            / max(1e-12, y_max - y_min)
            * rect.height()
        )
        return QPointF(px, py)

    def _partial_points(self, points):
        if len(points) <= 1 or self.animation_progress >= 1.0:
            return points

        position = max(
            1.0,
            1.0 + (len(points) - 1) * self.animation_progress
        )
        whole = min(len(points), int(position))
        visible = points[:whole]
        fraction = position - whole

        if whole < len(points) and fraction > 0:
            x1, y1 = points[whole - 1]
            x2, y2 = points[whole]
            visible = visible + [
                (
                    x1 + (x2 - x1) * fraction,
                    y1 + (y2 - y1) * fraction
                )
            ]

        return visible

    @staticmethod
    def _smooth_path(points, rect, x_min, x_max, y_min, y_max):
        mapped = [
            SensorTrendWidget._map_static(
                x, y, x_min, x_max, y_min, y_max, rect
            )
            for x, y in points
        ]

        path = QPainterPath()
        if not mapped:
            return path

        path.moveTo(mapped[0])

        if len(mapped) == 2:
            path.lineTo(mapped[1])
            return path

        for index in range(1, len(mapped) - 1):
            midpoint = QPointF(
                (mapped[index].x() + mapped[index + 1].x()) / 2,
                (mapped[index].y() + mapped[index + 1].y()) / 2
            )
            path.quadTo(mapped[index], midpoint)

        path.lineTo(mapped[-1])
        return path

    @staticmethod
    def _map_static(
        cycle, value, x_min, x_max, y_min, y_max, rect
    ):
        px = (
            rect.left()
            + (cycle - x_min)
            / max(1e-12, x_max - x_min)
            * rect.width()
        )
        py = (
            rect.bottom()
            - (value - y_min)
            / max(1e-12, y_max - y_min)
            * rect.height()
        )
        return QPointF(px, py)

    @staticmethod
    def _format_axis_value(value):
        return f"{value:.4g}"

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

        rect = self._plot_bounds()
        self._plot_rect = rect
        self._plot_cache = []

        if (
            not self.series
            or rect.width() <= 10
            or rect.height() <= 10
        ):
            painter.setPen(QColor("#91A9BC"))
            message = (
                "Select an engine to load recorded sensor measurements"
                if not self.history
                else "Insufficient recorded observations for selected sensors"
            )
            painter.drawText(
                rect, Qt.AlignmentFlag.AlignCenter, message
            )
            painter.end()
            return

        all_plotted = [
            point
            for item in self.series.values()
            for point in (
                item["plotted"]
                + (item.get("transition_from") or [])
            )
        ]

        if not all_plotted:
            painter.end()
            return

        x_min = self.range_low
        x_max = self.range_high

        if self.multi_sensor:
            y_min, y_max = 0.0, 1.0
        else:
            values = [value for _, value in all_plotted]
            y_min = min(values)
            y_max = max(values)
            spread = y_max - y_min
            padding = (
                max(abs(y_max) * 0.025, 0.01)
                if spread < 1e-12
                else spread * 0.08
            )
            y_min -= padding
            y_max += padding

        self._axis_state = (x_min, x_max, y_min, y_max)
        self._draw_axes(
            painter, rect, x_min, x_max, y_min, y_max
        )

        for key in self.sensor_keys:
            item = self.series.get(key)
            if not item:
                continue

            transitioning = item.get("transition_from") is not None
            display_points = self._transition_points(item)
            visible = (
                display_points
                if transitioning
                else self._partial_points(display_points)
            )

            if len(visible) < 2:
                continue

            color = SENSOR_COLOR_MAP.get(
                key, QColor("#55D9FF")
            )
            path = self._smooth_path(
                visible, rect, x_min, x_max, y_min, y_max
            )

            glow = QColor(color)
            glow.setAlpha(38)
            glow_pen = QPen(glow, 5.0)
            glow_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            glow_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(glow_pen)
            painter.drawPath(path)

            line_pen = QPen(color, 2.0)
            line_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            line_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(line_pen)
            painter.drawPath(path)

            last_visible_cycle = visible[-1][0]

            for cycle, actual_value in item["raw"]:
                if cycle > last_visible_cycle:
                    break

                plotted_value = (
                    self._normalise_value(item, actual_value)
                    if self.multi_sensor else actual_value
                )

                point = self._map_point(
                    cycle, plotted_value,
                    x_min, x_max, y_min, y_max, rect
                )
                self._plot_cache.append(
                    (point, key, cycle, actual_value)
                )

        if self.hovered_point is not None:
            self._draw_glass_value(
                painter, self.hovered_point, rect
            )

        if (
            self._drag_start is not None
            and self._drag_current is not None
        ):
            left = min(
                self._drag_start.x(), self._drag_current.x()
            )
            right = max(
                self._drag_start.x(), self._drag_current.x()
            )

            if right - left > 4:
                selection = QRectF(
                    left, rect.top(), right - left, rect.height()
                )
                painter.setPen(
                    QPen(QColor(95, 205, 235, 170), 1.0)
                )
                painter.setBrush(QColor(60, 170, 205, 32))
                painter.drawRoundedRect(selection, 3, 3)

        painter.end()

    @staticmethod
    def _normalise_value(item, value):
        low = item["minimum"]
        high = item["maximum"]
        if abs(high - low) < 1e-12:
            return 0.5
        return (value - low) / (high - low)

    def _draw_axes(
        self, painter, rect, x_min, x_max, y_min, y_max
    ):
        axis_pen = QPen(self.AXIS_COLOR, 1.35)
        painter.setPen(axis_pen)

        painter.drawLine(
            QPointF(rect.left(), rect.top()),
            QPointF(rect.left(), rect.bottom())
        )
        painter.drawLine(
            QPointF(rect.left(), rect.bottom()),
            QPointF(rect.right(), rect.bottom())
        )

        painter.setFont(
            QFont("Segoe UI", 7, QFont.Weight.DemiBold)
        )
        painter.setPen(QColor("#B6C9D8"))
        painter.drawText(3, 11, "Sensor")
        painter.drawText(3, 21, "Measurements")

        for index in range(5):
            ratio = index / 4
            y = rect.bottom() - ratio * rect.height()
            value = y_min + ratio * (y_max - y_min)

            painter.setPen(QPen(self.AXIS_COLOR, 1.0))
            painter.drawLine(
                QPointF(rect.left() - 3, y),
                QPointF(rect.left(), y)
            )
            painter.setPen(QColor("#B6C9D8"))
            painter.drawText(
                QRectF(30, y - 7, 41, 14),
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter,
                self._format_axis_value(value)
            )

        for index in range(5):
            ratio = index / 4
            x = rect.left() + ratio * rect.width()
            cycle = x_min + ratio * (x_max - x_min)

            painter.setPen(QPen(self.AXIS_COLOR, 1.0))
            painter.drawLine(
                QPointF(x, rect.bottom()),
                QPointF(x, rect.bottom() + 3)
            )
            painter.setPen(QColor("#B6C9D8"))

            painter.drawText(
                QRectF(x - 22, rect.bottom() + 5, 44, 11),
                Qt.AlignmentFlag.AlignHCenter,
                f"{cycle:.0f}"
            )

        painter.setPen(QColor("#C6D9E7"))
        painter.setFont(
            QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        )
        painter.drawText(
            QRectF(
                rect.left(), self.height() - 16,
                rect.width(), 12
            ),
            Qt.AlignmentFlag.AlignHCenter,
            "Cycle"
        )

        if self.multi_sensor:
            painter.setFont(
                QFont("Segoe UI", 7, QFont.Weight.DemiBold)
            )
            painter.setPen(QColor("#87A9BD"))
            painter.drawText(
                QRectF(rect.right() - 150, 3, 150, 12),
                Qt.AlignmentFlag.AlignRight,
                "Per-sensor normalized scale (0–1)"
            )

    def _nearest_point(self, position):
        if not self._plot_cache:
            return None

        nearest = min(
            self._plot_cache,
            key=lambda item: math.hypot(
                item[0].x() - position.x(),
                item[0].y() - position.y()
            )
        )

        distance = math.hypot(
            nearest[0].x() - position.x(),
            nearest[0].y() - position.y()
        )
        return nearest if distance <= 15 else None

    def _set_hover_at(self, position):
        if not self._plot_rect.contains(position):
            self.hovered_point = None
            self.update()
            return

        nearest = self._nearest_point(position)
        if nearest is None:
            self.hovered_point = None
            self.update()
            return

        _, key, cycle, value = nearest
        marker = (key, cycle, value)

        if marker != self.hovered_point:
            self.hovered_point = marker
            self.pointHovered.emit(key, cycle, value)
            self.update()

    def _draw_glass_value(self, painter, selected, plot_rect):
        key, cycle, value = selected
        item = self.series.get(key)
        if not item:
            return

        plotted_value = (
            self._normalise_value(item, value)
            if self.multi_sensor else value
        )

        state = self._axis_state
        if state is None:
            return

        x_min, x_max, y_min, y_max = state
        point = self._map_point(
            cycle, plotted_value,
            x_min, x_max, y_min, y_max, plot_rect
        )

        color = SENSOR_COLOR_MAP.get(
            key, QColor("#55D9FF")
        )

        painter.setPen(
            QPen(QColor(245, 250, 255, 220), 1.2)
        )
        painter.setBrush(color)
        painter.drawEllipse(point, 4.2, 4.2)

        first_line = (
            f"{sensor_display_name(key)}  ·  CYCLE {cycle:g}"
        )
        second_line = f"VALUE  {value:.7g}"

        bubble_width = 126.0
        bubble_height = 43.0

        x = point.x() + 11
        y = point.y() - bubble_height - 9

        if x + bubble_width > self.width() - 4:
            x = point.x() - bubble_width - 11
        if y < 4:
            y = point.y() + 10

        x = max(4.0, min(x, self.width() - bubble_width - 4))
        y = max(4.0, min(y, self.height() - bubble_height - 4))

        painter.save()
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(7, 21, 35, 205))
        painter.drawRoundedRect(
            QRectF(x, y, bubble_width, bubble_height), 9, 9
        )

        tint = QColor(color)
        tint.setAlpha(38)
        painter.setBrush(tint)
        painter.drawRoundedRect(
            QRectF(
                x + 1, y + 1,
                bubble_width - 2, bubble_height - 2
            ),
            8, 8
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)
        border = QColor(color)
        border.setAlpha(205)
        painter.setPen(QPen(border, 1.2))
        painter.drawRoundedRect(
            QRectF(x, y, bubble_width, bubble_height), 9, 9
        )

        painter.setPen(QPen(QColor(255, 255, 255, 42), 1))
        painter.drawLine(
            QPointF(x + 10, y + 2),
            QPointF(x + bubble_width - 10, y + 2)
        )

        painter.setFont(
            QFont("Segoe UI", 7, QFont.Weight.Bold)
        )
        painter.setPen(color)
        painter.drawText(
            QRectF(x + 9, y + 6, bubble_width - 18, 13),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            first_line
        )

        painter.setFont(
            QFont("Segoe UI", 9, QFont.Weight.Black)
        )
        painter.drawText(
            QRectF(x + 9, y + 20, bubble_width - 18, 17),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            second_line
        )
        painter.restore()

    def mouseMoveEvent(self, event):
        if (
            event.buttons() & Qt.MouseButton.LeftButton
            and self._drag_start is not None
        ):
            self._drag_current = event.position()
            self.update()
        else:
            self._set_hover_at(event.position())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            position = event.position()
            if self._plot_rect.contains(position):
                self._drag_start = position
                self._drag_current = position
                self.update()

    def mouseReleaseEvent(self, event):
        if (
            event.button() != Qt.MouseButton.LeftButton
            or self._drag_start is None
        ):
            return

        start = self._drag_start
        end = event.position()
        self._drag_start = None
        self._drag_current = None

        if (
            abs(end.x() - start.x()) >= 12
            and self._plot_rect.contains(start)
            and self._plot_rect.contains(end)
        ):
            rect = self._plot_rect
            span = self.range_high - self.range_low

            x1 = max(
                0.0,
                min(
                    1.0,
                    (min(start.x(), end.x()) - rect.left())
                    / max(1.0, rect.width())
                )
            )
            x2 = max(
                0.0,
                min(
                    1.0,
                    (max(start.x(), end.x()) - rect.left())
                    / max(1.0, rect.width())
                )
            )

            low = int(round(self.range_low + x1 * span))
            high = int(round(self.range_low + x2 * span))

            if high > low:
                self.rangeZoomRequested.emit(low, high)
        else:
            self._set_hover_at(end)

        self.update()

    def leaveEvent(self, event):
        if self.hovered_point is not None:
            self.hovered_point = None
            self.update()
        super().leaveEvent(event)


class SensorTrendPanel(GlassPanel):
    """Trend plot with a compact cycle selector and inline sensor picker."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.history = []
        self.available_sensor_keys = []
        self.selected_sensor_keys = []

        self.cycle_min = 0
        self.cycle_max = 0
        self.range_low = 0
        self.range_high = 0
        self._syncing_range = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(11, 8, 11, 8)
        layout.setSpacing(6)

        layout.addLayout(
            make_panel_heading(
                "SENSOR TREND ANALYSIS",
                "HISTORICAL SENSOR BEHAVIOUR"
            )
        )

        controls_row = QHBoxLayout()
        controls_row.setSpacing(7)

        self.cycle_card = QFrame()
        self.cycle_card.setObjectName("cycleRangeCard")
        self.cycle_card.setStyleSheet(
            "QFrame#cycleRangeCard{"
            "background:rgba(7,29,47,105);"
            "border:1px solid rgba(135,190,220,58);"
            "border-radius:9px;"
            "}"
        )

        cycle_layout = QVBoxLayout(self.cycle_card)
        cycle_layout.setContentsMargins(8, 5, 8, 5)
        cycle_layout.setSpacing(3)

        cycle_header = QHBoxLayout()
        cycle_title = QLabel("CYCLE RANGE")
        cycle_title.setStyleSheet(
            "color:#C6DCEB;"
            "font-size:8px;"
            "font-weight:900;"
            "letter-spacing:.5px;"
            "background:transparent;"
            "border:0;"
        )

        self.range_readout = QLabel("—  –  —")
        self.range_readout.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )
        self.range_readout.setStyleSheet(
            "color:#9ED9E8;"
            "font-size:8px;"
            "font-weight:800;"
            "background:transparent;"
            "border:0;"
        )

        cycle_header.addWidget(cycle_title)
        cycle_header.addStretch(1)
        cycle_header.addWidget(self.range_readout)
        cycle_layout.addLayout(cycle_header)

        endpoints = QHBoxLayout()
        self.minimum_label = QLabel("Cycle —")
        self.maximum_label = QLabel("—")

        for label in (self.minimum_label, self.maximum_label):
            label.setStyleSheet(
                "color:#8FAFC4;"
                "font-size:7px;"
                "background:transparent;"
                "border:0;"
            )

        endpoints.addWidget(self.minimum_label)
        endpoints.addStretch(1)
        endpoints.addWidget(self.maximum_label)
        cycle_layout.addLayout(endpoints)

        self.range_slider = CycleRangeSlider()
        self.range_slider.rangeChanged.connect(self._range_changed)
        cycle_layout.addWidget(self.range_slider)

        self.cycle_card.setMinimumWidth(150)
        controls_row.addWidget(self.cycle_card, 1)

        self.sensor_selector = SensorSelectionPanel()
        self.sensor_selector.selectionApplied.connect(
            self._apply_sensor_selection
        )
        self.sensor_selector.setMinimumWidth(250)
        controls_row.addWidget(self.sensor_selector, 2)

        layout.addLayout(controls_row)

        graph_row = QHBoxLayout()
        graph_row.setSpacing(6)

        self.chart = SensorTrendWidget()
        self.chart.setMinimumHeight(150)
        self.chart.rangeZoomRequested.connect(
            self._zoom_range_changed
        )
        graph_row.addWidget(self.chart, 1)

        self.legend_scroll = QScrollArea()
        self.legend_scroll.setWidgetResizable(True)
        self.legend_scroll.setFixedWidth(70)
        self.legend_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.legend_scroll.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.legend_scroll.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self.legend_scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:0;}"
            "QScrollBar:vertical{width:4px;background:transparent;}"
            "QScrollBar::handle:vertical{"
            "background:rgba(110,190,220,120);"
            "border-radius:2px;"
            "}"
        )

        self.legend_host = QWidget()
        self.legend_host.setStyleSheet("background:transparent;")

        self.legend_layout = QVBoxLayout(self.legend_host)
        self.legend_layout.setContentsMargins(2, 4, 3, 4)
        self.legend_layout.setSpacing(6)

        self.legend_scroll.setWidget(self.legend_host)
        graph_row.addWidget(self.legend_scroll)
        layout.addLayout(graph_row, 1)

        self.setMinimumHeight(260)
        # No trend interaction is available until valid
        # committed sensor history has been loaded.
        self.set_interaction_enabled(False)

    def set_interaction_enabled(self, enabled):
        """
        Enable trend interactions only when valid sensor history
        contains enough points to render at least one sensor.
        """

        enabled = bool(enabled)

        self.cycle_card.setEnabled(enabled)
        self.sensor_selector.setEnabled(enabled)
        self.chart.setEnabled(enabled)
        self.legend_scroll.setEnabled(enabled)

    def set_history(self, history):
        """
        Load committed sensor history and determine whether
        trend-analysis interactions are available.
        """

        previous_selection = list(
            self.selected_sensor_keys
        )

        self.history = list(history or [])

        available = []

        for index in range(1, 22):
            key = f"sensor_{index}"

            valid_points = _valid_sensor_points(
                self.history,
                key,
            )

            if len(valid_points) >= 2:
                available.append(key)

        self.available_sensor_keys = available

        cycles = sorted({
            int(float(row["cycle"]))
            for row in self.history
            if (
                "cycle" in row
                and _is_finite(row.get("cycle"))
            )
        })

        self.cycle_min = cycles[0] if cycles else 0
        self.cycle_max = cycles[-1] if cycles else 0

        self.range_low = self.cycle_min
        self.range_high = self.cycle_max

        retained_selection = [
            key
            for key in previous_selection
            if key in available
        ]

        self.selected_sensor_keys = (
            retained_selection
            or (
                ["sensor_1"]
                if "sensor_1" in available
                else available[:1]
            )
        )

        self.range_slider.set_range(
            self.cycle_min,
            self.cycle_max,
        )

        self.range_slider.set_values(
            self.range_low,
            self.range_high,
            emit=False,
        )

        self.minimum_label.setText(
            f"Cycle {self.cycle_min}"
        )

        self.maximum_label.setText(
            str(self.cycle_max)
        )

        self.sensor_selector.set_sensors(
            available,
            self.selected_sensor_keys,
        )

        self._refresh_legend()
        self._refresh_chart(animate=True)
        self._update_range_readout()

        # Availability is based exclusively on committed history.
        self.set_interaction_enabled(
            bool(available)
        )

    def _apply_sensor_selection(self, selected_keys):
        selected = [
            key for key in selected_keys
            if key in self.available_sensor_keys
        ]
        if not selected:
            return

        self.selected_sensor_keys = sorted(
            selected, key=_sensor_sort_key
        )
        self._refresh_legend()
        self._refresh_chart(animate=True)

    def _refresh_chart(self, animate=False):
        self.chart.set_view(
            self.history,
            self.selected_sensor_keys,
            self.range_low,
            self.range_high,
            full_range=(self.cycle_min, self.cycle_max),
            animate=animate
        )

    def _range_changed(self, low, high):
        if self._syncing_range:
            return

        self.range_low = int(low)
        self.range_high = int(high)
        self._update_range_readout()
        self._refresh_chart(animate=True)

    def _zoom_range_changed(self, low, high):
        candidate_low = max(self.cycle_min, int(low))
        candidate_high = min(self.cycle_max, int(high))

        # Reject invalid ranges without modifying the current state.
        if candidate_low >= candidate_high:
            return

        self.range_low = candidate_low
        self.range_high = candidate_high

        self._syncing_range = True
        self.range_slider.set_values(
            self.range_low, self.range_high, emit=False
        )
        self._syncing_range = False

        self._update_range_readout()
        self._refresh_chart(animate=True)
    def _update_range_readout(self):
        self.range_readout.setText(
            f"{self.range_low}  –  {self.range_high}"
        )

    def _refresh_legend(self):
        while self.legend_layout.count():
            item = self.legend_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        for key in self.selected_sensor_keys:
            row = QWidget()
            row.setStyleSheet("background:transparent;border:0;")

            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(4)

            color = SENSOR_COLOR_MAP.get(
                key, QColor("#55D9FF")
            )

            swatch = QLabel("●")
            swatch.setStyleSheet(
                f"color:{color.name()};"
                "font-size:9px;"
                "background:transparent;"
                "border:0;"
            )

            name = QLabel(sensor_display_name(key))
            name.setStyleSheet(
                f"color:{color.name()};"
                "font-size:9px;"
                "font-weight:900;"
                "background:transparent;"
                "border:0;"
            )

            row_layout.addWidget(swatch)
            row_layout.addWidget(name)
            row_layout.addStretch(1)
            self.legend_layout.addWidget(row)

        self.legend_layout.addStretch(1)


class SensorCategoryIcon(QWidget):
    def __init__(self, category, color=None, parent=None):
        super().__init__(parent)
        self.category = category
        self.color = QColor(color or "#59D5F2")
        self.setFixedSize(25, 25)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(self.color, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)

        if self.category == "temperature":
            p.drawRoundedRect(10, 2, 6, 15, 3, 3)
            p.drawEllipse(7, 15, 12, 12)
            p.drawLine(13, 8, 13, 20)
        elif self.category == "pressure":
            p.drawArc(3, 4, 19, 19, 0, 180 * 16)
            p.drawLine(12, 14, 19, 7)
            p.drawLine(4, 16, 21, 16)
        elif self.category == "settings":
            p.drawEllipse(5, 5, 14, 14)
            p.drawEllipse(10, 10, 4, 4)
            p.drawLine(12, 1, 12, 5)
            p.drawLine(12, 19, 12, 23)
            p.drawLine(1, 12, 5, 12)
            p.drawLine(19, 12, 23, 12)
            p.drawLine(4, 4, 7, 7)
            p.drawLine(17, 17, 20, 20)
            p.drawLine(4, 20, 7, 17)
            p.drawLine(17, 7, 20, 4)
        else:
            p.drawArc(3, 4, 19, 19, 0, 180 * 16)
            p.drawLine(12, 14, 20, 7)
            p.drawEllipse(10, 12, 4, 4)

        p.end()


class SensorTrendIcon(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.trend = "unavailable"
        self.setFixedSize(16, 16)

    def set_trend(self, trend):
        self.trend = trend
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        color = TREND_COLORS.get(
            self.trend, TREND_COLORS["unavailable"]
        )
        p.setPen(
            QPen(
                color, 2.2,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap
            )
        )

        if self.trend == "increasing":
            p.drawLine(3, 12, 12, 3)
            p.drawLine(7, 3, 12, 3)
            p.drawLine(12, 3, 12, 8)
        elif self.trend == "decreasing":
            p.drawLine(3, 4, 12, 13)
            p.drawLine(7, 13, 12, 13)
            p.drawLine(12, 8, 12, 13)
        else:
            p.drawLine(2, 8, 14, 8)

        p.end()


class AnimatedSensorValueLabel(QLabel):
    """Numeric sensor readout that eases smoothly between successive values."""

    def __init__(self, text="--", parent=None):
        super().__init__(text, parent)
        self._display_value = None
        self._has_received_value = False
        self._value_animation = None

    def set_animated_value(self, value):
        try:
            target = float(value)
            if not math.isfinite(target):
                raise ValueError("Non-finite sensor value")
        except (TypeError, ValueError):
            if self._value_animation is not None:
                self._value_animation.stop()
                self._value_animation = None

            self._display_value = None
            self._has_received_value = False
            self.setText("--")
            return

        # Display the first valid reading immediately.
        if not self._has_received_value:
            if self._value_animation is not None:
                self._value_animation.stop()
                self._value_animation = None

            self._display_value = target
            self._has_received_value = True
            self.setText(f"{target:.2f}")
            return

        if abs(target - self._display_value) < 1e-10:
            self.setText(f"{target:.2f}")
            self._display_value = target
            return

        if self._value_animation is not None:
            self._value_animation.stop()

        animation = QVariantAnimation(self)
        animation.setDuration(850)
        animation.setStartValue(float(self._display_value))
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        animation.valueChanged.connect(
            self._update_animated_value
        )
        animation.finished.connect(
            lambda final_value=target:
            self._finish_animated_value(final_value)
        )

        self._value_animation = animation
        animation.start()
    def _update_animated_value(self, value):
        self._display_value = float(value)
        self.setText(f"{self._display_value:.2f}")

    def _finish_animated_value(self, value):
        self._display_value = float(value)
        self.setText(f"{self._display_value:.2f}")


class SensorValuesPanel(GlassPanel):
    SENSOR_GROUPS = {
        "TEMPERATURE": {
            "icon": "temperature",
            "sensors": {
                f"T{i}": f"sensor_{i}" for i in range(1, 8)
            },
            "columns": 2
        },
        "PRESSURE": {
            "icon": "pressure",
            "sensors": {
                f"P{i}": f"sensor_{i + 7}" for i in range(1, 8)
            },
            "columns": 2
        },
        "SPEED": {
            "icon": "speed",
            "sensors": {
                f"S{i}": f"sensor_{i + 14}" for i in range(1, 8)
            },
            "columns": 2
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
            make_panel_heading(
                "SENSOR MONITORING",
                "LIVE ENGINE MEASUREMENTS"
            )
        )

        # First row: Temperature and Pressure (unchanged).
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

        # Second row: Speed and Operational Settings.
        bottom = QHBoxLayout()
        bottom.setSpacing(8)

        self.speed_panel = self._create_group_panel(
            "SPEED", self.SENSOR_GROUPS["SPEED"]
        )
        self.operating_settings_panel = self._create_settings_panel()

        bottom.addWidget(self.speed_panel, 1)
        bottom.addWidget(self.operating_settings_panel, 1)

        layout.addLayout(bottom, 1)

        self.setMinimumHeight(330)

    def _create_group_panel(self, title, config):
        panel = QWidget()
        panel.setObjectName("sensorGroupPanel")
        panel.setStyleSheet(
            "QWidget#sensorGroupPanel{"
            "background:rgba(255,255,255,5);"
            "border:1px solid rgba(150,195,225,55);"
            "border-radius:9px;"
            "}"
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(9, 7, 9, 7)
        layout.setSpacing(5)

        head = QHBoxLayout()
        icon = SensorCategoryIcon(config["icon"])

        label = QLabel(title)
        label.setStyleSheet(
            "color:#E8F4FC;"
            "font-size:10px;"
            "font-weight:900;"
            "background:transparent;"
            "border:0;"
        )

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
            cell.setStyleSheet("background:transparent;border:0;")

            row = QHBoxLayout(cell)
            row.setContentsMargins(1, 1, 1, 1)
            row.setSpacing(4)

            trend = SensorTrendIcon()
            name = QLabel(short)
            value = AnimatedSensorValueLabel("--")

            name.setStyleSheet(
                "color:#D9E8F2;"
                "font-size:10px;"
                "font-weight:900;"
                "background:transparent;"
            )
            value.setStyleSheet(
                "color:white;"
                "font-size:12px;"
                "font-weight:900;"
                "background:transparent;"
            )

            row.addWidget(trend)
            row.addWidget(name)
            row.addStretch()
            row.addWidget(value)

            grid.addWidget(
                cell,
                index // config["columns"],
                index % config["columns"]
            )

            self.trend_icons[key] = trend
            self.sensor_labels[key] = name
            self.value_labels[key] = value

        layout.addLayout(grid)
        layout.addStretch()
        return panel

    def _create_settings_panel(self):
        panel = QWidget()
        panel.setObjectName("sensorGroupPanel")
        panel.setStyleSheet(
            "QWidget#sensorGroupPanel{"
            "background:rgba(255,255,255,5);"
            "border:1px solid rgba(150,195,225,55);"
            "border-radius:9px;"
            "}"
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(9, 7, 9, 7)
        layout.setSpacing(5)

        heading = QHBoxLayout()
        icon = SensorCategoryIcon("settings")

        label = QLabel("OPERATIONAL SETTINGS")
        label.setStyleSheet(
            "color:#E8F4FC;"
            "font-size:10px;"
            "font-weight:900;"
            "background:transparent;"
            "border:0;"
        )

        heading.addWidget(icon)
        heading.addWidget(label)
        heading.addStretch()
        layout.addLayout(heading)

        grid = QGridLayout()
        grid.setContentsMargins(2, 2, 2, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(12)

        self.operating_setting_labels = {}

        for index, key in enumerate(
            ("setting_1", "setting_2", "setting_3")
        ):
            cell = QWidget()
            cell.setStyleSheet("background:transparent;border:0;")

            row = QHBoxLayout(cell)
            row.setContentsMargins(1, 1, 1, 1)
            row.setSpacing(4)

            name = QLabel(key.upper())
            name.setStyleSheet(
                "color:#D9E8F2;"
                "font-size:10px;"
                "font-weight:900;"
                "background:transparent;"
            )

            value = AnimatedSensorValueLabel("--")
            value.setStyleSheet(
                "color:white;"
                "font-size:12px;"
                "font-weight:900;"
                "background:transparent;"
            )

            row.addWidget(name)
            row.addStretch()
            row.addWidget(value)

            grid.addWidget(cell, index // 2, index % 2)
            self.operating_setting_labels[key] = value

        layout.addLayout(grid)
        layout.addStretch()

        return panel
    
    def set_values(self, sensor_values, history=None, operating_settings=None):
        sensor_values = sensor_values or {}
        history = history or []

        for key, label in self.value_labels.items():
            self.trend_icons[key].set_trend(
                classify_sensor_trend(history, key)
            )

            try:
                value = float(sensor_values[key])
                label.set_animated_value(value)
            except (KeyError, TypeError, ValueError):
                label.set_animated_value(None)


        operating_settings = operating_settings or {}

        for key, label in self.operating_setting_labels.items():
            try:
                value = float(operating_settings[key])
                label.set_animated_value(value)
            except (KeyError, TypeError, ValueError):
                label.set_animated_value(None)

class PythonConsolePanel(GlassPanel):
    """Read-only, color-coded runtime console."""

    LEVEL_COLORS = {
        "INFO": "#65D9FF",
        "SUCCESS": "#65D6A3",
        "WARNING": "#F4BD65",
        "ERROR": "#FF788B",
        "DEBUG": "#8294AA",
    }

    def __init__(self, voice_manager, parent=None):
        super().__init__(parent)
        self.voice_manager = voice_manager

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(7)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(8)

        header_row.addLayout(
            make_panel_heading(
                "PYTHON CONSOLE",
                "RUNTIME OUTPUT & DIAGNOSTICS"
            ),
            1
        )

        self.voice_toggle_button = QToolButton(self)
        self.voice_toggle_button.setObjectName("voiceToggleButton")
        self.voice_toggle_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.voice_toggle_button.setToolTip(
            "Toggle spoken system announcements"
        )
        self.voice_toggle_button.setAccessibleName(
            "Voice announcements toggle"
        )
        self.voice_toggle_button.setAutoRaise(True)
        self.voice_toggle_button.setFixedSize(54, 23)
        self.voice_toggle_button.setIconSize(QSize(16, 16))
        self.voice_toggle_button.setStyleSheet("""
            QToolButton {
                background: rgba(20, 65, 95, 100);
                border: 1px solid rgba(105, 217, 255, 90);
                border-radius: 7px;
                padding: 5px;
            }
            QToolButton:hover {
                background: rgba(35, 105, 145, 170);
                border: 1px solid #69D9FF;
            }
            QToolButton:pressed {
                background: rgba(10, 40, 65, 210);
            }
        """)

        self._voice_speaking = False

        self.voice_glow = QGraphicsDropShadowEffect(self.voice_toggle_button)
        self.voice_glow.setColor(QColor("#69D9FF"))
        self.voice_glow.setOffset(0, 0)
        self.voice_glow.setBlurRadius(0)
        self.voice_toggle_button.setGraphicsEffect(self.voice_glow)

        self.voice_glow_animation = QPropertyAnimation(
            self.voice_glow,
            b"blurRadius",
            self.voice_toggle_button,
        )
        self.voice_glow_animation.setDuration(900)
        self.voice_glow_animation.setStartValue(2.0)
        self.voice_glow_animation.setEndValue(13.0)
        self.voice_glow_animation.setEasingCurve(
            QEasingCurve.Type.InOutSine
        )
        self.voice_glow_animation.setLoopCount(-1)

        def update_voice_glow(speaking):
            self._voice_speaking = bool(speaking)

            if not self.voice_manager.is_enabled() or not speaking:
                self.voice_glow_animation.stop()
                self.voice_glow.setBlurRadius(0)
                return

            if self.voice_glow_animation.state() != (
                QPropertyAnimation.State.Running
            ):
                self.voice_glow_animation.start()

        def update_voice_icon(enabled):
            icon_name = "volume" if enabled else "volume-muted"
            self.voice_toggle_button.setIcon(
                svg_icon(icon_name, "#69D9FF", 22)
            )
            state = "enabled" if enabled else "disabled"
            self.voice_toggle_button.setToolTip(
                f"Voice announcements {state}. Click to toggle."
            )
            self.voice_toggle_button.setAccessibleName(
                f"Voice announcements {state}"
            )

            update_voice_glow(
                self._voice_speaking if enabled else False
            )

        update_voice_icon(self.voice_manager.is_enabled())
        self.voice_toggle_button.clicked.connect(
            self.voice_manager.toggle
        )
        self.voice_manager.enabledChanged.connect(update_voice_icon)
        self.voice_manager.speakingChanged.connect(update_voice_glow)

        self.clear_button = QPushButton("CLEAR")
        self.clear_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.clear_button.setFixedSize(54, 23)
        self.clear_button.setToolTip("Clear console output")
        self.clear_button.setStyleSheet(
            "QPushButton{"
            "color:#BBD3E2;"
            "background:rgba(35,72,96,90);"
            "border:1px solid rgba(125,185,215,75);"
            "border-radius:6px;"
            "padding:2px 7px;"
            "font-size:8px;"
            "font-weight:800;"
            "letter-spacing:.4px;"
            "}"
            "QPushButton:hover{"
            "color:#F2FAFF;"
            "background:rgba(48,112,143,145);"
            "border-color:rgba(105,210,240,145);"
            "}"
            "QPushButton:pressed{"
            "background:rgba(25,82,112,180);"
            "}"
        )
        self.clear_button.clicked.connect(self.clear_output)

        header_row.addWidget(
            self.clear_button,
            0,
            Qt.AlignmentFlag.AlignVCenter
        )
        header_row.addWidget(
            self.voice_toggle_button,
            0,
            Qt.AlignmentFlag.AlignVCenter
        )

        layout.addLayout(header_row)

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setUndoRedoEnabled(False)
        self.output.setMaximumBlockCount(500)
        self.output.setLineWrapMode(
            QPlainTextEdit.LineWrapMode.WidgetWidth
        )
        self.output.setPlaceholderText(
            "Waiting for application output..."
        )

        self.output.setStyleSheet(
            "QPlainTextEdit{"
            "color:#D5E5EF;"
            "background:rgba(2,12,23,155);"
            "border:1px solid rgba(130,190,220,65);"
            "border-radius:8px;"
            "padding:8px;"
            "selection-background-color:rgba(65,155,190,130);"
            "font:10px 'Consolas';"
            "}"

            "QScrollBar:vertical{"
            "width:10px;"
            "background:rgba(8,25,39,90);"
            "border:none;"
            "border-radius:5px;"
            "margin:5px 3px 5px 3px;"
            "}"

            "QScrollBar::handle:vertical{"
            "background:rgba(91,166,199,155);"
            "border:1px solid rgba(130,205,230,65);"
            "border-radius:4px;"
            "min-height:32px;"
            "margin:1px;"
            "}"

            "QScrollBar::handle:vertical:hover{"
            "background:rgba(85,205,235,220);"
            "border-color:rgba(145,230,250,150);"
            "}"

            "QScrollBar::handle:vertical:pressed{"
            "background:rgba(65,175,215,245);"
            "}"

            "QScrollBar::add-line:vertical,"
            "QScrollBar::sub-line:vertical{"
            "height:0px;"
            "border:none;"
            "background:none;"
            "}"

            "QScrollBar::add-page:vertical,"
            "QScrollBar::sub-page:vertical{"
            "background:transparent;"
            "}"
        )

        # Smooth automatic scrolling animation.
        self._scroll_animation = QPropertyAnimation(
            self.output.verticalScrollBar(),
            b"value",
            self
        )
        self._scroll_animation.setDuration(220)
        self._scroll_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        layout.addWidget(self.output, 1)
        self.setMinimumHeight(170)

    def clear_output(self):
        self._scroll_animation.stop()
        self.output.clear()

    def append_output(self, message, level="INFO"):
        level_text = str(level).strip().upper() or "INFO"

        if level_text == "WARN":
            level_text = "WARNING"
        elif level_text in ("FATAL", "CRITICAL"):
            level_text = "ERROR"

        color = self.LEVEL_COLORS.get(
            level_text, "#AFC3D5"
        )

        stamp = QDateTime.currentDateTime().toString("HH:mm:ss")

        cursor = self.output.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        if self.output.document().blockCount() > 0:
            cursor.insertBlock()

        timestamp_format = QTextCharFormat()
        timestamp_format.setForeground(QColor("#71899D"))

        level_format = QTextCharFormat()
        level_format.setForeground(QColor(color))
        level_format.setFontWeight(QFont.Weight.Bold)

        message_format = QTextCharFormat()
        message_format.setForeground(QColor("#D5E5EF"))

        cursor.insertText(f"[{stamp}] ", timestamp_format)
        cursor.insertText(
            f"[{level_text:<7}] ",
            level_format
        )
        cursor.insertText(str(message), message_format)

        self.output.setTextCursor(cursor)

        # Animate movement to the latest console entry.
        scrollbar = self.output.verticalScrollBar()

        self._scroll_animation.stop()
        self._scroll_animation.setStartValue(
            scrollbar.value()
        )
        self._scroll_animation.setEndValue(
            scrollbar.maximum()
        )
        self._scroll_animation.start()


class DashboardPanel(QWidget):
    message_logged = Signal(str, str)

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.engine_view = Engine3DPanel()
        layout.addWidget(self.engine_view, 1)

    def set_result(self, result, log=True):
        """Display the prediction and optionally log its identity."""

        self.engine_view.set_analysis_result(result)

        if log:
            model_name = result.get(
                "model_name",
                "MODEL UNAVAILABLE",
            )

            self.log_message(
                f"Analysis complete: "
                f"{result.get('subset')} / "
                f"Engine {result.get('unit_id')} / "
                f"Cycle {result.get('cycle')} / "
                f"Model: {model_name} / "
                f"Predicted RUL "
                f"{float(result.get('predicted_rul', 0)):.2f}"
            )
    def clear(self):
        """Hide the digital twin when the current analysis is cleared."""
        self.engine_view.clear_analysis()

        self.log_message(
            "Displayed engine selection and measurements reset."
        )

    def log_message(self, message, level="INFO"):
        self.message_logged.emit(str(message), str(level))