
import math

from PySide6.QtCore import Qt, QTimer, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
)


class CircularLifecycleRing(QWidget):
    """Animated segmented gauge for predicted remaining useful life."""

    MAX_RUL = 125.0
    SEGMENTS = 48

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(132, 132)
        self.setMaximumSize(160, 160)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        self.value = 0.0
        self.target_value = 0.0
        self.accent_color = QColor("#56C9E9")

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

        if abs(difference) < 0.15:
            self.value = self.target_value
            self.timer.stop()
        else:
            self.value += difference * 0.12

        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        center = self.rect().center()
        radius = min(self.width(), self.height()) * 0.39
        inner_radius = radius - 7
        outer_radius = radius + 7

        progress = self.value / self.MAX_RUL
        active_segments = round(progress * self.SEGMENTS)

        inactive_pen = QPen(QColor(75, 102, 125, 85), 5)
        inactive_pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        active_pen = QPen(self.accent_color, 5)
        active_pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        for index in range(self.SEGMENTS):
            angle = math.radians(-90 + index * (360 / self.SEGMENTS))

            start = QPointF(
                center.x() + inner_radius * math.cos(angle),
                center.y() + inner_radius * math.sin(angle),
            )
            end = QPointF(
                center.x() + outer_radius * math.cos(angle),
                center.y() + outer_radius * math.sin(angle),
            )

            painter.setPen(active_pen if index < active_segments else inactive_pen)
            painter.drawLine(start, end)

        painter.setPen(QColor("#FFFFFF"))
        value_font = QFont("Segoe UI", 23, QFont.Weight.Bold)
        painter.setFont(value_font)
        painter.drawText(
            self.rect().adjusted(0, -3, 0, -3),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.value:.1f}",
        )

        label_font = QFont("Segoe UI", 8, QFont.Weight.DemiBold)
        painter.setFont(label_font)
        painter.setPen(QColor("#A9C0D2"))
        painter.drawText(
            self.rect().adjusted(0, 30, 0, 30),
            Qt.AlignmentFlag.AlignCenter,
            "RUL",
        )


