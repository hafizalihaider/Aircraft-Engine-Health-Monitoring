
import math

from gui.custom_icons import svg_icon
from gui.workspace_panels import GlassPanel

from PySide6.QtCore import (
    Qt,
    QTimer,
    QPointF,
    QRectF,
    Property,
    QPropertyAnimation,
    QVariantAnimation,
    QEasingCurve,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QPainterPath,
    QLinearGradient,
)
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QGraphicsOpacityEffect,
)


# =============================================================
# STANDARDIZED MAIN PANEL HEADING
# =============================================================

def make_heading_icon():
    icon = QLabel()
    icon.setFixedSize(27, 27)
    icon.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("background:transparent;border:none;")
    return icon


def make_main_heading(text, subtitle="LIFECYCLE MONITORING"):
    """Create the standardized two-line dashboard panel heading."""

    container = QWidget()
    container.setAttribute(
        Qt.WidgetAttribute.WA_TranslucentBackground,
        True,
    )
    container.setStyleSheet("background:transparent;")

    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)

    heading_layout = QVBoxLayout()
    heading_layout.setContentsMargins(0, 0, 0, 0)
    heading_layout.setSpacing(2)

    heading = QLabel(text)
    heading.setStyleSheet(
        """
        color:white;
        font-family:Arial;
        font-size:14px;
        font-weight:800;
        letter-spacing:0.8px;
        background:transparent;
        border:none;
        """
    )

    subtitle_label = QLabel(subtitle)
    subtitle_label.setStyleSheet(
        """
        color:rgba(155,205,235,190);
        font-family:Arial;
        font-size:8px;
        font-weight:700;
        letter-spacing:1px;
        background:transparent;
        border:none;
        """
    )

    heading_layout.addWidget(heading)
    heading_layout.addWidget(subtitle_label)

    layout.addWidget(make_heading_icon())
    layout.addLayout(heading_layout, 1)

    return container


def make_plain_heading(text, centered=False, font_size=12):
    """Create a text-only subsection heading."""

    heading = QLabel(text)
    heading.setWordWrap(True)

    if centered:
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
    else:
        heading.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )

    heading.setStyleSheet(
        f"""
        color:white;
        font-size:{font_size}px;
        font-weight:800;
        letter-spacing:0.8px;
        background:transparent;
        border:none;
        """
    )

    return heading


# =============================================================
# ROUNDED PROGRESS BAR
# =============================================================

