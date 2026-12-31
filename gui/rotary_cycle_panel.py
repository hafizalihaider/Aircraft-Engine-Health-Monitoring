
import math

from PySide6.QtCore import (
    Qt,
    QRectF,
    QPointF,
    Signal,
    QTimer,
    QVariantAnimation,
    QEasingCurve,
)
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QFont,
    QLinearGradient,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
)

from gui.custom_icons import svg_icon
from gui.glass_effect import GlassPanel


class RotaryCyclePanel(GlassPanel):
    cycle_changed = Signal(int)
    apply_requested = Signal(int)
    cancel_requested = Signal()

    START_ANGLE = 225.0
    SWEEP_ANGLE = 270.0

    def __init__(self, parent=None):
        super().__init__(parent)

        self._has_dataset = False
        self._resetting = False

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1

        self._display_fraction = 0.0
        self._display_cycle = 1.0
        self._display_total = 0.0
        self._display_minimum = 1.0
        self._display_maximum = 1.0

        self._dragging = False
        self._pending_cycle = None
        self._last_emitted_cycle = 1

        self.setMinimumSize(310, 205)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setMouseTracking(True)

        # HEADER
        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(14, 8, 14, 4)
        outer_layout.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(8)

        heading_icon = QLabel()
        heading_icon.setFixedSize(27, 27)
        heading_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        heading_icon.setPixmap(
            svg_icon(
                "intelligence",
                "#69D9FF",
                25
            ).pixmap(25, 25)
        )
        heading_icon.setStyleSheet("background: transparent;")

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(2)

        heading = QLabel("ENGINE CYCLE SELECTOR")
        heading.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 14px;
                font-weight: 800;
                letter-spacing: 0.8px;
                background: transparent;
            }
        """)

        subtitle = QLabel("ROTARY CYCLE SELECTION")
        subtitle.setStyleSheet("""
            QLabel {
                color: rgba(155, 205, 235, 190);
                font-size: 8px;
                font-weight: 700;
                letter-spacing: 1px;
                background: transparent;
            }
        """)

        heading_layout.addWidget(heading)
        heading_layout.addWidget(subtitle)

        header.addWidget(heading_icon)
        header.addLayout(heading_layout, 1)

        # APPLY / CANCEL CONTROLS
        self.apply_button = QPushButton("Apply")
        self.cancel_button = QPushButton("Cancel")

        self.apply_button.setFixedSize(58, 25)
        self.cancel_button.setFixedSize(58, 25)

        self.apply_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.cancel_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.apply_button.setStyleSheet("""
            QPushButton {
                color: #69D9FF;
                background-color: rgba(12, 38, 62, 105);
                border: 1px solid rgba(105, 217, 255, 170);
                border-radius: 7px;
                font-size: 9px;
                font-weight: 800;
                padding: 3px;
            }

            QPushButton:hover {
                color: #FFFFFF;
                background-color: rgba(35, 85, 115, 190);
                border: 1px solid #69D9FF;
            }

            QPushButton:pressed {
                background-color: rgba(20, 60, 88, 210);
                border: 1px solid #69D9FF;
            }

            QPushButton:disabled {
                color: rgba(170, 190, 205, 120);
                background-color: rgba(12, 25, 40, 65);
                border: 1px solid rgba(130, 155, 175, 65);
            }
        """)

        self.cancel_button.setStyleSheet("""
            QPushButton {
                color: #DCEAF5;
                background-color: rgba(12, 38, 62, 105);
                border: 1px solid rgba(160, 190, 210, 90);
                border-radius: 7px;
                font-size: 9px;
                font-weight: 800;
                padding: 3px;
            }

            QPushButton:hover {
                color: #FFFFFF;
                background-color: rgba(70, 100, 125, 150);
                border: 1px solid rgba(190, 220, 240, 160);
            }

            QPushButton:pressed {
                background-color: rgba(35, 60, 80, 190);
            }

            QPushButton:disabled {
                color: rgba(170, 190, 205, 120);
                background-color: rgba(12, 25, 40, 65);
                border: 1px solid rgba(130, 155, 175, 65);
            }
        """)

        self.apply_button.setEnabled(False)
        self.cancel_button.setEnabled(False)

        self.apply_button.clicked.connect(
            self._on_apply_clicked
        )

        self.cancel_button.clicked.connect(
            self._on_cancel_clicked
        )

        header.addWidget(self.apply_button)
        header.addWidget(self.cancel_button)

        outer_layout.addLayout(header)
        outer_layout.addStretch(1)

        # SIGNAL THROTTLING
        self._emit_timer = QTimer(self)
        self._emit_timer.setSingleShot(True)
        self._emit_timer.setInterval(25)
        self._emit_timer.timeout.connect(self._emit_pending_cycle)

        # ANIMATIONS
        self._fraction_animation = QVariantAnimation(self)
        self._fraction_animation.setDuration(280)
        self._fraction_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._fraction_animation.valueChanged.connect(
            self._on_fraction_animation
        )

        self._number_animation = QVariantAnimation(self)
        self._number_animation.setDuration(280)
        self._number_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._number_animation.valueChanged.connect(
            self._on_number_animation
        )

        self._total_animation = QVariantAnimation(self)
        self._total_animation.setDuration(450)
        self._total_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._total_animation.valueChanged.connect(
            self._on_total_animation
        )

        self._minimum_animation = QVariantAnimation(self)
        self._minimum_animation.setDuration(450)
        self._minimum_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._minimum_animation.valueChanged.connect(
            self._on_minimum_animation
        )
        self._minimum_animation.finished.connect(
            self._finish_reset_animation
        )

        self._maximum_animation = QVariantAnimation(self)
        self._maximum_animation.setDuration(450)
        self._maximum_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._maximum_animation.valueChanged.connect(
            self._on_maximum_animation
        )

    # ==============================================================
    # APPLY / CANCEL CONTROLS
    # ==============================================================

    def _on_apply_clicked(self):
        if not self._has_dataset:
            return

        self.apply_requested.emit(
            int(self.current_cycle)
        )

    def _on_cancel_clicked(self):
        if not self._has_dataset:
            return

        self.cancel_requested.emit()

    def set_action_buttons_enabled(
        self,
        apply_enabled,
        cancel_enabled,
    ):
        self.apply_button.setEnabled(
            bool(apply_enabled)
        )

        self.cancel_button.setEnabled(
            bool(cancel_enabled)
        )
    # ==============================================================
    # PUBLIC API
    # ==============================================================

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

        if current is None:
            current = minimum

        if isinstance(current, bool) or not isinstance(current, int):
            raise TypeError("Selected cycle must be an integer.")

        # A newly loaded dataset cancels any in-progress reset animation.
        self._resetting = False
        self._emit_timer.stop()
        self._pending_cycle = None
        self._dragging = False
        for animation in (
            self._fraction_animation,
            self._number_animation,
            self._total_animation,
            self._minimum_animation,
            self._maximum_animation,
        ):
            animation.stop()

        self._has_dataset = True
        self.minimum_cycle = minimum
        self.maximum_cycle = maximum

        self._total_animation.setDuration(450)
        self._total_animation.setStartValue(self._display_total)
        self._total_animation.setEndValue(float(maximum))
        self._total_animation.start()

        self._minimum_animation.setDuration(450)
        self._minimum_animation.setStartValue(self._display_minimum)
        self._minimum_animation.setEndValue(float(minimum))
        self._minimum_animation.start()

        self._maximum_animation.setDuration(450)
        self._maximum_animation.setStartValue(self._display_maximum)
        self._maximum_animation.setEndValue(float(maximum))
        self._maximum_animation.start()

        self.current_cycle = max(minimum, min(maximum, current))
        target_fraction = self._cycle_fraction(self.current_cycle)

        self._fraction_animation.setDuration(450)
        self._fraction_animation.setStartValue(self._display_fraction)
        self._fraction_animation.setEndValue(target_fraction)
        self._fraction_animation.start()

        self._number_animation.setDuration(450)
        self._number_animation.setStartValue(self._display_cycle)
        self._number_animation.setEndValue(float(self.current_cycle))
        self._number_animation.start()

        self._last_emitted_cycle = self.current_cycle
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()

    def set_cycle(self, cycle, emit=False, animate=True):
        if not self._has_dataset:
            return

        if isinstance(cycle, bool) or not isinstance(cycle, int):
            raise TypeError("Selected cycle must be an integer.")

        cycle = max(
            self.minimum_cycle,
            min(self.maximum_cycle, cycle)
        )

        # Discard any delayed interaction from the previous selection.
        self._emit_timer.stop()
        self._pending_cycle = None
        self._dragging = False

        changed = cycle != self.current_cycle
        self.current_cycle = cycle

        target_fraction = self._cycle_fraction(cycle)

        self._fraction_animation.stop()
        self._number_animation.stop()
        self._fraction_animation.setDuration(280)
        self._number_animation.setDuration(280)

        if animate and changed and not self._dragging:
            self._fraction_animation.setStartValue(
                self._display_fraction
            )
            self._fraction_animation.setEndValue(target_fraction)
            self._fraction_animation.start()

            self._number_animation.setStartValue(
                self._display_cycle
            )
            self._number_animation.setEndValue(float(cycle))
            self._number_animation.start()
        else:
            self._display_fraction = target_fraction
            self._display_cycle = float(cycle)
            self.update()

        if emit and changed:
            self.cycle_changed.emit(cycle)
            self._last_emitted_cycle = cycle

    def reset(self):
        """Animate the selector back to its empty, default state."""

        self._emit_timer.stop()
        self._pending_cycle = None
        self._dragging = False
        self.setCursor(Qt.CursorShape.ArrowCursor)

        if not self._has_dataset and not self._resetting:
            self.minimum_cycle = 1
            self.maximum_cycle = 1
            self.current_cycle = 1
            self._display_fraction = 0.0
            self._display_cycle = 1.0
            self._display_total = 0.0
            self._display_minimum = 1.0
            self._display_maximum = 1.0
            self._last_emitted_cycle = 1
            self.update()
            return

        # Stop any selection/loading animation but retain its current visual
        # values. Those values become the starting points of the reverse.
        for animation in (
            self._fraction_animation,
            self._number_animation,
            self._total_animation,
            self._minimum_animation,
            self._maximum_animation,
        ):
            animation.stop()

        self._resetting = True
        self._has_dataset = False

        # Keep the old logical limits until the visual transition finishes.
        # The displayed labels use animated values, not these logical limits.
        self.current_cycle = 1
        self._last_emitted_cycle = 1

        duration = 420
        for animation in (
            self._fraction_animation,
            self._number_animation,
            self._total_animation,
            self._minimum_animation,
            self._maximum_animation,
        ):
            animation.setDuration(duration)

        self._fraction_animation.setStartValue(self._display_fraction)
        self._fraction_animation.setEndValue(0.0)
        self._fraction_animation.start()

        self._number_animation.setStartValue(self._display_cycle)
        self._number_animation.setEndValue(1.0)
        self._number_animation.start()

        self._total_animation.setStartValue(self._display_total)
        self._total_animation.setEndValue(0.0)
        self._total_animation.start()

        self._minimum_animation.setStartValue(self._display_minimum)
        self._minimum_animation.setEndValue(1.0)
        self._minimum_animation.start()

        self._maximum_animation.setStartValue(self._display_maximum)
        self._maximum_animation.setEndValue(1.0)
        self._maximum_animation.start()

        self.update()

    # ==============================================================
    # ANIMATIONS
    # ==============================================================

    def _cycle_fraction(self, cycle):
        cycle_range = (
            self.maximum_cycle - self.minimum_cycle
        )

        if cycle_range <= 0:
            return 0.0

        return (
            cycle - self.minimum_cycle
        ) / cycle_range

    def _on_fraction_animation(self, value):
        self._display_fraction = float(value)
        self.update()

    def _on_number_animation(self, value):
        self._display_cycle = float(value)
        self.update()

    def _on_total_animation(self, value):
        self._display_total = float(value)
        self.update()

    def _on_minimum_animation(self, value):
        self._display_minimum = float(value)
        self.update()

    def _on_maximum_animation(self, value):
        self._display_maximum = float(value)
        self.update()

    def _finish_reset_animation(self):
        if not self._resetting:
            return

        # The minimum animation is the reset completion signal. Snap every
        # animated value to its exact baseline before hiding the readouts.
        self._display_fraction = 0.0
        self._display_cycle = 1.0
        self._display_total = 0.0
        self._display_minimum = 1.0
        self._display_maximum = 1.0

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1
        self._resetting = False
        self.update()

    def _animate_drag_number(self, target):
        self._number_animation.stop()
        self._number_animation.setDuration(110)
        self._number_animation.setStartValue(self._display_cycle)
        self._number_animation.setEndValue(float(target))
        self._number_animation.start()

    # ==============================================================
    # SIGNAL MANAGEMENT
    # ==============================================================

    def _queue_cycle_signal(self):
        if not self._has_dataset:
            return

        self._pending_cycle = self.current_cycle

        if not self._emit_timer.isActive():
            self._emit_timer.start()

    def _emit_pending_cycle(self):
        if self._pending_cycle is None or not self._has_dataset:
            self._pending_cycle = None
            return

        cycle = self._pending_cycle
        self._pending_cycle = None

        if cycle != self._last_emitted_cycle:
            self.cycle_changed.emit(cycle)
            self._last_emitted_cycle = cycle

    def _flush_cycle_signal(self):
        if not self._has_dataset:
            return

        self._emit_timer.stop()
        self._pending_cycle = self.current_cycle
        self._emit_pending_cycle()

    # ==============================================================
    # RESPONSIVE GEOMETRY
    # ==============================================================

    def _layout_geometry(self):
        rect = QRectF(self.rect())

        width = rect.width()
        height = rect.height()

        heading_height = 43.0
        bottom_margin = 21.0

        content_top = rect.top() + heading_height
        content_bottom = rect.bottom() - bottom_margin

        content_height = max(
            1.0,
            content_bottom - content_top
        )

        dial_area_width = width * 0.48

        dial_center_x = (
            rect.left() + dial_area_width * 0.48
        )

        dial_center_y = (
            content_top + content_height * 0.49
        )

        dial_radius = min(
            dial_area_width * 0.34,
            content_height * 0.36
        )

        dial_radius = max(1.0, dial_radius)

        right_left = rect.left() + dial_area_width

        right_rect = QRectF(
            right_left + 5,
            content_top + 4,
            max(1.0, rect.right() - right_left - 12),
            max(1.0, content_height - 8)
        )

        return (
            dial_center_x,
            dial_center_y,
            dial_radius,
            right_rect
        )

    # ==============================================================
    # POSITION MAPPING
    # ==============================================================

    def _pointer_angle(self, position):
        center_x, center_y, _, _ = self._layout_geometry()

        dx = position.x() - center_x
        dy = center_y - position.y()

        angle = math.degrees(math.atan2(dy, dx))

        if angle < -45.0:
            angle += 360.0

        return angle

    def _fraction_from_position(self, position):
        angle = self._pointer_angle(position)

        if angle > 225.0:
            angle = 225.0 if angle <= 270.0 else -45.0

        angle = max(-45.0, min(225.0, angle))

        fraction = (
            self.START_ANGLE - angle
        ) / self.SWEEP_ANGLE

        return max(0.0, min(1.0, fraction))

    def _cycle_from_fraction(self, fraction):
        cycle_range = (
            self.maximum_cycle - self.minimum_cycle
        )

        return round(
            self.minimum_cycle + fraction * cycle_range
        )

    def _is_near_dial(self, position):
        if not self._has_dataset:
            return False

        center_x, center_y, radius, _ = self._layout_geometry()

        dx = position.x() - center_x
        dy = position.y() - center_y

        distance = math.hypot(dx, dy)
        angle = self._pointer_angle(position)

        return (
            radius - 34 <= distance <= radius + 34
            and -45.0 <= angle <= 225.0
        )

    def _set_from_position(self, position):
        if (
            not self._has_dataset
            or self.maximum_cycle <= self.minimum_cycle
        ):
            return

        fraction = self._fraction_from_position(position)

        self._fraction_animation.stop()
        self._display_fraction = fraction

        new_cycle = self._cycle_from_fraction(fraction)
        changed = new_cycle != self.current_cycle

        self.current_cycle = new_cycle

        if changed:
            self._animate_drag_number(new_cycle)
            self._queue_cycle_signal()

        self.update()

    # ==============================================================
    # MOUSE EVENTS
    # ==============================================================

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._is_near_dial(event.position()):
                self._dragging = True

                self._fraction_animation.stop()
                self._number_animation.stop()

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

        if self._is_near_dial(event.position()):
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self.setCursor(Qt.CursorShape.ArrowCursor)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._dragging
        ):
            self._dragging = False

            self.setCursor(
                Qt.CursorShape.OpenHandCursor
                if self._has_dataset
                else Qt.CursorShape.ArrowCursor
            )

            self._flush_cycle_signal()

            event.accept()
            return

        super().mouseReleaseEvent(event)

    # ==============================================================
    # KEYBOARD EVENTS
    # ==============================================================

    def keyPressEvent(self, event):
        if (
            not self._has_dataset
            or self.maximum_cycle <= self.minimum_cycle
        ):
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

        self.set_cycle(
            cycle,
            emit=False,
            animate=True
        )

        self._queue_cycle_signal()
        event.accept()

    # ==============================================================
    # INTERNAL GLASS ELEMENTS
    # ==============================================================
    # These are only used for the dial's inner readout and sidebar.
    # The outer panel background is painted by GlassPanel itself.

    def _draw_glass_surface(
        self,
        painter,
        rect,
        radius=9
    ):
        """
        Delegate inner-surface rendering to the shared glass component.

        `strong` remains in the signature for compatibility with the
        existing call site; the shared treatment is intentionally uniform.
        """
        if rect.width() <= 0 or rect.height() <= 0:
            return

        GlassPanel.draw_surface(
            painter,
            rect,
            radius=radius
        )

    # ==============================================================
    # INFORMATION SIDEBAR
    # ==============================================================

    def _draw_sidebar(self, painter, rect):
        if rect.width() < 55 or rect.height() < 90:
            return

        self._draw_glass_surface(
            painter,
            rect,
            radius=9
        )

        left = rect.left() + 15
        width = rect.width() - 30

        accent = QLinearGradient(
            left,
            rect.top() + 12,
            left,
            rect.top() + 44
        )

        accent.setColorAt(0.0, QColor(105, 217, 255, 210))
        accent.setColorAt(1.0, QColor(105, 217, 255, 0))

        painter.setPen(QPen(accent, 2))
        painter.drawLine(
            QPointF(left, rect.top() + 12),
            QPointF(left, rect.top() + 44)
        )

        # TOTAL CYCLES
        painter.setPen(QColor("#B8D6E9"))
        painter.setFont(QFont("Arial", 8, QFont.Weight.DemiBold))

        painter.drawText(
            QRectF(left + 9, rect.top() + 10, width - 9, 17),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "TOTAL CYCLES"
        )

        painter.setPen(QColor("#F0FAFF"))
        painter.setFont(
            QFont(
                "Arial",
                25 if rect.width() > 160 else 20,
                QFont.Weight.Bold
            )
        )

        total_text = (
            f"{round(self._display_total):,}"
            if (self._has_dataset or self._resetting)
            else "--"
        )

        painter.drawText(
            QRectF(left + 9, rect.top() + 29, width - 9, 36),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            total_text
        )

        painter.setPen(QColor("#91B6CD"))
        painter.setFont(QFont("Arial", 7, QFont.Weight.Medium))

        painter.drawText(
            QRectF(left + 9, rect.top() + 64, width - 9, 15),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "AVAILABLE ENGINE CYCLES"
        )

        # DIVIDER
        divider_y = rect.top() + rect.height() * 0.52

        divider = QLinearGradient(
            left,
            divider_y,
            left + width,
            divider_y
        )

        divider.setColorAt(0.0, QColor(105, 217, 255, 0))
        divider.setColorAt(0.25, QColor(105, 217, 255, 95))
        divider.setColorAt(0.75, QColor(105, 217, 255, 65))
        divider.setColorAt(1.0, QColor(105, 217, 255, 0))

        painter.setPen(QPen(divider, 1))
        painter.drawLine(
            QPointF(left, divider_y),
            QPointF(left + width, divider_y)
        )

        # SELECTION
        selection_top = divider_y + 9

        painter.setPen(QColor("#B8D6E9"))
        painter.setFont(QFont("Arial", 8, QFont.Weight.DemiBold))

        painter.drawText(
            QRectF(left, selection_top, width, 17),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "SELECTION"
        )

        percentage_text = (
            f"{self._display_fraction * 100.0:.1f}%"
            if (self._has_dataset or self._resetting)
            else "--"
        )

        painter.setPen(QColor("#EAF9FF"))
        painter.setFont(
            QFont(
                "Arial",
                23 if rect.width() > 160 else 19,
                QFont.Weight.Bold
            )
        )

        painter.drawText(
            QRectF(left, selection_top + 15, width, 32),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            percentage_text
        )

        # PROGRESS TRACK
        bar_y = rect.bottom() - 27

        bar_rect = QRectF(
            left,
            bar_y,
            width,
            6
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(7, 21, 35, 110))
        painter.drawRoundedRect(bar_rect, 3, 3)

        if self._has_dataset or self._resetting:
            fill_width = bar_rect.width() * self._display_fraction

            if fill_width > 0:
                fill_rect = QRectF(
                    bar_rect.left(),
                    bar_rect.top(),
                    fill_width,
                    bar_rect.height()
                )

                fill_gradient = QLinearGradient(
                    fill_rect.topLeft(),
                    fill_rect.topRight()
                )

                fill_gradient.setColorAt(0.0, QColor("#299BD9"))
                fill_gradient.setColorAt(0.55, QColor("#58C8F2"))
                fill_gradient.setColorAt(1.0, QColor("#A4EEFF"))

                painter.setBrush(fill_gradient)
                painter.drawRoundedRect(fill_rect, 3, 3)

                endpoint = min(
                    bar_rect.right(),
                    bar_rect.left() + fill_width
                )

                painter.setBrush(QColor(132, 226, 255, 185))
                painter.drawEllipse(
                    QRectF(endpoint - 3, bar_y - 1, 8, 8)
                )

        painter.setPen(QColor("#91B6CD"))
        painter.setFont(QFont("Arial", 7, QFont.Weight.Medium))

        painter.drawText(
            QRectF(left, bar_y + 8, width, 12),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "POSITION WITHIN CYCLE RANGE"
        )

    # ==============================================================
    # MAIN PAINT EVENT
    # ==============================================================

    def paintEvent(self, event):
        # The inherited GlassPanel is responsible for the outer
        # panel surface. Do not paint another background over it.
        super().paintEvent(event)

        painter = QPainter(self)

        if not painter.isActive():
            return

        try:
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing,
                True
            )
            painter.setRenderHint(
                QPainter.RenderHint.TextAntialiasing,
                True
            )

            rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

            if rect.width() <= 0 or rect.height() <= 0:
                return

            center_x, center_y, radius, right_rect = (
                self._layout_geometry()
            )

            # DIAL GLOW
            dial_glow = QRadialGradient(
                center_x,
                center_y,
                radius * 1.6
            )

            dial_glow.setColorAt(0.0, QColor(49, 163, 220, 32))
            dial_glow.setColorAt(0.65, QColor(37, 120, 175, 11))
            dial_glow.setColorAt(1.0, QColor(10, 50, 90, 0))

            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(dial_glow)

            painter.drawEllipse(
                QRectF(
                    center_x - radius * 1.6,
                    center_y - radius * 1.6,
                    radius * 3.2,
                    radius * 3.2
                )
            )

            arc_rect = QRectF(
                center_x - radius,
                center_y - radius,
                radius * 2,
                radius * 2
            )

            # DIAL TRACK
            painter.setBrush(Qt.BrushStyle.NoBrush)

            painter.setPen(
                QPen(
                    QColor(0, 0, 0, 75),
                    14,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap
                )
            )

            painter.drawArc(
                arc_rect.adjusted(0, 2, 0, 2),
                int(self.START_ANGLE * 16),
                int(-self.SWEEP_ANGLE * 16)
            )

            track_gradient = QLinearGradient(
                arc_rect.topLeft(),
                arc_rect.bottomRight()
            )

            track_gradient.setColorAt(0.0, QColor("#54758D"))
            track_gradient.setColorAt(0.5, QColor("#304D63"))
            track_gradient.setColorAt(1.0, QColor("#263E53"))

            painter.setPen(
                QPen(
                    track_gradient,
                    9,
                    Qt.PenStyle.SolidLine,
                    Qt.PenCapStyle.RoundCap
                )
            )

            painter.drawArc(
                arc_rect,
                int(self.START_ANGLE * 16),
                int(-self.SWEEP_ANGLE * 16)
            )

            # TICK MARKS
            for index in range(55):
                fraction = index / 54.0

                angle = math.radians(
                    self.START_ANGLE - self.SWEEP_ANGLE * fraction
                )

                outer_radius = radius + (
                    7 if index % 5 == 0 else 4
                )

                inner_radius = radius + (
                    14 if index % 5 == 0 else 9
                )

                x1 = center_x + outer_radius * math.cos(angle)
                y1 = center_y - outer_radius * math.sin(angle)

                x2 = center_x + inner_radius * math.cos(angle)
                y2 = center_y - inner_radius * math.sin(angle)

                tick_active = (
                    (self._has_dataset or self._resetting)
                    and fraction <= self._display_fraction
                )

                tick_color = (
                    QColor("#8ADFFF")
                    if tick_active
                    else QColor(145, 177, 199, 105)
                )

                painter.setPen(
                    QPen(
                        tick_color,
                        1.5 if index % 5 == 0 else 1.0
                    )
                )

                painter.drawLine(
                    QPointF(x1, y1),
                    QPointF(x2, y2)
                )

            # ACTIVE ARC
            if self._has_dataset or self._resetting:
                progress_gradient = QLinearGradient(
                    arc_rect.topLeft(),
                    arc_rect.bottomRight()
                )

                progress_gradient.setColorAt(0.0, QColor("#299BD9"))
                progress_gradient.setColorAt(0.5, QColor("#57C9F5"))
                progress_gradient.setColorAt(1.0, QColor("#B5EEFF"))

                painter.setPen(
                    QPen(
                        progress_gradient,
                        9,
                        Qt.PenStyle.SolidLine,
                        Qt.PenCapStyle.RoundCap
                    )
                )

                painter.drawArc(
                    arc_rect,
                    int(self.START_ANGLE * 16),
                    int(
                        -self.SWEEP_ANGLE
                        * 16
                        * self._display_fraction
                    )
                )

                # ROTARY HANDLE
                angle = math.radians(
                    self.START_ANGLE
                    - self.SWEEP_ANGLE * self._display_fraction
                )

                knob_x = center_x + radius * math.cos(angle)
                knob_y = center_y - radius * math.sin(angle)

                painter.setPen(
                    QPen(QColor(70, 195, 245, 75), 10)
                )
                painter.setBrush(Qt.BrushStyle.NoBrush)

                painter.drawEllipse(
                    QRectF(knob_x - 9, knob_y - 9, 18, 18)
                )

                knob_gradient = QRadialGradient(
                    knob_x - 2,
                    knob_y - 3,
                    10
                )

                knob_gradient.setColorAt(0.0, QColor("#F1FCFF"))
                knob_gradient.setColorAt(0.4, QColor("#76D9FA"))
                knob_gradient.setColorAt(1.0, QColor("#258FCB"))

                painter.setPen(QPen(QColor("#E2F8FF"), 1.3))
                painter.setBrush(knob_gradient)

                painter.drawEllipse(
                    QRectF(knob_x - 7, knob_y - 7, 14, 14)
                )

                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor("#FFFFFF"))

                painter.drawEllipse(
                    QRectF(knob_x - 2, knob_y - 2, 4, 4)
                )

            # CENTRAL READOUT
            readout_radius = radius * 0.52

            readout_rect = QRectF(
                center_x - readout_radius,
                center_y - readout_radius,
                readout_radius * 2,
                readout_radius * 2
            )

            self._draw_glass_surface(
                painter,
                readout_rect,
                radius=int(readout_radius)
            )

            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(190, 237, 255, 45), 1))

            painter.drawEllipse(
                readout_rect.adjusted(4, 4, -4, -4)
            )

            painter.setPen(QColor("#AFC9DB"))
            painter.setFont(
                QFont("Arial", 7, QFont.Weight.DemiBold)
            )

            painter.drawText(
                QRectF(
                    center_x - radius * 0.48,
                    center_y - 24,
                    radius * 0.96,
                    14
                ),
                Qt.AlignmentFlag.AlignCenter,
                "CYCLE"
            )

            painter.setPen(QColor("#F0FAFF"))
            painter.setFont(
                QFont("Arial", 22, QFont.Weight.Bold)
            )

            cycle_text = (
                f"{round(self._display_cycle):,}"
                if (self._has_dataset or self._resetting)
                else "--"
            )

            painter.drawText(
                QRectF(
                    center_x - radius * 0.48,
                    center_y - 8,
                    radius * 0.96,
                    31
                ),
                Qt.AlignmentFlag.AlignCenter,
                cycle_text
            )

            # MINIMUM AND MAXIMUM LABELS
            painter.setPen(QColor("#AFC6D8"))
            painter.setFont(
                QFont("Arial", 7, QFont.Weight.Medium)
            )

            minimum_text = (
                f"{round(self._display_minimum):,}"
                if (self._has_dataset or self._resetting)
                else "--"
            )

            maximum_text = (
                f"{round(self._display_maximum):,}"
                if (self._has_dataset or self._resetting)
                else "--"
            )

            painter.drawText(
                QRectF(
                    center_x - radius - 23,
                    center_y + radius * 0.55,
                    48,
                    14
                ),
                Qt.AlignmentFlag.AlignLeft
                | Qt.AlignmentFlag.AlignVCenter,
                minimum_text
            )

            painter.drawText(
                QRectF(
                    center_x + radius - 25,
                    center_y + radius * 0.55,
                    48,
                    14
                ),
                Qt.AlignmentFlag.AlignRight
                | Qt.AlignmentFlag.AlignVCenter,
                maximum_text
            )

            # RIGHT INFORMATION SIDEBAR
            self._draw_sidebar(painter, right_rect)

            # INTERACTION HINT
            painter.setPen(QColor("#83A8C0"))
            painter.setFont(QFont("Arial", 7))

            hint = (
                "DRAG THE ROTARY CONTROL  •  USE ARROW KEYS FOR PRECISE SELECTION"
                if self._has_dataset
                else "LOAD A DATASET TO ENABLE CYCLE SELECTION"
            )

            painter.drawText(
                QRectF(
                    rect.left() + 8,
                    rect.bottom() - 17,
                    rect.width() - 16,
                    12
                ),
                Qt.AlignmentFlag.AlignCenter,
                hint
            )

        finally:
            painter.end()


