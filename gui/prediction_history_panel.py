import csv
from datetime import datetime

from PySide6.QtCore import (
    Qt, QRectF, QSize, Signal, QVariantAnimation,
    QPropertyAnimation, QEasingCurve, QDate, QTime, QDateTime, QTimer
)
from PySide6.QtGui import (
    QColor, QPen, QLinearGradient, QPalette,
    QIcon, QDoubleValidator, QIntValidator, QStandardItem,
)
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFrame, QLabel,
    QPushButton, QLineEdit, QComboBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QFileDialog,
    QGraphicsOpacityEffect,
    QDialog, QAbstractItemView,
    QSizePolicy, QMenu, QScrollArea,
)
from PySide6.QtCore import QByteArray
from PySide6.QtGui import QPainter, QPixmap, QTransform
from PySide6.QtSvg import QSvgRenderer
from gui.custom_icons import svg_icon
import re, json
from gui.glass_effect import GlassPanel

# =============================================================
# ICON / STYLE HELPERS
# =============================================================


def style_glass_combo(combo, width=None, height=34):
    combo.setFixedHeight(height)
    if width is not None:
        combo.setFixedWidth(width)

    combo.setMaxVisibleItems(8)
    combo.setCursor(Qt.CursorShape.PointingHandCursor)
    combo.setStyleSheet("""
        QComboBox {
            color: #F0F8FF;
            background-color: #0B243B;
            border: 1px solid rgba(105,190,225,125);
            border-radius: 7px;
            padding: 5px 28px 5px 10px;
            font-size: 10px;
            font-weight: 700;
        }
        QComboBox:hover, QComboBox:focus {
            border: 1px solid #69D9FF;
            background-color: #10334F;
        }
        QComboBox::drop-down {
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 25px;
            background-color: rgba(25,70,100,100);
            border: none;
            border-left: 1px solid rgba(135,195,228,65);
            border-top-right-radius: 7px;
            border-bottom-right-radius: 7px;
        }
        QComboBox QAbstractItemView {
            color: #EAF7FF;
            background: #0B243B;
            border: 1px solid #397FA3;
            outline: none;
            selection-background-color: #24658A;
            selection-color: white;
        }
    """)

    view = combo.view()
    view.setFrameShape(QFrame.Shape.NoFrame)
    view.setUniformItemSizes(True)
    view.setMouseTracking(True)
    view.setTextElideMode(Qt.TextElideMode.ElideRight)
    view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    view.setMinimumWidth(max(combo.width(), 145))
    view.setContentsMargins(0, 0, 0, 0)
    view.setViewportMargins(0, 0, 0, 0)

    # QComboBox creates a separate native popup container. Styling only the
    # item view leaves the container's frame/gutters under the Windows native
    # palette, which is the source of the recurring white strips.
    popup = view.window()
    popup.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    popup.setAutoFillBackground(True)
    popup_palette = popup.palette()
    for role in (
        QPalette.ColorRole.Window,
        QPalette.ColorRole.Base,
        QPalette.ColorRole.Button,
        QPalette.ColorRole.AlternateBase,
    ):
        popup_palette.setColor(role, QColor("#0B243B"))
    popup_palette.setColor(QPalette.ColorRole.WindowText, QColor("#EAF7FF"))
    popup_palette.setColor(QPalette.ColorRole.Text, QColor("#EAF7FF"))
    popup.setPalette(popup_palette)
    popup.setStyleSheet("""
        QFrame {
            background-color: #0B243B;
            color: #EAF7FF;
            border: 1px solid #397FA3;
            border-radius: 9px;
        }
        QFrame#qt_scrollarea_viewport,
        QWidget#qt_scrollarea_viewport {
            background-color: #0B243B;
            border: none;
            border-radius: 8px;
        }
    """)

    # Force the popup and its viewport to use the dark glass palette.
    # Without this, the native Windows style can paint white strips in the
    # unused viewport / scrollbar gutter of combo-box popups.
    view.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    view.setAutoFillBackground(True)
    view.viewport().setAutoFillBackground(True)
    popup_palette = view.palette()
    popup_palette.setColor(QPalette.ColorRole.Window, QColor("#0B243B"))
    popup_palette.setColor(QPalette.ColorRole.Base, QColor("#0B243B"))
    popup_palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#102F49"))
    popup_palette.setColor(QPalette.ColorRole.Text, QColor("#EAF7FF"))
    popup_palette.setColor(QPalette.ColorRole.WindowText, QColor("#EAF7FF"))
    popup_palette.setColor(QPalette.ColorRole.Highlight, QColor("#24658A"))
    popup_palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    view.setPalette(popup_palette)
    view.viewport().setPalette(popup_palette)
    view.viewport().setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
    view.viewport().setAutoFillBackground(True)
    view.setStyleSheet("""
        QAbstractItemView {
            color: #EAF7FF;
            background: #0B243B;
            border: none;
            border-radius: 8px;
            padding: 5px;
            outline: none;
            font-size: 10px;
            selection-background-color: #24658A;
            selection-color: white;
        }
        QAbstractItemView::item {
            min-height: 28px;
            padding: 5px 9px;
            border: none;
            border-radius: 5px;
        }
        QAbstractItemView::item:hover { background: #1B4968; }
        QAbstractItemView::item:selected { background: #24658A; }
        QAbstractItemView::corner { background: #0B243B; border: none; }
        QAbstractScrollArea, QAbstractScrollArea::viewport {
            background: #0B243B;
            border: none;
        }
        QScrollBar:vertical {
            background: #071B2D;
            width: 7px;
            margin: 4px 2px;
            border: none;
        }
        QScrollBar::handle:vertical {
            background: #397FA3;
            min-height: 25px;
            border-radius: 3px;
        }
        QScrollBar::handle:vertical:hover { background: #69D9FF; }
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
            height: 0;
            border: none;
            background: #0B243B;
        }
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
            background: #071B2D;
            border: none;
        }
        QScrollBar::corner { background: #0B243B; border: none; }
    """)


def style_line_edit(field, height=34):
    field.setFixedHeight(height)
    field.setStyleSheet("""
        QLineEdit {
            color: #F0F8FF;
            background: rgba(7,30,52,175);
            border: 1px solid rgba(150,205,235,95);
            border-radius: 7px;
            padding: 5px 9px;
            font-size: 10px;
            selection-background-color: rgba(40,145,190,180);
        }
        QLineEdit:focus { border: 1px solid #69D9FF; }
        QLineEdit:disabled { color: rgba(170,190,205,120); }
    """)


# =============================================================
# ACTION BUTTONS
# =============================================================

class FilterActionButton(QPushButton):
    def __init__(self, icon_name, text, accent, parent=None):
        super().__init__(text, parent)

        self.accent = accent

        # Use the project's custom SVG icon in the button's accent color.
        self.setIcon(svg_icon(icon_name, accent, 19))
        self.setIconSize(QSize(19, 19))

        self.setFixedHeight(36)
        self.setMinimumWidth(112)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self.setStyleSheet(f"""
            QPushButton {{
                color: {accent};
                background-color: rgba(12, 38, 62, 105);
                border: 1px solid {accent};
                border-radius: 9px;
                padding: 5px 10px;
                font-size: 10px;
                font-weight: 900;
                spacing: 7px;
            }}

            QPushButton:hover {{
                color: #FFFFFF;
                background-color: #235573;
                border: 1px solid {accent};
            }}

            QPushButton:pressed {{
                background-color: #143C58;
                border: 1px solid {accent};
            }}

            QPushButton:disabled {{
                color: rgba(170, 190, 205, 120);
                background-color: rgba(12, 25, 40, 65);
                border: 1px solid rgba(130, 155, 175, 65);
            }}
        """)


# =============================================================
# GLASS SURFACES AND STATISTICS
# =============================================================

class GlassSurface(GlassPanel):

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True
        )
        self.setStyleSheet("background: transparent;")

