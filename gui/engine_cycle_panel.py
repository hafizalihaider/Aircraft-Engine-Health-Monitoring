
import math

from PySide6.QtCore import (
    Qt,
    QTimer,
    QPointF,
    QPropertyAnimation,
    QVariantAnimation,
    QEasingCurve,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QFrame,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QGraphicsOpacityEffect,
)


class CircularLifecycleRing(QWidget):
    """Animated segmented gauge displaying predicted remaining useful life."""

    MAX_RUL = 125.0
    SEGMENTS = 64

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumSize(205, 205)
        self.setMaximumSize(235, 235)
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
        painter.setFont(QFont("Segoe UI", 29, QFont.Weight.Bold))
        painter.drawText(
            self.rect().adjusted(0, -7, 0, -7),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.value:.1f}",
        )

        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        painter.setPen(QColor("#A9C0D2"))
        painter.drawText(
            self.rect().adjusted(0, 34, 0, 34),
            Qt.AlignmentFlag.AlignCenter,
            "CYCLES",
        )


class EngineCyclePanel(QWidget):
    """Engine lifecycle, RUL prediction, sensor trends and condition."""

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
            "label": "Increasing",
            "color": "#F59E0B",
            "key": "increasing_sensors",
        },
        "decreasing": {
            "label": "Decreasing",
            "color": "#16BDE0",
            "key": "decreasing_sensors",
        },
        "stable": {
            "label": "Stable",
            "color": "#22C995",
            "key": "stable_sensors",
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None

        self._count_animations = {}
        self._bar_animations = {}
        self._condition_animations = {}

        self.setMinimumHeight(430)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._build_ui()

        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

    # ---------------------------------------------------------
    # UI CONSTRUCTION
    # ---------------------------------------------------------

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(17, 13, 17, 14)
        self.main_layout.setSpacing(11)

        heading = QLabel("ENGINE LIFECYCLE")
        heading.setStyleSheet(
            "color: #FFFFFF;"
            "font-size: 15px;"
            "font-weight: 900;"
            "letter-spacing: 1.4px;"
            "background: transparent;"
        )
        self.main_layout.addWidget(heading)

        # Upper section: equal-height RUL and sensor-trend columns.
        content_layout = QHBoxLayout()
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(15)

        self._build_rul_section(content_layout)
        self._build_trend_section(content_layout)

        self.main_layout.addLayout(content_layout, 1)

        # Full-width engine condition section below both columns.
        self._build_condition_section()

    def _create_panel(self, background="#172B3D"):
        panel = QFrame()
        panel.setObjectName("lifecycleCard")
        panel.setStyleSheet(
            f"""
            QFrame#lifecycleCard {{
                background-color: {background};
                border: 1px solid rgba(150, 190, 220, 35);
                border-radius: 12px;
            }}
            """
        )
        return panel

    def _build_rul_section(self, parent_layout):
        self.rul_panel = self._create_panel("#172B3D")

        layout = QVBoxLayout(self.rul_panel)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(5)

        heading = QLabel("REMAINING USEFUL LIFE")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet(
            "color: #FFFFFF;"
            "font-size: 12px;"
            "font-weight: 900;"
            "letter-spacing: 0.8px;"
            "background: transparent;"
        )

        self.rul_ring = CircularLifecycleRing()

        self.rul_description = QLabel("Predicted RUL")
        self.rul_description.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rul_description.setStyleSheet(
            "color: #16BDE0;"
            "font-size: 12px;"
            "font-weight: 800;"
            "background: transparent;"
        )

        layout.addWidget(heading)
        layout.addStretch(1)
        layout.addWidget(
            self.rul_ring,
            0,
            Qt.AlignmentFlag.AlignCenter,
        )
        layout.addWidget(self.rul_description)
        layout.addStretch(1)

        parent_layout.addWidget(self.rul_panel, 1)

    def _build_trend_section(self, parent_layout):
        container = QWidget()
        container.setStyleSheet("background: transparent;")

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        heading = QLabel("SENSOR TREND DISTRIBUTION")
        heading.setStyleSheet(
            "color: #FFFFFF;"
            "font-size: 12px;"
            "font-weight: 900;"
            "letter-spacing: 0.8px;"
            "background: transparent;"
        )
        layout.addWidget(heading)

        self.trend_labels = {}
        self.trend_bars = {}
        self.trend_cards = {}

        card_backgrounds = {
            "increasing": "#263329",
            "decreasing": "#263544",
            "stable": "#263B3A",
        }

        for key, config in self.TREND_STYLES.items():
            card = self._create_panel(card_backgrounds[key])
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(12, 9, 12, 9)
            card_layout.setSpacing(7)

            label_row = QHBoxLayout()
            label_row.setContentsMargins(0, 0, 0, 0)

            name_label = QLabel(config["label"].upper())
            name_label.setStyleSheet(
                f"color: {config['color']};"
                "font-size: 12px;"
                "font-weight: 900;"
                "letter-spacing: 0.7px;"
                "background: transparent;"
            )

            count_label = QLabel("-- / 21")
            count_label.setAlignment(Qt.AlignmentFlag.AlignRight)
            count_label.setStyleSheet(
                "color: #FFFFFF;"
                "font-size: 13px;"
                "font-weight: 800;"
                "background: transparent;"
            )

            label_row.addWidget(name_label)
            label_row.addStretch()
            label_row.addWidget(count_label)

            progress = QProgressBar()
            progress.setRange(0, self.MAX_SENSORS)
            progress.setValue(0)
            progress.setTextVisible(False)
            progress.setFixedHeight(11)
            progress.setStyleSheet(
                "QProgressBar {"
                "background-color: rgba(255, 255, 255, 25);"
                "border: none;"
                "border-radius: 5px;"
                "}"
                f"QProgressBar::chunk {{"
                f"background-color: {config['color']};"
                "border: none;"
                "border-radius: 5px;"
                "}"
            )

            card_layout.addLayout(label_row)
            card_layout.addWidget(progress)

            # Equal stretch makes all three cards share the same height.
            layout.addWidget(card, 1)

            self.trend_labels[key] = count_label
            self.trend_bars[key] = progress
            self.trend_cards[key] = card

        parent_layout.addWidget(container, 1)

    def _build_condition_section(self):
        self.condition_panel = self._create_panel("#202D3A")

        layout = QVBoxLayout(self.condition_panel)
        layout.setContentsMargins(14, 11, 14, 11)
        layout.setSpacing(9)

        # Heading and status stay on the same horizontal line.
        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)

        heading = QLabel("ENGINE CONDITION")
        heading.setStyleSheet(
            "color: #FFFFFF;"
            "font-size: 13px;"
            "font-weight: 900;"
            "letter-spacing: 1px;"
            "background: transparent;"
        )

        self.condition_label = QLabel("--")
        self.condition_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.condition_label.setStyleSheet(
            "color: #A9C0D2;"
            "font-size: 18px;"
            "font-weight: 900;"
            "letter-spacing: 0.7px;"
            "background: transparent;"
        )

        self.condition_opacity = QGraphicsOpacityEffect(
            self.condition_label
        )
        self.condition_label.setGraphicsEffect(self.condition_opacity)
        self.condition_opacity.setOpacity(1.0)

        heading_row.addWidget(heading)
        heading_row.addStretch()
        heading_row.addWidget(self.condition_label)

        layout.addLayout(heading_row)

        # Five severity bars are arranged horizontally.
        bars_layout = QHBoxLayout()
        bars_layout.setContentsMargins(0, 0, 0, 0)
        bars_layout.setSpacing(7)

        self.condition_bars = []

        for index in range(5):
            bar = QWidget()
            bar.setMinimumHeight(13)
            bar.setMaximumHeight(13)
            bar.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed,
            )
            bar.setStyleSheet(
                f"background-color: {self.INACTIVE_CONDITION_COLOR};"
                "border: none;"
                "border-radius: 4px;"
            )

            self.condition_bars.append(bar)
            bars_layout.addWidget(bar, 1)

        layout.addLayout(bars_layout)

        # Maintenance recommendation at the end of the condition panel.
        recommendation_row = QHBoxLayout()
        recommendation_row.setContentsMargins(0, 3, 0, 0)
        recommendation_row.setSpacing(8)

        recommendation_heading = QLabel(
            "MAINTENANCE RECOMMENDATION"
        )
        recommendation_heading.setStyleSheet(
            "color: #A9C0D2;"
            "font-size: 10px;"
            "font-weight: 900;"
            "letter-spacing: 0.7px;"
            "background: transparent;"
        )

        self.recommendation_label = QLabel(
            "Awaiting maintenance assessment"
        )
        self.recommendation_label.setWordWrap(True)
        self.recommendation_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.recommendation_label.setStyleSheet(
            "color: #DCE8F1;"
            "font-size: 11px;"
            "font-weight: 600;"
            "background: transparent;"
        )

        self.recommendation_opacity = QGraphicsOpacityEffect(
            self.recommendation_label
        )
        self.recommendation_label.setGraphicsEffect(
            self.recommendation_opacity
        )
        self.recommendation_opacity.setOpacity(1.0)

        recommendation_row.addWidget(recommendation_heading)
        recommendation_row.addStretch()
        recommendation_row.addWidget(self.recommendation_label, 2)

        layout.addLayout(recommendation_row)

        self.main_layout.addWidget(self.condition_panel)

    # ---------------------------------------------------------
    # ANIMATION HELPERS
    # ---------------------------------------------------------

    def _animate_count(self, key, target):
        label = self.trend_labels[key]

        old_animation = self._count_animations.get(key)
        if old_animation is not None:
            old_animation.stop()

        current_text = label.text().split("/")[0].strip()

        try:
            start = int(current_text)
        except ValueError:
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
        animation.setStartValue(bar.value())
        animation.setEndValue(target)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self._bar_animations[key] = animation
        animation.start()

    @staticmethod
    def _interpolate_color(start, end, progress):
        return QColor(
            round(start.red() + (end.red() - start.red()) * progress),
            round(start.green() + (end.green() - start.green()) * progress),
            round(start.blue() + (end.blue() - start.blue()) * progress),
        )

    def _animate_condition_bar(self, index, target_color):
        bar = self.condition_bars[index]

        old_animation = self._condition_animations.get(index)
        if old_animation is not None:
            old_animation.stop()
            start_color = old_animation.currentValue()
            if not isinstance(start_color, QColor):
                start_color = QColor(self.INACTIVE_CONDITION_COLOR)
        else:
            start_color = QColor(self.INACTIVE_CONDITION_COLOR)

        animation = QVariantAnimation(self)
        animation.setDuration(500)
        animation.setStartValue(start_color)
        animation.setEndValue(QColor(target_color))
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        def update_color(value, target=bar):
            color = value
            target.setStyleSheet(
                f"background-color: {color.name()};"
                "border: none;"
                "border-radius: 4px;"
            )

        animation.valueChanged.connect(update_color)
        animation.finished.connect(
            lambda target=bar, color=QColor(target_color): target.setStyleSheet(
                f"background-color: {color.name()};"
                "border: none;"
                "border-radius: 4px;"
            )
        )

        self._condition_animations[index] = animation
        animation.start()

    def _fade_label(self, label, effect, animation_name):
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
    # SENSOR TRENDS
    # ---------------------------------------------------------

    @staticmethod
    def _get_trend_count(health_status, key):
        if not isinstance(health_status, dict):
            return None

        value = health_status.get(key)

        if isinstance(value, bool):
            return None

        if isinstance(value, (int, float)):
            return max(0, min(int(value), EngineCyclePanel.MAX_SENSORS))

        if isinstance(value, (list, tuple, set, dict)):
            return min(len(value), EngineCyclePanel.MAX_SENSORS)

        return None

    def _update_trends(self, health_status):
        counts = {}

        for key, config in self.TREND_STYLES.items():
            counts[key] = self._get_trend_count(
                health_status,
                config["key"],
            )

        # Do not show misleading values if backend data is incomplete.
        if any(value is None for value in counts.values()):
            for key in self.trend_labels:
                self.trend_labels[key].setText("-- / 21")
                self._animate_trend_bar(key, 0)
            return

        for key, count in counts.items():
            self._animate_count(key, count)
            self._animate_trend_bar(key, count)

        # Counts are displayed as returned by the backend.
        # They are not artificially adjusted to total 21.

    # ---------------------------------------------------------
    # ENGINE CONDITION
    # ---------------------------------------------------------

    def _update_condition(self, maintenance_status):
        recommendation = None

        if isinstance(maintenance_status, dict):
            recommendation = maintenance_status.get("recommendation")
            maintenance_status = maintenance_status.get("status")

        status = str(maintenance_status or "Unknown").strip()
        self.maintenance_status = status

        style = self.STATUS_STYLES.get(status)

        if style is None:
            active_segments = 0
            status_color = "#A9C0D2"
            display_status = status.upper()
        else:
            active_segments = style["active_segments"]
            status_color = style["color"]
            display_status = status.upper()

        self.condition_label.setText(display_status)
        self.condition_label.setStyleSheet(
            f"color: {status_color};"
            "font-size: 18px;"
            "font-weight: 900;"
            "letter-spacing: 0.7px;"
            "background: transparent;"
        )

        self._fade_label(
            self.condition_label,
            self.condition_opacity,
            "_condition_fade_animation",
        )

        # Animate all five segments into their new severity states.
        for index, bar in enumerate(self.condition_bars):
            if index < active_segments:
                color = self.CONDITION_COLORS[index]
            else:
                color = self.INACTIVE_CONDITION_COLOR

            self._animate_condition_bar(index, color)

        if recommendation:
            self.recommendation_label.setText(str(recommendation))
        elif status == "Unknown":
            self.recommendation_label.setText(
                "Maintenance assessment unavailable"
            )
        else:
            self.recommendation_label.setText(
                "No recommendation supplied by the maintenance manager"
            )

        self._fade_label(
            self.recommendation_label,
            self.recommendation_opacity,
            "_recommendation_fade_animation",
        )

        return status_color

    # ---------------------------------------------------------
    # PUBLIC UPDATE METHODS
    # ---------------------------------------------------------

    def set_prediction(
        self,
        current_cycle,
        predicted_rul=None,
        health_status=None,
        maintenance_status=None,
    ):
        """Update the panel using individual values or a result dictionary."""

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
            self.rul_description.setText("PREDICTED REMAINING LIFE")
        else:
            self.predicted_rul = None
            self.rul_description.setText("AWAITING PREDICTION")

        self.rul_ring.set_values(
            self.predicted_rul if self.predicted_rul is not None else 0,
            "#16BDE0",
        )

        self._update_condition(maintenance_status)
        self._update_trends(health_status)

    def set_cycles(self, current_cycle, total_cycles):
        """Preserve compatibility with the existing reset/update interface."""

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

            self.rul_description.setText("PREDICTED REMAINING LIFE")

    def reset(self):
        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None

        self.rul_description.setText("AWAITING PREDICTION")
        self.rul_ring.set_values(0, "#16BDE0")

        self.condition_label.setText("--")
        self.condition_label.setStyleSheet(
            "color: #A9C0D2;"
            "font-size: 18px;"
            "font-weight: 900;"
            "background: transparent;"
        )

        self.recommendation_label.setText(
            "Awaiting maintenance assessment"
        )

        for index in range(len(self.condition_bars)):
            self._animate_condition_bar(
                index,
                self.INACTIVE_CONDITION_COLOR,
            )

        for key in self.trend_labels:
            self.trend_labels[key].setText("-- / 21")
            self._animate_trend_bar(key, 0)
