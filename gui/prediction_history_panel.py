import csv
from datetime import datetime
from html import escape

from PySide6.QtCore import (
    Qt, QRectF, QSize, Signal, QVariantAnimation,
    QPropertyAnimation, QEasingCurve, QDate, QTime, QDateTime,
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QLinearGradient, QFont,
    QFontMetrics, QIcon, QDoubleValidator,
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel,
    QPushButton, QLineEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog, QMessageBox, QSlider,
    QGraphicsOpacityEffect, QGraphicsDropShadowEffect,
    QStyle, QStyleOptionButton, QDialog, QCalendarWidget,
    QAbstractItemView, QSizePolicy,
)

from gui.custom_icons import svg_icon


# =============================================================
# ICON / STYLE HELPERS
# =============================================================

def make_heading_icon():
    icon = QLabel()
    icon.setFixedSize(27, 27)
    icon.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )
    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("background: transparent;")
    return icon


def style_glass_combo(combo, width=None, height=34):
    """Apply the dark glass dropdown styling."""

    combo.setFixedHeight(height)

    if width is not None:
        combo.setFixedWidth(width)

    combo.setMaxVisibleItems(8)
    combo.setCursor(Qt.CursorShape.PointingHandCursor)

    combo.setStyleSheet("""
        QComboBox {
            color: #F0F8FF;
            background-color: #0B243B;
            border: 1px solid rgba(105, 190, 225, 125);
            border-radius: 7px;
            padding: 5px 28px 5px 10px;
            font-size: 10px;
            font-weight: 700;
        }

        QComboBox:hover,
        QComboBox:focus {
            border: 1px solid #69D9FF;
            background-color: #10334F;
        }

        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 25px;
            background-color: rgba(25, 70, 100, 100);
            border: none;
            border-left: 1px solid rgba(135, 195, 228, 65);
            border-top-right-radius: 7px;
            border-bottom-right-radius: 7px;
        }

        QComboBox::drop-down:hover {
            background-color: rgba(45, 115, 150, 130);
        }

        QComboBox QAbstractItemView {
            background: transparent;
            border: none;
            outline: none;
        }
    """)

    view = combo.view()

    view.setFrameShape(QFrame.Shape.NoFrame)
    view.setUniformItemSizes(True)
    view.setMouseTracking(True)
    view.setTextElideMode(Qt.TextElideMode.ElideRight)

    view.setVerticalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAsNeeded
    )
    view.setHorizontalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    view.setMinimumWidth(max(combo.width(), 145))
    view.setContentsMargins(0, 0, 0, 0)

    popup = view.window()

    popup.setWindowFlags(
        Qt.WindowType.Popup |
        Qt.WindowType.FramelessWindowHint
    )

    popup.setAttribute(
        Qt.WidgetAttribute.WA_TranslucentBackground,
        True,
    )

    popup.setAttribute(
        Qt.WidgetAttribute.WA_NoSystemBackground,
        True,
    )

    popup.setContentsMargins(0, 0, 0, 0)

    popup.setStyleSheet("""
        QWidget {
            background: transparent;
            border: none;
            margin: 0px;
            padding: 0px;
        }
    """)

    view.setStyleSheet("""
        QAbstractItemView {
            color: #EAF7FF;
            background-color: #0B243B;
            border: 1px solid rgba(105, 190, 225, 170);
            border-radius: 10px;
            padding: 6px;
            outline: none;
            font-size: 10px;
            font-weight: 600;
            selection-background-color: #24658A;
            selection-color: #FFFFFF;
        }

        QAbstractItemView::item {
            color: #EAF7FF;
            background: transparent;
            min-height: 28px;
            padding: 5px 9px;
            border: none;
            border-radius: 5px;
        }

        QAbstractItemView::item:hover {
            color: #FFFFFF;
            background-color: #1B4968;
        }

        QAbstractItemView::item:selected {
            color: #FFFFFF;
            background-color: #24658A;
        }

        QAbstractItemView::item:disabled {
            color: #617B90;
        }

        QScrollBar:vertical {
            background-color: #071B2D;
            width: 7px;
            margin: 5px 3px;
            border: none;
            border-radius: 3px;
        }

        QScrollBar::handle:vertical {
            background-color: #397FA3;
            min-height: 25px;
            border-radius: 3px;
        }

        QScrollBar::handle:vertical:hover {
            background-color: #69D9FF;
        }

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0px;
            border: none;
        }

        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: transparent;
        }

        QScrollBar:horizontal {
            height: 0px;
            border: none;
        }
    """)


def style_glass_calendar(calendar):
    """Style the calendar using the dark glass theme."""

    calendar.setStyleSheet("""
        QCalendarWidget {
            background: #0B243B;
            color: #EAF7FF;
            border: 1px solid rgba(105, 217, 255, 150);
            border-radius: 9px;
        }

        QCalendarWidget QWidget {
            background: #0B243B;
            color: #DCEFFC;
        }

        QCalendarWidget QToolButton {
            color: #EAF7FF;
            background: rgba(25, 75, 105, 180);
            border: 1px solid rgba(105, 190, 225, 90);
            border-radius: 5px;
            min-height: 25px;
            padding: 3px 7px;
            font-size: 10px;
            font-weight: 800;
        }

        QCalendarWidget QToolButton:hover {
            background: #1B4968;
            border: 1px solid #69D9FF;
        }

        QCalendarWidget QToolButton:pressed {
            background: #174967;
        }

        QCalendarWidget QSpinBox {
            color: #EAF7FF;
            background: #102F49;
            border: 1px solid rgba(105, 190, 225, 110);
            border-radius: 4px;
            padding: 3px;
            selection-background-color: #24658A;
        }

        QCalendarWidget QAbstractItemView {
            color: #DCEFFC;
            background: #0B243B;
            alternate-background-color: #102F49;
            selection-background-color: #24658A;
            selection-color: white;
            border: none;
            outline: none;
            font-size: 10px;
        }

        QCalendarWidget QAbstractItemView:enabled {
            color: #DCEFFC;
            background: #0B243B;
        }

        QCalendarWidget QAbstractItemView:disabled {
            color: rgba(150, 175, 195, 90);
        }

        QCalendarWidget QAbstractItemView::item:hover {
            color: white;
            background: #1B4968;
        }

        QCalendarWidget QAbstractItemView::item:selected {
            color: white;
            background: #24658A;
            border: 1px solid #69D9FF;
        }

        QCalendarWidget QHeaderView::section {
            color: #8FE3FF;
            background: #102F49;
            border: none;
            padding: 5px;
            font-size: 9px;
            font-weight: 900;
        }

        QScrollBar:vertical {
            background: #081B2D;
            width: 8px;
            margin: 2px;
            border-radius: 4px;
        }

        QScrollBar::handle:vertical {
            background: rgba(105, 190, 225, 180);
            min-height: 22px;
            border-radius: 4px;
        }

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0;
            border: none;
        }
    """)


def style_line_edit(field, height=34):
    field.setFixedHeight(height)

    field.setStyleSheet("""
        QLineEdit {
            color: #F0F8FF;
            background: rgba(7, 30, 52, 175);
            border: 1px solid rgba(150, 205, 235, 95);
            border-radius: 7px;
            padding: 5px 9px;
            font-size: 10px;
            selection-background-color: rgba(40, 145, 190, 180);
        }

        QLineEdit:focus {
            border: 1px solid #69D9FF;
        }

        QLineEdit:disabled {
            color: rgba(170, 190, 205, 120);
        }
    """)


# =============================================================
# ACTION BUTTONS
# =============================================================