class HistoryStatistic(GlassSurface):
    """Glass statistic card with a left-aligned heading and right-aligned value."""

    def __init__(
        self,
        title,
        icon_name,
        value="0",
        accent="#69D9FF",
        description="",
        parent=None,
    ):
        super().__init__(parent)

        self.accent = QColor(accent)
        self.current_value = 0

        self.animation = QVariantAnimation(self)
        self.animation.setDuration(650)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.animation.valueChanged.connect(
            self._update_animated_value
        )

        self.setMinimumHeight(92)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 10, 13, 9)
        layout.setSpacing(5)

        # TOP ROW: ICON + TITLE LEFT, VALUE RIGHT
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(7)

        icon = QLabel()
        icon.setFixedSize(25, 25)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(
            svg_icon(icon_name, accent, 23).pixmap(23, 23)
        )
        icon.setStyleSheet("background: transparent; border: none;")

        self.title_label = QLabel(title)
        self.title_label.setWordWrap(False)
        self.title_label.setMinimumWidth(0)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #EAF7FF;
                font-size: 12px;
                font-weight: 900;
                letter-spacing: 0.35px;
                background: transparent;
                border: none;
            }
        """)

        self.value_label = QLabel(str(value))
        self.value_label.setMinimumWidth(42)
        self.value_label.setAlignment(
            Qt.AlignmentFlag.AlignRight |
            Qt.AlignmentFlag.AlignVCenter
        )
        self.value_label.setStyleSheet(f"""
            QLabel {{
                color: {accent};
                font-size: 32px;
                font-weight: 900;
                background: transparent;
                border: none;
            }}
        """)

        top_row.addWidget(
            icon,
            0,
            Qt.AlignmentFlag.AlignVCenter
        )
        top_row.addWidget(
            self.title_label,
            1,
            Qt.AlignmentFlag.AlignVCenter
        )
        top_row.addWidget(
            self.value_label,
            0,
            Qt.AlignmentFlag.AlignRight |
            Qt.AlignmentFlag.AlignVCenter
        )

        layout.addLayout(top_row)

        # DESCRIPTION
        self.description_label = QLabel(description)
        self.description_label.setWordWrap(False)
        self.description_label.setStyleSheet("""
            QLabel {
                color: rgba(190, 218, 238, 205);
                font-size: 9px;
                font-weight: 600;
                letter-spacing: 0.15px;
                background: transparent;
                border: none;
            }
        """)

        layout.addWidget(
            self.description_label,
            0,
            Qt.AlignmentFlag.AlignLeft
        )

    def paintEvent(self, event):
        GlassPanel.paintEvent(self, event)

    def _update_animated_value(self, value):
        self.value_label.setText(f"{round(value):,}")

    def set_value(self, value, animate=True, from_zero=False):
        if value is None:
            self.animation.stop()
            self.current_value = None
            self.value_label.setText("—")
            return

        try:
            value = int(value)
        except (TypeError, ValueError):
            self.animation.stop()
            self.current_value = None
            self.value_label.setText("—")
            return

        if not animate:
            self.animation.stop()
            self.current_value = value
            self.value_label.setText(f"{value:,}")
            return

        self.animation.stop()

        start_value = (
            0
            if from_zero or self.current_value is None
            else self.current_value
        )

        if from_zero or self.current_value is None:
            self.value_label.setText("0")

        self.animation.setStartValue(start_value)
        self.animation.setEndValue(value)
        self.animation.start()

        self.current_value = value

# =============================================================
# COMPACT CALENDAR DROPDOWN
# =============================================================

class CompactCalendarComboBox(QComboBox):
    """Calendar combo with a dedicated blank row after its final real value."""

    ROW_HEIGHT = 30
    POPUP_BORDER = 2

    def add_bottom_spacer_row(self):
        """Append one visible, disabled blank row after the final option."""
        model = self.model()
        if model.rowCount() and model.index(model.rowCount() - 1, 0).data() == "":
            return

        spacer = QStandardItem("")
        spacer.setFlags(Qt.ItemFlag.NoItemFlags)
        spacer.setSizeHint(QSize(0, self.ROW_HEIGHT))
        model.appendRow(spacer)

    def showPopup(self):
        super().showPopup()

        view = self.view()
        popup = view.window()
        visible_rows = min(max(1, self.count()), self.maxVisibleItems())

        # The final blank model row is intentional: it creates a real row
        # beneath the final value, so the last value is no longer hidden by
        # the popup's lower edge.
        view.setSpacing(0)
        view.setUniformItemSizes(True)
        view.setVerticalScrollMode(
            QAbstractItemView.ScrollMode.ScrollPerPixel
        )
        view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        view.setContentsMargins(0, 0, 0, 0)
        # The disabled spacer is included in count(), and therefore occupies
        # the extra bottom row as an actual item in the popup view.
        view.setFixedHeight(visible_rows * self.ROW_HEIGHT)
        view.setMinimumWidth(self.width())
        view.setMaximumWidth(self.width())

        popup.setContentsMargins(0, 0, 0, 0)
        if popup.layout() is not None:
            popup.layout().setContentsMargins(0, 0, 0, 0)
            popup.layout().setSpacing(0)
        popup.setFixedSize(
            self.width() + self.POPUP_BORDER,
            visible_rows * self.ROW_HEIGHT + self.POPUP_BORDER,
        )

        # Keep the currently selected item visible without Qt's default
        # centered-popup behavior leaving unused space above or below it.
        current_index = self.currentIndex()
        if current_index >= 0:
            view.scrollTo(
                self.model().index(current_index, self.modelColumn()),
                QAbstractItemView.ScrollHint.PositionAtTop,
            )

        screen = self.screen()
        if screen is None:
            return
        available = screen.availableGeometry()
        below = self.mapToGlobal(self.rect().bottomLeft())
        above_y = self.mapToGlobal(self.rect().topLeft()).y() - popup.height()

        x = below.x()
        y = below.y()
        if y + popup.height() > available.bottom() + 1:
            y = above_y
        if y < available.top():
            y = available.top()
        if x + popup.width() > available.right() + 1:
            x = available.right() - popup.width() + 1
        if x < available.left():
            x = available.left()
        popup.move(x, y)


# =============================================================
# CUSTOM GLASS DATE / TIME PICKER
# =============================================================

class GlassDateTimeDialog(QDialog):
    MONTHS = (
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December",
    )
    WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
    MIN_YEAR = 2000
    POPUP_VISIBLE_ITEMS = 5

    def __init__(self, initial_value=None, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Date and Time")
        self.setFixedSize(390, 560)
        self.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(False)

        current_date = QDate.currentDate()
        self.initial_value = (
            initial_value
            if isinstance(initial_value, QDateTime) and initial_value.isValid()
            else QDateTime.currentDateTime()
        )
        self.selected_date = self.initial_value.date()
        minimum_date = QDate(self.MIN_YEAR, 1, 1)
        if self.selected_date < minimum_date:
            self.selected_date = minimum_date
        if self.selected_date > current_date:
            self.selected_date = current_date

        self.date_buttons = []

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
            QLabel { color: #EAF7FF; background: transparent; }
        """)

        header = QHBoxLayout()
        header.setSpacing(8)
        heading_icon = QLabel("◈")
        heading_icon.setFixedWidth(23)
        heading_icon.setStyleSheet(
            "color:#69D9FF;font-size:20px;font-weight:900;"
        )
        heading = QLabel("SELECT DATE & TIME")
        heading.setStyleSheet(
            "color:white;font-size:12px;font-weight:900;letter-spacing:1px;"
        )
        header.addWidget(heading_icon)
        header.addWidget(heading)
        header.addStretch(1)
        layout.addLayout(header)

        description = QLabel("Choose a date and configure the time")
        description.setStyleSheet(
            "color:#86AFC9;font-size:9px;font-weight:600;"
        )
        layout.addWidget(description)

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

        self.month_combo = CompactCalendarComboBox()
        self.month_combo.addItems(self.MONTHS)
        self.year_combo = CompactCalendarComboBox()
        self.year_combo.addItems([
            str(year) for year in range(self.MIN_YEAR, current_date.year() + 1)
        ])
        self.month_combo.setCurrentIndex(self.selected_date.month() - 1)
        self.year_combo.setCurrentText(str(self.selected_date.year()))
        self.month_combo.setMinimumWidth(150)
        self.year_combo.setMinimumWidth(100)
        self._style_picker_combo(self.month_combo)
        self._style_picker_combo(self.year_combo)
        date_row.addWidget(self.month_combo, 1)
        date_row.addWidget(self.year_combo)
        layout.addWidget(date_container)

        weekday_grid = QGridLayout()
        weekday_grid.setContentsMargins(2, 0, 2, 0)
        weekday_grid.setHorizontalSpacing(4)
        for column, weekday in enumerate(self.WEEKDAYS):
            label = QLabel(weekday)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setMinimumHeight(23)
            label.setStyleSheet("""
                color:#69CBEF;font-size:8px;font-weight:900;
                letter-spacing:.5px;
            """)
            weekday_grid.addWidget(label, 0, column)
            weekday_grid.setColumnStretch(column, 1)
        layout.addLayout(weekday_grid)

        self.date_grid = QGridLayout()
        self.date_grid.setContentsMargins(2, 0, 2, 0)
        self.date_grid.setHorizontalSpacing(4)
        self.date_grid.setVerticalSpacing(4)
        for column in range(7):
            self.date_grid.setColumnStretch(column, 1)

        for row in range(6):
            self.date_grid.setRowMinimumHeight(row, 29)
            for column in range(7):
                button = QPushButton()
                button.setMinimumSize(0, 29)
                button.setMaximumHeight(29)
                button.setSizePolicy(
                    QSizePolicy.Policy.Expanding,
                    QSizePolicy.Policy.Fixed,
                )
                button.setCursor(Qt.CursorShape.PointingHandCursor)
                button.clicked.connect(
                    lambda checked=False, cell=button:
                    self._select_date_from_button(cell)
                )
                self.date_grid.addWidget(button, row, column)
                self.date_buttons.append(button)
        layout.addLayout(self.date_grid)

        self.selected_date_label = QLabel()
        self.selected_date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.selected_date_label.setFixedHeight(28)
        self.selected_date_label.setStyleSheet("""
            QLabel {
                color:#8FE3FF;background:rgba(25,83,117,100);
                border:1px solid rgba(105,190,225,85);
                border-radius:6px;font-size:9px;font-weight:800;
            }
        """)
        layout.addWidget(self.selected_date_label)

        time_heading = QLabel("TIME CONFIGURATION")
        time_heading.setStyleSheet(
            "color:#A9C5D9;font-size:9px;font-weight:900;letter-spacing:.8px;"
        )
        layout.addWidget(time_heading)

        time_row = QHBoxLayout()
        time_row.setSpacing(7)
        initial_time = self.initial_value.time()
        hour_12 = initial_time.hour() % 12 or 12
        period = "PM" if initial_time.hour() >= 12 else "AM"

        self.hour_combo = CompactCalendarComboBox()
        self.hour_combo.addItems([f"{hour:02d}" for hour in range(1, 13)])
        self.hour_combo.setCurrentText(f"{hour_12:02d}")
        self.minute_combo = CompactCalendarComboBox()
        self.minute_combo.addItems([f"{minute:02d}" for minute in range(60)])
        self.minute_combo.setCurrentText(f"{initial_time.minute():02d}")
        self.second_combo = CompactCalendarComboBox()
        self.second_combo.addItems([f"{second:02d}" for second in range(60)])
        self.second_combo.setCurrentText(f"{initial_time.second():02d}")
        self.period_combo = CompactCalendarComboBox()
        self.period_combo.addItems(["AM", "PM"])
        self.period_combo.setCurrentText(period)

        # Add one genuine blank row after the final real value in every
        # calendar/time dropdown. The row is disabled and cannot be selected.
        for combo in (
            self.month_combo, self.year_combo,
            self.hour_combo, self.minute_combo,
            self.second_combo, self.period_combo,
        ):
            combo.add_bottom_spacer_row()

        for combo in (
            self.hour_combo, self.minute_combo,
            self.second_combo, self.period_combo,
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
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            label.setStyleSheet(
                "color:#86AFC9;font-size:8px;font-weight:900;"
            )
            combo.setFixedWidth(width)
            column.addWidget(label)
            column.addWidget(combo)
            time_row.addLayout(column)
        time_row.addStretch(1)
        layout.addLayout(time_row)

        self.time_validation_label = QLabel()
        self.time_validation_label.setMinimumHeight(15)
        self.time_validation_label.setStyleSheet(
            "color:#FF8996;font-size:8px;font-weight:700;background:transparent;"
        )
        layout.addWidget(self.time_validation_label)

        buttons = QHBoxLayout()
        buttons.setSpacing(9)
        buttons.addStretch(1)
        self.cancel_button = QPushButton("CANCEL")
        self.cancel_button.setFixedSize(92, 34)
        self.confirm_button = QPushButton("CONFIRM")
        self.confirm_button.setFixedSize(105, 34)
        for button in (self.cancel_button, self.confirm_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.cancel_button.setStyleSheet("""
            QPushButton {
                color:#BBD2E2;background:rgba(30,65,89,155);
                border:1px solid rgba(135,180,210,100);
                border-radius:7px;font-size:9px;font-weight:900;
            }
            QPushButton:hover {
                color:white;background:rgba(55,91,118,200);
                border-color:#A9D9F0;
            }
        """)
        self.confirm_button.setStyleSheet("""
            QPushButton {
                color:#061C2E;background:#69D9FF;
                border:1px solid #A8EDFF;border-radius:7px;
                font-size:9px;font-weight:900;
            }
            QPushButton:hover { background:#A2E9FF; }
            QPushButton:pressed { background:#36BCEB; }
            QPushButton:disabled {
                color:#58788C;background:#24465D;border-color:#45677D;
            }
        """)
        buttons.addWidget(self.cancel_button)
        buttons.addWidget(self.confirm_button)
        layout.addLayout(buttons)

        self.month_combo.currentIndexChanged.connect(self._on_month_changed)
        self.year_combo.currentIndexChanged.connect(self._on_year_changed)
        self.cancel_button.clicked.connect(self.reject)
        self.confirm_button.clicked.connect(self._confirm_if_valid)

        for combo in (
            self.hour_combo, self.minute_combo,
            self.second_combo, self.period_combo,
        ):
            combo.currentTextChanged.connect(self._update_confirm_state)

        self._refresh_calendar()
        self._update_confirm_state()


    @staticmethod
    def _make_panel_heading(title_text, subtitle_text):
        """Create a heading using the Engine Control reference design."""

        container = QWidget()
        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        icon_label = QLabel()
        icon_label.setFixedSize(27, 27)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setPixmap(
            svg_icon("intelligence", "#69D9FF", 25).pixmap(27, 27)
        )
        icon_label.setStyleSheet(
            "background:transparent;border:none;"
        )

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        title = QLabel(title_text)
        title.setStyleSheet("""
            color:#F0F8FF;
            font-size:14px;
            font-weight:800;
            letter-spacing:0.8px;
            background:transparent;
            border:none;
        """)

        subtitle = QLabel(subtitle_text)
        subtitle.setStyleSheet("""
            color:rgba(155,205,235,190);
            font-size:8px;
            font-weight:700;
            letter-spacing:1px;
            background:transparent;
            border:none;
        """)

        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)

        layout.addWidget(icon_label)
        layout.addLayout(text_layout)
        layout.addStretch(1)

        return container

    @staticmethod
    def _style_picker_combo(combo):
        combo.setFixedHeight(34)
        combo.setCursor(Qt.CursorShape.PointingHandCursor)
        combo.setMaxVisibleItems(GlassDateTimeDialog.POPUP_VISIBLE_ITEMS)
        combo.setStyleSheet("""
            QComboBox {
                color:#F0F8FF;background:#0B2942;
                border:1px solid rgba(105,190,225,125);
                border-radius:6px;padding:4px 19px 4px 8px;
                font-size:10px;font-weight:800;
            }
            QComboBox:hover,QComboBox:focus {
                border:1px solid #69D9FF;background:#123B59;
            }
            QComboBox::drop-down {
                width:20px;border:none;
                background:rgba(25,70,100,100);
                border-left:1px solid rgba(135,195,228,65);
            }
            QComboBox QAbstractItemView {
                color:#EAF7FF;background:#0B243B;
                border:1px solid #397FA3;outline:none;padding:0px;
                font-size:10px;font-weight:700;
                selection-background-color:#24658A;
                selection-color:white;
            }
            QComboBox QAbstractItemView::item {
                color:#EAF7FF;background:#0B243B;
                height:30px;min-height:30px;max-height:30px;
                padding:0px 8px;margin:0px;border:none;
            }
            QComboBox QAbstractItemView::item:hover { background:#1B4968; }
            QComboBox QAbstractItemView::item:selected { background:#24658A; }
            QScrollBar:vertical {
                background:#071B2D;width:8px;margin:2px;border:none;
            }
            QScrollBar::handle:vertical {
                background:#397FA3;min-height:24px;border-radius:4px;
            }
            QScrollBar::handle:vertical:hover { background:#69D9FF; }
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {
                height:0;border:none;
            }
        """)
        view = combo.view()
        view.setFrameShape(QFrame.Shape.NoFrame)
        view.setUniformItemSizes(True)
        view.setMouseTracking(True)
        view.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        view.setSpacing(0)
        view.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        view.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        view.setTextElideMode(Qt.TextElideMode.ElideRight)
        visible_rows = min(
            max(1, combo.count()),
            GlassDateTimeDialog.POPUP_VISIBLE_ITEMS,
        )
        # The additional blank row is a real disabled model item, not a
        # guessed pixel margin, so it appears below the final option.
        view.setFixedHeight(
            visible_rows * CompactCalendarComboBox.ROW_HEIGHT
        )
        view.setMinimumWidth(combo.width())
        view.setMaximumWidth(combo.width())
        # Force every layer of the native Qt popup to use the same dark
        # palette. Styling only the item view leaves the popup frame/viewport
        # palette white on some Windows Fusion/Windows styles.
        dark = QColor("#0B243B")
        palette = view.palette()
        palette.setColor(palette.ColorRole.Base, dark)
        palette.setColor(palette.ColorRole.Window, dark)
        palette.setColor(palette.ColorRole.Button, dark)
        palette.setColor(palette.ColorRole.Text, QColor("#EAF7FF"))
        palette.setColor(palette.ColorRole.WindowText, QColor("#EAF7FF"))
        view.setPalette(palette)
        view.setAutoFillBackground(True)
        view.viewport().setPalette(palette)
        view.viewport().setAutoFillBackground(True)
        view.setStyleSheet("""
            QAbstractItemView {
                color:#EAF7FF;
                background-color:#0B243B;
                border:0px;
                outline:0px;
                padding:0px;
                margin:0px;
            }
            QAbstractItemView::viewport {
                background-color:#0B243B;
                border:0px;
                padding:0px;
                margin:0px;
            }
            QAbstractItemView::item {
                color:#EAF7FF;
                background-color:#0B243B;
                height:30px;
                min-height:30px;
                max-height:30px;
                padding:0px 8px;
                margin:0px;
                border:0px;
            }
            QAbstractItemView::item:hover { background-color:#1B4968; }
            QAbstractItemView::item:selected { background-color:#24658A; }
            QScrollBar:vertical {
                background:#071B2D;
                width:8px;
                margin:0px;
                border:0px;
            }
            QScrollBar::handle:vertical {
                background:#397FA3;
                min-height:24px;
                border-radius:4px;
            }
            QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical,
            QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical {
                background:#071B2D;
                border:0px;
                height:0px;
            }
            QScrollBar::corner { background:#0B243B; }
        """)

        popup = view.window()
        popup.setWindowFlags(
            Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint
        )
        popup.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)
        popup.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, False)
        popup.setAutoFillBackground(True)
        popup.setContentsMargins(0, 0, 0, 0)
        popup_palette = popup.palette()
        popup_palette.setColor(popup_palette.ColorRole.Window, dark)
        popup_palette.setColor(popup_palette.ColorRole.Base, dark)
        popup.setPalette(popup_palette)
        popup.setStyleSheet("""
            QFrame {
                color:#EAF7FF;
                background-color:#0B243B;
                border:1px solid #397FA3;
                border-radius:5px;
                margin:0px;
                padding:0px;
            }
            QWidget { background-color:#0B243B; }
        """)
        if popup.layout() is not None:
            popup.layout().setContentsMargins(0, 0, 0, 0)
            popup.layout().setSpacing(0)

    def _on_month_changed(self, month_index):
        if month_index < 0:
            return
        year = self.selected_date.year()
        month = month_index + 1
        day = min(
            self.selected_date.day(),
            QDate(year, month, 1).daysInMonth(),
        )
        candidate = QDate(year, month, day)
        candidate = min(candidate, QDate.currentDate())
        candidate = max(candidate, QDate(self.MIN_YEAR, 1, 1))
        self.selected_date = candidate
        self._refresh_calendar()
        self._update_confirm_state()

    def _on_year_changed(self, year_index):
        if year_index < 0:
            return
        year_text = self.year_combo.itemText(year_index)
        try:
            year = int(year_text)
        except ValueError:
            return
        month = self.selected_date.month()
        day = min(
            self.selected_date.day(),
            QDate(year, month, 1).daysInMonth(),
        )
        candidate = QDate(year, month, day)
        candidate = min(candidate, QDate.currentDate())
        candidate = max(candidate, QDate(self.MIN_YEAR, 1, 1))
        self.selected_date = candidate
        self._refresh_calendar()
        self._update_confirm_state()

    def _refresh_calendar(self):
        year, month = self.selected_date.year(), self.selected_date.month()
        self.month_combo.blockSignals(True)
        self.year_combo.blockSignals(True)
        self.month_combo.setCurrentIndex(month - 1)
        self.year_combo.setCurrentText(str(year))
        self.month_combo.blockSignals(False)
        self.year_combo.blockSignals(False)

        self.selected_date_label.setText(
            self.selected_date.toString("dddd, dd MMMM yyyy")
        )
        first_day = QDate(year, month, 1)
        grid_start = first_day.addDays(-(first_day.dayOfWeek() - 1))
        today = QDate.currentDate()
        minimum_date = QDate(self.MIN_YEAR, 1, 1)

        for index, button in enumerate(self.date_buttons):
            date = grid_start.addDays(index)
            button.setText(str(date.day()))
            button.setProperty("calendarDate", date.toString("yyyy-MM-dd"))
            is_current_month = date.month() == month and date.year() == year
            is_selected = date == self.selected_date
            is_today = date == today

            if is_selected:
                style = """
                    QPushButton {
                        color:#041D2D;background:#69D9FF;
                        border:1px solid #B4F0FF;border-radius:7px;
                        font-size:10px;font-weight:900;
                    }
                    QPushButton:hover { background:#A2E9FF;border:1px solid white; }
                """
            elif is_today:
                style = """
                    QPushButton {
                        color:#8FE3FF;background:rgba(29,102,139,110);
                        border:1px solid #69D9FF;border-radius:7px;
                        font-size:10px;font-weight:900;
                    }
                    QPushButton:hover { color:white;background:#24658A; }
                """
            elif is_current_month:
                style = """
                    QPushButton {
                        color:#DCEFFC;background:rgba(17,49,74,115);
                        border:1px solid rgba(105,190,225,30);
                        border-radius:7px;font-size:10px;font-weight:700;
                    }
                    QPushButton:hover {
                        color:white;background:#1B4968;border:1px solid #69D9FF;
                    }
                    QPushButton:pressed { background:#24658A; }
                """
            else:
                style = """
                    QPushButton {
                        color:#617F96;background:rgba(8,29,47,80);
                        border:1px solid transparent;border-radius:7px;
                        font-size:10px;font-weight:600;
                    }
                    QPushButton:hover {
                        color:#BDEEFF;background:rgba(27,73,104,160);
                        border:1px solid rgba(105,217,255,130);
                    }
                """
            button.setStyleSheet(style)
            button.setEnabled(minimum_date <= date <= today)

    def _select_date_from_button(self, button):
        date_string = button.property("calendarDate")
        if not date_string:
            return
        date = QDate.fromString(date_string, "yyyy-MM-dd")
        if not date.isValid():
            return
        if not QDate(self.MIN_YEAR, 1, 1) <= date <= QDate.currentDate():
            return
        self.selected_date = date
        self._refresh_calendar()
        self._update_confirm_state()

    def selected_datetime(self):
        hour = int(self.hour_combo.currentText())
        minute = int(self.minute_combo.currentText())
        second = int(self.second_combo.currentText())
        period = self.period_combo.currentText()
        if period == "AM":
            hour_24 = 0 if hour == 12 else hour
        else:
            hour_24 = 12 if hour == 12 else hour + 12
        return QDateTime(
            self.selected_date,
            QTime(hour_24, minute, second),
        )

    def _update_confirm_state(self, *_):
        selected = self.selected_datetime()
        now = QDateTime.currentDateTime()
        is_future = selected > now
        self.confirm_button.setEnabled(not is_future)
        self.time_validation_label.setText(
            "Future date/time cannot be selected." if is_future else ""
        )

    def _confirm_if_valid(self):
        self._update_confirm_state()
        if self.confirm_button.isEnabled():
            self.accept()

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
                border-top-right-radius:0;
                border-bottom-right-radius:0;
            }
            """
        )

        self.button = QPushButton()
        self.button.setFixedSize(35, 34)
        self.button.setIcon(svg_icon("calendar", "#69D9FF", 18))
        self.button.setIconSize(QSize(18, 18))
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.setStyleSheet("""
            QPushButton {
                background:rgba(7,30,52,175);
                border:1px solid rgba(150,205,235,95);
                border-left:none;border-radius:0 7px 7px 0;
            }
            QPushButton:hover {
                background:rgba(30,82,112,190);border-color:#69D9FF;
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

        dialog = GlassDateTimeDialog(self.selected_value, self.window())
        self._picker_dialog = dialog
        dialog.finished.connect(
            lambda result, picker=dialog:
            self._picker_finished(picker, result)
        )

        global_pos = self.mapToGlobal(self.rect().bottomLeft())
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
                self.selected_value.toString("yyyy-MM-dd hh:mm:ss AP")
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
# ROUNDED, SILENT DELETE CONFIRMATION
# =============================================================

class DeleteConfirmationDialog(QDialog):
    """Application-styled confirmation dialog without native alert sounds."""

    def __init__(self, title, message, details, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMinimumWidth(390)

        self.setStyleSheet("background: transparent; border: none;")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        surface = QFrame()
        surface.setObjectName("deleteConfirmationSurface")
        surface.setStyleSheet("""
            QFrame#deleteConfirmationSurface {
                background-color: #0B2035;
                border: 1px solid #547F9C;
                border-radius: 13px;
            }
            QLabel { background: transparent; border: 0; border-radius: 0; }
        """)
        outer.addWidget(surface)

        layout = QVBoxLayout(surface)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)

        heading_row = QHBoxLayout()
        icon_label = QLabel("!")
        icon_label.setFixedSize(32, 32)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet("""
            QLabel {
                color: #FF8997;
                background: rgba(255, 104, 122, 28);
                border: 1px solid #FF687A;
                border-radius: 16px;
                font-size: 17px;
                font-weight: 900;
            }
        """)
        title_label = QLabel(title)
        title_label.setWordWrap(True)
        title_label.setStyleSheet("""
            QLabel {
                color: #F0F8FF;
                font-size: 13px;
                font-weight: 900;
                letter-spacing: 0.5px;
            }
        """)
        heading_row.addWidget(icon_label)
        heading_row.addWidget(title_label, 1)
        layout.addLayout(heading_row)

        message_label = QLabel(message)
        message_label.setWordWrap(True)
        message_label.setStyleSheet("""
            QLabel { color: #EAF7FF; font-size: 12px; font-weight: 700; }
        """)
        layout.addWidget(message_label)

        details_label = QLabel(details)
        details_label.setWordWrap(True)
        details_label.setStyleSheet("""
            QLabel { color: #A9C3D5; font-size: 10px; }
        """)
        layout.addWidget(details_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)

        cancel_button = QPushButton("CANCEL")
        cancel_button.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel_button.setMinimumSize(92, 34)
        cancel_button.setStyleSheet("""
            QPushButton {
                color: #C8DCE9;
                background: rgba(45, 75, 98, 150);
                border: 1px solid #66869C;
                border-radius: 8px;
                padding: 6px 14px;
                font-size: 10px;
                font-weight: 800;
            }
            QPushButton:hover { background: rgba(65, 105, 132, 190); }
        """)

        delete_button = QPushButton("DELETE")
        delete_button.setCursor(Qt.CursorShape.PointingHandCursor)
        delete_button.setMinimumSize(92, 34)
        delete_button.setStyleSheet("""
            QPushButton {
                color: white;
                background: rgba(145, 43, 62, 190);
                border: 1px solid #FF687A;
                border-radius: 8px;
                padding: 6px 14px;
                font-size: 10px;
                font-weight: 900;
            }
            QPushButton:hover { background: rgba(180, 48, 70, 225); }
        """)

        cancel_button.clicked.connect(self.reject)
        delete_button.clicked.connect(self.accept)
        buttons.addWidget(cancel_button)
        buttons.addWidget(delete_button)
        layout.addLayout(buttons)


# =============================================================
# PREDICTION HISTORY PANEL
# =============================================================


class ExportFormatDialog(QDialog):
    """Compact popup for selecting a prediction-history export format."""

    format_selected = Signal(str)

    FORMATS = [
        (
            "PDF",
            "pdf",
            "Professional report with summary and statistics",
            "#FF8295",
        ),
        (
            "EXCEL",
            "excel",
            "Spreadsheet workbook for further analysis",
            "#68D6A4",
        ),
        (
            "CSV",
            "csv",
            "Comma-separated prediction records",
            "#55D9FF",
        ),
        (
            "JSON",
            "json",
            "Structured data for applications and processing",
            "#B69CFF",
        ),
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setWindowFlags(
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground
        )

        self.setFixedWidth(390)

        self.setStyleSheet("""
            QDialog {
                background: transparent;
            }

            QFrame#exportPopup {
                background-color: #091D30;
                border: 1px solid #29465F;
                border-radius: 16px;
            }

            QLabel#popupHeading {
                color: #FFFFFF;
                font-size: 15px;
                font-weight: 900;
                background: transparent;
                border: none;
            }

            QLabel#popupSubtitle {
                color: #8FA9BD;
                font-size: 10px;
                font-weight: 500;
                background: transparent;
                border: none;
            }

            QPushButton#formatButton {
                text-align: left;
                color: #FFFFFF;
                background: rgba(18, 43, 65, 180);
                border: 1px solid rgba(92, 132, 160, 75);
                border-radius: 10px;
                padding: 9px 12px;
                font-size: 11px;
                font-weight: 800;
            }

            QPushButton#formatButton:hover {
                background: rgba(35, 68, 96, 220);
                border: 1px solid #69D9FF;
            }

            QPushButton#formatButton:pressed {
                background: rgba(15, 35, 54, 240);
            }

            QLabel#formatDescription {
                color: #91A8BA;
                font-size: 9px;
                font-weight: 500;
                background: transparent;
                border: none;
            }

            QPushButton#cancelButton {
                color: #BBD0DF;
                background: rgba(35, 55, 73, 150);
                border: 1px solid #45647B;
                border-radius: 8px;
                padding: 8px 20px;
                font-size: 10px;
                font-weight: 900;
            }

            QPushButton#cancelButton:hover {
                color: #FFFFFF;
                background: #304D65;
                border: 1px solid #7896AC;
            }

            QPushButton#cancelButton:pressed {
                background: #203B52;
            }
        """)

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        popup = QFrame()
        popup.setObjectName("exportPopup")

        layout = QVBoxLayout(popup)
        layout.setContentsMargins(18, 17, 18, 17)
        layout.setSpacing(11)

        heading = QLabel("EXPORT PREDICTION HISTORY")
        heading.setObjectName("popupHeading")

        subtitle = QLabel(
            "Choose the file format you want to generate."
        )
        subtitle.setObjectName("popupSubtitle")

        layout.addWidget(heading)
        layout.addWidget(subtitle)

        separator = QFrame()
        separator.setFixedHeight(1)
        separator.setStyleSheet("""
            background: rgba(110, 150, 180, 65);
            border: none;
        """)
        layout.addWidget(separator)

        for label, icon_name, description, accent in self.FORMATS:
            button = QPushButton()
            button.setObjectName("formatButton")
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            button.setMinimumHeight(65)

            button_layout = QHBoxLayout(button)
            button_layout.setContentsMargins(10, 5, 10, 5)
            button_layout.setSpacing(12)

            icon_label = QLabel()
            icon_label.setFixedSize(34, 34)
            icon_label.setAlignment(
                Qt.AlignmentFlag.AlignCenter
            )
            icon_label.setStyleSheet(
                "background: transparent; border: none;"
            )
            icon_label.setPixmap(
                svg_icon(icon_name, accent, 30).pixmap(30, 30)
            )

            text_layout = QVBoxLayout()
            text_layout.setContentsMargins(0, 0, 0, 0)
            text_layout.setSpacing(4)

            format_label = QLabel(label)
            format_label.setStyleSheet("""
                color: #FFFFFF;
                font-size: 11px;
                font-weight: 900;
                background: transparent;
                border: none;
            """)

            description_label = QLabel(description)
            description_label.setObjectName(
                "formatDescription"
            )

            text_layout.addWidget(format_label)
            text_layout.addWidget(description_label)

            button_layout.addWidget(icon_label)
            button_layout.addLayout(text_layout, 1)

            button.clicked.connect(
                lambda checked=False, selected=icon_name:
                    self._select_format(selected)
            )

            layout.addWidget(button)

        # Cancel button
        cancel_layout = QHBoxLayout()
        cancel_layout.setContentsMargins(0, 5, 0, 0)
        cancel_layout.addStretch(1)

        self.cancel_button = QPushButton("CANCEL")
        self.cancel_button.setObjectName("cancelButton")
        self.cancel_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.cancel_button.setFixedSize(105, 34)
        self.cancel_button.setToolTip(
            "Close without exporting prediction history"
        )
        self.cancel_button.clicked.connect(self.reject)

        cancel_layout.addWidget(self.cancel_button)
        layout.addLayout(cancel_layout)

        outer_layout.addWidget(popup)

    def _select_format(self, selected_format):
        self.format_selected.emit(selected_format)
        self.close()


class PredictionDetailsDialog(QDialog):
    """Display the immutable snapshot stored with a prediction record."""

    def __init__(self, record, parent=None):
        super().__init__(parent)

        self.setWindowTitle("Prediction Record Details")
        self.setMinimumSize(650, 520)
        self.resize(760, 680)

        self.setStyleSheet("""
            QDialog {
                background: #071B2D;
                color: #EAF7FF;
            }
            QLabel {
                color: #EAF7FF;
                background: transparent;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 16)
        root.setSpacing(12)

        title = QLabel("PREDICTION SNAPSHOT")
        title.setStyleSheet("""
            QLabel {
                color: #69D9FF;
                font-size: 17px;
                font-weight: 900;
            }
        """)
        root.addWidget(title)

        if len(record) < 9 or not record[8]:
            message = QLabel(
                "This record has no saved prediction snapshot.\n"
                "It was likely created before snapshot support."
            )
            message.setWordWrap(True)
            message.setStyleSheet("""
                QLabel {
                    color: #FFC66D;
                    font-size: 12px;
                    padding: 12px;
                }
            """)
            root.addWidget(message)
            root.addStretch()
            self._add_close_button(root)
            return

        try:
            snapshot = json.loads(record[8])

            if not isinstance(snapshot, dict):
                raise ValueError("Snapshot is not a JSON object.")

        except (TypeError, ValueError, json.JSONDecodeError):
            message = QLabel(
                "The saved snapshot is malformed or cannot be read."
            )
            message.setWordWrap(True)
            message.setStyleSheet(
                "color: #FF687A; font-size: 12px;"
            )
            root.addWidget(message)
            root.addStretch()
            self._add_close_button(root)
            return

        subtitle = QLabel(
            f"RECORD #{record[0]}  |  "
            f"{record[1]}  |  ENGINE {record[2]}  |  "
            f"CYCLE {record[3]}"
        )
        subtitle.setStyleSheet("""
            QLabel {
                color: #A9D7F0;
                font-size: 10px;
                font-weight: 700;
            }
        """)
        root.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(4, 4, 4, 4)
        content_layout.setSpacing(14)

        self._add_section(
            content_layout,
            "PREDICTION SUMMARY",
            {
                "Saved At": record[7],
                "Model": snapshot.get("model_name", "Unavailable"),
                "Dataset": snapshot.get("dataset", record[1]),
                "Engine ID": snapshot.get("engine_id", record[2]),
                "Selected Cycle": snapshot.get("cycle", record[3]),
                "Maximum Cycle": snapshot.get("max_cycle", "Unavailable"),
                "Predicted RUL": snapshot.get(
                    "predicted_rul", record[4]
                ),
                "Health Status": snapshot.get(
                    "health_status", record[5]
                ),
                "Maintenance Status": snapshot.get(
                    "maintenance_status", "Unavailable"
                ),
                "Recommendation": snapshot.get(
                    "recommendation", record[6]
                ),
            },
        )

        self._add_section(
            content_layout,
            "OPERATING SETTINGS",
            snapshot.get("operating_settings", {}),
        )

        self._add_section(
            content_layout,
            "SENSOR READINGS",
            snapshot.get("sensor_values", {}),
        )

        self._add_section(
            content_layout,
            "MODEL INPUT FEATURES",
            snapshot.get("feature_values", {}),
        )

        content_layout.addStretch()
        scroll.setWidget(content)

        root.addWidget(scroll, 1)
        self._add_close_button(root)

    @staticmethod
    def _add_section(parent_layout, title, values):
        heading = QLabel(str(title).upper())
        heading.setStyleSheet("""
            QLabel {
                color: #69D9FF;
                font-size: 11px;
                font-weight: 900;
                padding-top: 5px;
            }
        """)
        parent_layout.addWidget(heading)

        if not isinstance(values, dict) or not values:
            empty = QLabel("No saved values.")
            empty.setStyleSheet("color: #9BB5C8;")
            parent_layout.addWidget(empty)
            return

        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(6)

        for row, (key, value) in enumerate(values.items()):
            name = QLabel(str(key))
            name.setStyleSheet("""
                QLabel {
                    color: #A9C8DD;
                    font-size: 10px;
                    font-weight: 700;
                }
            """)

            if isinstance(value, float):
                display_value = f"{value:.6f}".rstrip("0").rstrip(".")
            else:
                display_value = str(value)

            result = QLabel(display_value)
            result.setWordWrap(True)
            result.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            result.setStyleSheet("""
                QLabel {
                    color: #F0F8FF;
                    font-size: 10px;
                }
            """)

            grid.addWidget(name, row, 0)
            grid.addWidget(result, row, 1)

        parent_layout.addLayout(grid)

    def _add_close_button(self, parent_layout):
        close_button = QPushButton("CLOSE")
        close_button.setFixedSize(100, 32)
        close_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        close_button.setStyleSheet("""
            QPushButton {
                color: #EAF7FF;
                background: #164A6B;
                border: 1px solid #397FA3;
                border-radius: 7px;
                font-size: 10px;
                font-weight: 800;
            }
            QPushButton:hover {
                background: #24658A;
                border-color: #69D9FF;
            }
        """)
        close_button.clicked.connect(self.accept)

        button_layout = QHBoxLayout()
        button_layout.addStretch()
        button_layout.addWidget(close_button)
        parent_layout.addLayout(button_layout)

class PredictionHistoryPanel(QWidget):
    refresh_requested = Signal()
    back_requested = Signal()
    export_notification_requested = Signal(str, str, str)
    import_records_requested = Signal(list)
    delete_records_requested = Signal(list)
    delete_all_requested = Signal()
    PAGE_SIZE = 10
    ROW_HEIGHT = 28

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
        "Model",
        "Created At",
    ]

    def __init__(self, parent=None):
        super().__init__(parent)

        self.records = []
        self.filtered_records = []
        self.current_page = 1

        self.page_size = self.PAGE_SIZE
        self._displayed_result_count = 0
        self._displayed_page_size = self.PAGE_SIZE
        self._page_size_animation_target = self.PAGE_SIZE

        self.page_size_animation = QVariantAnimation(self)
        self.page_size_animation.setDuration(450)
        self.page_size_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self.page_size_animation.valueChanged.connect(
            self._update_page_size_label
        )

        self.result_count_animation = QVariantAnimation(self)
        self.result_count_animation.setDuration(450)
        self.result_count_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self.result_count_animation.valueChanged.connect(
            self._update_result_count_label
        )

        # Animated pagination range: start, end, and total.
        self._displayed_range = (0, 0, 0)
        self._pagination_animation_start = (0, 0, 0)
        self._pagination_animation_end = (0, 0, 0)

        self.pagination_count_animation = QVariantAnimation(self)
        self.pagination_count_animation.setDuration(450)
        self.pagination_count_animation.setStartValue(0.0)
        self.pagination_count_animation.setEndValue(1.0)
        self.pagination_count_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )
        self.pagination_count_animation.valueChanged.connect(
            self._update_pagination_count_labels
        )

        self.setObjectName("predictionHistoryPage")
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground, True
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

        # Initialize controls for an empty prediction history.
        self._update_empty_state_controls()

        # Recalculate the number of records that fit after resizing.
        self._page_size_timer = QTimer(self)
        self._page_size_timer.setSingleShot(True)
        self._page_size_timer.timeout.connect(
            self._adjust_page_size
        )

    # ---------------------------------------------------------
    # MAIN UI
    # ---------------------------------------------------------


    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        root.setSpacing(7)

        self._build_header(root)
        self._build_statistics(root)
        self._build_filters(root)
        self._build_records(root)

        # Keep the header, statistics, and filters at their
        # size-hint heights. Give the remaining space to records.
        root.setStretch(0, 0)
        root.setStretch(1, 0)
        root.setStretch(2, 0)
        root.setStretch(3, 1)


    # ---------------------------------------------------------
    # DASHBOARD HEADER ICON
    # ---------------------------------------------------------

    @staticmethod
    def _svg_icon(svg, size):
        renderer = QSvgRenderer(
            QByteArray(svg.encode("utf-8"))
        )

        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()

        return pixmap

    # ---------------------------------------------------------
    # MAIN HEADER HEADING
    # ---------------------------------------------------------

    # ---------------------------------------------------------
    # MAIN HEADER HEADING — PREDICTION HISTORY ICON
    # ---------------------------------------------------------

    @classmethod
    def _make_main_header_heading(cls, title_text, subtitle_text):
        container = QWidget()
        container.setStyleSheet("""
            QWidget {
                background: transparent;
                border: none;
            }
        """)

        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        # Prediction history icon: circular history arrow + clock.
        history_icon = """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
            <path
                d="M13 20
                   A23 23 0 1 1 9 36"
                fill="none"
                stroke="#55D9FF"
                stroke-width="5.5"
                stroke-linecap="round"
            />

            <path
                d="M5 11 L13 20 L23 19"
                fill="none"
                stroke="#55D9FF"
                stroke-width="5.5"
                stroke-linecap="round"
                stroke-linejoin="round"
            />

            <circle
                cx="34"
                cy="33"
                r="15"
                fill="#55D9FF"
            />

            <path
                d="M34 23 V33 L41 38"
                fill="none"
                stroke="#123B56"
                stroke-width="3.8"
                stroke-linecap="round"
                stroke-linejoin="round"
            />

            <circle
                cx="34"
                cy="33"
                r="2"
                fill="#123B56"
            />
        </svg>
        """

        history_icon_label = QLabel()
        history_icon_label.setFixedSize(39, 39)
        history_icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        history_icon_label.setPixmap(
            cls._svg_icon(history_icon, 36)
        )

        history_icon_label.setStyleSheet("""
            QLabel {
                background: rgba(30,105,145,55);
                border: 1px solid rgba(110,215,250,65);
                border-radius: 10px;
            }
        """)

        # Dashboard-matched title and subtitle.
        # The text is slightly lower without moving the icon.
        title_layout = QVBoxLayout()
        title_layout.setSpacing(3)
        title_layout.setContentsMargins(0, 5, 0, 0)

        title = QLabel(title_text)
        title.setStyleSheet("""
            QLabel {
                color: rgba(255,255,255,248);
                font-size: 19px;
                font-weight: 800;
                letter-spacing: 0.65px;
                background: transparent;
                border: none;
            }
        """)

        subtitle = QLabel(subtitle_text)
        subtitle.setStyleSheet("""
            QLabel {
                color: rgba(205,230,248,205);
                font-size: 10px;
                font-weight: 500;
                letter-spacing: 0.2px;
                background: transparent;
                border: none;
            }
        """)

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        layout.addWidget(history_icon_label)
        layout.addLayout(title_layout, 1)

        return container

    # ---------------------------------------------------------
    # SHARED SECTION HEADING
    # ---------------------------------------------------------

    @staticmethod
    def _make_panel_heading(title_text, subtitle_text):
        container = QWidget()
        container.setStyleSheet("""
            QWidget {
                background: transparent;
                border: none;
            }
        """)

        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        icon_label = QLabel()
        icon_label.setFixedSize(27, 27)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon_label.setStyleSheet("""
            QLabel {
                background: transparent;
                border: none;
            }
        """)

        icon_pixmap = svg_icon(
            "intelligence", "#69D9FF", 25
        ).pixmap(27, 27)

        icon_label.setPixmap(icon_pixmap)

        text_layout = QVBoxLayout()
        text_layout.setContentsMargins(0, 0, 0, 0)
        text_layout.setSpacing(2)

        title = QLabel(title_text)
        title.setStyleSheet("""
            QLabel {
                color: #F0F8FF;
                font-size: 14px;
                font-weight: 800;
                letter-spacing: 0.8px;
                background: transparent;
                border: none;
            }
        """)

        subtitle = QLabel(subtitle_text)
        subtitle.setStyleSheet("""
            QLabel {
                color: rgba(155,205,235,190);
                font-size: 8px;
                font-weight: 700;
                letter-spacing: 1px;
                background: transparent;
                border: none;
            }
        """)

        text_layout.addWidget(title)
        text_layout.addWidget(subtitle)

        layout.addWidget(icon_label)
        layout.addLayout(text_layout)
        layout.addStretch(1)

        return container

    # ---------------------------------------------------------
    # HEADER
    # ---------------------------------------------------------
        
    def _build_header(self, root):
        header = GlassSurface()

        layout = QHBoxLayout(header)
        layout.setContentsMargins(20, 14, 20, 14)
        layout.setSpacing(16)

        # LEFT: Prediction History heading
        heading = self._make_main_header_heading(
            "PREDICTION HISTORY",
            "Historical engine predictions and maintenance records"
        )

        layout.addWidget(
            heading,
            1,
            Qt.AlignmentFlag.AlignVCenter
        )

        # RIGHT: Action buttons
        self.export_button = FilterActionButton(
            "history",
            "EXPORT",
            "#2ECC71",
        )
        self.export_button.setToolTip(
            "Export filtered prediction history as PDF, Excel, CSV, or JSON"
        )

        self.import_button = FilterActionButton(
            "refresh",
            "IMPORT",
            "#69D9FF"
        )

        import_svg = """
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="M12 15V3m0 0L7.5 7.5M12 3l4.5 4.5M4 15v5h16v-5"
                fill="none" stroke="#69D9FF" stroke-width="1.8"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        """

        self.import_button.setIcon(
            QIcon(self._svg_icon(import_svg, 20))
        )
        self.import_button.setIconSize(QSize(20, 20))
        self.import_button.setToolTip(
            "Import prediction history from CSV, Excel, or JSON files"
        )

        self.refresh_button = FilterActionButton(
            "refresh",
            "REFRESH",
            "#B69CFF",
        )

        self._refresh_icon = self.refresh_button.icon()
        self._refresh_angle = 0

        self._refresh_timer = QTimer(self)
        self._refresh_timer.setInterval(35)
        self._refresh_timer.timeout.connect(
            self._rotate_refresh_icon
        )

        self._refresh_in_progress = False

        self.delete_button = QPushButton("DELETE")
        self.delete_button.setFixedSize(104, 36)
        self.delete_button.setToolTip(
            "Delete selected prediction records or delete all records"
        )
        self.delete_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        trash_svg = '''
        <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
            <path d="M3 6h18M8 6V4h8v2m3 0-1 14H6L5 6m4 4v7m6-7v7"
                fill="none" stroke="#FF687A" stroke-width="1.8"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        '''

        self.delete_button.setIcon(
            QIcon(self._svg_icon(trash_svg, 20))
        )
        self.delete_button.setIconSize(QSize(20, 20))
        self.delete_button.setStyleSheet("""
            QPushButton {
                color: #FF687A;
                background: rgba(65, 22, 38, 125);
                border: 1px solid #FF687A;
                border-radius: 8px;
                padding: 4px 10px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 0.4px;
            }
            QPushButton:hover {
                background: #7D233A;
                border: 1px solid #FF9AA7;
            }
            QPushButton:pressed {
                background: #5A192D;
            }
            QPushButton:disabled {
                background: rgba(30, 25, 35, 80);
                border: 1px solid rgba(150, 120, 130, 65);
            }
        """)

        self.back_button = FilterActionButton(
            "back",
            "BACK TO DASHBOARD",
            "#FFC078",
        )

        buttons = [
            self.export_button,
            self.import_button,
            self.refresh_button,
            self.delete_button,
            self.back_button,
        ]

        actions_layout = QHBoxLayout()
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(8)

        for button in buttons:
            actions_layout.addWidget(button)

        layout.addLayout(actions_layout)

        root.addWidget(header)




    @staticmethod
    def _make_button(text, accent):
        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(39)
        button.setStyleSheet(f"""
            QPushButton {{
                color: {accent};
                background: rgba(15,42,66,155);
                border: 1px solid {accent};
                border-radius: 8px;
                padding: 7px 12px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 0.4px;
            }}

            QPushButton:hover {{
                color: #FFFFFF;
                background: rgba(48,105,140,180);
                border: 1px solid {accent};
            }}

            QPushButton:pressed {{
                background: rgba(25,75,105,220);
            }}

            QPushButton:disabled {{
                color: rgba(150,175,195,100);
                background: rgba(15,30,45,90);
                border: 1px solid rgba(120,150,175,65);
            }}
        """)
        return button

    @staticmethod
    def _format_rul(value):
        try:
            return f"{float(value):.2f} cycles"
        except (TypeError, ValueError):
            return str(value)

    # ---------------------------------------------------------
    # STATISTICS
    # ---------------------------------------------------------


    def _build_statistics(self, root):
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(9)
        grid.setVerticalSpacing(0)

        # -------------------------------------------------
        # FIVE STATISTIC CARDS
        # -------------------------------------------------

        self.total_stat = HistoryStatistic(
            "TOTAL RECORDS",
            "history",
            "0",
            "#69D9FF",
            "All prediction entries"
        )

        self.engines_stat = HistoryStatistic(
            "ENGINES ANALYZED",
            "analyze",
            "0",
            "#A9C7E8",
            "Unique engines across datasets"
        )

        self.critical_stat = HistoryStatistic(
            "CRITICAL",
            "conditions",
            "0",
            "#FF687A",
            "Critical health records"
        )

        self.severe_stat = HistoryStatistic(
            "SEVERE",
            "intelligence",
            "0",
            "#FF9A78",
            "Severe warning records"
        )

        self.normal_stat = HistoryStatistic(
            "NORMAL",
            "speed",
            "0",
            "#68D6A4",
            "Healthy engine records"
        )

        cards = (
            self.total_stat,
            self.engines_stat,
            self.critical_stat,
            self.normal_stat,
        )

        # Exactly five columns, one row.
        for column, card in enumerate(cards):
            card.setMinimumHeight(92)
            grid.addWidget(card, 0, column)
            grid.setColumnStretch(column, 1)

        root.addLayout(grid)


    # ---------------------------------------------------------
    # FILTER HELPERS
    # ---------------------------------------------------------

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
    # SEARCH AND ADVANCED FILTERS
    # ---------------------------------------------------------

    def _build_filters(self, root):
        panel = GlassSurface()

        # Protect the filter panel from vertical compression.
        panel.setMinimumHeight(276)
        panel.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum
        )

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(12, 10, 12, 16)
        layout.setSpacing(7)

        # ---------------------------------------------------------
        # LOCAL HELPERS
        # ---------------------------------------------------------

        def make_filter_heading(title_text, subtitle_text):
            container = QWidget()
            container.setStyleSheet("""
                QWidget {
                    background: transparent;
                    border: none;
                }
            """)
            container.setMinimumHeight(36)

            heading_layout = QHBoxLayout(container)
            heading_layout.setContentsMargins(0, 0, 0, 0)
            heading_layout.setSpacing(9)

            icon_label = QLabel()
            icon_label.setFixedSize(29, 29)
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon_label.setPixmap(
                svg_icon("intelligence", "#69D9FF", 27).pixmap(29, 29)
            )
            icon_label.setStyleSheet("background: transparent;")

            text_layout = QVBoxLayout()
            text_layout.setContentsMargins(0, 0, 0, 0)
            text_layout.setSpacing(3)

            title = QLabel(title_text)
            title.setStyleSheet("""
                QLabel {
                    color: #F0F8FF;
                    font-size: 15px;
                    font-weight: 900;
                    letter-spacing: 0.8px;
                    background: transparent;
                    border: none;
                }
            """)

            subtitle = QLabel(subtitle_text)
            subtitle.setStyleSheet("""
                QLabel {
                    color: rgba(155,205,235,210);
                    font-size: 9px;
                    font-weight: 700;
                    letter-spacing: 0.8px;
                    background: transparent;
                    border: none;
                }
            """)

            text_layout.addWidget(title)
            text_layout.addWidget(subtitle)

            heading_layout.addWidget(icon_label)
            heading_layout.addLayout(text_layout)
            heading_layout.addStretch(1)

            return container

        def increase_font_size(widget, old_size=10, new_size=11):
            stylesheet = widget.styleSheet()
            stylesheet = stylesheet.replace(
                f"font-size: {old_size}px;",
                f"font-size: {new_size}px;"
            )
            widget.setStyleSheet(stylesheet)

        def add_filter_group(grid, row, column, title_text, widget):
            container = QWidget()

            group_layout = QVBoxLayout(container)
            group_layout.setContentsMargins(0, 0, 0, 0)
            group_layout.setSpacing(6)

            label = QLabel(title_text)
            label.setStyleSheet("""
                QLabel {
                    color: #BBD3E5;
                    font-size: 9px;
                    font-weight: 900;
                    letter-spacing: 0.6px;
                    background: transparent;
                }
            """)

            group_layout.addWidget(label)
            group_layout.addWidget(widget)

            grid.addWidget(container, row, column)

        # ---------------------------------------------------------
        # RECORD SEARCH HEADING
        # ---------------------------------------------------------

        search_heading = make_filter_heading(
            "RECORD SEARCH",
            "FIND HISTORICAL ENGINE PREDICTION RECORDS"
        )
        layout.addWidget(search_heading)

        # ---------------------------------------------------------
        # SEARCH CONTROLS
        # ---------------------------------------------------------

        search_row = QHBoxLayout()
        search_row.setContentsMargins(0, 0, 0, 0)
        search_row.setSpacing(10)

        self.search_type = QComboBox()
        self.search_type.addItems([
            "ENGINE ID",
            "RECORD ID"
        ])

        style_glass_combo(
            self.search_type,
            width=155,
            height=34
        )
        increase_font_size(self.search_type)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Enter engine ID...")
        self.search_input.setClearButtonEnabled(True)

        style_line_edit(self.search_input, 34)
        increase_font_size(self.search_input)

        self.search_button = FilterActionButton(
            "analyze",
            "SEARCH",
            "#69D9FF"
        )
        self.search_button.setMinimumWidth(115)
        self.search_button.setFixedHeight(34)
        increase_font_size(self.search_button, 9, 10)

        self.search_button.setToolTip(
            "Search records using the selected identifier"
        )

        search_row.addWidget(self.search_type)
        search_row.addWidget(self.search_input, 1)
        search_row.addWidget(self.search_button)

        layout.addLayout(search_row)

        # ---------------------------------------------------------
        # ADVANCED FILTERS HEADING
        # ---------------------------------------------------------

        advanced_heading = make_filter_heading(
            "ADVANCED FILTERS",
            "REFINE RECORDS USING ENGINE HEALTH AND OPERATING PARAMETERS"
        )
        layout.addWidget(advanced_heading)

        # ---------------------------------------------------------
        # DATASET AND HEALTH STATUS
        # ---------------------------------------------------------

        self.dataset_filter = QComboBox()
        self.dataset_filter.addItems([
            "ALL DATASETS",
            "FD001",
            "FD002",
            "FD003",
            "FD004"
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

        style_glass_combo(self.dataset_filter, height=34)
        style_glass_combo(self.status_filter, height=34)

        increase_font_size(self.dataset_filter)
        increase_font_size(self.status_filter)

        # ---------------------------------------------------------
        # CYCLE RANGE
        # ---------------------------------------------------------

        self.cycle_min_input = QLineEdit()
        self.cycle_max_input = QLineEdit()

        for field, placeholder in (
            (self.cycle_min_input, "Min"),
            (self.cycle_max_input, "Max"),
        ):
            field.setPlaceholderText(placeholder)
            field.setValidator(
                QIntValidator(0, 1000000, field)
            )
            style_line_edit(field, 34)
            increase_font_size(field)

        # ---------------------------------------------------------
        # PREDICTED RUL RANGE
        # ---------------------------------------------------------

        self.rul_min_input = QLineEdit()
        self.rul_max_input = QLineEdit()

        for field, placeholder in (
            (self.rul_min_input, "Min"),
            (self.rul_max_input, "Max"),
        ):
            field.setPlaceholderText(placeholder)
            field.setValidator(
                QDoubleValidator(0.0, 1000000.0, 2, field)
            )
            field.validator().setNotation(
                QDoubleValidator.Notation.StandardNotation
            )
            style_line_edit(field, 34)
            increase_font_size(field)

        # ---------------------------------------------------------
        # DATE AND TIME CONTROLS
        # ---------------------------------------------------------

        self.from_datetime = DateTimeField("Select from")
        self.to_datetime = DateTimeField("Select to")

        self.from_datetime.setFixedHeight(34)
        self.to_datetime.setFixedHeight(34)

        increase_font_size(self.from_datetime.field)
        increase_font_size(self.to_datetime.field)

        # ---------------------------------------------------------
        # FILTER ACTION BUTTONS
        # ---------------------------------------------------------

        self.apply_filters_button = FilterActionButton(
            "filter",
            "APPLY",
            "#69D9FF"
        )

        self.reset_filters_button = FilterActionButton(
            "rotate-ccw",
            "RESET",
            "#A9C7E8"
        )

        self.apply_filters_button.setFixedHeight(34)
        self.reset_filters_button.setFixedHeight(34)

        increase_font_size(
            self.apply_filters_button, 9, 10
        )
        increase_font_size(
            self.reset_filters_button, 9, 10
        )

        # ---------------------------------------------------------
        # FIRST FILTER ROW
        # ---------------------------------------------------------

        first_row = QGridLayout()
        first_row.setContentsMargins(0, 0, 0, 0)
        first_row.setHorizontalSpacing(12)
        first_row.setVerticalSpacing(5)

        add_filter_group(
            first_row,
            0,
            0,
            "DATASET",
            self.dataset_filter
        )

        add_filter_group(
            first_row,
            0,
            1,
            "HEALTH STATUS",
            self.status_filter
        )

        add_filter_group(
            first_row,
            0,
            2,
            "CYCLE RANGE",
            self._make_range_widget(
                self.cycle_min_input,
                self.cycle_max_input
            )
        )

        for column in range(3):
            first_row.setColumnStretch(column, 1)

        layout.addLayout(first_row)

        # ---------------------------------------------------------
        # SECOND FILTER ROW
        # ---------------------------------------------------------

        second_row = QGridLayout()
        second_row.setContentsMargins(0, 0, 0, 0)
        second_row.setHorizontalSpacing(12)
        second_row.setVerticalSpacing(5)

        add_filter_group(
            second_row,
            0,
            0,
            "PREDICTED RUL RANGE",
            self._make_range_widget(
                self.rul_min_input,
                self.rul_max_input
            )
        )

        add_filter_group(
            second_row,
            0,
            1,
            "FROM DATE/TIME",
            self.from_datetime
        )

        add_filter_group(
            second_row,
            0,
            2,
            "TO DATE/TIME",
            self.to_datetime
        )

        actions = QWidget()
        actions_layout = QHBoxLayout(actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(7)

        actions_layout.addWidget(self.apply_filters_button)
        actions_layout.addWidget(self.reset_filters_button)

        add_filter_group(
            second_row,
            0,
            3,
            "ACTIONS",
            actions
        )

        for column in range(4):
            second_row.setColumnStretch(column, 2)

        layout.addLayout(second_row)

        # Extra breathing room after the final filter row.
        layout.addSpacing(3)

        root.addWidget(panel)

    # ---------------------------------------------------------
    # PREDICTION RECORDS TABLE
    # ---------------------------------------------------------


    def _build_records(self, root):
        panel = GlassSurface()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(6)

        # SECTION HEADING
        heading = QHBoxLayout()
        heading.setContentsMargins(0, 0, 0, 0)
        heading.setSpacing(8)

        title = self._make_panel_heading(
            "PREDICTION RECORDS",
            "FILTERED HISTORICAL RESULTS / ENGINE HEALTH PREDICTIONS"
        )

        self.result_count = QLabel("0 MATCHING RECORDS")
        self.result_count.setAlignment(
            Qt.AlignmentFlag.AlignRight |
            Qt.AlignmentFlag.AlignVCenter
        )
        self.result_count.setStyleSheet("""
            QLabel {
                color: #69D9FF;
                font-size: 11px;
                font-weight: 900;
                background: transparent;
                border: none;
            }
        """)

        heading.addWidget(title, 1)
        heading.addWidget(self.result_count)
        layout.addLayout(heading)

        # TABLE
        self.table = QTableWidget(0, len(self.HEADERS))
        self.table.setHorizontalHeaderLabels([
            header.upper() for header in self.HEADERS
        ])

        self.table.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding
        )

        self.table.setMinimumHeight(330)
        self.table.setAlternatingRowColors(True)
        self.table.setWordWrap(False)
        self.table.setTextElideMode(
            Qt.TextElideMode.ElideRight
        )

        self.table.setEditTriggers(
            QTableWidget.EditTrigger.NoEditTriggers
        )
        self.table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        self.table.setSelectionMode(
            QTableWidget.SelectionMode.ExtendedSelection
        )

        # ROW CONFIGURATION
        vertical_header = self.table.verticalHeader()

        vertical_header.setVisible(False)
        vertical_header.setSectionResizeMode(
            QHeaderView.ResizeMode.Fixed
        )
        vertical_header.setStretchLastSection(False)
        vertical_header.setDefaultSectionSize(self.ROW_HEIGHT)
        vertical_header.setMinimumSectionSize(self.ROW_HEIGHT)

        # COLUMN CONFIGURATION
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(
            QHeaderView.ResizeMode.Stretch
        )
        header.setMinimumSectionSize(60)
        header.setFixedHeight(38)
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        # SCROLLBARS
        self.table.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.table.verticalScrollBar().setEnabled(False)

        self.table.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )

        # TABLE STYLING
        self.table.setStyleSheet("""
            QTableWidget {
                color: rgba(240,248,255,250);
                background: rgba(3,19,37,125);
                alternate-background-color: rgba(28,63,91,75);
                border: 1px solid rgba(160,215,245,65);
                border-radius: 9px;
                background-clip: padding;
                gridline-color: rgba(175,215,240,45);
                font-size: 11px;
                font-weight: 600;
                outline: none;
            }

            QHeaderView::section {
                color: #E8F7FF;
                background: rgba(37,91,128,205);
                border: none;
                border-right: 1px solid rgba(190,225,245,55);
                border-bottom: 1px solid rgba(190,225,245,45);
                padding: 6px 5px;
                font-size: 12px;
                font-weight: 900;
                text-align: center;
            }

            QTableWidget::item {
                padding: 4px 6px;
                border-bottom: 1px solid rgba(180,215,240,35);
                text-align: center;
            }

            QTableWidget::item:selected {
                background: rgba(40,145,190,145);
                color: white;
            }

            QScrollBar:horizontal {
                background: rgba(5,25,45,75);
                height: 8px;
                margin: 2px;
                border-radius: 4px;
            }

            QScrollBar::handle:horizontal {
                background: rgba(115,190,225,145);
                border-radius: 4px;
                min-width: 30px;
            }
        """)

        # EMPTY STATE
        self.empty_label = QLabel(
            "NO PREDICTION RECORDS FOUND"
        )
        self.empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.empty_label.setStyleSheet("""
            QLabel {
                color: rgba(190,220,240,195);
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                padding: 12px;
            }
        """)

        # TABLE FADE ANIMATION
        self.table_opacity = QGraphicsOpacityEffect(self.table)
        self.table.setGraphicsEffect(self.table_opacity)

        self.table_fade = QPropertyAnimation(
            self.table_opacity,
            b"opacity",
            self
        )
        self.table_fade.setDuration(260)
        self.table_fade.setStartValue(0.35)
        self.table_fade.setEndValue(1.0)
        self.table_fade.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        # ADD WIDGETS
        layout.addWidget(self.table, 1)
        layout.addWidget(self.empty_label, 1)
        self.empty_label.hide()

        self._build_pagination(layout)

        root.addWidget(panel, 1)



    # ---------------------------------------------------------
    # PAGINATION UI
    # ---------------------------------------------------------

    def _build_pagination(self, parent_layout):
        self.pagination_panel = QWidget()
        self.pagination_panel.setObjectName(
            "predictionPagination"
        )

        self.pagination_panel.setStyleSheet("""
            QWidget#predictionPagination {
                background: transparent;
                border: none;
            }
        """)

        self.pagination_panel.setFixedHeight(40)

        layout = QHBoxLayout(self.pagination_panel)
        layout.setContentsMargins(2, 2, 2, 0)
        layout.setSpacing(8)

        # --------------------------------------------------
        # PAGE SIZE INDICATOR — BOTTOM LEFT
        # --------------------------------------------------
        self.page_size_label = QLabel(
            f"{self.page_size} PER PAGE"
        )
        self.page_size_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.page_size_label.setFixedHeight(27)
        self.page_size_label.setMinimumWidth(88)

        self.page_size_label.setStyleSheet("""
            QLabel {
                color: #69D9FF;
                background: rgba(25,75,105,100);
                border: 1px solid rgba(105,217,255,110);
                border-radius: 7px;
                padding: 3px 9px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 0.4px;
            }
        """)

        # --------------------------------------------------
        # ANIMATED RECORD RANGE
        # --------------------------------------------------
        self.entries_label = QLabel(
            "SHOWING 0–0 OF 0 RECORDS"
        )
        self.entries_label.setAlignment(
            Qt.AlignmentFlag.AlignLeft |
            Qt.AlignmentFlag.AlignVCenter
        )

        self.entries_label.setMinimumWidth(185)

        self.entries_label.setStyleSheet("""
            QLabel {
                color: #B7D2E7;
                font-size: 9px;
                font-weight: 800;
                background: transparent;
                border: none;
            }
        """)

        # --------------------------------------------------
        # NAVIGATION BUTTONS — RIGHT
        # --------------------------------------------------
        self.previous_button = self._make_button(
            "‹  PREVIOUS", "#69D9FF"
        )
        self.previous_button.setFixedSize(105, 30)

        self.page_label = QLabel("PAGE 1 / 1")
        self.page_label.setMinimumWidth(85)
        self.page_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.page_label.setStyleSheet("""
            QLabel {
                color: #69D9FF;
                font-size: 10px;
                font-weight: 900;
                background: transparent;
                border: none;
            }
        """)

        self.next_button = self._make_button(
            "NEXT  ›", "#69D9FF"
        )
        self.next_button.setFixedSize(105, 30)

        # Left: page size + animated range.
        layout.addWidget(self.page_size_label)
        layout.addWidget(self.entries_label)

        # Right: pagination controls.
        layout.addStretch(1)
        layout.addWidget(self.previous_button)
        layout.addWidget(self.page_label)
        layout.addWidget(self.next_button)

        parent_layout.addWidget(self.pagination_panel)
        self.pagination_panel.setVisible(False)

    def _update_empty_state_controls(self):
        """
        Enable or disable history controls according to available records.

        Search and filtering depend on the existence of history records.
        Export additionally requires at least one matching record.
        """

        has_records = bool(self.records)
        has_filtered_records = bool(self.filtered_records)

        # ---------------------------------------------------------
        # HEADER ACTIONS
        # ---------------------------------------------------------

        self.export_button.setEnabled(has_filtered_records)
        self.delete_button.setEnabled(has_records)

        # Import, Refresh, and Back must always remain available.
        self.import_button.setEnabled(True)
        self.refresh_button.setEnabled(not self._refresh_in_progress)
        self.back_button.setEnabled(True)

        # ---------------------------------------------------------
        # SEARCH CONTROLS
        # ---------------------------------------------------------

        self.search_type.setEnabled(has_records)
        self.search_input.setEnabled(has_records)
        self.search_button.setEnabled(has_records)

        # ---------------------------------------------------------
        # FILTER CONTROLS
        # ---------------------------------------------------------

        self.dataset_filter.setEnabled(has_records)
        self.status_filter.setEnabled(has_records)

        self.cycle_min_input.setEnabled(has_records)
        self.cycle_max_input.setEnabled(has_records)

        self.rul_min_input.setEnabled(has_records)
        self.rul_max_input.setEnabled(has_records)

        self.from_datetime.setEnabled(has_records)
        self.to_datetime.setEnabled(has_records)

        self.apply_filters_button.setEnabled(has_records)
        self.reset_filters_button.setEnabled(has_records)

    # ---------------------------------------------------------
    # SIGNAL CONNECTIONS
    # ---------------------------------------------------------

        
    def _connect_signals(self):
        self.export_button.clicked.connect(
            self._show_export_format_dialog
        )

        self.import_button.clicked.connect(
            self.import_records
        )

        self.refresh_button.clicked.connect(
            self._request_refresh
        )

        self.delete_button.clicked.connect(
            self._show_delete_menu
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

        self.table.itemDoubleClicked.connect(
            self._show_record_details
        )

        self.table.itemDoubleClicked.connect(
            self._show_prediction_details
        )

    def _request_refresh(self):
        """Reload history and animate only the refresh button icon."""
        if self._refresh_in_progress:
            return

        self._refresh_in_progress = True
        self.refresh_button.setEnabled(False)
        self._refresh_timer.start()
        # Give the icon a visible head start before the synchronous reload.
        QTimer.singleShot(140, self.refresh_requested.emit)

    def _rotate_refresh_icon(self):
        if not self._refresh_in_progress:
            self._refresh_timer.stop()
            return

        self._refresh_angle = (self._refresh_angle + 18) % 360
        pixmap = self._refresh_icon.pixmap(QSize(19, 19))
        rotated = pixmap.transformed(
            QTransform().rotate(self._refresh_angle),
            Qt.TransformationMode.SmoothTransformation,
        )
        self.refresh_button.setIcon(QIcon(rotated))

    def stop_refresh_animation(self):
        """Stop the refresh-button animation after the database reload."""
        self._refresh_timer.stop()
        self._refresh_in_progress = False
        self.refresh_button.setIcon(self._refresh_icon)
        self.refresh_button.setEnabled(True)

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
        """Update the history snapshot and animate its counters."""

        self.table_fade.stop()
        self.table_opacity.setOpacity(1.0)

        incoming_records = list(records or [])
        unchanged_snapshot = incoming_records == self.records

        self.records = incoming_records
        self.table.clearSelection()

        if unchanged_snapshot:
            # Restart the statistic cards from zero for an identical refresh.
            self._update_statistics(
                restart_from_zero=True,
                animate=True,
            )

            # Reset the remaining numeric counters.
            self.result_count_animation.stop()
            self._displayed_result_count = 0
            self.result_count.setText("0 MATCHING RECORDS")

            self.page_size_animation.stop()
            self._displayed_page_size = 0
            self._page_size_animation_target = -1
            self.page_size_label.setText("0 PER PAGE")

            self.pagination_count_animation.stop()
            self._displayed_range = (0, 0, 0)
            self._pagination_animation_start = (0, 0, 0)
            self._pagination_animation_end = (0, 0, 0)
            self.entries_label.setText("SHOWING 0–0 OF 0 RECORDS")

        else:
            # Animate smoothly when the database contents change.
            self._update_statistics(animate=True)

        # Recalculate matching records and update the interface.
        self.apply_filters(
            animate_table=False,
            animate_counters=True,
        )

        # Update all enabled/disabled controls.
        self._update_empty_state_controls()

    def _show_record_details(self, item):
        """
        Display the original saved prediction snapshot.

        Historical predictions are never recalculated using
        the currently loaded model.
        """

        if item is None:
            return

        record_id = item.text().strip()

        try:
            record_id = int(record_id)
        except (TypeError, ValueError):
            return

        record = next(
            (
                entry
                for entry in self.records
                if len(entry) >= 1
                and str(entry[0]).strip() == str(record_id)
            ),
            None,
        )

        if record is None:
            return

        dialog = QDialog(self)
        dialog.setWindowTitle(
            f"Prediction Details — Record {record_id}"
        )
        dialog.setMinimumSize(700, 580)
        dialog.resize(760, 680)

        dialog.setStyleSheet("""
            QDialog {
                background: #071B2D;
                color: #EAF7FF;
            }

            QLabel {
                background: transparent;
                border: none;
            }

            QScrollArea {
                background: transparent;
                border: none;
            }

            QPushButton {
                color: #FFFFFF;
                background: #205B7B;
                border: 1px solid #69D9FF;
                border-radius: 7px;
                padding: 7px 22px;
                font-size: 10px;
                font-weight: 900;
            }

            QPushButton:hover {
                background: #28799F;
            }
        """)

        root = QVBoxLayout(dialog)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        heading = QLabel(
            f"PREDICTION DETAILS  |  RECORD #{record_id}"
        )
        heading.setStyleSheet("""
            color: #69D9FF;
            font-size: 15px;
            font-weight: 900;
        """)
        root.addWidget(heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(5, 5, 5, 5)
        content_layout.setSpacing(13)

        scroll.setWidget(content)
        root.addWidget(scroll, 1)

        def add_section(title):
            label = QLabel(title.upper())
            label.setStyleSheet("""
                color: #69D9FF;
                font-size: 11px;
                font-weight: 900;
                padding-top: 5px;
                padding-bottom: 4px;
                border-bottom: 1px solid rgba(105,217,255,75);
            """)
            content_layout.addWidget(label)

            grid = QGridLayout()
            grid.setHorizontalSpacing(18)
            grid.setVerticalSpacing(7)

            content_layout.addLayout(grid)

            return grid

        def format_value(value):
            if isinstance(value, float):
                return f"{value:.5f}"

            return str(value)

        def add_pair(grid, row, column, name, value):
            name_label = QLabel(f"{name}:")
            name_label.setStyleSheet("""
                color: #91B7D0;
                font-size: 10px;
                font-weight: 700;
            """)

            value_label = QLabel(
                format_value(value)
            )
            value_label.setWordWrap(True)
            value_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )
            value_label.setStyleSheet("""
                color: #F0F8FF;
                font-size: 10px;
                font-weight: 600;
            """)

            grid.addWidget(name_label, row, column * 2)
            grid.addWidget(value_label, row, column * 2 + 1)

        # -------------------------------------------------
        # SNAPSHOT AVAILABILITY
        # -------------------------------------------------

        snapshot = None

        if len(record) >= 9 and record[8]:

            try:
                snapshot = (
                    json.loads(record[8])
                    if isinstance(record[8], str)
                    else record[8]
                )

                if not isinstance(snapshot, dict):
                    snapshot = None

            except (TypeError, ValueError, json.JSONDecodeError):
                snapshot = None

        if snapshot is None:
            unavailable = QLabel(
                "A complete prediction snapshot is unavailable "
                "for this record. It may have been created before "
                "snapshot support was introduced, or its stored "
                "snapshot data is invalid."
            )
            unavailable.setWordWrap(True)
            unavailable.setStyleSheet("""
                color: #FFC66D;
                font-size: 11px;
                padding: 12px;
            """)
            content_layout.addWidget(unavailable)

        else:

            # ---------------------------------------------
            # PREDICTION SUMMARY
            # ---------------------------------------------

            summary_grid = add_section(
                "Prediction Summary"
            )

            summary_fields = [
                ("Model", snapshot.get("model_name", "Unknown")),
                ("Dataset", snapshot.get("dataset", "Unknown")),
                ("Engine ID", snapshot.get("engine_id", "Unknown")),
                ("Cycle", snapshot.get("cycle", "Unknown")),
                ("Maximum Cycle", snapshot.get("max_cycle", "Unknown")),
                ("Predicted RUL", snapshot.get("predicted_rul", "Unknown")),
                ("Health Status", snapshot.get("health_status", "Unknown")),
                ("Maintenance Status", snapshot.get("maintenance_status", "Unknown")),
                ("Timestamp", record[7]),
            ]

            for index, (name, value) in enumerate(summary_fields):
                add_pair(
                    summary_grid,
                    index,
                    0,
                    name,
                    value,
                )

            # ---------------------------------------------
            # OPERATING SETTINGS
            # ---------------------------------------------

            settings_grid = add_section(
                "Operating Settings"
            )

            settings = snapshot.get(
                "operating_settings",
                {},
            )

            if isinstance(settings, dict):
                for index, (name, value) in enumerate(
                    sorted(settings.items())
                ):
                    add_pair(
                        settings_grid,
                        index,
                        0,
                        name,
                        value,
                    )

            # ---------------------------------------------
            # SENSOR READINGS
            # ---------------------------------------------

            sensor_grid = add_section(
                "Sensor Readings"
            )

            sensors = snapshot.get(
                "sensor_values",
                {},
            )

            if isinstance(sensors, dict):

                sensor_items = sorted(
                    sensors.items(),
                    key=lambda entry: (
                        int(entry[0].split("_")[-1])
                        if entry[0].split("_")[-1].isdigit()
                        else 0
                    ),
                )

                for index, (name, value) in enumerate(
                    sensor_items
                ):
                    add_pair(
                        sensor_grid,
                        index // 2,
                        index % 2,
                        name,
                        value,
                    )

            # ---------------------------------------------
            # FEATURE VALUES
            # ---------------------------------------------

            feature_grid = add_section(
                "Model Input Features"
            )

            features = snapshot.get(
                "feature_values",
                {},
            )

            if isinstance(features, dict):
                for index, (name, value) in enumerate(
                    sorted(features.items())
                ):
                    add_pair(
                        feature_grid,
                        index // 2,
                        index % 2,
                        name,
                        value,
                    )

            # ---------------------------------------------
            # MAINTENANCE RECOMMENDATION
            # ---------------------------------------------

            recommendation_grid = add_section(
                "Maintenance Recommendation"
            )

            add_pair(
                recommendation_grid,
                0,
                0,
                "Recommendation",
                snapshot.get(
                    "recommendation",
                    record[6],
                ),
            )

        content_layout.addStretch(1)

        close_button = QPushButton("CLOSE")
        close_button.clicked.connect(dialog.accept)

        button_layout = QHBoxLayout()
        button_layout.addStretch(1)
        button_layout.addWidget(close_button)

        root.addLayout(button_layout)

        dialog.exec()


    def _show_prediction_details(self, item):
        """Open the immutable snapshot belonging to the selected record."""

        if item is None:
            return

        row = item.row()
        id_item = self.table.item(row, 0)

        if id_item is None:
            return

        try:
            record_id = int(id_item.text())
        except (TypeError, ValueError):
            return

        record = next(
            (
                record
                for record in self.records
                if len(record) >= 1
                and int(record[0]) == record_id
            ),
            None,
        )

        if record is None:
            return

        dialog = PredictionDetailsDialog(
            record,
            self,
        )

        dialog.exec()

    def _selected_record_ids(self):
        """Return database primary keys for all selected table rows."""
        selected_ids = []

        for model_index in self.table.selectionModel().selectedRows(0):
            item = self.table.item(model_index.row(), 0)

            if item is None:
                continue

            record_id = item.text().strip()

            try:
                record_id = int(record_id)
            except (TypeError, ValueError):
                continue

            if record_id > 0:
                selected_ids.append(record_id)

        return list(dict.fromkeys(selected_ids))

    def _show_delete_menu(self):
        selected_ids = self._selected_record_ids()

        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        menu.setWindowFlags(
            menu.windowFlags() | Qt.WindowType.FramelessWindowHint
        )
        menu.setStyleSheet("""
            QMenu {
                color: #EAF7FF;
                background-color: #0B243B;
                border: 1px solid #397FA3;
                border-radius: 11px;
                padding: 6px;
            }
            QMenu::item {
                padding: 9px 24px 9px 12px;
                border-radius: 6px;
                font-size: 10px;
                font-weight: 800;
            }
            QMenu::item:selected {
                color: white;
                background: #7D2942;
            }
            QMenu::item:disabled {
                color: #71889A;
            }
        """)

        delete_selected_action = menu.addAction(
            f"DELETE SELECTED ({len(selected_ids)})"
        )
        delete_selected_action.setEnabled(bool(selected_ids))

        delete_all_action = menu.addAction(
            "DELETE ALL RECORDS"
        )
        delete_all_action.setEnabled(bool(self.records))

        chosen_action = menu.exec(
            self.delete_button.mapToGlobal(
                self.delete_button.rect().bottomLeft()
            )
        )

        if chosen_action is delete_selected_action:
            self._delete_selected_records(selected_ids)
        elif chosen_action is delete_all_action:
            self._delete_all_records()

    def _confirm_delete(self, title, message, details):
        dialog = DeleteConfirmationDialog(
            title,
            message,
            details,
            self,
        )
        return dialog.exec() == QDialog.DialogCode.Accepted

    def _delete_selected_records(self, record_ids):
        if not record_ids:
            self.export_notification_requested.emit(
                "No Records Selected",
                "Select one or more prediction records before deleting.",
                "warning",
            )
            return

        confirmed = self._confirm_delete(
            "DELETE SELECTED RECORDS",
            f"Delete {len(record_ids)} selected prediction record(s)?",
            "This permanently removes the selected records from the database.",
        )

        if confirmed:
            self.delete_records_requested.emit(list(record_ids))

    def _delete_all_records(self):
        if not self.records:
            self.export_notification_requested.emit(
                "No Prediction Records",
                "There are no loaded prediction records to delete.",
                "warning",
            )
            return

        confirmed = self._confirm_delete(
            "DELETE ALL PREDICTION HISTORY",
            "Delete every prediction record stored in the database?",
            "This permanently clears the entire prediction history database, "
            "including records not currently visible in the table. "
            "This action cannot be undone.",
        )

        if confirmed:
            self.delete_all_requested.emit()

    def _update_statistics(
        self,
        restart_from_zero=False,
        animate=True,
    ):
        total = len(self.records)

        engines = {
            (
                str(record[1]).strip().upper(),
                str(record[2]).strip()
            )
            for record in self.records
            if len(record) > 2
        }

        critical = 0
        severe = 0
        normal = 0

        for record in self.records:
            if len(record) <= 5:
                continue

            status = str(record[5]).strip().lower()

            if "critical" in status:
                critical += 1

            elif "severe" in status:
                severe += 1

            elif "normal" in status:
                normal += 1

        self.total_stat.set_value(
            total,
            animate=animate,
            from_zero=restart_from_zero
        )

        self.engines_stat.set_value(
            len(engines),
            animate=animate,
            from_zero=restart_from_zero
        )

        self.critical_stat.set_value(
            critical,
            animate=animate,
            from_zero=restart_from_zero
        )

        self.severe_stat.set_value(
            severe,
            animate=animate,
            from_zero=restart_from_zero
        )

        self.normal_stat.set_value(
            normal,
            animate=animate,
            from_zero=restart_from_zero
        )


    def showEvent(self, event):
        super().showEvent(event)
        # Showing the page must not replay the statistic animations.
        self._update_statistics(animate=False)

    @staticmethod
    def _parse_optional_number(field):
        text = field.text().strip()

        if not text:
            return None

        try:
            value = float(text)
        except (TypeError, ValueError):
            return None

        return value if value >= 0 else None

    @staticmethod
    def _record_datetime(value):
        if isinstance(value, datetime):
            parsed = value
        else:
            text = str(value).strip()

            if not text:
                return None

            parsed = None

            try:
                parsed = datetime.fromisoformat(
                    text.replace("Z", "+00:00")
                )
            except ValueError:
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
                        parsed = datetime.strptime(text, fmt)
                        break
                    except ValueError:
                        continue

            if parsed is None:
                return None

        if parsed.tzinfo is not None:
            parsed = parsed.astimezone().replace(tzinfo=None)

        return parsed

    def resizeEvent(self, event):
        super().resizeEvent(event)

        if hasattr(self, "_page_size_timer"):
            self._page_size_timer.start(0)

    def _adjust_page_size(self):
        """Calculate page capacity using the fixed prediction row height."""

        if not hasattr(self, "table"):
            return

        if not self.table.isVisible():
            return

        viewport_height = self.table.viewport().height()

        if viewport_height <= 0:
            return

        new_page_size = max(
            1,
            viewport_height // self.ROW_HEIGHT,
        )

        if new_page_size == self.page_size:
            return

        # Preserve the first record currently displayed.
        previous_start_index = (
            (self.current_page - 1) * self.page_size
        )

        self.page_size = new_page_size

        self.current_page = (
            previous_start_index // self.page_size
        ) + 1

        self._update_pagination(animate=False)

        self._populate_current_page(
            animate_table=False,
            animate_pagination=False,
        )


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
            return "warning" in status and "severe" not in status
        if target == "caution":
            return "caution" in status
        if target == "normal":
            return "normal" in status

        return target in status

    def _validate_filters(self):
        numeric_fields = (
            (self.cycle_min_input, "Cycle minimum", True),
            (self.cycle_max_input, "Cycle maximum", True),
            (self.rul_min_input, "Predicted RUL minimum", False),
            (self.rul_max_input, "Predicted RUL maximum", False),
        )

        parsed = {}

        for field, label, integer_only in numeric_fields:
            text = field.text().strip()

            if not text:
                parsed[field] = None
                continue

            try:
                value = int(text) if integer_only else float(text)
            except ValueError:
                self.export_notification_requested.emit(
                    "Invalid Filter Value",
                    f"{label} must be a valid "
                    f"{'whole number' if integer_only else 'number'}.",
                    "error",
                )
                field.setFocus()
                return False

            if value < 0:
                self.export_notification_requested.emit(
                    "Invalid Filter Value",
                    f"{label} cannot be negative.",
                    "error",
                )
                field.setFocus()
                return False

            parsed[field] = value

        for min_field, max_field, label in (
            (
                self.cycle_min_input,
                self.cycle_max_input,
                "Cycle range"
            ),
            (
                self.rul_min_input,
                self.rul_max_input,
                "Predicted RUL range"
            ),
        ):
            minimum = parsed[min_field]
            maximum = parsed[max_field]

            if (
                minimum is not None
                and maximum is not None
                and minimum > maximum
            ):
                self.export_notification_requested.emit(
                    "Invalid Filter Range",
                    f"{label}: minimum cannot exceed maximum.",
                    "error",
                )
                min_field.setFocus()
                return False

        start = self.from_datetime.value()
        end = self.to_datetime.value()

        if start and end and start > end:
            self.export_notification_requested.emit(
                "Invalid Date Range",
                "The From date/time cannot be later than the To date/time.",
                "error",
            )
            return False

        return True

    @staticmethod
    def _normalize_identifier(value):
        text = str(value).strip().casefold()

        try:
            return str(int(text))
        except (ValueError, TypeError):
            return text

    def _update_result_count_label(self, value):
        self._displayed_result_count = round(value)
        self.result_count.setText(
            f"{self._displayed_result_count:,} MATCHING RECORDS"
        )

    def _animate_result_count(self, target):
        self.result_count_animation.stop()

        start = self._displayed_result_count
        target = int(target)

        self.result_count_animation.setStartValue(start)
        self.result_count_animation.setEndValue(target)
        self.result_count_animation.start()

    def _update_page_size_label(self, value):
        self._displayed_page_size = round(value)
        self.page_size_label.setText(
            f"{self._displayed_page_size:,} PER PAGE"
        )

    def _animate_page_size(self, target):
        target = int(target)

        if target == self._page_size_animation_target:
            return

        self._page_size_animation_target = target
        self.page_size_animation.stop()
        self.page_size_animation.setStartValue(
            self._displayed_page_size
        )
        self.page_size_animation.setEndValue(target)
        self.page_size_animation.start()

    def _effective_page_size(self):
        matching_records = len(self.filtered_records)

        if matching_records == 0:
            return 0

        return min(self.page_size, matching_records)


    def apply_filters(
        self,
        animate_table=True,
        animate_counters=True,
    ):
        if not self._validate_filters():
            return

        dataset = self.dataset_filter.currentText()
        selected_status = self.status_filter.currentText()
        query = self.search_input.text().strip()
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

        if start_dt is not None:
            start_dt = self._record_datetime(start_dt)

        if end_dt is not None:
            end_dt = self._record_datetime(end_dt)

        normalized_query = self._normalize_identifier(query)
        filtered = []

        for record in self.records:
            if len(record) < 8:
                continue

            if (
                dataset != "ALL DATASETS"
                and str(record[1]).strip().upper() != dataset
            ):
                continue

            if (
                selected_status != "ALL CONDITIONS"
                and not self._status_matches(
                    record[5], selected_status
                )
            ):
                continue

            if query:
                value = (
                    record[2]
                    if search_type == "ENGINE ID"
                    else record[0]
                )

                if (
                    self._normalize_identifier(value)
                    != normalized_query
                ):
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

            if start_dt is not None or end_dt is not None:
                record_dt = self._record_datetime(record[7])

                if record_dt is None:
                    continue

                if start_dt is not None and record_dt < start_dt:
                    continue

                if end_dt is not None and record_dt > end_dt:
                    continue

            filtered.append(record)

        def record_id_sort_key(record):
            record_id = str(record[0]).strip()

            if record_id.isdigit():
                return (0, int(record_id))

            return (1, record_id.casefold())

        filtered.sort(key=record_id_sort_key)

        self.filtered_records = filtered
        self.current_page = 1

        # ---------------------------------------------------------
        # RESULT COUNT
        # ---------------------------------------------------------

        if animate_counters:
            self._animate_result_count(
                len(self.filtered_records)
            )
        else:
            self.result_count_animation.stop()
            self._displayed_result_count = len(
                self.filtered_records
            )
            self.result_count.setText(
                f"{self._displayed_result_count:,} MATCHING RECORDS"
            )

        # ---------------------------------------------------------
        # PAGINATION AND TABLE
        # ---------------------------------------------------------

        self._update_pagination(
            animate=animate_counters
        )

        self._populate_current_page(
            animate_table=animate_table,
            animate_pagination=animate_counters,
        )

        if hasattr(self, "_page_size_timer"):
            self._page_size_timer.start(0)

        # ---------------------------------------------------------
        # EMPTY-STATE CONTROL MANAGEMENT
        # ---------------------------------------------------------

        self._update_empty_state_controls()



    def reset_filters(self):
        combos = (
            self.search_type,
            self.dataset_filter,
            self.status_filter,
        )

        for combo in combos:
            combo.blockSignals(True)

        self.search_type.setCurrentIndex(0)
        self.dataset_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)

        for combo in combos:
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

        self._update_empty_state_controls()


    # ---------------------------------------------------------
    # PAGINATION / TABLE
    # ---------------------------------------------------------

    def _animate_pagination_counts(self, start, end, total):
        target = (int(start), int(end), int(total))

        if target == self._displayed_range:
            return

        self.pagination_count_animation.stop()

        self._pagination_animation_start = (
            self._displayed_range
        )
        self._pagination_animation_end = target

        self.pagination_count_animation.start()

    def _update_pagination_count_labels(self, progress):
        start_values = self._pagination_animation_start
        end_values = self._pagination_animation_end

        current_values = tuple(
            round(
                start_values[index]
                + (end_values[index] - start_values[index])
                * float(progress)
            )
            for index in range(3)
        )

        self._displayed_range = current_values

        start, end, total = current_values

        self.entries_label.setText(
            f"SHOWING {start:,}–{end:,} OF {total:,} RECORDS"
        )

    def _update_pagination(self, animate=True):
        total = len(self.filtered_records)
        page_size = self._effective_page_size()

        if animate:
            self._animate_page_size(page_size)
        else:
            self.page_size_animation.stop()
            self._displayed_page_size = page_size
            self._page_size_animation_target = page_size
            self.page_size_label.setText(
                f"{page_size:,} PER PAGE"
            )

        self.total_pages = (
            max(1, (total + page_size - 1) // page_size)
            if page_size > 0
            else 1
        )

        self.current_page = max(
            1,
            min(self.current_page, self.total_pages)
        )

        self.pagination_panel.setVisible(total > 0)

        self.previous_button.setEnabled(
            total > 0 and self.current_page > 1
        )

        self.next_button.setEnabled(
            total > 0 and self.current_page < self.total_pages
        )

        self.page_label.setText(
            f"PAGE {self.current_page} / {self.total_pages}"
        )

        start = (
            (self.current_page - 1) * page_size + 1
            if total else 0
        )

        end = (
            min(self.current_page * page_size, total)
            if total else 0
        )

        if animate:
            self._animate_pagination_counts(
                start,
                end,
                total
            )
        else:
            self.pagination_count_animation.stop()
            self._displayed_range = (start, end, total)
            self._pagination_animation_start = self._displayed_range
            self._pagination_animation_end = self._displayed_range
            self.entries_label.setText(
                f"SHOWING {start:,}–{end:,} OF {total:,} RECORDS"
            )

    def previous_page(self):
        if self.current_page > 1:
            self.go_to_page(self.current_page - 1)

    def next_page(self):
        if self.current_page < self.total_pages:
            self.go_to_page(self.current_page + 1)

    def go_to_page(self, page):
        page = max(1, min(int(page), self.total_pages))

        if page == self.current_page:
            return

        self.current_page = page
        self._update_pagination()
        self._populate_current_page()

    def _populate_current_page(
        self,
        animate_table=True,
        animate_pagination=True,
    ):
        page_size = self._effective_page_size()

        if page_size <= 0:
            self.table.setRowCount(0)
            self.table.setVisible(False)
            self.empty_label.setVisible(True)
            self._update_pagination(animate=animate_pagination)
            self.table_opacity.setOpacity(1.0)
            return

        start = (
            (self.current_page - 1) * page_size
        )

        page_records = [
            record
            for record in self.filtered_records[
                start:start + page_size
            ]
            if len(record) >= 8
        ]

        self.table_fade.stop()
        self.table_opacity.setOpacity(
            0.35 if animate_table else 1.0
        )
        self.table.setRowCount(0)

        for record in page_records:
            values = [
                str(record[0]),
                str(record[1]),
                str(record[2]),
                str(record[3]),
                self._format_rul(record[4]),
                str(record[5]),
                str(record[6]),
                self._get_model_name(record),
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

                item.setTextAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )

                if column == 5:
                    lower = value.strip().lower()

                    for key, color in self.STATUS_COLORS.items():
                        if key in lower:
                            item.setForeground(QColor(color))
                            break

                self.table.setItem(row, column, item)

        has_records = bool(page_records)

        self.table.setVisible(has_records)
        self.empty_label.setVisible(not has_records)

        # Calculate row heights using the full page capacity.
        # This keeps row heights consistent on full and partial pages.
        if has_records:
            self.table.doItemsLayout()

            available_height = self.table.viewport().height()
            full_page_capacity = self.page_size

            if available_height > 0 and full_page_capacity > 0:
                base_height, remainder = divmod(
                    available_height,
                    full_page_capacity
                )

                for row_index in range(self.table.rowCount()):
                    row_height = base_height

                    if row_index < remainder:
                        row_height += 1

                    self.table.setRowHeight(
                        row_index,
                        row_height
                    )

        self._update_pagination(animate=animate_pagination)

        if has_records and animate_table:
            self.table_fade.start()
        else:
            self.table_opacity.setOpacity(1.0)

    # ---------------------------------------------------------
    # EXPORT HELPERS
    # ---------------------------------------------------------

    def _get_export_records(self):
        return [
            [
                *list(record[:7]),
                self._get_model_name(record),
                record[7],
            ]
            for record in self.filtered_records
            if len(record) >= 8
        ]

    def _get_export_records_or_notify(self):
        records = self._get_export_records()

        if records:
            return records

        if not self.records:
            self.export_notification_requested.emit(
                "No Prediction History",
                "No prediction history records found. "
                "Run an engine analysis before exporting.",
                "warning",
            )
        else:
            self.export_notification_requested.emit(
                "No Matching Records",
                "No records match the current filters. "
                "Reset the filters and try exporting again.",
                "warning",
            )

        return None

    @staticmethod
    def _get_export_statistics(records):
        engines = {
            (
                str(record[1]).strip().upper(),
                str(record[2]).strip()
            )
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

    @staticmethod
    def _spreadsheet_safe(value):
        if not isinstance(value, str):
            return value

        if value.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value

        return value

    def _safe_export_record(self, record):
        numeric_columns = {3, 4}
        result = []

        for index, value in enumerate(record):
            if index in numeric_columns:
                result.append(value)
            else:
                result.append(
                    self._spreadsheet_safe(str(value))
                )

        return result

    def _show_export_format_dialog(self):
        """Display the export format popup centered over the main window."""

        self.export_format_dialog = ExportFormatDialog(
            self.window()
        )

        self.export_format_dialog.format_selected.connect(
            self._handle_export_format_selected
        )

        self.export_format_dialog.adjustSize()

        parent_window = self.window()
        center = parent_window.frameGeometry().center()

        popup_geometry = self.export_format_dialog.frameGeometry()
        popup_geometry.moveCenter(center)

        self.export_format_dialog.move(
            popup_geometry.topLeft()
        )

        self.export_format_dialog.show()


    def _handle_export_format_selected(self, selected_format):
        """Dispatch only to exporters that actually exist."""

        exporters = {
            "csv": "export_csv",
            "excel": "export_excel",
            "json": "export_json",
        }

        method_name = exporters.get(selected_format)

        if method_name is None:
            self.export_notification_requested.emit(
                "Export Unavailable",
                f"The selected export format is not supported: "
                f"{selected_format}.",
                "error",
            )
            return

        exporter = getattr(self, method_name, None)

        if not callable(exporter):
            self.export_notification_requested.emit(
                "Export Unavailable",
                f"The {selected_format.upper()} exporter "
                "is not implemented.",
                "error",
            )
            return

        QTimer.singleShot(0, exporter)

    def _get_export_path(
        self, title, filename, file_filter, extension
    ):
        timestamp = datetime.now().strftime("%Y-%m-%d_%I-%M-%p")

        if extension.lower() == ".pdf":
            default_filename = (
                f"Engine_Health_Report_{timestamp}.pdf"
            )
        else:
            default_filename = (
                f"Engine_Health_Records_{timestamp}{extension.lower()}"
            )

        path, _ = QFileDialog.getSaveFileName(
            self,
            title,
            default_filename,
            file_filter,
        )

        if not path:
            return None

        if not path.lower().endswith(extension.lower()):
            path += extension.lower()

        return path

    def _show_export_success(self, file_format, path):
        self.export_notification_requested.emit(
            f"{file_format} Export Complete",
            f"{file_format} file exported successfully:\n{path}",
            "success",
        )

    def _show_export_error(self, file_format, error):
        self.export_notification_requested.emit(
            f"{file_format} Export Failed",
            str(error),
            "error",
        )

    # ---------------------------------------------------------
    # IMPORT PREDICTION HISTORY
    # ---------------------------------------------------------

    @staticmethod
    def _normalize_import_header(value):
        return " ".join(str(value or "").strip().casefold().replace("_", " ").split())


    @classmethod
    def _map_import_headers(cls, headers):
        aliases = {
            "record id": {"record id", "id"},
            "dataset": {"dataset", "subset"},
            "engine id": {"engine id", "unit id", "unit"},
            "cycle": {"cycle", "cycle number"},
            "predicted rul": {
                "predicted rul",
                "rul",
                "predicted remaining useful life",
            },
            "health status": {
                "health status",
                "status",
                "maintenance status",
            },
            "recommendation": {
                "recommendation",
                "maintenance recommendation",
            },
            "created at": {
                "created at",
                "timestamp",
                "date created",
            },
            "snapshot": {
                "snapshot",
                "snapshot json",
                "prediction snapshot",
            },
        }

        normalized = [
            cls._normalize_import_header(value)
            for value in headers
        ]

        mapping = {}

        for canonical, accepted in aliases.items():
            for index, header in enumerate(normalized):
                if header in accepted:
                    mapping[canonical] = index
                    break

        required = {
            "dataset",
            "engine id",
            "cycle",
            "predicted rul",
            "health status",
            "recommendation",
        }

        missing = sorted(required - set(mapping))

        if missing:
            raise ValueError(
                "The file does not contain the required "
                "prediction-history columns: "
                + ", ".join(missing)
            )

        return mapping


    @classmethod
    def _records_from_rows(cls, rows):
        rows = [
            list(row)
            for row in rows
            if row and any(value not in (None, "") for value in row)
        ]

        if not rows:
            raise ValueError(
                "The selected file contains no prediction records."
            )

        header_index = None
        mapping = None

        for index, row in enumerate(rows[:30]):
            try:
                candidate = cls._map_import_headers(row)
                header_index = index
                mapping = candidate
                break
            except ValueError:
                continue

        if mapping is None:
            raise ValueError(
                "Could not locate a valid prediction-history "
                "header row in the file."
            )

        imported = []

        required_positions = [
            mapping[name]
            for name in (
                "dataset",
                "engine id",
                "cycle",
                "predicted rul",
                "health status",
                "recommendation",
            )
        ]

        for row in rows[header_index + 1:]:

            def cell(name, default=None):
                position = mapping.get(name)

                if position is None or position >= len(row):
                    return default

                return row[position]

            if cls._normalize_import_header(
                cell("dataset", "")
            ) in {"dataset", "subset"}:
                continue

            if all(value in (None, "") for value in row):
                continue

            if len(row) <= max(required_positions):
                continue

            rul_value = str(
                cell("predicted rul", "")
            ).strip()

            rul_value = re.sub(
                r"\s*cycles?\s*$",
                "",
                rul_value,
                flags=re.IGNORECASE,
            ).replace(",", "")

            created_at = cell("created at")
            snapshot = cell("snapshot")

            if snapshot in ("", None):
                snapshot = None

            elif isinstance(snapshot, str):
                try:
                    snapshot = json.loads(snapshot)
                except json.JSONDecodeError as error:
                    raise ValueError(
                        "An imported prediction snapshot "
                        "contains invalid JSON."
                    ) from error

            if snapshot is not None and not isinstance(snapshot, dict):
                raise ValueError(
                    "An imported prediction snapshot must be a JSON object."
                )

            imported.append({
                "subset": str(
                    cell("dataset", "")
                ).strip().upper(),

                "unit_id": cell("engine id"),
                "cycle": cell("cycle"),
                "predicted_rul": rul_value,

                "status": str(
                    cell("health status", "")
                ).strip(),

                "recommendation": str(
                    cell("recommendation", "")
                ).strip(),

                "created_at": (
                    str(created_at).strip()
                    if created_at not in (None, "")
                    else None
                ),

                "snapshot": snapshot,
            })

        if not imported:
            raise ValueError(
                "The selected file contains no prediction "
                "records below its header."
            )

        return imported


    def import_records(self):
        """Import prediction history from CSV, Excel, or JSON."""

        path, _ = QFileDialog.getOpenFileName(
            self,
            "Import Prediction History",
            "",
            (
                "Supported Files (*.csv *.xlsx *.json);;"
                "CSV Files (*.csv);;"
                "Excel Workbooks (*.xlsx);;"
                "JSON Files (*.json);;"
            ),
        )

        if not path:
            return

        try:
            suffix = path.lower().rsplit(".", 1)[-1]

            if suffix == "csv":
                with open(
                    path,
                    "r",
                    newline="",
                    encoding="utf-8-sig",
                ) as file:
                    rows = list(csv.reader(file))

                records = self._records_from_rows(rows)

            elif suffix == "xlsx":
                from openpyxl import load_workbook

                workbook = load_workbook(
                    path,
                    read_only=True,
                    data_only=True,
                )

                try:
                    sheet = (
                        workbook["Prediction History"]
                        if "Prediction History" in workbook.sheetnames
                        else workbook.active
                    )

                    records = self._records_from_rows(
                        sheet.iter_rows(values_only=True)
                    )
                finally:
                    workbook.close()

            elif suffix == "json":
                with open(
                    path,
                    "r",
                    encoding="utf-8-sig",
                ) as file:
                    data = json.load(file)

                if isinstance(data, dict):
                    rows = data.get("records")

                elif isinstance(data, list):
                    rows = data

                else:
                    rows = None

                if not isinstance(rows, list) or not rows:
                    raise ValueError(
                        "The JSON file must contain a non-empty "
                        "'records' list."
                    )

                if not all(
                    isinstance(record, dict)
                    for record in rows
                ):
                    raise ValueError(
                        "Every JSON prediction record must be an object."
                    )

                headers = list(rows[0].keys())

                if not headers:
                    raise ValueError(
                        "The JSON prediction records contain no fields."
                    )

                normalized_headers = [
                    self._normalize_import_header(header)
                    for header in headers
                ]

                if (
                    len(set(normalized_headers))
                    != len(normalized_headers)
                ):
                    raise ValueError(
                        "The JSON file contains duplicate fields "
                        "after header normalization."
                    )

                # Validate required prediction-history columns.
                self._map_import_headers(headers)

                expected_fields = set(normalized_headers)

                json_rows = [headers]

                for record_number, record in enumerate(
                    rows,
                    start=1,
                ):
                    normalized_record = {}

                    for key, value in record.items():
                        normalized_key = (
                            self._normalize_import_header(key)
                        )

                        if normalized_key in normalized_record:
                            raise ValueError(
                                f"JSON record {record_number} "
                                "contains duplicate normalized fields."
                            )

                        normalized_record[normalized_key] = value

                    actual_fields = set(normalized_record)

                    if actual_fields != expected_fields:
                        raise ValueError(
                            f"JSON record {record_number} has "
                            "inconsistent fields. Every record must "
                            "contain the same fields."
                        )

                    json_rows.append([
                        normalized_record[normalized]
                        for normalized in normalized_headers
                    ])

                records = self._records_from_rows(json_rows)

            else:
                raise ValueError(
                    "Unsupported file format. "
                    "Choose CSV, XLSX, or JSON."
                )

            self.import_records_requested.emit(records)

        except ImportError as error:
            self.export_notification_requested.emit(
                "Missing Dependency",
                str(error),
                "error",
            )

        except Exception as error:
            self.export_notification_requested.emit(
                "Import Failed",
                str(error),
                "error",
            )

    # ---------------------------------------------------------
    # CSV EXPORT
    # ---------------------------------------------------------

    def export_csv(self):
        records = self._get_export_records_or_notify()

        if records is None:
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
                path, "w", newline="", encoding="utf-8-sig"
            ) as file:
                writer = csv.writer(file)
                writer.writerow(self.HEADERS)
                writer.writerows(
                    self._safe_export_record(record)
                    for record in records
                )

            self._show_export_success("CSV", path)

        except Exception as error:
            self._show_export_error("CSV", error)

    # ---------------------------------------------------------
    # EXCEL EXPORT
    # ---------------------------------------------------------

    def export_excel(self):
        records = self._get_export_records_or_notify()

        if records is None:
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
                sheet.append(
                    self._safe_export_record(record)
                )

            header_fill = PatternFill(
                "solid", fgColor="183D5B"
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
                        "solid", fgColor=fill
                    )

                status_cell.font = Font(
                    name="Arial",
                    size=10,
                    bold=True,
                    color=font_color,
                )

                sheet.row_dimensions[row_index].height = 25

            widths = [13, 13, 13, 12, 18, 19, 55, 24, 23]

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

            summary_rows = [
                ("Total Records", stats["total"]),
                ("Unique Engines", stats["engines"]),
                ("Critical / Severe", stats["critical"]),
                ("Normal Records", stats["normal"]),
            ]

            for row_number, (label, value) in enumerate(
                summary_rows, start=7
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
            self.export_notification_requested.emit(
                "Missing Dependency",
                "Excel export requires openpyxl. Install it using: pip install openpyxl",
                "error",
            )

        except Exception as error:
            self._show_export_error("Excel", error)


    # ---------------------------------------------------------
    # JSON EXPORT
    # ---------------------------------------------------------

    def export_json(self):
        """Export filtered prediction history, including snapshots."""

        records = [
            record
            for record in self.filtered_records
            if len(record) >= 8
        ]

        if not records:
            self._get_export_records_or_notify()
            return

        path = self._get_export_path(
            "Export Prediction History as JSON",
            "prediction_history.json",
            "JSON Files (*.json)",
            ".json",
        )

        if not path:
            return

        try:
            exported_records = []

            for record in records:
                snapshot = None

                if len(record) >= 9 and record[8] not in (
                    None,
                    "",
                ):
                    raw_snapshot = record[8]

                    if isinstance(raw_snapshot, str):
                        try:
                            snapshot = json.loads(raw_snapshot)
                        except json.JSONDecodeError as error:
                            raise ValueError(
                                f"Record ID {record[0]} contains "
                                "invalid stored snapshot JSON."
                            ) from error

                    elif isinstance(raw_snapshot, dict):
                        snapshot = raw_snapshot

                    else:
                        raise ValueError(
                            f"Record ID {record[0]} contains "
                            "an unsupported snapshot data type."
                        )

                    if not isinstance(snapshot, dict):
                        raise ValueError(
                            f"Record ID {record[0]} has a snapshot "
                            "that is not a JSON object."
                        )

                exported_records.append({
                    "Record ID": record[0],
                    "Dataset": record[1],
                    "Engine ID": record[2],
                    "Cycle": record[3],
                    "Predicted RUL": record[4],
                    "Health Status": record[5],
                    "Recommendation": record[6],
                    "Model": (
                        snapshot.get("model_name", "Unknown")
                        if isinstance(snapshot, dict)
                        else "Unknown"
                    ),
                    "Created At": record[7],
                    "Snapshot": snapshot,
                })

            export_data = {
                "report": (
                    "Aircraft Engine Health Monitoring System"
                ),
                "export_type": "Prediction History",
                "schema_version": 1,
                "generated_at": datetime.now().isoformat(
                    timespec="seconds"
                ),
                "record_count": len(exported_records),
                "records": exported_records,
            }

            with open(
                path,
                "w",
                encoding="utf-8",
            ) as file:
                json.dump(
                    export_data,
                    file,
                    indent=4,
                    ensure_ascii=False,
                    allow_nan=False,
                )

            self._show_export_success("JSON", path)

        except Exception as error:
            self._show_export_error("JSON", error)

    @staticmethod
    def _get_model_name(record):
        """Extract the model display name from a prediction snapshot."""

        if len(record) < 9 or not record[8]:
            return "Unknown"

        try:
            snapshot = (
                json.loads(record[8])
                if isinstance(record[8], str)
                else record[8]
            )

            if not isinstance(snapshot, dict):
                return "Unknown"

            model_name = snapshot.get("model_name")

            if not isinstance(model_name, str) or not model_name.strip():
                return "Unknown"

            return model_name.strip()

        except (TypeError, ValueError, json.JSONDecodeError):
            return "Unknown"