class RoundedProgressBar(QWidget):
    """Custom progress bar with rounded track and rounded fill."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._value = 0
        self._minimum = 0
        self._maximum = 100

        self._bar_color = QColor("#16BDE0")
        self._track_color = QColor(220, 238, 250, 35)
        self._border_color = QColor(220, 240, 255, 35)

        self.setFixedHeight(10)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

    def setRange(self, minimum, maximum):
        self._minimum = minimum
        self._maximum = max(minimum + 1, maximum)
        self._value = max(
            self._minimum,
            min(self._value, self._maximum),
        )
        self.update()

    def get_value(self):
        return self._value

    def setValue(self, value):
        value = max(
            self._minimum,
            min(int(value), self._maximum),
        )

        if self._value != value:
            self._value = value
            self.update()

    value = Property(int, get_value, setValue)

    def setBarColor(self, color):
        self._bar_color = QColor(color)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(
            0.5, 0.5, -0.5, -0.5
        )

        if rect.width() <= 0 or rect.height() <= 0:
            return

        radius = rect.height() / 2

        painter.setPen(QPen(self._border_color, 1))
        painter.setBrush(self._track_color)
        painter.drawRoundedRect(rect, radius, radius)

        progress = (
            (self._value - self._minimum)
            / (self._maximum - self._minimum)
        )

        fill_width = rect.width() * progress

        if fill_width <= 0:
            return

        fill_rect = QRectF(
            rect.left(),
            rect.top(),
            fill_width,
            rect.height(),
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._bar_color)

        fill_radius = min(radius, fill_width / 2)

        painter.drawRoundedRect(
            fill_rect,
            fill_radius,
            fill_radius,
        )


# =============================================================
# SENSOR DISTRIBUTION BAR
# =============================================================

class SensorDistributionBar(QWidget):
    """Animated sensor distribution with rounded outer edges only."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(9)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self.colors = [
            QColor("#F59E0B"),
            QColor("#EF4444"),
            QColor("#22C995"),
        ]

        self.track_color = QColor(220, 238, 250, 35)
        self.border_color = QColor(220, 240, 255, 35)

        self.counts = None
        self.display_counts = None

        self.animation_start = [0.0, 0.0, 0.0]
        self.animation_target = [0.0, 0.0, 0.0]

        self.animation = QVariantAnimation(self)
        self.animation.setDuration(650)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(
            self._animate_distribution
        )

    def set_counts(self, counts):
        self.animation.stop()

        if counts is None:
            self.counts = None
            self.display_counts = None
            self.update()
            return

        new_counts = [
            max(0, int(count))
            for count in counts
        ]

        if self.display_counts is None:
            self.display_counts = [0.0, 0.0, 0.0]

        self.animation_start = self.display_counts.copy()
        self.animation_target = [
            float(value) for value in new_counts
        ]

        self.counts = new_counts

        if self.animation_start == self.animation_target:
            self.display_counts = self.animation_target.copy()
            self.update()
            return

        self.animation.start()

    def _animate_distribution(self, progress):
        progress = float(progress)

        self.display_counts = [
            start + (target - start) * progress
            for start, target in zip(
                self.animation_start,
                self.animation_target,
            )
        ]

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(
            0.5, 0.5, -0.5, -0.5
        )

        if rect.width() <= 0 or rect.height() <= 0:
            return

        radius = rect.height() / 2

        painter.setPen(QPen(self.border_color, 1))
        painter.setBrush(self.track_color)
        painter.drawRoundedRect(rect, radius, radius)

        if self.display_counts is None:
            return

        total = sum(self.display_counts)

        if total <= 0:
            return

        active_segments = [
            (count, color)
            for count, color in zip(
                self.display_counts,
                self.colors,
            )
            if count > 0
        ]

        if not active_segments:
            return

        clip_path = QPainterPath()
        clip_path.addRoundedRect(rect, radius, radius)
        painter.setClipPath(clip_path)

        x = rect.left()

        for index, (count, color) in enumerate(active_segments):
            if index == len(active_segments) - 1:
                segment_width = rect.right() - x
            else:
                segment_width = rect.width() * count / total

            if segment_width <= 0:
                continue

            segment_rect = QRectF(
                x,
                rect.top(),
                segment_width,
                rect.height(),
            )

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            painter.drawRect(segment_rect)

            x += segment_width


# =============================================================
# CIRCULAR LIFECYCLE RING
# =============================================================

class CircularLifecycleRing(QWidget):
    MAX_RUL = 125.0
    SEGMENTS = 48

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumSize(190, 190)
        self.setMaximumSize(220, 220)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self.value = 0.0
        self.target_value = 0.0
        self.accent_color = QColor("#16BDE0")

        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._animate)

    def set_values(self, value, color=None):
        value = max(0.0, min(float(value), self.MAX_RUL))
        self.target_value = value

        if color:
            self.accent_color = QColor(color)

        if not self.timer.isActive():
            self.timer.start()

    def _animate(self):
        difference = self.target_value - self.value

        if abs(difference) < 0.12:
            self.value = self.target_value
            self.timer.stop()
        else:
            self.value += difference * 0.10

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center = self.rect().center()
        radius = min(self.width(), self.height()) * 0.37
        inner_radius = radius - 8
        outer_radius = radius + 8

        progress = self.value / self.MAX_RUL
        active_segments = round(progress * self.SEGMENTS)

        inactive_pen = QPen(QColor("#354D62"), 6)
        inactive_pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        active_pen = QPen(self.accent_color, 6)
        active_pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        for index in range(self.SEGMENTS):
            angle = math.radians(
                -90 + index * (360 / self.SEGMENTS)
            )

            start = QPointF(
                center.x() + inner_radius * math.cos(angle),
                center.y() + inner_radius * math.sin(angle),
            )

            end = QPointF(
                center.x() + outer_radius * math.cos(angle),
                center.y() + outer_radius * math.sin(angle),
            )

            painter.setPen(
                active_pen if index < active_segments else inactive_pen
            )
            painter.drawLine(start, end)

        painter.setPen(QColor("#FFFFFF"))

        font = QFont("Segoe UI")
        font.setWeight(QFont.Weight.Bold)
        font.setPixelSize(
            int(min(self.width(), self.height()) * 0.145)
        )
        painter.setFont(font)

        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.value:.2f}",
        )