class AnimatedActionButton(QPushButton):

    def __init__(self, icon_name, label, tooltip, accent, parent=None):
        super().__init__(parent)

        self.accent = QColor(accent)
        self.button_icon = svg_icon(icon_name, accent, 25)

        self.setText(label)
        self.setIcon(self.button_icon)
        self.setIconSize(QSize(25, 25))

        font = QFont()
        font.setPointSize(9)
        font.setWeight(QFont.Weight.ExtraBold)
        font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing, 0.5
        )
        self.setFont(font)

        width = (
            QFontMetrics(font).horizontalAdvance(label)
            + 25 + 7 + 24
        )

        self.setFixedSize(max(104, int(width)), 42)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)

        self.setStyleSheet("""
            QPushButton {
                color: rgba(235,247,255,245);
                background: rgba(14,42,67,125);
                border: 1px solid rgba(115,190,225,105);
                border-radius: 10px;
                padding: 4px 6px;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: .5px;
            }

            QPushButton:hover {
                background: rgba(30,82,112,155);
                border: 1px solid rgba(125,220,255,210);
            }

            QPushButton:pressed {
                background: rgba(22,65,94,190);
            }

            QPushButton:disabled {
                color: rgba(170,190,205,120);
                background: rgba(40,60,75,65);
                border: 1px solid rgba(130,160,180,45);
            }
        """)

        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(3)
        self.shadow.setOffset(0, 0)
        self.shadow.setColor(QColor(
            self.accent.red(),
            self.accent.green(),
            self.accent.blue(),
            45,
        ))

        self.setGraphicsEffect(self.shadow)

        self.blur_animation = QPropertyAnimation(
            self.shadow, b"blurRadius", self
        )
        self.blur_animation.setDuration(220)
        self.blur_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.color_animation = QPropertyAnimation(
            self.shadow, b"color", self
        )
        self.color_animation.setDuration(220)
        self.color_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )
        painter.setRenderHint(
            QPainter.RenderHint.TextAntialiasing
        )

        option = QStyleOptionButton()
        option.initFrom(self)
        option.text = ""
        option.icon = QIcon()

        self.style().drawControl(
            QStyle.ControlElement.CE_PushButtonBevel,
            option,
            painter,
            self,
        )

        font = self.font()
        metrics = QFontMetrics(font)

        text_width = metrics.horizontalAdvance(self.text())

        icon_size = 25
        spacing = 7
        total = icon_size + spacing + text_width

        start_x = (self.width() - total) / 2

        mode = (
            QIcon.Mode.Normal if self.isEnabled()
            else QIcon.Mode.Disabled
        )

        pixmap = self.button_icon.pixmap(
            QSize(icon_size, icon_size), mode
        )

        painter.drawPixmap(
            int(start_x),
            int((self.height() - icon_size) / 2),
            pixmap,
        )

        painter.setFont(font)

        painter.setPen(
            QColor(235, 247, 255, 245)
            if self.isEnabled()
            else QColor(170, 190, 205, 120)
        )

        painter.drawText(
            QRectF(
                start_x + icon_size + spacing,
                0,
                text_width + 2,
                self.height(),
            ),
            Qt.AlignmentFlag.AlignLeft |
            Qt.AlignmentFlag.AlignVCenter,
            self.text(),
        )

        painter.end()

    def animate_glow(self, hovered):
        self.blur_animation.stop()
        self.color_animation.stop()

        target = QColor(
            self.accent.red(),
            self.accent.green(),
            self.accent.blue(),
            135 if hovered else 45,
        )

        self.blur_animation.setStartValue(
            self.shadow.blurRadius()
        )
        self.blur_animation.setEndValue(
            15 if hovered else 3
        )

        self.color_animation.setStartValue(
            self.shadow.color()
        )
        self.color_animation.setEndValue(target)

        self.blur_animation.start()
        self.color_animation.start()

    def enterEvent(self, event):
        self.animate_glow(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animate_glow(False)
        super().leaveEvent(event)


class FilterActionButton(QPushButton):

    def __init__(self, icon_name, text, accent, parent=None):
        super().__init__(text, parent)

        self.setIcon(svg_icon(icon_name, "#EAF8FF", 16))
        self.setIconSize(QSize(16, 16))

        self.setFixedHeight(34)
        self.setMinimumWidth(112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet(f"""
            QPushButton {{
                color: #FFFFFF;
                background: rgba(22, 85, 125, 185);
                border: 1px solid {accent};
                border-radius: 7px;
                padding: 4px 8px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: .3px;
            }}

            QPushButton:hover {{
                background: rgba(40, 115, 155, 220);
                border: 1px solid #9CE8FF;
            }}

            QPushButton:pressed {{
                background: rgba(12, 54, 85, 220);
            }}

            QPushButton:disabled {{
                color: rgba(170,190,205,120);
            }}
        """)


# =============================================================
# GLASS SURFACES AND STATISTICS
# =============================================================

class GlassSurface(QFrame):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )
        self.setStyleSheet("background: transparent;")

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        gradient = QLinearGradient(
            0, 0, self.width(), self.height()
        )

        gradient.setColorAt(0.0, QColor(210, 240, 255, 38))
        gradient.setColorAt(0.3, QColor(100, 160, 210, 22))
        gradient.setColorAt(0.7, QColor(25, 65, 105, 62))
        gradient.setColorAt(1.0, QColor(5, 20, 45, 100))

        painter.setBrush(gradient)
        painter.setPen(
            QPen(QColor(210, 240, 255, 100), 1.2)
        )
        painter.drawRoundedRect(rect, 18, 18)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(QColor(255, 255, 255, 28), 1)
        )
        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2),
            16,
            16,
        )

        reflection = QLinearGradient(0, 2, 0, 55)
        reflection.setColorAt(
            0, QColor(255, 255, 255, 32)
        )
        reflection.setColorAt(
            1, QColor(255, 255, 255, 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)

        painter.drawRoundedRect(
            QRectF(3, 2, self.width() - 6, 52),
            16,
            16,
        )

        painter.end()


class HistoryStatistic(GlassSurface):

    def __init__(
        self,
        title,
        icon_name,
        value="0",
        accent="#69D9FF",
        parent=None,
    ):
        super().__init__(parent)

        self.current_value = 0
        self.accent = accent

        self.animation = QVariantAnimation(self)
        self.animation.setDuration(650)
        self.animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self.animation.valueChanged.connect(
            self._update_animated_value
        )

        self.setMinimumHeight(88)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(6)

        title_row = QHBoxLayout()
        title_row.setSpacing(7)

        icon = QLabel()
        icon.setFixedSize(19, 19)
        icon.setPixmap(
            svg_icon(icon_name, accent, 18).pixmap(18, 18)
        )
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("background: transparent;")

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("""
            color: rgba(190, 215, 235, 230);
            font-size: 9px;
            font-weight: 900;
            letter-spacing: .7px;
            background: transparent;
        """)

        title_row.addWidget(icon)
        title_row.addWidget(self.title_label)
        title_row.addStretch(1)

        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet(f"""
            color: {accent};
            font-size: 25px;
            font-weight: 900;
            background: transparent;
        """)

        layout.addLayout(title_row)
        layout.addWidget(self.value_label)
        layout.addStretch(1)

    def _update_animated_value(self, value):
        self.value_label.setText(f"{round(value):,}")

    def set_value(self, value, animate=True):
        try:
            value = int(value)
        except (TypeError, ValueError):
            value = 0

        if not animate:
            self.animation.stop()
            self.current_value = value
            self.value_label.setText(f"{value:,}")
            return

        self.animation.stop()
        self.animation.setStartValue(self.current_value)
        self.animation.setEndValue(value)
        self.animation.start()

        self.current_value = value


# =============================================================
# CUSTOM GLASS DATE / TIME PICKER
# =============================================================


# =============================================================
# CUSTOM GLASS DATE / TIME PICKER
# =============================================================



class GlassDateTimeDialog(QDialog):

    MONTHS = (
        "January", "February", "March", "April",
        "May", "June", "July", "August",
        "September", "October", "November", "December",
    )

    WEEKDAYS = (
        "MON", "TUE", "WED", "THU",
        "FRI", "SAT", "SUN",
    )

    MIN_YEAR = 2000
    POPUP_VISIBLE_ITEMS = 5
    POPUP_ROW_HEIGHT = 29

    def __init__(self, initial_value=None, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Select Date and Time")
        self.setFixedSize(390, 560)

        self.setWindowFlags(
            Qt.WindowType.Popup |
            Qt.WindowType.FramelessWindowHint
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )

        self.setModal(False)

        current_date = QDate.currentDate()

        self.initial_value = (
            initial_value
            if isinstance(initial_value, QDateTime)
            and initial_value.isValid()
            else QDateTime.currentDateTime()
        )

        self.selected_date = self.initial_value.date()

        minimum_date = QDate(self.MIN_YEAR, 1, 1)

        if self.selected_date < minimum_date:
            self.selected_date = minimum_date

        if self.selected_date > current_date:
            self.selected_date = current_date

        self.date_buttons = []

        # -----------------------------------------------------
        # OUTER SURFACE
        # -----------------------------------------------------

        outer = QVBoxLayout(self)
        outer.setContentsMargins(1, 1, 1, 1)
        outer.setSpacing(0)

        self.surface = QFrame()
        self.surface.setObjectName("calendarSurface")

        outer.addWidget(self.surface)

        layout = QVBoxLayout(self.surface)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        self.surface.setStyleSheet("""
            QFrame#calendarSurface {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:1,
                    stop:0 rgba(20,57,83,255),
                    stop:0.55 rgba(9,34,57,255),
                    stop:1 rgba(5,22,41,255)
                );
                border: 1px solid rgba(105,217,255,190);
                border-radius: 16px;
            }

            QLabel {
                color: #EAF7FF;
                background: transparent;
            }
        """)

        # -----------------------------------------------------
        # HEADER
        # -----------------------------------------------------

        header = QHBoxLayout()
        header.setSpacing(8)

        heading_icon = QLabel("◈")
        heading_icon.setFixedWidth(23)

        heading_icon.setStyleSheet("""
            color: #69D9FF;
            font-size: 20px;
            font-weight: 900;
        """)

        heading = QLabel("SELECT DATE & TIME")

        heading.setStyleSheet("""
            color: #FFFFFF;
            font-size: 12px;
            font-weight: 900;
            letter-spacing: 1px;
        """)

        header.addWidget(heading_icon)
        header.addWidget(heading)
        header.addStretch(1)

        layout.addLayout(header)

        description = QLabel(
            "Choose a date and configure the time"
        )

        description.setStyleSheet("""
            color: #86AFC9;
            font-size: 9px;
            font-weight: 600;
        """)

        layout.addWidget(description)

        # -----------------------------------------------------
        # MONTH AND YEAR DROPDOWNS
        # -----------------------------------------------------

        date_container = QFrame()
        date_container.setObjectName("dateContainer")

        date_container.setStyleSheet("""
            QFrame#dateContainer {
                background: rgba(24,69,99,125);
                border: 1px solid rgba(105,190,225,75);
                border-radius: 9px;
            }
        """)

        date_row = QHBoxLayout(date_container)
        date_row.setContentsMargins(9, 6, 9, 6)
        date_row.setSpacing(9)

        self.month_combo = QComboBox()
        self.month_combo.addItems(self.MONTHS)

        self.year_combo = QComboBox()

        current_year = current_date.year()

        self.year_combo.addItems([
            str(year)
            for year in range(
                self.MIN_YEAR,
                current_year + 1,
            )
        ])

        self.month_combo.setCurrentIndex(
            self.selected_date.month() - 1
        )

        self.year_combo.setCurrentText(
            str(self.selected_date.year())
        )

        self.month_combo.setMinimumWidth(150)
        self.year_combo.setMinimumWidth(100)

        self._style_picker_combo(self.month_combo)
        self._style_picker_combo(self.year_combo)

        date_row.addWidget(self.month_combo, 1)
        date_row.addWidget(self.year_combo)

        layout.addWidget(date_container)

        # -----------------------------------------------------
        # WEEKDAY HEADER
        # -----------------------------------------------------

        weekday_grid = QGridLayout()
        weekday_grid.setContentsMargins(2, 0, 2, 0)
        weekday_grid.setHorizontalSpacing(4)

        for column, weekday in enumerate(self.WEEKDAYS):
            label = QLabel(weekday)

            label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            label.setMinimumHeight(23)

            label.setStyleSheet("""
                color: #69CBEF;
                font-size: 8px;
                font-weight: 900;
                letter-spacing: .5px;
            """)

            weekday_grid.addWidget(
                label,
                0,
                column,
            )

            weekday_grid.setColumnStretch(
                column,
                1,
            )

        layout.addLayout(weekday_grid)

        # -----------------------------------------------------
        # CALENDAR GRID
        # -----------------------------------------------------

        self.date_grid = QGridLayout()

        self.date_grid.setContentsMargins(2, 0, 2, 0)
        self.date_grid.setHorizontalSpacing(4)
        self.date_grid.setVerticalSpacing(4)

        for column in range(7):
            self.date_grid.setColumnStretch(
                column,
                1,
            )

        for row in range(6):
            self.date_grid.setRowMinimumHeight(
                row,
                29,
            )

            for column in range(7):

                button = QPushButton()

                # Width is controlled by the grid.
                # Fixed width here was causing geometry conflicts.
                button.setMinimumSize(0, 29)
                button.setMaximumHeight(29)

                button.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Fixed,
                )

                button.setCursor(
                    Qt.CursorShape.PointingHandCursor
                )

                button.clicked.connect(
                    lambda checked=False, cell=button:
                        self._select_date_from_button(cell)
                )

                self.date_grid.addWidget(
                    button,
                    row,
                    column,
                )

                self.date_buttons.append(button)

        layout.addLayout(self.date_grid)

        # -----------------------------------------------------
        # SELECTED DATE INFORMATION
        # -----------------------------------------------------

        self.selected_date_label = QLabel()

        self.selected_date_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.selected_date_label.setFixedHeight(28)

        self.selected_date_label.setStyleSheet("""
            QLabel {
                color: #8FE3FF;
                background: rgba(25,83,117,100);
                border: 1px solid rgba(105,190,225,85);
                border-radius: 6px;
                font-size: 9px;
                font-weight: 800;
            }
        """)

        layout.addWidget(self.selected_date_label)

        # -----------------------------------------------------
        # TIME CONFIGURATION
        # -----------------------------------------------------

        time_heading = QLabel("TIME CONFIGURATION")

        time_heading.setStyleSheet("""
            color: #A9C5D9;
            font-size: 9px;
            font-weight: 900;
            letter-spacing: .8px;
        """)

        layout.addWidget(time_heading)

        time_row = QHBoxLayout()
        time_row.setSpacing(7)

        initial_time = self.initial_value.time()

        hour_24 = initial_time.hour()
        hour_12 = hour_24 % 12

        if hour_12 == 0:
            hour_12 = 12

        period = "PM" if hour_24 >= 12 else "AM"

        self.hour_combo = QComboBox()
        self.hour_combo.addItems([
            f"{hour:02d}"
            for hour in range(1, 13)
        ])

        self.hour_combo.setCurrentText(
            f"{hour_12:02d}"
        )

        self.minute_combo = QComboBox()
        self.minute_combo.addItems([
            f"{minute:02d}"
            for minute in range(60)
        ])

        self.minute_combo.setCurrentText(
            f"{initial_time.minute():02d}"
        )

        self.second_combo = QComboBox()
        self.second_combo.addItems([
            f"{second:02d}"
            for second in range(60)
        ])

        self.second_combo.setCurrentText(
            f"{initial_time.second():02d}"
        )

        self.period_combo = QComboBox()
        self.period_combo.addItems(["AM", "PM"])
        self.period_combo.setCurrentText(period)

        for combo in (
            self.hour_combo,
            self.minute_combo,
            self.second_combo,
            self.period_combo,
        ):
            self._style_picker_combo(combo)

        for label_text, combo, width in (
            ("HOUR", self.hour_combo, 65),
            ("MINUTE", self.minute_combo, 65),
            ("SECOND", self.second_combo, 65),
            ("PERIOD", self.period_combo, 75),
        ):
            column = QVBoxLayout()
            column.setSpacing(4)

            label = QLabel(label_text)

            label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )

            label.setStyleSheet("""
                color: #86AFC9;
                font-size: 8px;
                font-weight: 900;
                letter-spacing: .4px;
            """)

            combo.setFixedWidth(width)

            column.addWidget(label)
            column.addWidget(combo)

            time_row.addLayout(column)

        time_row.addStretch(1)

        layout.addLayout(time_row)

        # -----------------------------------------------------
        # CONFIRM / CANCEL
        # -----------------------------------------------------

        buttons = QHBoxLayout()
        buttons.setSpacing(9)
        buttons.addStretch(1)

        self.cancel_button = QPushButton("CANCEL")
        self.cancel_button.setFixedSize(92, 34)

        self.confirm_button = QPushButton("CONFIRM")
        self.confirm_button.setFixedSize(105, 34)

        self.cancel_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.confirm_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.cancel_button.setStyleSheet("""
            QPushButton {
                color: #BBD2E2;
                background: rgba(30,65,89,155);
                border: 1px solid rgba(135,180,210,100);
                border-radius: 7px;
                font-size: 9px;
                font-weight: 900;
            }

            QPushButton:hover {
                color: white;
                background: rgba(55,91,118,200);
                border-color: #A9D9F0;
            }
        """)

        self.confirm_button.setStyleSheet("""
            QPushButton {
                color: #061C2E;
                background: #69D9FF;
                border: 1px solid #A8EDFF;
                border-radius: 7px;
                font-size: 9px;
                font-weight: 900;
            }

            QPushButton:hover {
                background: #A2E9FF;
            }

            QPushButton:pressed {
                background: #36BCEB;
            }
        """)

        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.confirm_button)

        layout.addLayout(buttons)

        # -----------------------------------------------------
        # SIGNALS
        # -----------------------------------------------------

        self.month_combo.currentIndexChanged.connect(
            self._on_month_changed
        )

        self.year_combo.currentIndexChanged.connect(
            self._on_year_changed
        )

        self.cancel_button.clicked.connect(
            self.reject
        )

        self.confirm_button.clicked.connect(
            self.accept
        )

        self._refresh_calendar()

    # =========================================================
    # DARK OPAQUE DROPDOWN IMPLEMENTATION
    # =========================================================

    @staticmethod
    def _style_picker_combo(combo):

        combo.setFixedHeight(34)

        combo.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        combo.setMaxVisibleItems(
            GlassDateTimeDialog.POPUP_VISIBLE_ITEMS
        )

        combo.setStyleSheet("""
            QComboBox {
                color: #F0F8FF;
                background: #0B2942;
                border: 1px solid rgba(105,190,225,125);
                border-radius: 6px;
                padding: 4px 19px 4px 8px;
                font-size: 10px;
                font-weight: 800;
            }

            QComboBox:hover,
            QComboBox:focus {
                border: 1px solid #69D9FF;
                background: #123B59;
            }

            QComboBox::drop-down {
                width: 20px;
                border: none;
                background: rgba(25,70,100,100);
                border-left: 1px solid rgba(135,195,228,65);
                border-top-right-radius: 6px;
                border-bottom-right-radius: 6px;
            }

            QComboBox QAbstractItemView {
                color: #EAF7FF;
                background-color: #0B243B;
                border: none;
                outline: none;
                padding: 4px;
                font-size: 10px;
                font-weight: 700;
                selection-background-color: #24658A;
                selection-color: white;
            }

            QComboBox QAbstractItemView::item {
                color: #EAF7FF;
                background: #0B243B;
                min-height: 27px;
                padding: 5px 8px;
                border: none;
                border-radius: 4px;
            }

            QComboBox QAbstractItemView::item:hover {
                background: #1B4968;
                color: white;
            }

            QComboBox QAbstractItemView::item:selected {
                background: #24658A;
                color: white;
            }

            QScrollBar:vertical {
                background: #071B2D;
                width: 8px;
                margin: 2px;
                border: none;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background: #397FA3;
                min-height: 24px;
                border: none;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical:hover {
                background: #69D9FF;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
                width: 0px;
                border: none;
                background: transparent;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: #071B2D;
                border: none;
            }

            QScrollBar:horizontal {
                height: 0px;
                border: none;
                background: transparent;
            }
        """)

        view = combo.view()

        view.setFrameShape(
            QFrame.Shape.NoFrame
        )

        view.setUniformItemSizes(True)
        view.setMouseTracking(True)

        view.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )

        view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )

        view.setTextElideMode(
            Qt.TextElideMode.ElideRight
        )

        view.setContentsMargins(0, 0, 0, 0)

        # Five rows plus popup padding.
        maximum_popup_height = (
            GlassDateTimeDialog.POPUP_VISIBLE_ITEMS
            * GlassDateTimeDialog.POPUP_ROW_HEIGHT
            + 14
        )

        view.setMaximumHeight(maximum_popup_height)

        view.setMinimumWidth(
            max(combo.width(), 120)
        )

        # Explicitly style the viewport.
        # Styling only QAbstractItemView is not sufficient
        # on every Windows Qt style.
        view.setAutoFillBackground(True)

        view.viewport().setAutoFillBackground(True)

        view.viewport().setStyleSheet("""
            background-color: #0B243B;
            border: none;
        """)

        # Popup container.
        popup = view.window()

        popup.setWindowFlags(
            Qt.WindowType.Popup |
            Qt.WindowType.FramelessWindowHint
        )

        popup.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            False,
        )

        popup.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground,
            False,
        )

        popup.setAutoFillBackground(True)
        popup.setContentsMargins(0, 0, 0, 0)

        popup.setStyleSheet("""
            QWidget {
                color: #EAF7FF;
                background-color: #0B243B;
                border: none;
                margin: 0px;
                padding: 0px;
            }
        """)

        if popup.layout() is not None:
            popup.layout().setContentsMargins(
                0, 0, 0, 0
            )

        # Reapply the view border after popup styling.
        view.setStyleSheet("""
            QAbstractItemView {
                color: #EAF7FF;
                background-color: #0B243B;
                border: 1px solid #397FA3;
                border-radius: 7px;
                padding: 4px;
                outline: none;
                font-size: 10px;
                font-weight: 700;
                selection-background-color: #24658A;
                selection-color: white;
            }

            QAbstractItemView::item {
                color: #EAF7FF;
                background-color: #0B243B;
                min-height: 27px;
                padding: 5px 8px;
                border: none;
                border-radius: 4px;
            }

            QAbstractItemView::item:hover {
                color: white;
                background-color: #1B4968;
            }

            QAbstractItemView::item:selected {
                color: white;
                background-color: #24658A;
            }

            QScrollBar:vertical {
                background-color: #071B2D;
                width: 8px;
                margin: 2px;
                border: none;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background-color: #397FA3;
                min-height: 24px;
                border: none;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical:hover {
                background-color: #69D9FF;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
                border: none;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background-color: #071B2D;
            }

            QScrollBar:horizontal {
                height: 0px;
                border: none;
            }
        """)

    # =========================================================
    # MONTH / YEAR SELECTION
    # =========================================================

    def _on_month_changed(self, month_index):

        if month_index < 0:
            return

        year = self.selected_date.year()
        month = month_index + 1

        # Keep the selected day valid in the new month.
        day = min(
            self.selected_date.day(),
            QDate(year, month, 1).daysInMonth(),
        )

        candidate = QDate(year, month, day)

        # Do not allow a future date.
        today = QDate.currentDate()

        if candidate > today:
            candidate = today

        # Do not allow dates before the supported minimum.
        minimum_date = QDate(self.MIN_YEAR, 1, 1)

        if candidate < minimum_date:
            candidate = minimum_date

        self.selected_date = candidate

        self._refresh_calendar()

    def _on_year_changed(self, year_index):

        if year_index < 0:
            return

        year = int(
            self.year_combo.itemText(year_index)
        )

        month = self.selected_date.month()

        day = min(
            self.selected_date.day(),
            QDate(year, month, 1).daysInMonth(),
        )

        candidate = QDate(year, month, day)

        if candidate > QDate.currentDate():
            candidate = QDate.currentDate()

        self.selected_date = candidate

        self._refresh_calendar()

    # =========================================================
    # CALENDAR LOGIC
    # =========================================================

    def _refresh_calendar(self):

        year = self.selected_date.year()
        month = self.selected_date.month()

        self.month_combo.blockSignals(True)
        self.year_combo.blockSignals(True)

        self.month_combo.setCurrentIndex(month - 1)
        self.year_combo.setCurrentText(str(year))

        self.month_combo.blockSignals(False)
        self.year_combo.blockSignals(False)

        self.selected_date_label.setText(
            self.selected_date.toString(
                "dddd, dd MMMM yyyy"
            )
        )

        first_day = QDate(year, month, 1)

        # Qt weekday: Monday = 1, Sunday = 7.
        offset = first_day.dayOfWeek() - 1

        grid_start = first_day.addDays(-offset)

        today = QDate.currentDate()

        minimum_date = QDate(self.MIN_YEAR, 1, 1)
        maximum_date = today

        for index, button in enumerate(self.date_buttons):

            date = grid_start.addDays(index)

            button.setText(str(date.day()))

            button.setProperty(
                "calendarDate",
                date.toString("yyyy-MM-dd"),
            )

            is_current_month = (
                date.month() == month
                and date.year() == year
            )

            is_selected = date == self.selected_date
            is_today = date == today

            if is_selected:

                button.setStyleSheet("""
                    QPushButton {
                        color: #041D2D;
                        background: #69D9FF;
                        border: 1px solid #B4F0FF;
                        border-radius: 7px;
                        font-size: 10px;
                        font-weight: 900;
                    }

                    QPushButton:hover {
                        background: #A2E9FF;
                        border: 1px solid white;
                    }
                """)

            elif is_today:

                button.setStyleSheet("""
                    QPushButton {
                        color: #8FE3FF;
                        background: rgba(29,102,139,110);
                        border: 1px solid #69D9FF;
                        border-radius: 7px;
                        font-size: 10px;
                        font-weight: 900;
                    }

                    QPushButton:hover {
                        color: white;
                        background: #24658A;
                    }
                """)

            elif is_current_month:

                button.setStyleSheet("""
                    QPushButton {
                        color: #DCEFFC;
                        background: rgba(17,49,74,115);
                        border: 1px solid rgba(105,190,225,30);
                        border-radius: 7px;
                        font-size: 10px;
                        font-weight: 700;
                    }

                    QPushButton:hover {
                        color: white;
                        background: #1B4968;
                        border: 1px solid #69D9FF;
                    }

                    QPushButton:pressed {
                        background: #24658A;
                    }
                """)

            else:

                button.setStyleSheet("""
                    QPushButton {
                        color: #617F96;
                        background: rgba(8,29,47,80);
                        border: 1px solid transparent;
                        border-radius: 7px;
                        font-size: 10px;
                        font-weight: 600;
                    }

                    QPushButton:hover {
                        color: #BDEEFF;
                        background: rgba(27,73,104,160);
                        border: 1px solid rgba(105,217,255,130);
                    }
                """)

            button.setEnabled(
                minimum_date <= date <= maximum_date
            )

    def _select_date_from_button(self, button):

        date_string = button.property("calendarDate")

        if not date_string:
            return

        date = QDate.fromString(
            date_string,
            "yyyy-MM-dd",
        )

        if not date.isValid():
            return

        minimum_date = QDate(self.MIN_YEAR, 1, 1)
        maximum_date = QDate.currentDate()

        if not minimum_date <= date <= maximum_date:
            return

        self.selected_date = date

        self._refresh_calendar()

    # =========================================================
    # DATE / TIME RESULT
    # =========================================================

    def selected_datetime(self):

        hour = int(self.hour_combo.currentText())
        minute = int(self.minute_combo.currentText())
        second = int(self.second_combo.currentText())

        period = self.period_combo.currentText()

        if period == "AM":
            hour_24 = 0 if hour == 12 else hour
        else:
            hour_24 = 12 if hour == 12 else hour + 12

        selected_time = QTime(
            hour_24,
            minute,
            second,
        )

        return QDateTime(
            self.selected_date,
            selected_time,
        )

    def keyPressEvent(self, event):

        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return

        super().keyPressEvent(event)



