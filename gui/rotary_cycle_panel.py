
import math

from PySide6.QtCore import (
    Qt,
    QRectF,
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
    QWidget,
    QLabel,
    QVBoxLayout,
    QHBoxLayout,
)

from gui.custom_icons import svg_icon


class RotaryCyclePanel(QWidget):
    cycle_changed = Signal(int)

    START_ANGLE = 225.0
    SWEEP_ANGLE = 270.0

    def __init__(self, parent=None):
        super().__init__(parent)

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1

        self._display_fraction = 0.0
        self._display_cycle = 1.0
        self._display_total = 0.0

        self._dragging = False
        self._pending_cycle = None
        self._last_emitted_cycle = 1

        # ----------------------------------------------------------
        # Heading: exact Engine Control styling
        # ----------------------------------------------------------

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(14, 5, 14, 0)
        outer_layout.setSpacing(0)

        header = QHBoxLayout()
        header.setSpacing(8)

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(2)

        heading = QLabel("ENGINE CYCLE SELECTOR")
        heading.setStyleSheet("""
            color:white;
            font-size:14px;
            font-weight:800;
            letter-spacing:.8px;
            background:transparent;
        """)

        subtitle = QLabel("ROTARY CYCLE SELECTION")
        subtitle.setStyleSheet("""
            color:rgba(155,205,235,190);
            font-size:8px;
            font-weight:700;
            letter-spacing:1px;
            background:transparent;
        """)

        heading_layout.addWidget(heading)
        heading_layout.addWidget(subtitle)

        heading_icon = QLabel()
        heading_icon.setFixedSize(27, 27)
        heading_icon.setPixmap(
            svg_icon(
                "intelligence",
                "#69D9FF",
                25
            ).pixmap(25, 25)
        )
        heading_icon.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        heading_icon.setStyleSheet(
            "background:transparent;"
        )

        header.addWidget(heading_icon)
        header.addLayout(heading_layout, 1)

        outer_layout.addLayout(header)
        outer_layout.addStretch(1)

        # ----------------------------------------------------------
        # Signal throttling
        # ----------------------------------------------------------

        self._emit_timer = QTimer(self)
        self._emit_timer.setSingleShot(True)
        self._emit_timer.setInterval(25)
        self._emit_timer.timeout.connect(
            self._emit_pending_cycle
        )

        # ----------------------------------------------------------
        # Rotary position animation
        # ----------------------------------------------------------

        self._fraction_animation = QVariantAnimation(self)
        self._fraction_animation.setDuration(280)
        self._fraction_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._fraction_animation.valueChanged.connect(
            self._on_fraction_animation
        )

        # ----------------------------------------------------------
        # Selected cycle number animation
        # ----------------------------------------------------------

        self._number_animation = QVariantAnimation(self)
        self._number_animation.setDuration(280)
        self._number_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._number_animation.valueChanged.connect(
            self._on_number_animation
        )

        # ----------------------------------------------------------
        # Total cycle number animation
        # ----------------------------------------------------------

        self._total_animation = QVariantAnimation(self)
        self._total_animation.setDuration(450)
        self._total_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self._total_animation.valueChanged.connect(
            self._on_total_animation
        )

        self.setMinimumSize(310, 205)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setMouseTracking(True)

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

        self.minimum_cycle = minimum
        self.maximum_cycle = maximum

        if current is None:
            current = self.current_cycle

        # Animate the total-cycle value.
        self._total_animation.stop()
        self._total_animation.setStartValue(
            self._display_total
        )
        self._total_animation.setEndValue(
            float(maximum)
        )
        self._total_animation.start()

        self.set_cycle(
            current,
            emit=False,
            animate=False
        )

        self.update()

    def set_cycle(self, cycle, emit=False, animate=True):
        if isinstance(cycle, bool) or not isinstance(cycle, int):
            raise TypeError("Selected cycle must be an integer.")

        cycle = max(
            self.minimum_cycle,
            min(self.maximum_cycle, cycle)
        )

        changed = cycle != self.current_cycle
        self.current_cycle = cycle

        target_fraction = self._cycle_fraction(cycle)

        self._fraction_animation.stop()
        self._number_animation.stop()

        if animate and changed and not self._dragging:
            self._fraction_animation.setStartValue(
                self._display_fraction
            )
            self._fraction_animation.setEndValue(
                target_fraction
            )
            self._fraction_animation.start()

            self._number_animation.setStartValue(
                self._display_cycle
            )
            self._number_animation.setEndValue(
                float(cycle)
            )
            self._number_animation.start()

        else:
            self._display_fraction = target_fraction
            self._display_cycle = float(cycle)
            self.update()

        if emit and changed:
            self.cycle_changed.emit(cycle)
            self._last_emitted_cycle = cycle

    def reset(self):
        self._emit_timer.stop()
        self._fraction_animation.stop()
        self._number_animation.stop()
        self._total_animation.stop()

        self._pending_cycle = None
        self._dragging = False

        self.minimum_cycle = 1
        self.maximum_cycle = 1
        self.current_cycle = 1

        self._display_fraction = 0.0
        self._display_cycle = 1.0
        self._display_total = 0.0

        self._last_emitted_cycle = 1

        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()

    # ==============================================================
    # VALUE ANIMATIONS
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

    def _animate_drag_number(self, target):
        self._number_animation.stop()

        self._number_animation.setDuration(110)
        self._number_animation.setStartValue(
            self._display_cycle
        )
        self._number_animation.setEndValue(
            float(target)
        )
        self._number_animation.start()

    # ==============================================================
    # SIGNAL MANAGEMENT
    # ==============================================================

    def _queue_cycle_signal(self):
        self._pending_cycle = self.current_cycle

        if not self._emit_timer.isActive():
            self._emit_timer.start()

    def _emit_pending_cycle(self):
        if self._pending_cycle is None:
            return

        cycle = self._pending_cycle
        self._pending_cycle = None

        if cycle != self._last_emitted_cycle:
            self.cycle_changed.emit(cycle)
            self._last_emitted_cycle = cycle

    def _flush_cycle_signal(self):
        self._emit_timer.stop()
        self._pending_cycle = self.current_cycle
        self._emit_pending_cycle()

    # ==============================================================
    # RESPONSIVE LAYOUT
    # ==============================================================

    def _layout_geometry(self):
        rect = self.rect()

        heading_height = 43

        content_top = rect.top() + heading_height
        content_bottom = rect.bottom() - 23

        content_height = max(
            100,
            content_bottom - content_top
        )

        dial_area_width = min(
            rect.width() * 0.49,
            content_height * 1.20
        )

        dial_center_x = (
            rect.left() + dial_area_width * 0.49
        )

        dial_center_y = (
            content_top + content_height * 0.51
        )

        dial_radius = min(
            dial_area_width * 0.34,
            content_height * 0.36
        )

        dial_radius = max(43.0, dial_radius)

        right_left = rect.left() + dial_area_width

        right_rect = QRectF(
            right_left + 5,
            content_top + 4,
            max(0, rect.right() - right_left - 13),
            max(0, content_height - 8)
        )

        return (
            dial_center_x,
            dial_center_y,
            dial_radius,
            right_rect,
        )

    # ==============================================================
    # ROTARY POSITION MAPPING
    # ==============================================================

    def _pointer_angle(self, position):
        center_x, center_y, _, _ = (
            self._layout_geometry()
        )

        dx = position.x() - center_x
        dy = center_y - position.y()

        angle = math.degrees(
            math.atan2(dy, dx)
        )

        if angle < -45.0:
            angle += 360.0

        return angle

    def _fraction_from_position(self, position):
        angle = self._pointer_angle(position)

        if angle > 225.0:
            if angle <= 270.0:
                angle = 225.0
            else:
                angle = -45.0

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
        center_x, center_y, radius, _ = (
            self._layout_geometry()
        )

        dx = position.x() - center_x
        dy = position.y() - center_y

        distance = math.hypot(dx, dy)
        angle = self._pointer_angle(position)

        return (
            radius - 34 <= distance <= radius + 34
            and -45.0 <= angle <= 225.0
        )

    def _set_from_position(self, position):
        if self.maximum_cycle <= self.minimum_cycle:
            return

        fraction = self._fraction_from_position(position)

        self._fraction_animation.stop()

        # Handle and percentage follow the pointer continuously.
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

                self.setCursor(
                    Qt.CursorShape.ClosedHandCursor
                )

                self.setFocus()

                self._set_from_position(
                    event.position()
                )

                event.accept()
                return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._set_from_position(
                event.position()
            )

            event.accept()
            return

        if self._is_near_dial(event.position()):
            self.setCursor(
                Qt.CursorShape.OpenHandCursor
            )
        else:
            self.setCursor(
                Qt.CursorShape.ArrowCursor
            )

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._dragging
        ):
            self._dragging = False

            self.setCursor(
                Qt.CursorShape.OpenHandCursor
            )

            self._flush_cycle_signal()

            event.accept()
            return

        super().mouseReleaseEvent(event)

    # ==============================================================
    # KEYBOARD EVENTS
    # ==============================================================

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

        self.set_cycle(
            cycle,
            emit=False,
            animate=True
        )

        self._queue_cycle_signal()
        event.accept()

    # ==============================================================
    # GLASS PAINTING
    # ==============================================================

    def _draw_glass_surface(
        self,
        painter,
        rect,
        radius=12,
        strong=False
    ):
        if rect.width() <= 0 or rect.height() <= 0:
            return

        gradient = QLinearGradient(
            0,
            0,
            self.width(),
            self.height()
        )

        if strong:
            gradient.setColorAt(
                0.0, QColor(210, 240, 255, 38)
            )
            gradient.setColorAt(
                0.3, QColor(100, 160, 210, 22)
            )
            gradient.setColorAt(
                0.7, QColor(25, 65, 105, 62)
            )
            gradient.setColorAt(
                1.0, QColor(5, 20, 45, 100)
            )
        else:
            gradient.setColorAt(
                0.0, QColor(170, 220, 245, 27)
            )
            gradient.setColorAt(
                0.45, QColor(65, 125, 170, 35)
            )
            gradient.setColorAt(
                1.0, QColor(8, 28, 52, 90)
            )

        painter.setBrush(gradient)

        painter.setPen(
            QPen(
                QColor(210, 240, 255, 100),
                1.2
            )
        )

        painter.drawRoundedRect(
            rect,
            radius,
            radius
        )

        # Inner reflective border.
        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.setPen(
            QPen(
                QColor(255, 255, 255, 28),
                1
            )
        )

        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2),
            max(1, radius - 2),
            max(1, radius - 2)
        )

        # Top glass reflection.
        reflection = QLinearGradient(
            0,
            rect.top(),
            0,
            rect.top() + min(55, rect.height())
        )

        reflection.setColorAt(
            0.0, QColor(255, 255, 255, 32)
        )

        reflection.setColorAt(
            1.0, QColor(255, 255, 255, 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)

        painter.drawRoundedRect(
            QRectF(
                rect.left() + 2,
                rect.top() + 2,
                rect.width() - 4,
                min(52, rect.height() - 4)
            ),
            max(1, radius - 2),
            max(1, radius - 2)
        )

    # ==============================================================
    # UNIQUE INFORMATION SIDEBAR
    # ==============================================================

    def _draw_sidebar(self, painter, rect):
        if rect.width() <= 40 or rect.height() <= 65:
            return

        self._draw_glass_surface(
            painter,
            rect,
            radius=16,
            strong=False
        )

        left = rect.left() + 16
        width = rect.width() - 32

        # Subtle vertical cyan accent.
        accent_gradient = QLinearGradient(
            left,
            rect.top() + 14,
            left,
            rect.top() + 46
        )

        accent_gradient.setColorAt(
            0.0, QColor(105, 217, 255, 210)
        )

        accent_gradient.setColorAt(
            1.0, QColor(105, 217, 255, 0)
        )

        painter.setPen(
            QPen(accent_gradient, 2)
        )

        painter.drawLine(
            int(left),
            int(rect.top() + 14),
            int(left),
            int(rect.top() + 46)
        )

        # TOTAL CYCLES label.
        painter.setPen(
            QColor("#B8D6E9")
        )

        painter.setFont(
            QFont("Arial", 8, QFont.Weight.DemiBold)
        )

        painter.drawText(
            QRectF(
                left + 9,
                rect.top() + 12,
                width - 9,
                17
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            "TOTAL CYCLES"
        )

        # Animated total-cycle number.
        total_font_size = 25 if rect.width() > 160 else 21

        painter.setPen(
            QColor("#F0FAFF")
        )

        painter.setFont(
            QFont(
                "Arial",
                total_font_size,
                QFont.Weight.Bold
            )
        )

        painter.drawText(
            QRectF(
                left + 9,
                rect.top() + 30,
                width - 9,
                38
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            f"{round(self._display_total):,}"
        )

        painter.setPen(
            QColor("#91B6CD")
        )

        painter.setFont(
            QFont("Arial", 7, QFont.Weight.Medium)
        )

        painter.drawText(
            QRectF(
                left + 9,
                rect.top() + 66,
                width - 9,
                15
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            "AVAILABLE ENGINE CYCLES"
        )

        # Decorative divider.
        divider_y = rect.top() + rect.height() * 0.53

        divider_gradient = QLinearGradient(
            left,
            divider_y,
            left + width,
            divider_y
        )

        divider_gradient.setColorAt(
            0.0, QColor(105, 217, 255, 0)
        )

        divider_gradient.setColorAt(
            0.25, QColor(105, 217, 255, 95)
        )

        divider_gradient.setColorAt(
            0.75, QColor(105, 217, 255, 65)
        )

        divider_gradient.setColorAt(
            1.0, QColor(105, 217, 255, 0)
        )

        painter.setPen(
            QPen(divider_gradient, 1)
        )

        painter.drawLine(
            int(left),
            int(divider_y),
            int(left + width),
            int(divider_y)
        )

        # SELECTION label.
        selection_top = divider_y + 10

        painter.setPen(
            QColor("#B8D6E9")
        )

        painter.setFont(
            QFont("Arial", 8, QFont.Weight.DemiBold)
        )

        painter.drawText(
            QRectF(
                left,
                selection_top,
                width,
                17
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            "SELECTION"
        )

        # Animated selection percentage.
        percentage = self._display_fraction * 100.0

        painter.setPen(
            QColor("#EAF9FF")
        )

        painter.setFont(
            QFont(
                "Arial",
                23 if rect.width() > 160 else 20,
                QFont.Weight.Bold
            )
        )

        painter.drawText(
            QRectF(
                left,
                selection_top + 16,
                width,
                34
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            f"{percentage:.1f}%"
        )

        # Animated selection progress track.
        bar_y = rect.bottom() - 27

        bar_rect = QRectF(
            left,
            bar_y,
            width,
            6
        )

        painter.setPen(Qt.PenStyle.NoPen)

        painter.setBrush(
            QColor(7, 21, 35, 110)
        )

        painter.drawRoundedRect(
            bar_rect,
            3,
            3
        )

        fill_width = (
            bar_rect.width()
            * self._display_fraction
        )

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

            fill_gradient.setColorAt(
                0.0, QColor("#299BD9")
            )

            fill_gradient.setColorAt(
                0.55, QColor("#58C8F2")
            )

            fill_gradient.setColorAt(
                1.0, QColor("#A4EEFF")
            )

            painter.setBrush(fill_gradient)

            painter.drawRoundedRect(
                fill_rect,
                3,
                3
            )

            # Glowing progress endpoint.
            endpoint = min(
                bar_rect.right(),
                bar_rect.left() + fill_width
            )

            painter.setBrush(
                QColor(132, 226, 255, 185)
            )

            painter.drawEllipse(
                QRectF(
                    endpoint - 3,
                    bar_y - 1,
                    8,
                    8
                )
            )

        painter.setPen(
            QColor("#91B6CD")
        )

        painter.setFont(
            QFont("Arial", 7, QFont.Weight.Medium)
        )

        painter.drawText(
            QRectF(
                left,
                bar_y + 8,
                width,
                12
            ),
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            "POSITION WITHIN CYCLE RANGE"
        )

    # ==============================================================
    # PAINTING
    # ==============================================================

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        rect = QRectF(
            self.rect()
        ).adjusted(1, 1, -1, -1)

        # ----------------------------------------------------------
        # Main glass surface: same visual language as GlassPanel
        # ----------------------------------------------------------

        self._draw_glass_surface(
            painter,
            rect,
            radius=18,
            strong=True
        )

        # Ambient reflected light.
        ambient = QRadialGradient(
            rect.left() + rect.width() * 0.24,
            rect.top() + rect.height() * 0.28,
            rect.width() * 0.7
        )

        ambient.setColorAt(
            0.0, QColor(105, 200, 245, 25)
        )

        ambient.setColorAt(
            0.65, QColor(65, 145, 200, 8)
        )

        ambient.setColorAt(
            1.0, QColor(5, 20, 45, 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(ambient)

        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2),
            16,
            16
        )

        (
            center_x,
            center_y,
            radius,
            right_rect,
        ) = self._layout_geometry()

        # ----------------------------------------------------------
        # LEFT: rotary dial ambient glow
        # ----------------------------------------------------------

        dial_glow = QRadialGradient(
            center_x,
            center_y,
            radius * 1.6
        )

        dial_glow.setColorAt(
            0.0, QColor(49, 163, 220, 32)
        )

        dial_glow.setColorAt(
            0.65, QColor(37, 120, 175, 11)
        )

        dial_glow.setColorAt(
            1.0, QColor(10, 50, 90, 0)
        )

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

        # Track shadow.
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

        # Track gradient.
        track_gradient = QLinearGradient(
            arc_rect.topLeft(),
            arc_rect.bottomRight()
        )

        track_gradient.setColorAt(
            0.0, QColor("#54758D")
        )

        track_gradient.setColorAt(
            0.5, QColor("#304D63")
        )

        track_gradient.setColorAt(
            1.0, QColor("#263E53")
        )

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

        # Tick marks.
        for index in range(55):
            fraction = index / 54.0

            angle = math.radians(
                self.START_ANGLE
                - self.SWEEP_ANGLE * fraction
            )

            outer_radius = radius + (
                7 if index % 5 == 0 else 4
            )

            inner_radius = radius + (
                14 if index % 5 == 0 else 9
            )

            x1 = (
                center_x
                + outer_radius * math.cos(angle)
            )

            y1 = (
                center_y
                - outer_radius * math.sin(angle)
            )

            x2 = (
                center_x
                + inner_radius * math.cos(angle)
            )

            y2 = (
                center_y
                - inner_radius * math.sin(angle)
            )

            tick_color = (
                QColor("#8ADFFF")
                if fraction <= self._display_fraction
                else QColor(145, 177, 199, 105)
            )

            painter.setPen(
                QPen(
                    tick_color,
                    1.5 if index % 5 == 0 else 1.0
                )
            )

            painter.drawLine(
                int(x1),
                int(y1),
                int(x2),
                int(y2)
            )

        # Active arc.
        progress_gradient = QLinearGradient(
            arc_rect.topLeft(),
            arc_rect.bottomRight()
        )

        progress_gradient.setColorAt(
            0.0, QColor("#299BD9")
        )

        progress_gradient.setColorAt(
            0.5, QColor("#57C9F5")
        )

        progress_gradient.setColorAt(
            1.0, QColor("#B5EEFF")
        )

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

        # ----------------------------------------------------------
        # Rotary handle
        # ----------------------------------------------------------

        angle = math.radians(
            self.START_ANGLE
            - self.SWEEP_ANGLE * self._display_fraction
        )

        knob_x = (
            center_x + radius * math.cos(angle)
        )

        knob_y = (
            center_y - radius * math.sin(angle)
        )

        # Handle glow.
        painter.setPen(
            QPen(QColor(70, 195, 245, 75), 10)
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.drawEllipse(
            QRectF(
                knob_x - 9,
                knob_y - 9,
                18,
                18
            )
        )

        # Handle body.
        knob_gradient = QRadialGradient(
            knob_x - 2,
            knob_y - 3,
            10
        )

        knob_gradient.setColorAt(
            0.0, QColor("#F1FCFF")
        )

        knob_gradient.setColorAt(
            0.4, QColor("#76D9FA")
        )

        knob_gradient.setColorAt(
            1.0, QColor("#258FCB")
        )

        painter.setPen(
            QPen(QColor("#E2F8FF"), 1.3)
        )

        painter.setBrush(knob_gradient)

        painter.drawEllipse(
            QRectF(
                knob_x - 7,
                knob_y - 7,
                14,
                14
            )
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#FFFFFF"))

        painter.drawEllipse(
            QRectF(
                knob_x - 2,
                knob_y - 2,
                4,
                4
            )
        )

        # ----------------------------------------------------------
        # Central glass readout
        # ----------------------------------------------------------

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
            radius=int(readout_radius),
            strong=True
        )

        painter.setBrush(Qt.BrushStyle.NoBrush)

        painter.setPen(
            QPen(QColor(190, 237, 255, 45), 1)
        )

        painter.drawEllipse(
            readout_rect.adjusted(4, 4, -4, -4)
        )

        # Selected cycle caption.
        painter.setPen(
            QColor("#AFC9DB")
        )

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

        # Animated selected-cycle number.
        painter.setPen(
            QColor("#F0FAFF")
        )

        painter.setFont(
            QFont("Arial", 22, QFont.Weight.Bold)
        )

        painter.drawText(
            QRectF(
                center_x - radius * 0.48,
                center_y - 8,
                radius * 0.96,
                31
            ),
            Qt.AlignmentFlag.AlignCenter,
            f"{round(self._display_cycle):,}"
        )

        # Minimum and maximum values.
        painter.setPen(
            QColor("#AFC6D8")
        )

        painter.setFont(
            QFont("Arial", 7, QFont.Weight.Medium)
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
            str(self.minimum_cycle)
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
            str(self.maximum_cycle)
        )

        # ----------------------------------------------------------
        # RIGHT: integrated glass sidebar
        # ----------------------------------------------------------

        self._draw_sidebar(
            painter,
            right_rect
        )

        # ----------------------------------------------------------
        # Bottom interaction hint
        # ----------------------------------------------------------

        painter.setPen(
            QColor("#83A8C0")
        )

        painter.setFont(
            QFont("Arial", 7)
        )

        painter.drawText(
            QRectF(
                rect.left() + 8,
                rect.bottom() - 18,
                rect.width() - 16,
                12
            ),
            Qt.AlignmentFlag.AlignCenter,
            "DRAG THE ROTARY CONTROL  •  USE ARROW KEYS FOR PRECISE SELECTION"
        )

        painter.end()
