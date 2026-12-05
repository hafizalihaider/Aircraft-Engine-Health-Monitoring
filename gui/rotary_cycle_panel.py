
import math

from PySide6.QtCore import Qt, QRectF, Signal, QTimer
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QFont,
    QLinearGradient
)
from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel


class RotaryCyclePanel(QWidget):
    cycle_changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1

        self._dragging = False
        self._pending_cycle = None

        self._keyboard_timer = QTimer(self)
        self._keyboard_timer.setSingleShot(True)
        self._keyboard_timer.setInterval(150)
        self._keyboard_timer.timeout.connect(self._emit_pending_cycle)

        self.setMinimumHeight(245)
        self.setMinimumWidth(230)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(2)

        self.heading = QLabel("ENGINE CYCLE SELECTOR")
        self.heading.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.heading.setStyleSheet("""
            color: #DCEAF7;
            font-size: 11px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
        """)

        self.value_label = QLabel("—")
        self.value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_label.setStyleSheet("""
            color: #8BD5FF;
            font-size: 30px;
            font-weight: 700;
            background: transparent;
        """)

        self.caption_label = QLabel("SELECTED CYCLE")
        self.caption_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.caption_label.setStyleSheet("""
            color: #AFC3D8;
            font-size: 9px;
            font-weight: 600;
            letter-spacing: 1px;
            background: transparent;
        """)

        self.range_label = QLabel("MIN: 1     MAX: 1")
        self.range_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.range_label.setStyleSheet("""
            color: #91A9BF;
            font-size: 9px;
            background: transparent;
        """)

        layout.addWidget(self.heading)
        layout.addStretch(1)
        layout.addWidget(self.value_label)
        layout.addWidget(self.caption_label)
        layout.addStretch(1)
        layout.addWidget(self.range_label)

        self._update_labels()

    def set_range(self, minimum, maximum, current=None):
        if (
            isinstance(minimum, bool)
            or isinstance(maximum, bool)
            or not isinstance(minimum, int)
            or not isinstance(maximum, int)
        ):
            raise TypeError("Cycle limits must be integers.")

        if minimum <= 0 or maximum < minimum:
            raise ValueError("Invalid cycle range.")

        self.minimum_cycle = minimum
        self.maximum_cycle = maximum

        if current is None:
            current = self.current_cycle

        self.set_cycle(current, emit=False)

        self.range_label.setText(
            f"MIN: {self.minimum_cycle}     "
            f"MAX: {self.maximum_cycle}"
        )

        self.update()

    def set_cycle(self, cycle, emit=False):
        if isinstance(cycle, bool) or not isinstance(cycle, int):
            raise TypeError("Selected cycle must be an integer.")

        cycle = max(
            self.minimum_cycle,
            min(self.maximum_cycle, cycle)
        )

        changed = cycle != self.current_cycle
        self.current_cycle = cycle

        self._update_labels()
        self.update()

        if emit and changed:
            self.cycle_changed.emit(cycle)

    def reset(self):
        self._keyboard_timer.stop()
        self._pending_cycle = None
        self._dragging = False

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1

        self._update_labels()
        self.range_label.setText("MIN: 1     MAX: 1")
        self.update()

    def _update_labels(self):
        self.value_label.setText(str(self.current_cycle))

    def _emit_pending_cycle(self):
        if self._pending_cycle is not None:
            cycle = self._pending_cycle
            self._pending_cycle = None
            self.cycle_changed.emit(cycle)

    def _cycle_from_position(self, position):
        rect = self.rect()

        center_x = rect.center().x()
        center_y = rect.center().y() + 7

        dx = position.x() - center_x
        dy = center_y - position.y()

        angle = math.degrees(math.atan2(dy, dx))

        # The dial covers the upper 270-degree arc.
        if angle < -45:
            angle += 360

        angle = max(-45, min(225, angle))

        fraction = (225 - angle) / 270

        cycle_range = self.maximum_cycle - self.minimum_cycle

        return round(
            self.minimum_cycle + fraction * cycle_range
        )

    def _set_from_position(self, position):
        if self.maximum_cycle <= self.minimum_cycle:
            return

        cycle = self._cycle_from_position(position)
        self.set_cycle(cycle, emit=False)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.setFocus()
            self._set_from_position(event.position())
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._set_from_position(event.position())
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._dragging
        ):
            self._dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)

            self.cycle_changed.emit(self.current_cycle)

            event.accept()
            return

        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if self.maximum_cycle <= self.minimum_cycle:
            super().keyPressEvent(event)
            return

        cycle = self.current_cycle

        if event.key() in (
            Qt.Key.Key_Right,
            Qt.Key.Key_Up
        ):
            cycle += 1

        elif event.key() in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Down
        ):
            cycle -= 1

        elif event.key() == Qt.Key.Key_Home:
            cycle = self.minimum_cycle

        elif event.key() == Qt.Key.Key_End:
            cycle = self.maximum_cycle

        else:
            super().keyPressEvent(event)
            return

        self.set_cycle(cycle, emit=False)

        self._pending_cycle = self.current_cycle
        self._keyboard_timer.start()

        event.accept()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = self.rect().adjusted(1, 1, -1, -1)

        background = QLinearGradient(
            rect.topLeft(),
            rect.bottomRight()
        )
        background.setColorAt(0, QColor("#20364A"))
        background.setColorAt(1, QColor("#142536"))

        painter.setPen(QPen(QColor(115, 165, 200, 55), 1))
        painter.setBrush(background)
        painter.drawRoundedRect(rect, 13, 13)

        center_x = rect.center().x()
        center_y = rect.center().y() + 7

        radius = min(rect.width() * 0.36, rect.height() * 0.32)
        radius = max(35, radius)

        arc_rect = QRectF(
            center_x - radius,
            center_y - radius,
            radius * 2,
            radius * 2
        )

        # Background track.
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(
                QColor("#40576B"),
                8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap
            )
        )
        painter.drawArc(arc_rect, 225 * 16, -270 * 16)

        # Progress track.
        if self.maximum_cycle > self.minimum_cycle:
            fraction = (
                self.current_cycle - self.minimum_cycle
            ) / (
                self.maximum_cycle - self.minimum_cycle
            )
        else:
            fraction = 0

        progress_gradient = QLinearGradient(
            arc_rect.topLeft(),
            arc_rect.bottomRight()
        )
        progress_gradient.setColorAt(0, QColor("#45A8E8"))
        progress_gradient.setColorAt(1, QColor("#8BD5FF"))

        painter.setPen(
            QPen(
                progress_gradient,
                8,
                Qt.PenStyle.SolidLine,
                Qt.PenCapStyle.RoundCap
            )
        )
        painter.drawArc(
            arc_rect,
            225 * 16,
            int(-270 * 16 * fraction)
        )

        # Selected-cycle indicator.
        angle = math.radians(225 - 270 * fraction)

        knob_x = center_x + radius * math.cos(angle)
        knob_y = center_y - radius * math.sin(angle)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#8BD5FF"))
        painter.drawEllipse(
            int(knob_x - 6),
            int(knob_y - 6),
            12,
            12
        )

        painter.setBrush(QColor("#E8F6FF"))
        painter.drawEllipse(
            int(knob_x - 2.5),
            int(knob_y - 2.5),
            5,
            5
        )

        # Range labels.
        painter.setPen(QColor("#AFC3D8"))
        painter.setFont(QFont("Arial", 8))

        painter.drawText(
            int(center_x - radius - 13),
            int(center_y + radius * 0.48),
            str(self.minimum_cycle)
        )

        painter.drawText(
            int(center_x + radius - 10),
            int(center_y + radius * 0.48),
            str(self.maximum_cycle)
        )

        painter.end()