# =============================================================
# DATE / TIME FIELD
# =============================================================

class DateTimeField(QWidget):

    value_changed = Signal()

    def __init__(self, placeholder, parent=None):
        super().__init__(parent)

        self.placeholder = placeholder
        self.selected_value = None
        self._picker_dialog = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.field = QLineEdit()
        self.field.setReadOnly(True)
        self.field.setPlaceholderText(placeholder)

        style_line_edit(self.field, 34)

        self.field.setStyleSheet(
            self.field.styleSheet() + """
                QLineEdit {
                    border-top-right-radius: 0;
                    border-bottom-right-radius: 0;
                }
            """
        )

        self.button = QPushButton()
        self.button.setFixedSize(35, 34)

        self.button.setIcon(
            svg_icon("calendar", "#69D9FF", 18)
        )

        self.button.setIconSize(QSize(18, 18))

        self.button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.button.setStyleSheet("""
            QPushButton {
                background: rgba(7,30,52,175);
                border: 1px solid rgba(150,205,235,95);
                border-left: none;
                border-radius: 0 7px 7px 0;
            }

            QPushButton:hover {
                background: rgba(30,82,112,190);
                border-color: #69D9FF;
            }
        """)

        layout.addWidget(self.field, 1)
        layout.addWidget(self.button)

        self.button.clicked.connect(self.open_picker)
        self.field.installEventFilter(self)

    def eventFilter(self, watched, event):
        if (
            watched is self.field
            and event.type() == event.Type.MouseButtonPress
        ):
            self.open_picker()
            return True

        return super().eventFilter(watched, event)

    def open_picker(self):
        if self._picker_dialog is not None:
            self._picker_dialog.raise_()
            self._picker_dialog.activateWindow()
            return

        dialog = GlassDateTimeDialog(
            self.selected_value,
            self.window(),
        )

        self._picker_dialog = dialog

        dialog.finished.connect(
            lambda result, picker=dialog:
                self._picker_finished(picker, result)
        )

        global_pos = self.mapToGlobal(
            self.rect().bottomLeft()
        )

        screen = self.screen()
        available = screen.availableGeometry()

        x = global_pos.x()
        y = global_pos.y() + 5

        if x + dialog.width() > available.right() + 1:
            x = available.right() - dialog.width() + 1

        if x < available.left():
            x = available.left()

        if y + dialog.height() > available.bottom() + 1:
            y = global_pos.y() - dialog.height() - 5

        if y < available.top():
            y = available.top()

        dialog.move(x, y)
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()

    def _picker_finished(self, dialog, result):
        if result == QDialog.DialogCode.Accepted:
            self.selected_value = dialog.selected_datetime()

            self.field.setText(
                self.selected_value.toString(
                    "yyyy-MM-dd hh:mm:ss AP"
                )
            )

            self.value_changed.emit()

        if self._picker_dialog is dialog:
            self._picker_dialog = None

        dialog.deleteLater()

    def clear(self):
        self.selected_value = None
        self.field.clear()
        self.value_changed.emit()

    def value(self):
        return self.selected_value



