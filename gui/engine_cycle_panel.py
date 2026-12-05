from PySide6.QtCore import Qt, QTimer, QRectF
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QFont
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSizePolicy
)


class EngineCyclePanel(QWidget):
    """Responsive side-by-side lifecycle indicators driven by backend data."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(190)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 7, 9, 8)
        layout.setSpacing(4)

        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)
        heading_row.setSpacing(7)
        heading_row.addStretch(1)

        heading_icon = QLabel("◈")
        heading_icon.setFixedWidth(23)
        heading_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading_icon.setStyleSheet("""
            color: #69D9FF;
            font-size: 20px;
            font-weight: 700;
            background: transparent;
        """)

        heading = QLabel("ENGINE LIFECYCLE")
        heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: 800;
            letter-spacing: 0.8px;
            background: transparent;
        """)

        heading_row.addWidget(heading_icon)
        heading_row.addWidget(heading)
        heading_row.addStretch(1)
        layout.addLayout(heading_row)

        rings_layout = QHBoxLayout()
        rings_layout.setContentsMargins(0, 0, 0, 0)
        rings_layout.setSpacing(4)

        self.cycle_ring = CircularLifecycleRing(
            "ENGINE CYCLE", "Current / Estimated", QColor(65, 205, 255)
        )
        self.rul_ring = CircularLifecycleRing(
            "PREDICTED RUL", "Remaining cycles", QColor(105, 230, 180)
        )

        rings_layout.addWidget(self.cycle_ring, 1)
        rings_layout.addWidget(self.rul_ring, 1)
        layout.addLayout(rings_layout, 1)

    def set_prediction(self, current_cycle, predicted_rul):
        if current_cycle is None or predicted_rul is None:
            self.set_cycles(None, None)
            return

        current_cycle = float(current_cycle)
        predicted_rul = max(0.0, float(predicted_rul))
        total_cycles = current_cycle + predicted_rul

        self.set_cycles(current_cycle, total_cycles)
        self.rul_ring.set_values(
            predicted_rul,
            total_cycles,
            f"{predicted_rul:.1f}",
            f"of {total_cycles:.1f} cycles"
        )

    def set_cycles(self, current_cycle, total_cycles):
        if current_cycle is None or total_cycles is None:
            self.cycle_ring.set_values(None, None, "--", "cycles")
            self.rul_ring.set_values(None, None, "--", "cycles")
            return

        current_cycle = float(current_cycle)
        total_cycles = float(total_cycles)

        if current_cycle < 0 or total_cycles <= 0 or current_cycle > total_cycles:
            raise ValueError("Invalid engine lifecycle values.")

        remaining = max(0.0, total_cycles - current_cycle)

        self.cycle_ring.set_values(
            current_cycle,
            total_cycles,
            f"{current_cycle:.0f}",
            f"of {total_cycles:.1f} cycles"
        )
        self.rul_ring.set_values(
            remaining,
            total_cycles,
            f"{remaining:.1f}",
            f"of {total_cycles:.1f} cycles"
        )

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -1, -1)
        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0, QColor(210, 240, 255, 42))
        gradient.setColorAt(0.35, QColor(65, 125, 175, 30))
        gradient.setColorAt(1, QColor(5, 20, 45, 105))

        painter.setBrush(gradient)
        painter.setPen(QPen(QColor(210, 240, 255, 100), 1.1))
        painter.drawRoundedRect(rect, 18, 18)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 25), 1))
        painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 16, 16)
        painter.end()