class EngineCyclePanel(QWidget):
    """Engine lifecycle, predicted RUL, condition, and sensor-trend summary."""

    STATUS_STYLES = {
        "Normal": {
            "color": "#59D6A5",
            "bars": 4,
        },
        "Caution": {
            "color": "#E4C65A",
            "bars": 3,
        },
        "Warning": {
            "color": "#F0A34A",
            "bars": 3,
        },
        "Severe Warning": {
            "color": "#F07855",
            "bars": 2,
        },
        "Critical": {
            "color": "#F05D67",
            "bars": 1,
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)

        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None

        self.setMinimumHeight(255)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        self._build_ui()
        self._apply_glass_style()

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(16, 13, 16, 13)
        self.main_layout.setSpacing(9)

        # Panel heading
        heading = QLabel("ENGINE LIFECYCLE")
        heading.setStyleSheet(
            "color: #D7E8F5; font-size: 12px; font-weight: 700;"
            "letter-spacing: 1.5px; background: transparent;"
        )
        self.main_layout.addWidget(heading)

        # RUL gauge and explanatory text
        rul_layout = QHBoxLayout()
        rul_layout.setSpacing(12)

        self.rul_ring = CircularLifecycleRing()
        rul_layout.addWidget(self.rul_ring, 0, Qt.AlignmentFlag.AlignVCenter)

        rul_info = QVBoxLayout()
        rul_info.setSpacing(3)

        self.rul_heading = QLabel("PREDICTED RUL")
        self.rul_heading.setStyleSheet(
            "color: #69D9FF; font-size: 13px; font-weight: 700;"
            "letter-spacing: 1px; background: transparent;"
        )

        self.rul_description = QLabel("Remaining Useful Life")
        self.rul_description.setStyleSheet(
            "color: #E4EDF5; font-size: 12px; font-weight: 600;"
            "background: transparent;"
        )

        self.rul_detail = QLabel("Awaiting prediction")
        self.rul_detail.setWordWrap(True)
        self.rul_detail.setStyleSheet(
            "color: #91A9BC; font-size: 10px; background: transparent;"
        )

        rul_info.addWidget(self.rul_heading)
        rul_info.addWidget(self.rul_description)
        rul_info.addWidget(self.rul_detail)
        rul_info.addStretch()

        rul_layout.addLayout(rul_info, 1)
        self.main_layout.addLayout(rul_layout)

        # Engine condition heading and status
        condition_layout = QHBoxLayout()
        condition_layout.setSpacing(6)

        condition_heading = QLabel("ENGINE CONDITION")
        condition_heading.setStyleSheet(
            "color: #D7E8F5; font-size: 11px; font-weight: 700;"
            "letter-spacing: 0.8px; background: transparent;"
        )

        self.condition_label = QLabel("--")
        self.condition_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.condition_label.setStyleSheet(
            "color: #9CAFC0; font-size: 11px; font-weight: 700;"
            "background: transparent;"
        )

        condition_layout.addWidget(condition_heading)
        condition_layout.addStretch()
        condition_layout.addWidget(self.condition_label)
        self.main_layout.addLayout(condition_layout)

        # Four severity bars
        bars_layout = QHBoxLayout()
        bars_layout.setSpacing(5)

        self.condition_bars = []
        for _ in range(4):
            bar = QWidget()
            bar.setFixedHeight(7)
            bar.setStyleSheet(
                "background-color: rgba(91, 119, 143, 85);"
                "border-radius: 3px;"
            )
            self.condition_bars.append(bar)
            bars_layout.addWidget(bar, 1)

        self.main_layout.addLayout(bars_layout)

        # Current cycle
        cycle_layout = QHBoxLayout()
        cycle_layout.setSpacing(5)

        cycle_icon = QLabel("⟳")
        cycle_icon.setStyleSheet(
            "color: #69D9FF; font-size: 15px; background: transparent;"
        )

        cycle_title = QLabel("CURRENT CYCLE")
        cycle_title.setStyleSheet(
            "color: #91A9BC; font-size: 10px; font-weight: 600;"
            "background: transparent;"
        )

        self.cycle_value = QLabel("--")
        self.cycle_value.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.cycle_value.setStyleSheet(
            "color: #E4EDF5; font-size: 12px; font-weight: 700;"
            "background: transparent;"
        )

        cycle_layout.addWidget(cycle_icon)
        cycle_layout.addWidget(cycle_title)
        cycle_layout.addStretch()
        cycle_layout.addWidget(self.cycle_value)
        self.main_layout.addLayout(cycle_layout)

        # Sensor trend icons and counts
        trend_layout = QHBoxLayout()
        trend_layout.setSpacing(15)

        self.increasing_label = self._create_trend_label(
            "↑", "#F0A34A", "Increasing sensors"
        )
        self.decreasing_label = self._create_trend_label(
            "↓", "#55C99A", "Decreasing sensors"
        )
        self.stable_label = self._create_trend_label(
            "—", "#9CAFC0", "Stable sensors"
        )

        trend_layout.addWidget(self.increasing_label)
        trend_layout.addWidget(self.decreasing_label)
        trend_layout.addWidget(self.stable_label)
        trend_layout.addStretch()

        self.main_layout.addLayout(trend_layout)

    @staticmethod
    def _create_trend_label(symbol, color, tooltip):
        label = QLabel(f"{symbol}  --")
        label.setToolTip(tooltip)
        label.setStyleSheet(
            f"color: {color}; font-size: 12px; font-weight: 700;"
            "background: transparent;"
        )
        return label

    def _apply_glass_style(self):
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet("background: transparent;")

    @staticmethod
    def _get_trend_count(health_status, key):
        if not isinstance(health_status, dict):
            return "--"

        values = health_status.get(key)

        if values is None:
            return "--"

        if isinstance(values, bool):
            return int(values)

        if isinstance(values, (int, float)):
            return int(values)

        if isinstance(values, (list, tuple, set, dict)):
            return len(values)

        return "--"

    def set_prediction(
        self,
        current_cycle,
        predicted_rul=None,
        health_status=None,
        maintenance_status=None,
    ):
        # Also accept the complete prediction result dictionary.
        if isinstance(current_cycle, dict):
            result = current_cycle
            current_cycle = result.get("cycle")
            predicted_rul = result.get("predicted_rul")
            health_status = result.get("health_status")
            maintenance_status = result.get("maintenance_status")

        self.current_cycle = current_cycle
        self.predicted_rul = predicted_rul
        self.maintenance_status = maintenance_status

        self.cycle_value.setText(
            str(current_cycle) if current_cycle is not None else "--"
        )

        if predicted_rul is not None:
            predicted_rul = max(0.0, min(float(predicted_rul), 125.0))
            self.predicted_rul = predicted_rul
            self.rul_description.setText(
                f"{predicted_rul:.1f} cycles remaining"
            )
            self.rul_detail.setText(
                "Estimated remaining engine life based on current "
                "operating conditions."
            )
        else:
            self.rul_description.setText("Remaining Useful Life")
            self.rul_detail.setText("Awaiting prediction")

        status = maintenance_status or "Unknown"
        style = self.STATUS_STYLES.get(
            status,
            {"color": "#9CAFC0", "bars": 0},
        )

        self.condition_label.setText(status)
        self.condition_label.setStyleSheet(
            f"color: {style['color']}; font-size: 11px;"
            "font-weight: 700; background: transparent;"
        )

        for index, bar in enumerate(self.condition_bars):
            if index < style["bars"]:
                bar.setStyleSheet(
                    f"background-color: {style['color']};"
                    "border-radius: 3px;"
                )
            else:
                bar.setStyleSheet(
                    "background-color: rgba(91, 119, 143, 85);"
                    "border-radius: 3px;"
                )

        self.rul_ring.set_values(
            predicted_rul if predicted_rul is not None else 0,
            style["color"],
        )

        increasing = self._get_trend_count(
            health_status, "increasing_sensors"
        )
        decreasing = self._get_trend_count(
            health_status, "decreasing_sensors"
        )
        stable = self._get_trend_count(
            health_status, "stable_sensors"
        )

        self.increasing_label.setText(f"↑  {increasing}")
        self.decreasing_label.setText(f"↓  {decreasing}")
        self.stable_label.setText(f"—  {stable}")

    def set_cycles(self, current_cycle, total_cycles):
        """Preserve compatibility with the existing reset/update call."""
        if current_cycle is None and total_cycles is None:
            self.reset()
            return

        self.current_cycle = current_cycle
        self.cycle_value.setText(
            str(current_cycle) if current_cycle is not None else "--"
        )

        if current_cycle is not None and total_cycles is not None:
            remaining = max(0.0, float(total_cycles) - float(current_cycle))
            self.predicted_rul = remaining
            self.rul_description.setText(f"{remaining:.1f} cycles remaining")
            self.rul_ring.set_values(remaining)

    def reset(self):
        self.current_cycle = None
        self.predicted_rul = None
        self.maintenance_status = None

        self.cycle_value.setText("--")
        self.rul_description.setText("Remaining Useful Life")
        self.rul_detail.setText("Awaiting prediction")
        self.condition_label.setText("--")
        self.condition_label.setStyleSheet(
            "color: #9CAFC0; font-size: 11px; font-weight: 700;"
            "background: transparent;"
        )

        for bar in self.condition_bars:
            bar.setStyleSheet(
                "background-color: rgba(91, 119, 143, 85);"
                "border-radius: 3px;"
            )

        self.increasing_label.setText("↑  --")
        self.decreasing_label.setText("↓  --")
        self.stable_label.setText("—  --")
        self.rul_ring.set_values(0, "#56C9E9")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        panel_rect = self.rect().adjusted(1, 1, -1, -1)

        painter.setPen(QPen(QColor(130, 170, 200, 35), 1))
        painter.setBrush(QColor(16, 30, 45, 205))
        painter.drawRoundedRect(panel_rect, 14, 14)