# =============================================================
# PREDICTION HISTORY PANEL
# =============================================================

class PredictionHistoryPanel(QWidget):

    refresh_requested = Signal()
    back_requested = Signal()

    PAGE_SIZE = 10

    STATUS_COLORS = {
        "critical": "#FF687A",
        "severe": "#FF687A",
        "warning": "#FFC66D",
        "caution": "#E6D477",
        "normal": "#68D6A4",
    }

    HEADERS = [
        "Record ID",
        "Dataset",
        "Engine ID",
        "Cycle",
        "Predicted RUL",
        "Health Status",
        "Recommendation",
        "Created At",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.records = []
        self.filtered_records = []
        self.current_page = 1
        self.total_pages = 1

        self.setObjectName("predictionHistoryPage")

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True,
        )

        self.setAutoFillBackground(False)

        self.setStyleSheet("""
            QWidget#predictionHistoryPage {
                background: transparent;
                border: none;
            }
        """)

        self._build_ui()
        self._connect_signals()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 17, 22, 19)
        root.setSpacing(13)

        self._build_header(root)
        self._build_statistics(root)
        self._build_filters(root)
        self._build_records(root)
        self._build_pagination(root)

    # ---------------------------------------------------------
    # HEADER
    # ---------------------------------------------------------

    def _build_header(self, root):
        header = GlassSurface()
        header.setMinimumHeight(88)
        header.setMaximumHeight(105)

        layout = QHBoxLayout(header)
        layout.setContentsMargins(17, 11, 17, 11)
        layout.setSpacing(9)

        layout.addWidget(make_heading_icon())

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)

        title = QLabel("PREDICTION HISTORY")
        title.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: 800;
            letter-spacing: .8px;
            background: transparent;
        """)

        subtitle = QLabel(
            "DATABASE INTELLIGENCE / HISTORICAL ENGINE ANALYSIS"
        )
        subtitle.setStyleSheet("""
            color: rgba(155,205,235,190);
            font-size: 8px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
        """)

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        layout.addLayout(title_layout, 1)

        self.export_csv_button = AnimatedActionButton(
            "csv",
            "EXPORT CSV",
            "Export filtered records as CSV",
            "#68D6A4",
        )

        self.export_pdf_button = AnimatedActionButton(
            "pdf",
            "EXPORT PDF",
            "Export filtered records as PDF",
            "#FF687A",
        )

        self.export_excel_button = AnimatedActionButton(
            "excel",
            "EXPORT EXCEL",
            "Export filtered records as Excel",
            "#68D6A4",
        )

        self.refresh_button = AnimatedActionButton(
            "refresh",
            "REFRESH",
            "Refresh prediction history",
            "#69D9FF",
        )

        self.back_button = AnimatedActionButton(
            "back",
            "BACK",
            "Return to the previous dashboard",
            "#B99AFF",
        )

        for button in (
            self.export_csv_button,
            self.export_pdf_button,
            self.export_excel_button,
            self.refresh_button,
            self.back_button,
        ):
            layout.addWidget(button)

        root.addWidget(header)

    # ---------------------------------------------------------
    # STATISTICS
    # ---------------------------------------------------------

    def _build_statistics(self, root):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(11)

        self.total_stat = HistoryStatistic(
            "TOTAL RECORDS",
            "history",
            "0",
            "#69D9FF",
        )

        self.engines_stat = HistoryStatistic(
            "ENGINES ANALYZED",
            "analyze",
            "0",
            "#A9C7E8",
        )

        self.critical_stat = HistoryStatistic(
            "CRITICAL / SEVERE",
            "conditions",
            "0",
            "#FF687A",
        )

        self.normal_stat = HistoryStatistic(
            "NORMAL RECORDS",
            "intelligence",
            "0",
            "#68D6A4",
        )

        for column, card in enumerate((
            self.total_stat,
            self.engines_stat,
            self.critical_stat,
            self.normal_stat,
        )):
            grid.addWidget(card, 0, column)
            grid.setColumnStretch(column, 1)

        root.addLayout(grid)

    # ---------------------------------------------------------
    # FILTER HELPERS
    # ---------------------------------------------------------

    @staticmethod
    def _style_section_heading(label):
        label.setStyleSheet("""
            color: #EAF7FF;
            font-size: 11px;
            font-weight: 900;
            letter-spacing: 1px;
            background: transparent;
        """)

    @staticmethod
    def _add_filter_group(grid, row, column, title, widget):
        container = QWidget()

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        label = QLabel(title)
        label.setStyleSheet("""
            color: #A9C5D9;
            font-size: 8px;
            font-weight: 900;
            letter-spacing: .5px;
            background: transparent;
        """)

        layout.addWidget(label)
        layout.addWidget(widget)

        grid.addWidget(container, row, column)

    @staticmethod
    def _make_range_widget(minimum, maximum):
        widget = QWidget()

        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)

        minimum.setFixedHeight(34)
        maximum.setFixedHeight(34)

        layout.addWidget(minimum, 1)
        layout.addWidget(maximum, 1)

        return widget

    # ---------------------------------------------------------
    # FILTER PANEL
    # ---------------------------------------------------------

    def _build_filters(self, root):
        panel = GlassSurface()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 13, 15, 13)
        layout.setSpacing(10)

        # RECORD SEARCH

        search_heading = QLabel("RECORD SEARCH")
        self._style_section_heading(search_heading)

        layout.addWidget(search_heading)

        search_row = QHBoxLayout()
        search_row.setSpacing(9)

        self.search_type = QComboBox()
        self.search_type.addItems([
            "ENGINE ID",
            "RECORD ID",
        ])

        style_glass_combo(
            self.search_type,
            width=145,
            height=36,
        )

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Enter engine ID..."
        )

        style_line_edit(self.search_input, 36)
        self.search_input.setClearButtonEnabled(True)

        self.search_button = FilterActionButton(
            "analyze",
            "SEARCH",
            "#69D9FF",
        )

        self.search_button.setMinimumWidth(118)
        self.search_button.setToolTip(
            "Search records using the selected identifier"
        )

        search_row.addWidget(self.search_type)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.search_button)

        layout.addLayout(search_row)

        # ADVANCED FILTERS

        advanced_heading = QLabel("ADVANCED FILTERS")
        self._style_section_heading(advanced_heading)

        layout.addWidget(advanced_heading)

        self.dataset_filter = QComboBox()
        self.dataset_filter.addItems([
            "ALL DATASETS",
            "FD001",
            "FD002",
            "FD003",
            "FD004",
        ])

        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "ALL CONDITIONS",
            "CRITICAL",
            "SEVERE WARNING",
            "WARNING",
            "CAUTION",
            "NORMAL",
        ])

        style_glass_combo(self.dataset_filter)
        style_glass_combo(self.status_filter)

        self.cycle_min_input = QLineEdit()
        self.cycle_max_input = QLineEdit()

        self.rul_min_input = QLineEdit()
        self.rul_max_input = QLineEdit()

        for field, placeholder in (
            (self.cycle_min_input, "Min"),
            (self.cycle_max_input, "Max"),
            (self.rul_min_input, "Min"),
            (self.rul_max_input, "Max"),
        ):
            field.setPlaceholderText(placeholder)

            field.setValidator(
                QDoubleValidator(
                    0.0,
                    1000000.0,
                    2,
                    field,
                )
            )

            style_line_edit(field)

        self.from_datetime = DateTimeField("Select from")
        self.to_datetime = DateTimeField("Select to")

        self.apply_filters_button = FilterActionButton(
            "filter",
            "APPLY",
            "#69D9FF",
        )

        self.reset_filters_button = FilterActionButton(
            "rotate-ccw",
            "RESET",
            "#A9C7E8",
        )

        # FIRST ROW

        first_row = QGridLayout()
        first_row.setHorizontalSpacing(10)
        first_row.setVerticalSpacing(5)

        self._add_filter_group(
            first_row,
            0,
            0,
            "DATASET",
            self.dataset_filter,
        )

        self._add_filter_group(
            first_row,
            0,
            1,
            "HEALTH STATUS",
            self.status_filter,
        )

        self._add_filter_group(
            first_row,
            0,
            2,
            "CYCLE RANGE",
            self._make_range_widget(
                self.cycle_min_input,
                self.cycle_max_input,
            ),
        )

        for column in range(3):
            first_row.setColumnStretch(column, 1)

        layout.addLayout(first_row)

        # SECOND ROW

        second_row = QGridLayout()
        second_row.setHorizontalSpacing(9)
        second_row.setVerticalSpacing(5)

        self._add_filter_group(
            second_row,
            0,
            0,
            "PREDICTED RUL RANGE",
            self._make_range_widget(
                self.rul_min_input,
                self.rul_max_input,
            ),
        )

        self._add_filter_group(
            second_row,
            0,
            1,
            "FROM DATE/TIME",
            self.from_datetime,
        )

        self._add_filter_group(
            second_row,
            0,
            2,
            "TO DATE/TIME",
            self.to_datetime,
        )

        actions = QWidget()

        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(5)

        actions_layout.addWidget(
            self.apply_filters_button
        )
        actions_layout.addWidget(
            self.reset_filters_button
        )

        self._add_filter_group(
            second_row,
            0,
            3,
            "ACTIONS",
            actions,
        )

        for column in range(4):
            second_row.setColumnStretch(column, 2)

        layout.addLayout(second_row)

        root.addWidget(panel)

    # ---------------------------------------------------------
    # RECORD TABLE
    # ---------------------------------------------------------

    def _build_records(self, root):
        panel = GlassSurface()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 13, 15, 13)
        layout.setSpacing(10)

        heading = QHBoxLayout()

        title = QLabel("PREDICTION RECORDS")
        title.setStyleSheet("""
            color: white;
            font-size: 12px;
            font-weight: 900;
            letter-spacing: 1.1px;
            background: transparent;
        """)

        self.result_count = QLabel("0 RECORDS")
        self.result_count.setStyleSheet("""
            color: #69D9FF;
            font-size: 11px;
            font-weight: 900;
            background: transparent;
        """)

        heading.addWidget(title)
        heading.addStretch(1)
        heading.addWidget(self.result_count)

        layout.addLayout(heading)

        self.table = QTableWidget(0, 8)

        self.table.setHorizontalHeaderLabels([
            "RECORD ID",
            "DATASET",
            "ENGINE ID",
            "CYCLE",
            "PREDICTED RUL",
            "HEALTH STATUS",
            "RECOMMENDATION",
            "CREATED AT",
        ])

        self.table.setAlternatingRowColors(True)

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )

        self.table.setSelectionMode(
            QTableWidget.SelectionMode.SingleSelection
        )

        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(49)
        self.table.setWordWrap(True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            6,
            QHeaderView.ResizeMode.Stretch,
        )

        header.setMinimumSectionSize(85)

        self.table.setStyleSheet("""
            QTableWidget {
                color: rgba(240,248,255,245);
                background: rgba(3,19,37,125);
                alternate-background-color: rgba(28,63,91,75);
                border: 1px solid rgba(160,215,245,65);
                border-radius: 9px;
                gridline-color: rgba(175,215,240,35);
                font-size: 12px;
                outline: none;
            }

            QHeaderView::section {
                color: #D9F0FF;
                background: rgba(37,91,128,185);
                border: none;
                border-right: 1px solid rgba(190,225,245,35);
                padding: 13px 8px;
                font-size: 10px;
                font-weight: 900;
            }

            QTableWidget::item {
                padding: 9px 7px;
                border-bottom: 1px solid rgba(180,215,240,25);
            }

            QTableWidget::item:selected {
                background: rgba(40,145,190,145);
                color: white;
            }

            QScrollBar:vertical {
                background: rgba(5,25,45,75);
                width: 9px;
                margin: 2px;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background: rgba(115,190,225,145);
                border-radius: 4px;
                min-height: 30px;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }

            QScrollBar:horizontal {
                background: rgba(5,25,45,75);
                height: 9px;
                margin: 2px;
                border-radius: 4px;
            }

            QScrollBar::handle:horizontal {
                background: rgba(115,190,225,145);
                border-radius: 4px;
                min-width: 30px;
            }
        """)

        self.empty_label = QLabel(
            "NO PREDICTION RECORDS FOUND"
        )

        self.empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.empty_label.setStyleSheet("""
            color: rgba(190,220,240,195);
            font-size: 14px;
            font-weight: 800;
            background: transparent;
            padding: 30px;
        """)

        self.table_opacity = QGraphicsOpacityEffect(
            self.table
        )

        self.table.setGraphicsEffect(
            self.table_opacity
        )

        self.table_fade = QPropertyAnimation(
            self.table_opacity,
            b"opacity",
            self,
        )

        self.table_fade.setDuration(260)
        self.table_fade.setStartValue(0.35)
        self.table_fade.setEndValue(1.0)

        self.table_fade.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty_label)

        root.addWidget(panel, 1)

    # ---------------------------------------------------------
    # PAGINATION
    # ---------------------------------------------------------

    @staticmethod
    def _make_button(text, accent):
        button = QPushButton(text)

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setMinimumHeight(39)

        button.setStyleSheet(f"""
            QPushButton {{
                color: white;
                background: rgba(22,65,96,145);
                border: 1px solid {accent};
                border-radius: 7px;
                padding: 8px 13px;
                font-size: 10px;
                font-weight: 900;
                letter-spacing: .5px;
            }}

            QPushButton:hover {{
                background: rgba(42,112,150,195);
            }}

            QPushButton:pressed {{
                background: rgba(15,48,76,220);
            }}

            QPushButton:disabled {{
                color: rgba(170,195,215,90);
                background: rgba(15,35,55,100);
                border: 1px solid rgba(130,165,190,45);
            }}
        """)

        return button

    def _build_pagination(self, root):
        self.pagination_panel = GlassSurface()
        self.pagination_panel.setMinimumHeight(65)

        layout = QHBoxLayout(self.pagination_panel)
        layout.setContentsMargins(15, 9, 15, 9)
        layout.setSpacing(13)

        self.entries_label = QLabel(
            "SHOWING 0–0 OF 0 ENTRIES"
        )

        self.entries_label.setStyleSheet("""
            color: #B7D2E7;
            font-size: 10px;
            font-weight: 800;
            background: transparent;
        """)

        self.previous_button = self._make_button(
            "‹  PREVIOUS",
            "#69D9FF",
        )

        self.page_slider = QSlider(
            Qt.Orientation.Horizontal
        )

        self.page_slider.setRange(1, 1)
        self.page_slider.setValue(1)
        self.page_slider.setMinimumWidth(180)
        self.page_slider.setMaximumWidth(360)
        self.page_slider.setSingleStep(1)
        self.page_slider.setPageStep(1)

        self.page_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: rgba(100,155,190,80);
                border-radius: 3px;
            }

            QSlider::sub-page:horizontal {
                background: #36BCEB;
                border-radius: 3px;
            }

            QSlider::handle:horizontal {
                background: #D9F5FF;
                border: 2px solid #55CFFF;
                width: 16px;
                height: 16px;
                margin: -7px 0;
                border-radius: 9px;
            }

            QSlider::handle:horizontal:hover {
                background: white;
                border: 2px solid #69D9FF;
            }
        """)

        self.page_label = QLabel("PAGE 1 / 1")
        self.page_label.setMinimumWidth(85)

        self.page_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.page_label.setStyleSheet("""
            color: #69D9FF;
            font-size: 11px;
            font-weight: 900;
            background: transparent;
        """)

        self.next_button = self._make_button(
            "NEXT  ›",
            "#69D9FF",
        )

        layout.addWidget(self.entries_label)
        layout.addStretch(1)
        layout.addWidget(self.previous_button)
        layout.addWidget(self.page_slider)
        layout.addWidget(self.page_label)
        layout.addWidget(self.next_button)

        root.addWidget(self.pagination_panel)

        self.pagination_panel.setVisible(False)

    # ---------------------------------------------------------
    # SIGNALS
    # ---------------------------------------------------------

    def _connect_signals(self):
        self.export_csv_button.clicked.connect(
            self.export_csv
        )

        self.export_pdf_button.clicked.connect(
            self.export_pdf
        )

        self.export_excel_button.clicked.connect(
            self.export_excel
        )

        self.refresh_button.clicked.connect(
            self.refresh_requested.emit
        )

        self.back_button.clicked.connect(
            self.back_requested.emit
        )

        self.apply_filters_button.clicked.connect(
            self.apply_filters
        )

        self.reset_filters_button.clicked.connect(
            self.reset_filters
        )

        self.search_button.clicked.connect(
            self.apply_filters
        )

        self.search_input.returnPressed.connect(
            self.apply_filters
        )

        self.search_type.currentTextChanged.connect(
            self._update_search_placeholder
        )

        self.previous_button.clicked.connect(
            self.previous_page
        )

        self.next_button.clicked.connect(
            self.next_page
        )

        self.page_slider.valueChanged.connect(
            self.go_to_page
        )

    def _update_search_placeholder(self, search_type):
        self.search_input.setPlaceholderText(
            "Enter engine ID..."
            if search_type == "ENGINE ID"
            else "Enter record ID..."
        )

        self.search_input.clear()

    # ---------------------------------------------------------
    # RECORDS / STATISTICS
    # ---------------------------------------------------------

    def set_records(self, records):
        self.records = list(records or [])

        self._update_statistics()
        self.apply_filters()

    def _update_statistics(self):
        total = len(self.records)

        engines = {
            str(record[2])
            for record in self.records
            if len(record) > 2
        }

        critical = 0
        normal = 0

        for record in self.records:
            if len(record) <= 5:
                continue

            status = str(record[5]).strip().lower()

            if "critical" in status or "severe" in status:
                critical += 1

            elif "normal" in status:
                normal += 1

        self.total_stat.set_value(total)
        self.engines_stat.set_value(len(engines))
        self.critical_stat.set_value(critical)
        self.normal_stat.set_value(normal)

    @staticmethod
    def _parse_optional_number(field):
        value = field.text().strip()

        if not value:
            return None

        try:
            return float(value)
        except ValueError:
            return None

    @staticmethod
    def _record_datetime(value):
        if isinstance(value, datetime):
            return value

        text = str(value).strip()

        formats = (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
            "%d-%m-%Y %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
        )

        for fmt in formats:
            try:
                return datetime.strptime(text, fmt)
            except (ValueError, TypeError):
                pass

        return None

    @staticmethod
    def _status_matches(record_status, selected_status):
        status = str(record_status).strip().lower()
        target = selected_status.strip().lower()

        if target == "all conditions":
            return True

        if target == "severe warning":
            return "severe" in status

        if target == "critical":
            return "critical" in status

        if target == "warning":
            return (
                "warning" in status
                and "severe" not in status
            )

        if target == "caution":
            return "caution" in status

        if target == "normal":
            return "normal" in status

        return target in status

    def _validate_filters(self):
        for minimum_field, maximum_field, label in (
            (
                self.cycle_min_input,
                self.cycle_max_input,
                "Cycle range",
            ),
            (
                self.rul_min_input,
                self.rul_max_input,
                "Predicted RUL range",
            ),
        ):
            minimum = self._parse_optional_number(
                minimum_field
            )

            maximum = self._parse_optional_number(
                maximum_field
            )

            if (
                minimum is not None
                and maximum is not None
                and minimum > maximum
            ):
                QMessageBox.warning(
                    self,
                    "Invalid Filter Range",
                    f"{label}: minimum cannot exceed maximum.",
                )
                return False

        start = self.from_datetime.value()
        end = self.to_datetime.value()

        if start and end and start > end:
            QMessageBox.warning(
                self,
                "Invalid Date Range",
                "The From date/time cannot be later than the To date/time.",
            )
            return False

        return True

    def apply_filters(self):
        if not self._validate_filters():
            return

        dataset = self.dataset_filter.currentText()
        status_filter = self.status_filter.currentText()

        query = self.search_input.text().strip().casefold()
        search_type = self.search_type.currentText()

        cycle_min = self._parse_optional_number(
            self.cycle_min_input
        )
        cycle_max = self._parse_optional_number(
            self.cycle_max_input
        )

        rul_min = self._parse_optional_number(
            self.rul_min_input
        )
        rul_max = self._parse_optional_number(
            self.rul_max_input
        )

        start_qdt = self.from_datetime.value()
        end_qdt = self.to_datetime.value()

        start_dt = start_qdt.toPython() if start_qdt else None
        end_dt = end_qdt.toPython() if end_qdt else None

        filtered = []

        for record in self.records:
            if len(record) < 8:
                continue

            if (
                dataset != "ALL DATASETS"
                and str(record[1]).upper() != dataset
            ):
                continue

            if (
                status_filter != "ALL CONDITIONS"
                and not self._status_matches(
                    record[5],
                    status_filter,
                )
            ):
                continue

            if query:
                value = (
                    record[2]
                    if search_type == "ENGINE ID"
                    else record[0]
                )

                if query not in str(value).casefold():
                    continue

            try:
                cycle = float(record[3])
                rul = float(record[4])
            except (TypeError, ValueError):
                continue

            if cycle_min is not None and cycle < cycle_min:
                continue

            if cycle_max is not None and cycle > cycle_max:
                continue

            if rul_min is not None and rul < rul_min:
                continue

            if rul_max is not None and rul > rul_max:
                continue

            if start_dt or end_dt:
                record_dt = self._record_datetime(record[7])

                if record_dt is None:
                    continue

                if start_dt and record_dt < start_dt:
                    continue

                if end_dt and record_dt > end_dt:
                    continue

            filtered.append(record)

        self.filtered_records = filtered
        self.current_page = 1

        self._update_pagination()
        self._populate_current_page()

    def reset_filters(self):
        for combo in (
            self.search_type,
            self.dataset_filter,
            self.status_filter,
        ):
            combo.blockSignals(True)

        self.search_type.setCurrentIndex(0)
        self.dataset_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)

        for combo in (
            self.search_type,
            self.dataset_filter,
            self.status_filter,
        ):
            combo.blockSignals(False)

        for field in (
            self.search_input,
            self.cycle_min_input,
            self.cycle_max_input,
            self.rul_min_input,
            self.rul_max_input,
        ):
            field.clear()

        self.from_datetime.clear()
        self.to_datetime.clear()

        self.apply_filters()

    # ---------------------------------------------------------
    # PAGINATION / TABLE
    # ---------------------------------------------------------

    def _update_pagination(self):
        total = len(self.filtered_records)

        self.total_pages = max(
            1,
            (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE,
        )

        self.current_page = min(
            self.current_page,
            self.total_pages,
        )

        self.page_slider.blockSignals(True)

        self.page_slider.setRange(
            1,
            self.total_pages,
        )

        self.page_slider.setValue(
            self.current_page
        )

        self.page_slider.blockSignals(False)

        self.pagination_panel.setVisible(
            total > self.PAGE_SIZE
        )

        self.previous_button.setEnabled(
            self.current_page > 1
        )

        self.next_button.setEnabled(
            self.current_page < self.total_pages
        )

        self.page_label.setText(
            f"PAGE {self.current_page} / {self.total_pages}"
        )

        start = (
            (self.current_page - 1) * self.PAGE_SIZE + 1
            if total else 0
        )

        end = (
            min(self.current_page * self.PAGE_SIZE, total)
            if total else 0
        )

        self.entries_label.setText(
            f"SHOWING {start:,}–{end:,} OF {total:,} ENTRIES"
        )

    def previous_page(self):
        if self.current_page > 1:
            self.go_to_page(self.current_page - 1)

    def next_page(self):
        if self.current_page < self.total_pages:
            self.go_to_page(self.current_page + 1)

    def go_to_page(self, page):
        page = max(
            1,
            min(int(page), self.total_pages),
        )

        if page == self.current_page:
            return

        self.current_page = page

        self._update_pagination()
        self._populate_current_page()

    def _populate_current_page(self):
        start = (
            (self.current_page - 1) * self.PAGE_SIZE
        )

        page_records = self.filtered_records[
            start:start + self.PAGE_SIZE
        ]

        self.table_fade.stop()
        self.table_opacity.setOpacity(0.35)
        self.table.setRowCount(0)

        for record in page_records:
            if len(record) < 8:
                continue

            values = [
                str(record[0]),
                str(record[1]),
                str(record[2]),
                str(record[3]),
                self._format_rul(record[4]),
                str(record[5]),
                str(record[6]),
                str(record[7]),
            ]

            row = self.table.rowCount()
            self.table.insertRow(row)

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)

                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )

                if column in (0, 2, 3, 4):
                    item.setTextAlignment(
                        Qt.AlignmentFlag.AlignCenter
                    )

                if column == 5:
                    lower = value.lower()

                    for key, color in self.STATUS_COLORS.items():
                        if key in lower:
                            item.setForeground(
                                QColor(color)
                            )
                            break

                self.table.setItem(
                    row,
                    column,
                    item,
                )

        self.result_count.setText(
            f"{len(self.filtered_records):,} MATCHING RECORDS"
        )

        has_records = self.table.rowCount() > 0

        self.table.setVisible(has_records)
        self.empty_label.setVisible(not has_records)

        self._update_pagination()

        if has_records:
            self.table_fade.start()
        else:
            self.table_opacity.setOpacity(1.0)

    @staticmethod
    def _format_rul(value):
        try:
            return f"{float(value):.2f} cycles"
        except (TypeError, ValueError):
            return str(value)

    # ---------------------------------------------------------
    # EXPORT HELPERS
    # ---------------------------------------------------------

    def _get_export_records(self):
        return [
            list(record[:8])
            for record in self.filtered_records
            if len(record) >= 8
        ]

    @staticmethod
    def _get_export_statistics(records):
        engines = {
            str(record[2])
            for record in records
        }

        critical = 0
        normal = 0

        for record in records:
            status = str(record[5]).strip().lower()

            if "critical" in status or "severe" in status:
                critical += 1

            elif "normal" in status:
                normal += 1

        return {
            "total": len(records),
            "engines": len(engines),
            "critical": critical,
            "normal": normal,
        }

    def _get_export_path(
        self,
        title,
        filename,
        file_filter,
        extension,
    ):
        path, _ = QFileDialog.getSaveFileName(
            self,
            title,
            filename,
            file_filter,
        )

        if not path:
            return None

        if not path.lower().endswith(extension):
            path += extension

        return path

    def _show_export_success(self, file_format, path):
        QMessageBox.information(
            self,
            f"{file_format} Export Complete",
            f"{file_format} file exported successfully:\n{path}",
        )

    def _show_export_error(self, file_format, error):
        QMessageBox.critical(
            self,
            f"{file_format} Export Failed",
            str(error),
        )

    # ---------------------------------------------------------
    # CSV EXPORT
    # ---------------------------------------------------------

    def export_csv(self):
        records = self._get_export_records()

        if not records:
            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        path = self._get_export_path(
            "Export Prediction History as CSV",
            "prediction_history.csv",
            "CSV Files (*.csv)",
            ".csv",
        )

        if not path:
            return

        try:
            with open(
                path,
                "w",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                writer = csv.writer(file)
                writer.writerow(self.HEADERS)
                writer.writerows(records)

            self._show_export_success("CSV", path)

        except Exception as error:
            self._show_export_error("CSV", error)

    # ---------------------------------------------------------
    # EXCEL EXPORT
    # ---------------------------------------------------------

    def export_excel(self):
        records = self._get_export_records()

        if not records:
            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        path = self._get_export_path(
            "Export Prediction History as Excel",
            "prediction_history.xlsx",
            "Excel Workbook (*.xlsx)",
            ".xlsx",
        )

        if not path:
            return

        try:
            from openpyxl import Workbook

            from openpyxl.styles import (
                Font,
                PatternFill,
                Border,
                Side,
                Alignment,
            )

            from openpyxl.utils import get_column_letter

            from openpyxl.worksheet.table import (
                Table,
                TableStyleInfo,
            )

            workbook = Workbook()

            sheet = workbook.active
            sheet.title = "Prediction History"

            sheet.append(self.HEADERS)

            for record in records:
                sheet.append(record)

            header_fill = PatternFill(
                "solid",
                fgColor="183D5B",
            )

            header_font = Font(
                name="Arial",
                bold=True,
                color="FFFFFF",
                size=10,
            )

            border_side = Side(
                style="thin",
                color="B7D9ED",
            )

            for cell in sheet[1]:
                cell.fill = header_fill
                cell.font = header_font

                cell.alignment = Alignment(
                    horizontal="center",
                    vertical="center",
                )

                cell.border = Border(
                    bottom=border_side
                )

            sheet.row_dimensions[1].height = 28

            for row_index in range(2, sheet.max_row + 1):
                for cell in sheet[row_index]:
                    cell.font = Font(
                        name="Arial",
                        size=10,
                        color="203448",
                    )

                    cell.alignment = Alignment(
                        vertical="center",
                        wrap_text=True,
                    )

                    if row_index % 2 == 0:
                        cell.fill = PatternFill(
                            "solid",
                            fgColor="EAF3F8",
                        )

                status_cell = sheet.cell(
                    row=row_index,
                    column=6,
                )

                status = str(
                    status_cell.value
                ).lower()

                if "critical" in status or "severe" in status:
                    fill, font_color = "FCE0E4", "C62845"

                elif "warning" in status:
                    fill, font_color = "FFF0D6", "A96B00"

                elif "caution" in status:
                    fill, font_color = "FFF8D9", "927600"

                elif "normal" in status:
                    fill, font_color = "DDF4E8", "187548"

                else:
                    fill, font_color = None, "203448"

                if fill:
                    status_cell.fill = PatternFill(
                        "solid",
                        fgColor=fill,
                    )

                status_cell.font = Font(
                    name="Arial",
                    size=10,
                    bold=True,
                    color=font_color,
                )

                sheet.row_dimensions[row_index].height = 25

            widths = [
                13, 13, 13, 12,
                18, 19, 55, 23,
            ]

            for index, width in enumerate(widths, start=1):
                sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width

            sheet.freeze_panes = "A2"

            if sheet.max_row >= 2:
                table = Table(
                    displayName="PredictionHistory",
                    ref=sheet.dimensions,
                )

                table.tableStyleInfo = TableStyleInfo(
                    name="TableStyleMedium2",
                    showFirstColumn=False,
                    showLastColumn=False,
                    showRowStripes=True,
                    showColumnStripes=False,
                )

                sheet.add_table(table)

            # SUMMARY SHEET

            summary = workbook.create_sheet("Summary")

            stats = self._get_export_statistics(records)

            summary["A1"] = (
                "AIRCRAFT ENGINE HEALTH MONITORING SYSTEM"
            )

            summary["A2"] = "PREDICTION HISTORY EXPORT"

            summary["A4"] = "Generated At"
            summary["B4"] = datetime.now().strftime(
                "%Y-%m-%d %H:%M:%S"
            )

            summary["A6"] = "Metric"
            summary["B6"] = "Value"

            rows = [
                ("Total Records", stats["total"]),
                ("Unique Engines", stats["engines"]),
                ("Critical / Severe", stats["critical"]),
                ("Normal Records", stats["normal"]),
            ]

            for row_number, (label, value) in enumerate(
                rows,
                start=7,
            ):
                summary.cell(row_number, 1, label)
                summary.cell(row_number, 2, value)

            for cell in summary[6]:
                cell.fill = header_fill
                cell.font = header_font

            summary.column_dimensions["A"].width = 32
            summary.column_dimensions["B"].width = 25

            summary["A1"].font = Font(
                name="Arial",
                size=15,
                bold=True,
                color="183D5B",
            )

            summary["A2"].font = Font(
                name="Arial",
                size=12,
                bold=True,
                color="287DA8",
            )

            workbook.save(path)

            self._show_export_success("Excel", path)

        except ImportError:
            QMessageBox.critical(
                self,
                "Missing Dependency",
                "Excel export requires openpyxl.\n\n"
                "Install it using:\npip install openpyxl",
            )

        except Exception as error:
            self._show_export_error("Excel", error)

    # ---------------------------------------------------------
    # PDF EXPORT
    # ---------------------------------------------------------

    def export_pdf(self):
        records = self._get_export_records()

        if not records:
            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        path = self._get_export_path(
            "Export Prediction History as PDF",
            "prediction_history_report.pdf",
            "PDF Files (*.pdf)",
            ".pdf",
        )

        if not path:
            return

        try:
            from reportlab.lib import colors

            from reportlab.lib.enums import (
                TA_CENTER,
                TA_LEFT,
            )

            from reportlab.lib.pagesizes import (
                landscape,
                A4,
            )

            from reportlab.lib.styles import (
                getSampleStyleSheet,
                ParagraphStyle,
            )

            from reportlab.lib.units import mm

            from reportlab.platypus import (
                SimpleDocTemplate,
                Paragraph,
                Spacer,
                Table,
                TableStyle,
            )

            stats = self._get_export_statistics(records)

            page_size = landscape(A4)

            document = SimpleDocTemplate(
                path,
                pagesize=page_size,
                rightMargin=12 * mm,
                leftMargin=12 * mm,
                topMargin=15 * mm,
                bottomMargin=17 * mm,
                title="Aircraft Engine Prediction History",
                author="Aircraft Health Monitoring System",
            )

            styles = getSampleStyleSheet()

            report_title = ParagraphStyle(
                "ReportTitle",
                parent=styles["Title"],
                fontName="Helvetica-Bold",
                fontSize=17,
                leading=21,
                textColor=colors.HexColor("#183D5B"),
                alignment=TA_CENTER,
                spaceAfter=5,
            )

            subtitle = ParagraphStyle(
                "ReportSubtitle",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#52748B"),
                alignment=TA_CENTER,
                spaceAfter=10,
            )

            section = ParagraphStyle(
                "SectionHeading",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                textColor=colors.HexColor("#183D5B"),
                spaceBefore=7,
                spaceAfter=7,
            )

            cell_style = ParagraphStyle(
                "TableCell",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=7,
                leading=9,
                textColor=colors.HexColor("#203448"),
                alignment=TA_LEFT,
            )

            header_style = ParagraphStyle(
                "TableHeader",
                parent=cell_style,
                fontName="Helvetica-Bold",
                fontSize=7,
                leading=9,
                textColor=colors.white,
                alignment=TA_CENTER,
            )

            story = [
                Paragraph(
                    "AIRCRAFT ENGINE HEALTH MONITORING SYSTEM",
                    report_title,
                ),

                Paragraph(
                    "PREDICTION HISTORY &amp; MAINTENANCE REPORT",
                    subtitle,
                ),

                Paragraph(
                    f"<b>Report generated:</b> "
                    f"{datetime.now():%d %B %Y | %H:%M:%S}",
                    styles["Normal"],
                ),

                Paragraph(
                    f"<b>Records included:</b> {len(records):,}",
                    styles["Normal"],
                ),

                Spacer(1, 7 * mm),

                Paragraph(
                    "EXECUTIVE SUMMARY",
                    section,
                ),
            ]

            summary_data = [
                [
                    "TOTAL RECORDS",
                    "ENGINES ANALYZED",
                    "CRITICAL / SEVERE",
                    "NORMAL RECORDS",
                ],
                [
                    str(stats["total"]),
                    str(stats["engines"]),
                    str(stats["critical"]),
                    str(stats["normal"]),
                ],
            ]

            summary_table = Table(
                summary_data,
                colWidths=[65 * mm] * 4,
            )

            summary_table.setStyle(TableStyle([
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#183D5B"),
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold",
                ),
                (
                    "FONTNAME",
                    (0, 1),
                    (-1, 1),
                    "Helvetica-Bold",
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "ALIGN",
                    (0, 0),
                    (-1, -1),
                    "CENTER",
                ),
                (
                    "BACKGROUND",
                    (0, 1),
                    (-1, 1),
                    colors.HexColor("#EAF3F8"),
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.5,
                    colors.HexColor("#B7D9ED"),
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    9,
                ),
            ]))

            story.extend([
                summary_table,
                Spacer(1, 6 * mm),
                Paragraph(
                    "PREDICTION RECORDS",
                    section,
                ),
            ])

            headers = [
                "RECORD ID",
                "DATASET",
                "ENGINE ID",
                "CYCLE",
                "PREDICTED RUL",
                "HEALTH STATUS",
                "RECOMMENDATION",
                "CREATED AT",
            ]

            table_data = [[
                Paragraph(escape(header), header_style)
                for header in headers
            ]]

            for record in records:
                table_data.append([
                    escape(str(record[0])),
                    escape(str(record[1])),
                    escape(str(record[2])),
                    escape(str(record[3])),
                    escape(self._format_rul(record[4])),
                    escape(str(record[5])),
                    Paragraph(
                        escape(str(record[6])),
                        cell_style,
                    ),
                    escape(str(record[7])),
                ])

            record_table = Table(
                table_data,
                colWidths=[
                    19 * mm,
                    16 * mm,
                    17 * mm,
                    15 * mm,
                    23 * mm,
                    25 * mm,
                    83 * mm,
                    35 * mm,
                ],
                repeatRows=1,
            )

            commands = [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#183D5B"),
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.35,
                    colors.HexColor("#C3D8E5"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "ALIGN",
                    (0, 0),
                    (5, -1),
                    "CENTER",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    4,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    4,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
            ]

            for row_index, record in enumerate(
                records,
                start=1,
            ):
                if row_index % 2 == 0:
                    commands.append((
                        "BACKGROUND",
                        (0, row_index),
                        (-1, row_index),
                        colors.HexColor("#EEF4F8"),
                    ))

                status = str(record[5]).lower()

                if (
                    "critical" in status
                    or "severe" in status
                ):
                    status_color = "#C62845"

                elif "warning" in status:
                    status_color = "#A96B00"

                elif "caution" in status:
                    status_color = "#927600"

                elif "normal" in status:
                    status_color = "#187548"

                else:
                    status_color = "#203448"

                commands.append((
                    "TEXTCOLOR",
                    (5, row_index),
                    (5, row_index),
                    colors.HexColor(status_color),
                ))

            record_table.setStyle(
                TableStyle(commands)
            )

            story.append(record_table)

            # FOOTER

            def draw_footer(canvas, doc):
                canvas.saveState()

                canvas.setStrokeColor(
                    colors.HexColor("#B7D9ED")
                )

                canvas.setLineWidth(0.5)

                canvas.line(
                    12 * mm,
                    12 * mm,
                    page_size[0] - 12 * mm,
                    12 * mm,
                )

                canvas.setFont("Helvetica", 7)

                canvas.setFillColor(
                    colors.HexColor("#52748B")
                )

                canvas.drawString(
                    12 * mm,
                    7 * mm,
                    "Aircraft Engine Health Monitoring System",
                )

                canvas.drawRightString(
                    page_size[0] - 12 * mm,
                    7 * mm,
                    f"Page {doc.page}",
                )

                canvas.restoreState()

            document.build(
                story,
                onFirstPage=draw_footer,
                onLaterPages=draw_footer,
            )

            self._show_export_success("PDF", path)

        except ImportError:
            QMessageBox.critical(
                self,
                "Missing Dependency",
                "PDF export requires ReportLab.\n\n"
                "Install it using:\npip install reportlab",
            )

        except Exception as error:
            self._show_export_error("PDF", error)