class CircularLifecycleRing(QWidget):
    def __init__(self, title, subtitle, accent, parent=None):
        super().__init__(parent)

        self.setMinimumSize(0, 0)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.title = title
        self.subtitle = subtitle
        self.accent = accent
        self.target_progress = 0.0
        self.display_progress = 0.0
        self.value_text = "--"
        self.detail_text = "cycles"
        self.rotation = 0
        self.has_value = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._animate)
        self.timer.start(30)

    def set_values(self, value, total, value_text, detail_text):
        self.value_text = value_text
        self.detail_text = detail_text
        self.has_value = (
            value is not None and total is not None and float(total) > 0
        )

        self.target_progress = (
            max(0.0, min(float(value) / float(total), 1.0))
            if self.has_value else 0.0
        )

        if not self.has_value:
            self.display_progress = 0.0

        self.update()

    def _animate(self):
        difference = self.target_progress - self.display_progress

        if abs(difference) > 0.001:
            self.display_progress += difference * 0.12
        else:
            self.display_progress = self.target_progress

        self.rotation = (self.rotation + 2) % 360
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        available_side = min(self.width(), self.height())
        diameter = max(0.0, available_side * 0.88)

        if diameter < 40:
            painter.end()
            return

        ring = QRectF(
            (self.width() - diameter) / 2.0,
            (self.height() - diameter) / 2.0,
            diameter,
            diameter
        )

        ring_width = max(4.0, min(10.0, diameter * 0.047))
        inset = ring_width * 0.75
        inner = ring.adjusted(inset, inset, -inset, -inset)
        center_y = ring.center().y()

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(210, 235, 255, 38), ring_width))
        painter.drawEllipse(
            ring.adjusted(
                ring_width / 2,
                ring_width / 2,
                -ring_width / 2,
                -ring_width / 2
            )
        )

        painter.setPen(
            QPen(QColor(155, 195, 225, 55), max(2.0, ring_width * 0.35))
        )
        painter.drawEllipse(inner)

        if self.has_value:
            progress_pen = QPen(self.accent, ring_width)
            progress_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(progress_pen)
            painter.drawArc(
                ring.adjusted(
                    ring_width / 2,
                    ring_width / 2,
                    -ring_width / 2,
                    -ring_width / 2
                ),
                90 * 16,
                -int(self.display_progress * 360 * 16)
            )

        shimmer = QColor(self.accent)
        shimmer.setAlpha(220)
        shimmer_pen = QPen(shimmer, max(1.5, ring_width * 0.28))
        shimmer_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(shimmer_pen)
        painter.drawArc(ring, -self.rotation * 16, 32 * 16)

        scale = diameter / 170.0
        title_size = max(7, min(11, round(9 * scale)))
        value_size = max(12, min(20, round(17 * scale)))
        detail_size = max(6, min(9, round(8 * scale)))
        percent_size = max(7, min(10, round(9 * scale)))

        painter.setPen(QColor(190, 220, 240))
        painter.setFont(QFont("Segoe UI", title_size, QFont.Weight.DemiBold))
        painter.drawText(
            QRectF(
                ring.left() + 5,
                center_y - 49 * scale,
                diameter - 10,
                17 * scale
            ),
            Qt.AlignmentFlag.AlignCenter,
            self.title
        )

        painter.setPen(QColor(255, 255, 255))
        painter.setFont(QFont("Segoe UI", value_size, QFont.Weight.Bold))
        painter.drawText(
            QRectF(
                ring.left() + 5,
                center_y - 23 * scale,
                diameter - 10,
                30 * scale
            ),
            Qt.AlignmentFlag.AlignCenter,
            self.value_text
        )

        painter.setPen(QColor(190, 215, 235, 220))
        painter.setFont(QFont("Segoe UI", detail_size))
        painter.drawText(
            QRectF(
                ring.left() + 5,
                center_y + 9 * scale,
                diameter - 10,
                18 * scale
            ),
            Qt.AlignmentFlag.AlignCenter,
            self.detail_text
        )

        painter.setPen(QColor(self.accent))
        painter.setFont(
            QFont("Segoe UI", percent_size, QFont.Weight.DemiBold)
        )

        progress_text = (
            f"{self.display_progress * 100:.1f}%"
            if self.has_value else "--"
        )

        painter.drawText(
            QRectF(
                ring.left() + 5,
                center_y + 31 * scale,
                diameter - 10,
                18 * scale
            ),
            Qt.AlignmentFlag.AlignCenter,
            progress_text
        )

        painter.end()