# =============================================================
# ENGINE CYCLE PANEL
# =============================================================

class EngineCyclePanel(GlassPanel):
    MAX_SENSORS = 21

    STATUS_STYLES = {
        "Normal": {
            "color": "#22C995",
            "active_segments": 1,
        },
        "Caution": {
            "color": "#E8C66A",
            "active_segments": 2,
        },
        "Warning": {
            "color": "#F59E0B",
            "active_segments": 3,
        },
        "Severe Warning": {
            "color": "#F07855",
            "active_segments": 4,
        },
        "Critical": {
            "color": "#EF4444",
            "active_segments": 5,
        },
    }

    CONDITION_COLORS = [
        "#22C995",
        "#E8C66A",
        "#F59E0B",
        "#F07855",
        "#EF4444",
    ]

    INACTIVE_CONDITION_COLOR = "#354D62"

    TREND_STYLES = {
        "increasing": {
            "label": "INCREASING",
            "color": "#F59E0B",
            "key": "increasing_sensors",
        },
        "decreasing": {
            "label": "DECREASING",
            "color": "#EF4444",
            "key": "decreasing_sensors",
        },
        "stable": {
            "label": "STABLE",
            "color": "#22C995",
            "key": "stable_sensors",
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None
        self.maintenance_recommendation = None

        self._count_animations = {}
        self._bar_animations = {}
        self._condition_animations = {}

        self._condition_colors = {
            index: QColor(self.INACTIVE_CONDITION_COLOR)
            for index in range(5)
        }

        self.setMinimumHeight(320)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._build_ui()

    # ---------------------------------------------------------
    # ENHANCED GLASS BACKGROUND
    # ---------------------------------------------------------

    def paintEvent(self, event):
        """Draw a stronger glass surface for this panel only."""

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(
            1, 1, -1, -1
        )

        if rect.width() <= 0 or rect.height() <= 0:
            painter.end()
            return

        # Main translucent blue glass gradient.
        gradient = QLinearGradient(
            0, 0,
            self.width(), self.height(),
        )

        gradient.setColorAt(
            0.0, QColor(175, 225, 255, 65)
        )
        gradient.setColorAt(
            0.22, QColor(90, 165, 215, 48)
        )
        gradient.setColorAt(
            0.50, QColor(35, 95, 145, 65)
        )
        gradient.setColorAt(
            0.78, QColor(15, 52, 88, 105)
        )
        gradient.setColorAt(
            1.0, QColor(5, 24, 48, 145)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, 18, 18)

        # Strong outer cyan glass border.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor(135, 220, 255, 175),
                1.4,
            )
        )
        painter.drawRoundedRect(rect, 18, 18)

        # Inner reflective border.
        inner_rect = rect.adjusted(
            2, 2, -2, -2
        )

        painter.setPen(
            QPen(
                QColor(235, 250, 255, 65),
                1,
            )
        )
        painter.drawRoundedRect(
            inner_rect,
            16,
            16,
        )

        # Broad upper glass reflection.
        reflection = QLinearGradient(
            0, 2,
            0, 115,
        )

        reflection.setColorAt(
            0.0, QColor(255, 255, 255, 65)
        )
        reflection.setColorAt(
            0.35, QColor(180, 225, 255, 28)
        )
        reflection.setColorAt(
            1.0, QColor(255, 255, 255, 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)
        painter.drawRoundedRect(
            QRectF(
                3,
                2,
                self.width() - 6,
                115,
            ),
            16,
            16,
        )

        # Subtle cyan reflection along the lower edge.
        bottom_reflection = QLinearGradient(
            0,
            self.height() - 35,
            0,
            self.height(),
        )

        bottom_reflection.setColorAt(
            0.0, QColor(65, 190, 255, 0)
        )
        bottom_reflection.setColorAt(
            1.0, QColor(65, 190, 255, 32)
        )

        painter.setBrush(bottom_reflection)
        painter.drawRoundedRect(
            QRectF(
                3,
                self.height() - 35,
                self.width() - 6,
                32,
            ),
            14,
            14,
        )

        painter.end()

    # ---------------------------------------------------------
    # GLASS PANEL CONTENT
    # ---------------------------------------------------------

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(15, 10, 15, 10)
        self.main_layout.setSpacing(8)

        self.main_layout.addWidget(
            make_main_heading(
                "ENGINE LIFECYCLE",
                "RUL PREDICTION & SENSOR HEALTH",
            )
        )

        upper_layout = QHBoxLayout()
        upper_layout.setContentsMargins(0, 0, 0, 0)
        upper_layout.setSpacing(16)

        self._build_rul_section(upper_layout)
        self._build_trend_section(upper_layout)

        self.main_layout.addLayout(upper_layout, 1)

        self._add_divider()
        self._build_condition_section()

    # ---------------------------------------------------------
    # RUL SECTION
    # ---------------------------------------------------------

    def _build_rul_section(self, parent_layout):
        self.rul_container = QWidget()
        self.rul_container.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.rul_container.setStyleSheet("background:transparent;")

        layout = QVBoxLayout(self.rul_container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)

        self.rul_ring = CircularLifecycleRing()

        layout.addStretch(1)
        layout.addWidget(
            self.rul_ring,
            0,
            Qt.AlignmentFlag.AlignCenter,
        )
        layout.addWidget(
            make_plain_heading(
                "PREDICTED RUL",
                centered=True,
                font_size=11,
            )
        )
        layout.addStretch(1)

        parent_layout.addWidget(self.rul_container, 9)

    # ---------------------------------------------------------
    # SENSOR TREND SECTION
    # ---------------------------------------------------------

    def _build_trend_section(self, parent_layout):
        self.trend_container = QWidget()
        self.trend_container.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.trend_container.setStyleSheet("background:transparent;")

        layout = QVBoxLayout(self.trend_container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)

        layout.addWidget(
            make_plain_heading(
                "SENSOR TREND DISTRIBUTION",
                font_size=12,
            )
        )

        self.trend_labels = {}
        self.trend_bars = {}

        for key, config in self.TREND_STYLES.items():
            row = self._create_trend_row(key, config)
            layout.addLayout(row)

        layout.addSpacing(2)
        self._build_sensor_summary(layout)

        parent_layout.addWidget(self.trend_container, 15)

    def _create_trend_row(self, key, config):
        row_layout = QVBoxLayout()
        row_layout.setContentsMargins(0, 0, 0, 0)
        row_layout.setSpacing(5)

        label_row = QHBoxLayout()
        label_row.setContentsMargins(0, 0, 0, 0)

        name_label = QLabel(config["label"])
        name_label.setStyleSheet(
            f"""
            color: {config['color']};
            font-size: 11px;
            font-weight: 900;
            letter-spacing: 0.7px;
            background: transparent;
            border: none;
            """
        )

        count_label = QLabel("-- / 21")
        count_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        count_label.setStyleSheet(
            """
            color: #FFFFFF;
            font-size: 12px;
            font-weight: 800;
            background: transparent;
            border: none;
            """
        )

        label_row.addWidget(name_label)
        label_row.addStretch()
        label_row.addWidget(count_label)

        progress = RoundedProgressBar()
        progress.setRange(0, self.MAX_SENSORS)
        progress.setValue(0)
        progress.setBarColor(config["color"])

        row_layout.addLayout(label_row)
        row_layout.addWidget(progress)

        self.trend_labels[key] = count_label
        self.trend_bars[key] = progress

        return row_layout

    # ---------------------------------------------------------
    # SENSOR CLASSIFICATION DISTRIBUTION
    # ---------------------------------------------------------

    def _build_sensor_summary(self, parent_layout):
        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)

        heading_row.addWidget(
            make_plain_heading(
                "SENSOR CLASSIFICATION",
                font_size=12,
            ),
            1,
        )

        self.sensor_summary_count = QLabel("AWAITING DATA")
        self.sensor_summary_count.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.sensor_summary_count.setStyleSheet(
            """
            color: #FFFFFF;
            font-size: 10px;
            font-weight: 800;
            background: transparent;
            border: none;
            """
        )

        heading_row.addWidget(self.sensor_summary_count)
        parent_layout.addLayout(heading_row)

        self.sensor_distribution_bar = SensorDistributionBar()
        self.sensor_distribution_bar.set_counts(None)

        parent_layout.addWidget(self.sensor_distribution_bar)

    def _update_sensor_summary(self, counts):
        if any(value is None for value in counts.values()):
            self.sensor_summary_count.setText("AWAITING DATA")
            self.sensor_distribution_bar.set_counts(None)
            return

        keys = ("increasing", "decreasing", "stable")
        values = [counts[key] for key in keys]
        total = sum(values)

        self.sensor_summary_count.setText(
            f"{total} / {self.MAX_SENSORS} SENSORS CLASSIFIED"
        )

        self.sensor_distribution_bar.set_counts(values)

    # ---------------------------------------------------------
    # ENGINE CONDITION SECTION
    # ---------------------------------------------------------

    def _add_divider(self):
        divider = QFrame()
        divider.setFixedHeight(1)
        divider.setStyleSheet(
            """
            background-color: rgba(220, 238, 250, 65);
            border: none;
            """
        )
        self.main_layout.addWidget(divider)

    def _build_condition_section(self):
        self.condition_section = QWidget()
        self.condition_section.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.condition_section.setStyleSheet("background:transparent;")

        layout = QVBoxLayout(self.condition_section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(7)

        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)

        heading_row.addWidget(
            make_plain_heading(
                "ENGINE CONDITION",
                font_size=12,
            ),
            1,
        )

        self.condition_label = QLabel("--")
        self.condition_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.condition_label.setStyleSheet(
            """
            color: #A9C0D2;
            font-size: 14px;
            font-weight: 900;
            background: transparent;
            border: none;
            """
        )

        self.condition_opacity = QGraphicsOpacityEffect(
            self.condition_label
        )
        self.condition_label.setGraphicsEffect(self.condition_opacity)

        heading_row.addWidget(self.condition_label)
        layout.addLayout(heading_row)

        bars_layout = QHBoxLayout()
        bars_layout.setContentsMargins(0, 0, 0, 0)
        bars_layout.setSpacing(6)

        self.condition_bars = []

        for index in range(5):
            bar = QWidget()
            bar.setFixedHeight(9)
            bar.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            bar.setStyleSheet(
                f"""
                background-color: {self.INACTIVE_CONDITION_COLOR};
                border: 1px solid rgba(220, 240, 255, 45);
                border-radius: 4px;
                """
            )

            self.condition_bars.append(bar)
            bars_layout.addWidget(bar, 1)

        layout.addLayout(bars_layout)

        self.main_layout.addWidget(self.condition_section)

        self.recommendation_label = QLabel(
            "Maintenance recommendation: Awaiting maintenance assessment"
        )
        self.recommendation_label.setWordWrap(True)
        self.recommendation_label.setStyleSheet(
            """
            color: #DCE8F1;
            font-size: 11px;
            font-weight: 600;
            background: transparent;
            border: none;
            """
        )

        self.recommendation_opacity = QGraphicsOpacityEffect(
            self.recommendation_label
        )
        self.recommendation_label.setGraphicsEffect(
            self.recommendation_opacity
        )

        self.main_layout.addWidget(self.recommendation_label)

    # ---------------------------------------------------------
    # ANIMATIONS
    # ---------------------------------------------------------

    def _animate_count(self, key, target):
        label = self.trend_labels[key]

        old_animation = self._count_animations.get(key)
        if old_animation is not None:
            old_animation.stop()

        try:
            start = int(label.text().split("/")[0].strip())
        except (ValueError, IndexError):
            start = 0

        animation = QVariantAnimation(self)
        animation.setDuration(550)
        animation.setStartValue(start)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        animation.valueChanged.connect(
            lambda value, lbl=label: lbl.setText(
                f"{round(value)} / {self.MAX_SENSORS}"
            )
        )

        animation.finished.connect(
            lambda lbl=label, value=target: lbl.setText(
                f"{value} / {self.MAX_SENSORS}"
            )
        )

        self._count_animations[key] = animation
        animation.start()

    def _animate_trend_bar(self, key, target):
        bar = self.trend_bars[key]

        old_animation = self._bar_animations.get(key)
        if old_animation is not None:
            old_animation.stop()

        animation = QPropertyAnimation(bar, b"value", self)
        animation.setDuration(650)
        animation.setStartValue(bar.value)
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._bar_animations[key] = animation
        animation.start()

    def _animate_condition_bar(self, index, target_color):
        bar = self.condition_bars[index]

        old_animation = self._condition_animations.get(index)
        if old_animation is not None:
            old_animation.stop()

        start_color = self._condition_colors[index]
        end_color = QColor(target_color)

        animation = QVariantAnimation(self)
        animation.setDuration(500)
        animation.setStartValue(start_color)
        animation.setEndValue(end_color)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        def update_color(value):
            color = QColor(value)
            self._condition_colors[index] = color
            bar.setStyleSheet(
                f"""
                background-color: {color.name()};
                border: 1px solid rgba(220, 240, 255, 55);
                border-radius: 4px;
                """
            )

        animation.valueChanged.connect(update_color)

        self._condition_animations[index] = animation
        animation.start()

    def _fade_label(self, effect, animation_name):
        old_animation = getattr(self, animation_name, None)
        if old_animation is not None:
            old_animation.stop()

        effect.setOpacity(0.0)

        animation = QPropertyAnimation(effect, b"opacity", self)
        animation.setDuration(350)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        setattr(self, animation_name, animation)
        animation.start()

    # ---------------------------------------------------------
    # SENSOR TREND DATA
    # ---------------------------------------------------------

    @staticmethod
    def _get_trend_count(health_status, key):
        if not isinstance(health_status, dict):
            return None

        value = health_status.get(key)

        if isinstance(value, bool):
            return None

        if isinstance(value, (int, float)):
            if not math.isfinite(value):
                return None

            if int(value) != value:
                return None

            if not 0 <= value <= EngineCyclePanel.MAX_SENSORS:
                return None

            return int(value)

        return None

    def _update_trends(self, health_status):
        counts = {}

        for key, config in self.TREND_STYLES.items():
            counts[key] = self._get_trend_count(
                health_status,
                config["key"],
            )

        self._update_sensor_summary(counts)

        if any(value is None for value in counts.values()):
            for key in self.trend_labels:
                self.trend_labels[key].setText("-- / 21")
                self._animate_trend_bar(key, 0)
            return

        for key, count in counts.items():
            self._animate_count(key, count)
            self._animate_trend_bar(key, count)

    # ---------------------------------------------------------
    # CONDITION DATA
    # ---------------------------------------------------------

    def _update_condition(self, maintenance_status):
        recommendation = None

        if isinstance(maintenance_status, dict):
            recommendation = maintenance_status.get("recommendation")
            maintenance_status = maintenance_status.get("status")

        status = str(maintenance_status or "Unknown").strip()

        self.maintenance_status = status
        self.maintenance_recommendation = recommendation

        style = self.STATUS_STYLES.get(status)

        if style is None:
            active_segments = 0
            status_color = "#A9C0D2"
        else:
            active_segments = style["active_segments"]
            status_color = style["color"]

        self.condition_label.setText(status.upper())
        self.condition_label.setStyleSheet(
            f"""
            color: {status_color};
            font-size: 14px;
            font-weight: 900;
            background: transparent;
            border: none;
            """
        )

        self._fade_label(
            self.condition_opacity,
            "_condition_fade_animation",
        )

        for index in range(5):
            if index < active_segments:
                color = self.CONDITION_COLORS[index]
            else:
                color = self.INACTIVE_CONDITION_COLOR

            self._animate_condition_bar(index, color)

        if recommendation:
            self.recommendation_label.setText(
                f"Maintenance recommendation: {recommendation}"
            )
        elif status == "Unknown":
            self.recommendation_label.setText(
                "Maintenance recommendation: Assessment unavailable"
            )
        else:
            self.recommendation_label.setText(
                "Maintenance recommendation: No recommendation supplied"
            )

        self._fade_label(
            self.recommendation_opacity,
            "_recommendation_fade_animation",
        )

        return status_color

    # ---------------------------------------------------------
    # PUBLIC INTERFACE
    # ---------------------------------------------------------

    def set_prediction(
        self,
        current_cycle,
        predicted_rul=None,
        health_status=None,
        maintenance_status=None,
    ):
        if isinstance(current_cycle, dict):
            result = current_cycle

            current_cycle = result.get(
                "cycle",
                result.get("current_cycle"),
            )
            predicted_rul = result.get("predicted_rul")
            health_status = result.get("health_status")
            maintenance_status = result.get("maintenance_status")

        self.current_cycle = current_cycle

        if predicted_rul is not None:
            predicted_rul = max(
                0.0,
                min(float(predicted_rul), self.rul_ring.MAX_RUL),
            )
            self.predicted_rul = predicted_rul
        else:
            self.predicted_rul = None

        self.rul_ring.set_values(
            self.predicted_rul if self.predicted_rul is not None else 0,
            "#16BDE0",
        )

        self._update_condition(maintenance_status)
        self._update_trends(health_status)

    def set_cycles(self, current_cycle, total_cycles):
        if current_cycle is None and total_cycles is None:
            self.reset()
            return

        self.current_cycle = current_cycle

        if current_cycle is not None and total_cycles is not None:
            remaining = max(
                0.0,
                float(total_cycles) - float(current_cycle),
            )

            self.predicted_rul = min(
                remaining,
                self.rul_ring.MAX_RUL,
            )

            self.rul_ring.set_values(
                self.predicted_rul,
                "#16BDE0",
            )

    def reset(self):
        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None
        self.maintenance_recommendation = None

        self.rul_ring.set_values(0, "#16BDE0")

        self.condition_label.setText("--")
        self.condition_label.setStyleSheet(
            """
            color: #A9C0D2;
            font-size: 14px;
            font-weight: 900;
            background: transparent;
            border: none;
            """
        )

        self.recommendation_label.setText(
            "Maintenance recommendation: Awaiting maintenance assessment"
        )

        for index in range(5):
            self._animate_condition_bar(
                index,
                self.INACTIVE_CONDITION_COLOR,
            )

        for key in self.trend_labels:
            self.trend_labels[key].setText("-- / 21")
            self._animate_trend_bar(key, 0)

        self._update_sensor_summary({
            "increasing": None,
            "decreasing": None,
            "stable": None,
        })
