
import csv
from datetime import datetime
from html import escape

from gui.custom_icons import svg_icon

from PySide6.QtCore import (
    Qt,
    QRectF,
    QSize,
    Signal,
    QVariantAnimation,
    QPropertyAnimation,
    QEasingCurve,
    QParallelAnimationGroup,
    QDate,
    QTime,
    QDateTime,
)

from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QLinearGradient,
    QFont,
    QFontMetrics,
    QIcon,
)

from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QFrame,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QFileDialog,
    QMessageBox,
    QSlider,
    QGraphicsOpacityEffect,
    QGraphicsDropShadowEffect,
    QStyle,
    QStyleOptionButton,
    QDialog,
    QCalendarWidget,
    QTimeEdit,
    QDialogButtonBox,
)


# =============================================================
# SHARED HEADING ICON
# =============================================================

def make_heading_icon():

    icon = QLabel()
    icon.setFixedSize(27, 27)

    icon.setPixmap(
        svg_icon("intelligence", "#69D9FF", 25).pixmap(25, 25)
    )

    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("background:transparent;")

    return icon


# =============================================================
# ANIMATED ACTION BUTTON
# =============================================================

class AnimatedActionButton(QPushButton):

    def __init__(
        self,
        icon_name,
        label,
        tooltip,
        accent,
        parent=None,
    ):
        super().__init__(parent)

        self.accent = QColor(accent)
        self.button_icon = svg_icon(icon_name, accent, 25)

        self.setText(label)
        self.setIcon(self.button_icon)
        self.setIconSize(QSize(25, 25))

        button_font = QFont()
        button_font.setPointSize(9)
        button_font.setWeight(QFont.Weight.ExtraBold)
        button_font.setLetterSpacing(
            QFont.SpacingType.AbsoluteSpacing,
            0.5,
        )

        self.setFont(button_font)

        metrics = QFontMetrics(button_font)
        text_width = metrics.horizontalAdvance(label)

        required_width = (
            text_width + 25 + 7 + 24 + len(label) * 0.5
        )

        self.setFixedSize(max(104, int(required_width)), 42)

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

        self.animation_group = QParallelAnimationGroup(self)
        self.animation_group.addAnimation(self.blur_animation)
        self.animation_group.addAnimation(self.color_animation)

    def paintEvent(self, event):

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing)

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

        text = self.text()
        text_width = metrics.horizontalAdvance(text)

        icon_width = 25
        icon_height = 25
        spacing = 7

        total_width = icon_width + spacing + text_width
        start_x = (self.width() - total_width) / 2

        icon_pixmap = self.button_icon.pixmap(
            QSize(icon_width, icon_height),
            QIcon.Mode.Disabled if not self.isEnabled()
            else QIcon.Mode.Normal,
            QIcon.State.Off,
        )

        painter.drawPixmap(
            int(start_x),
            int((self.height() - icon_height) / 2),
            icon_pixmap,
        )

        text_rect = QRectF(
            start_x + icon_width + spacing,
            0,
            text_width + 2,
            self.height(),
        )

        painter.setPen(
            QColor(235, 247, 255, 245)
            if self.isEnabled()
            else QColor(170, 190, 205, 120)
        )

        painter.setFont(font)

        painter.drawText(
            text_rect,
            Qt.AlignmentFlag.AlignLeft
            | Qt.AlignmentFlag.AlignVCenter,
            text,
        )

        painter.end()

    def animate_glow(self, hovered):

        self.animation_group.stop()

        target = QColor(
            self.accent.red(),
            self.accent.green(),
            self.accent.blue(),
            135 if hovered else 45,
        )

        self.blur_animation.setStartValue(
            self.shadow.blurRadius()
        )
        self.blur_animation.setEndValue(15 if hovered else 3)

        self.color_animation.setStartValue(
            self.shadow.color()
        )
        self.color_animation.setEndValue(target)

        self.animation_group.start()

    def enterEvent(self, event):
        self.animate_glow(True)
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animate_glow(False)
        self.update()
        super().leaveEvent(event)


# =============================================================
# COMPACT FILTER ACTION BUTTON
# =============================================================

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
                text-align: center;
            }}

            QPushButton:hover {{
                background: rgba(40, 115, 155, 220);
                border: 1px solid #9CE8FF;
            }}

            QPushButton:pressed {{
                background: rgba(12, 54, 85, 220);
            }}
        """)


# =============================================================
# GLASS SURFACE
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
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        gradient = QLinearGradient(
            0, 0, self.width(), self.height()
        )

        gradient.setColorAt(0.0, QColor(210, 240, 255, 38))
        gradient.setColorAt(0.3, QColor(100, 160, 210, 22))
        gradient.setColorAt(0.7, QColor(25, 65, 105, 62))
        gradient.setColorAt(1.0, QColor(5, 20, 45, 100))

        painter.setBrush(gradient)
        painter.setPen(QPen(QColor(210, 240, 255, 100), 1.2))
        painter.drawRoundedRect(rect, 18, 18)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1))

        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2), 16, 16
        )

        reflection = QLinearGradient(0, 2, 0, 55)
        reflection.setColorAt(0, QColor(255, 255, 255, 32))
        reflection.setColorAt(1, QColor(255, 255, 255, 0))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)

        painter.drawRoundedRect(
            QRectF(3, 2, self.width() - 6, 52),
            16,
            16,
        )

        painter.end()


# =============================================================
# ANIMATED STATISTIC CARD
# =============================================================

class HistoryStatistic(GlassSurface):

    def __init__(
        self,
        title,
        value="0",
        accent="#69D9FF",
        icon_name="intelligence",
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
        layout.setContentsMargins(15, 10, 15, 9)
        layout.setSpacing(5)

        heading_row = QHBoxLayout()
        heading_row.setSpacing(7)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(19, 19)
        self.icon_label.setPixmap(
            svg_icon(icon_name, accent, 17).pixmap(17, 17)
        )
        self.icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.icon_label.setStyleSheet(
            "background: transparent;"
        )

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet(f"""
            color: {accent};
            font-size: 9px;
            font-weight: 900;
            letter-spacing: .8px;
            background: transparent;
        """)

        heading_row.addWidget(self.icon_label)
        heading_row.addWidget(self.title_label)
        heading_row.addStretch(1)

        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet(f"""
            color: {accent};
            font-size: 25px;
            font-weight: 900;
            background: transparent;
        """)

        layout.addLayout(heading_row)
        layout.addWidget(self.value_label)
        layout.addStretch(1)

    def _update_animated_value(self, value):
        self.value_label.setText(str(round(value)))

    def set_value(self, value, animate=True):

        try:
            value = int(value)
        except (TypeError, ValueError):
            value = 0

        if not animate:
            self.animation.stop()
            self.current_value = value
            self.value_label.setText(str(value))
            return

        self.animation.stop()
        self.animation.setStartValue(self.current_value)
        self.animation.setEndValue(value)
        self.animation.start()

        self.current_value = value


# =============================================================
# CUSTOM DATE AND TIME DIALOG
# =============================================================

class GlassDateTimeDialog(QDialog):

    def __init__(self, initial_value=None, parent=None):

        super().__init__(parent)

        self.setWindowTitle("Select Date and Time")
        self.setModal(True)
        self.setFixedSize(340, 430)

        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
        )

        self.setStyleSheet("""
            QDialog {
                background: #0B2035;
                border: 1px solid #477B9B;
                border-radius: 14px;
            }

            QLabel {
                color: #D9EEFC;
                background: transparent;
            }

            QCalendarWidget {
                background: #102B43;
                color: white;
                border: 1px solid #355D79;
                border-radius: 8px;
            }

            QCalendarWidget QWidget {
                background: #102B43;
                color: white;
            }

            QCalendarWidget QToolButton {
                color: white;
                background: #173C59;
                border: none;
                border-radius: 5px;
                padding: 5px;
            }

            QCalendarWidget QToolButton:hover {
                background: #245B7B;
            }

            QCalendarWidget QAbstractItemView {
                color: white;
                background: #102B43;
                selection-background-color: #287DA8;
                selection-color: white;
                outline: none;
            }

            QTimeEdit {
                color: white;
                background: #102B43;
                border: 1px solid #47718B;
                border-radius: 7px;
                padding: 7px;
                min-height: 27px;
                font-size: 12px;
            }

            QPushButton {
                color: white;
                background: #174E70;
                border: 1px solid #69D9FF;
                border-radius: 7px;
                padding: 7px 14px;
                font-weight: 800;
            }

            QPushButton:hover {
                background: #246B91;
            }
        """)

        if isinstance(initial_value, QDateTime):
            initial = initial_value
        else:
            initial = QDateTime.currentDateTime()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(12)

        heading = QLabel("SELECT DATE AND TIME")
        heading.setStyleSheet("""
            color: white;
            font-size: 13px;
            font-weight: 900;
            letter-spacing: 1px;
        """)

        layout.addWidget(heading)

        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.setSelectedDate(initial.date())
        self.calendar.setMinimumDate(QDate(2000, 1, 1))
        self.calendar.setMaximumDate(QDate(2100, 12, 31))

        layout.addWidget(self.calendar, 1)

        time_heading = QLabel("SELECT TIME")
        time_heading.setStyleSheet("""
            color: #9FC7DF;
            font-size: 10px;
            font-weight: 800;
        """)

        layout.addWidget(time_heading)

        self.time_edit = QTimeEdit()
        self.time_edit.setDisplayFormat("HH:mm:ss")
        self.time_edit.setTime(initial.time())

        layout.addWidget(self.time_edit)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel
        )

        buttons.button(
            QDialogButtonBox.StandardButton.Ok
        ).setText("CONFIRM")

        buttons.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText("CANCEL")

        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout.addWidget(buttons)

    def selected_datetime(self):

        return QDateTime(
            self.calendar.selectedDate(),
            self.time_edit.time(),
        )


# =============================================================
# DATE TIME FIELD
# =============================================================

class DateTimeField(QWidget):

    value_changed = Signal()

    def __init__(self, placeholder, parent=None):

        super().__init__(parent)

        self.placeholder = placeholder
        self.selected_value = None

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.field = QLineEdit()
        self.field.setReadOnly(True)
        self.field.setPlaceholderText(placeholder)
        self.field.setFixedHeight(34)

        self.field.setStyleSheet("""
            QLineEdit {
                color: white;
                background: rgba(7, 30, 52, 155);
                border: 1px solid rgba(150, 205, 235, 85);
                border-right: none;
                border-radius: 7px 0 0 7px;
                padding: 5px 8px;
                font-size: 10px;
            }

            QLineEdit:focus {
                border-color: #69D9FF;
            }
        """)

        self.button = QPushButton()
        self.button.setFixedSize(34, 34)
        self.button.setIcon(
            svg_icon("calendar", "#69D9FF", 17)
        )
        self.button.setIconSize(QSize(17, 17))
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)

        self.button.setStyleSheet("""
            QPushButton {
                color: white;
                background: rgba(7, 30, 52, 155);
                border: 1px solid rgba(150, 205, 235, 85);
                border-radius: 0 7px 7px 0;
            }

            QPushButton:hover {
                background: rgba(30, 82, 112, 180);
                border-color: #69D9FF;
            }
        """)

        layout.addWidget(self.field, 1)
        layout.addWidget(self.button)

        self.button.clicked.connect(self.open_picker)
        self.field.mousePressEvent = self._field_clicked

    def _field_clicked(self, event):
        self.open_picker()
        QLineEdit.mousePressEvent(self.field, event)

    def open_picker(self):

        dialog = GlassDateTimeDialog(
            self.selected_value,
            self.window(),
        )

        if dialog.exec() == QDialog.DialogCode.Accepted:

            self.selected_value = dialog.selected_datetime()

            self.field.setText(
                self.selected_value.toString("yyyy-MM-dd HH:mm:ss")
            )

            self.value_changed.emit()

    def clear(self):

        self.selected_value = None
        self.field.clear()
        self.value_changed.emit()

    def value(self):
        return self.selected_value


# =============================================================
# PREDICTION HISTORY PAGE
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
        "Status",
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

    # =========================================================
    # MAIN UI
    # =========================================================

    def _build_ui(self):

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 17, 22, 19)
        root.setSpacing(13)

        self._build_header(root)
        self._build_statistics(root)
        self._build_filters(root)
        self._build_records(root)
        self._build_pagination(root)

    # =========================================================
    # HEADER
    # =========================================================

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
            "csv", "EXPORT CSV",
            "Export filtered records as CSV", "#68D6A4",
        )

        self.export_pdf_button = AnimatedActionButton(
            "pdf", "EXPORT PDF",
            "Export filtered records as PDF", "#FF687A",
        )

        self.export_excel_button = AnimatedActionButton(
            "excel", "EXPORT EXCEL",
            "Export filtered records as Excel", "#68D6A4",
        )

        self.refresh_button = AnimatedActionButton(
            "refresh", "REFRESH",
            "Refresh prediction history", "#69D9FF",
        )

        self.back_button = AnimatedActionButton(
            "back", "BACK",
            "Return to the previous dashboard", "#B99AFF",
        )

        layout.addWidget(self.export_csv_button)
        layout.addWidget(self.export_pdf_button)
        layout.addWidget(self.export_excel_button)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.back_button)

        root.addWidget(header)

    # =========================================================
    # STATISTICS
    # =========================================================

    def _build_statistics(self, root):

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(11)

        self.total_stat = HistoryStatistic(
            "TOTAL RECORDS",
            "0",
            "#69D9FF",
            "history",
        )

        self.engines_stat = HistoryStatistic(
            "ENGINES ANALYZED",
            "0",
            "#A9C7E8",
            "analyze",
        )

        self.critical_stat = HistoryStatistic(
            "CRITICAL / SEVERE",
            "0",
            "#FF687A",
            "conditions",
        )

        self.normal_stat = HistoryStatistic(
            "NORMAL RECORDS",
            "0",
            "#68D6A4",
            "intelligence",
        )

        statistics = [
            self.total_stat,
            self.engines_stat,
            self.critical_stat,
            self.normal_stat,
        ]

        for column, statistic in enumerate(statistics):
            grid.addWidget(statistic, 0, column)
            grid.setColumnStretch(column, 1)

        root.addLayout(grid)

    # =========================================================
    # FILTERS
    # =========================================================

    def _build_filters(self, root):

        panel = GlassSurface()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(15, 13, 15, 13)
        layout.setSpacing(12)

        # ---------------- RECORD SEARCH ----------------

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
        self.search_type.setFixedWidth(145)
        self.search_type.setFixedHeight(36)

        self.search_input = QLineEdit()
        self.search_input.setFixedHeight(36)
        self.search_input.setPlaceholderText("Enter engine ID...")

        search_row.addWidget(self.search_type)
        search_row.addWidget(self.search_input, 1)

        layout.addLayout(search_row)

        # ---------------- ADVANCED FILTERS ----------------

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

        self.cycle_min_input = QLineEdit()
        self.cycle_min_input.setPlaceholderText("Min")
        self.cycle_max_input = QLineEdit()
        self.cycle_max_input.setPlaceholderText("Max")

        self.rul_min_input = QLineEdit()
        self.rul_min_input.setPlaceholderText("Min")
        self.rul_max_input = QLineEdit()
        self.rul_max_input.setPlaceholderText("Max")

        for field in (
            self.cycle_min_input,
            self.cycle_max_input,
            self.rul_min_input,
            self.rul_max_input,
        ):
            field.setValidator(
                __import__("PySide6.QtGui", fromlist=["QDoubleValidator"])
                .QDoubleValidator(0.0, 1000000.0, 2, field)
            )

        self.from_datetime = DateTimeField("Select from")
        self.to_datetime = DateTimeField("Select to")

        self.apply_filters_button = FilterActionButton(
            "filter",
            "APPLY",
            "#69D9FF",
        )

        self.reset_filters_button = FilterActionButton(
            "refresh",
            "RESET",
            "#A9C7E8",
        )

        self._style_filter_controls()

        # First filter row: dataset, status, cycle range.

        first_row = QGridLayout()
        first_row.setHorizontalSpacing(10)
        first_row.setVerticalSpacing(5)

        self._add_filter_group(
            first_row, 0, 0, "DATASET", self.dataset_filter
        )

        self._add_filter_group(
            first_row, 0, 1, "HEALTH STATUS", self.status_filter
        )

        cycle_widget = self._make_range_widget(
            self.cycle_min_input,
            self.cycle_max_input,
        )

        self._add_filter_group(
            first_row, 0, 2, "CYCLE RANGE", cycle_widget
        )

        first_row.setColumnStretch(0, 1)
        first_row.setColumnStretch(1, 1)
        first_row.setColumnStretch(2, 1)

        layout.addLayout(first_row)

        # Second filter row: RUL, dates, action buttons.

        second_row = QGridLayout()
        second_row.setHorizontalSpacing(9)
        second_row.setVerticalSpacing(5)

        rul_widget = self._make_range_widget(
            self.rul_min_input,
            self.rul_max_input,
        )

        self._add_filter_group(
            second_row, 0, 0, "PREDICTED RUL RANGE", rul_widget
        )

        self._add_filter_group(
            second_row, 0, 1, "FROM DATE/TIME", self.from_datetime
        )

        self._add_filter_group(
            second_row, 0, 2, "TO DATE/TIME", self.to_datetime
        )

        actions_widget = QWidget()
        actions_layout = QHBoxLayout(actions_widget)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(5)

        actions_layout.addWidget(self.apply_filters_button)
        actions_layout.addWidget(self.reset_filters_button)

        self._add_filter_group(
            second_row, 0, 3, "ACTIONS", actions_widget
        )

        second_row.setColumnStretch(0, 2)
        second_row.setColumnStretch(1, 2)
        second_row.setColumnStretch(2, 2)
        second_row.setColumnStretch(3, 2)

        layout.addLayout(second_row)

        self._apply_filter_styles()

        root.addWidget(panel)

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

    def _style_filter_controls(self):

        style = """
            QLineEdit, QComboBox {
                color: white;
                background: rgba(7, 30, 52, 155);
                border: 1px solid rgba(150, 205, 235, 85);
                border-radius: 7px;
                padding: 5px 8px;
                font-size: 10px;
                selection-background-color: rgba(40, 145, 190, 180);
            }

            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #69D9FF;
            }

            QComboBox::drop-down {
                border: none;
                width: 23px;
            }

            QComboBox QAbstractItemView {
                color: white;
                background: #102B43;
                border: 1px solid #69D9FF;
                selection-background-color: #245B7B;
                outline: none;
                font-size: 10px;
            }
        """

        for control in (
            self.search_type,
            self.search_input,
            self.dataset_filter,
            self.status_filter,
            self.cycle_min_input,
            self.cycle_max_input,
            self.rul_min_input,
            self.rul_max_input,
        ):
            control.setStyleSheet(style)

        for control in (
            self.search_type,
            self.dataset_filter,
            self.status_filter,
        ):
            control.setFixedHeight(34)

    def _apply_filter_styles(self):
        self._style_filter_controls()

    # =========================================================
    # RECORD TABLE
    # =========================================================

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
                color: rgba(240, 248, 255, 245);
                background: rgba(3, 19, 37, 125);
                alternate-background-color: rgba(28, 63, 91, 75);
                border: 1px solid rgba(160, 215, 245, 65);
                border-radius: 9px;
                gridline-color: rgba(175, 215, 240, 35);
                font-size: 12px;
                outline: none;
            }

            QHeaderView::section {
                color: #D9F0FF;
                background: rgba(37, 91, 128, 185);
                border: none;
                border-right: 1px solid rgba(190, 225, 245, 35);
                padding: 13px 8px;
                font-size: 10px;
                font-weight: 900;
            }

            QTableWidget::item {
                padding: 9px 7px;
                border-bottom: 1px solid rgba(180, 215, 240, 25);
            }

            QTableWidget::item:selected {
                background: rgba(40, 145, 190, 145);
                color: white;
            }

            QScrollBar:vertical {
                background: rgba(5, 25, 45, 75);
                width: 9px;
                margin: 2px;
                border-radius: 4px;
            }

            QScrollBar::handle:vertical {
                background: rgba(115, 190, 225, 145);
                border-radius: 4px;
                min-height: 30px;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0;
            }

            QScrollBar:horizontal {
                background: rgba(5, 25, 45, 75);
                height: 9px;
                margin: 2px;
                border-radius: 4px;
            }

            QScrollBar::handle:horizontal {
                background: rgba(115, 190, 225, 145);
                border-radius: 4px;
                min-width: 30px;
            }
        """)

        self.empty_label = QLabel("NO PREDICTION RECORDS FOUND")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setStyleSheet("""
            color: rgba(190, 220, 240, 195);
            font-size: 14px;
            font-weight: 800;
            background: transparent;
            padding: 30px;
        """)

        self.table_opacity = QGraphicsOpacityEffect(self.table)
        self.table_opacity.setOpacity(1.0)
        self.table.setGraphicsEffect(self.table_opacity)

        self.table_fade = QPropertyAnimation(
            self.table_opacity, b"opacity", self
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

    # =========================================================
    # PAGINATION
    # =========================================================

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
            "‹  PREVIOUS", "#69D9FF"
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
        self.page_slider.setTracking(True)

        self.page_slider.setStyleSheet("""
            QSlider::groove:horizontal {
                height: 6px;
                background: rgba(100, 155, 190, 80);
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
            "NEXT  ›", "#69D9FF"
        )

        layout.addWidget(self.entries_label)
        layout.addStretch(1)
        layout.addWidget(self.previous_button)
        layout.addWidget(self.page_slider)
        layout.addWidget(self.page_label)
        layout.addWidget(self.next_button)

        root.addWidget(self.pagination_panel)
        self.pagination_panel.setVisible(False)

    # =========================================================
    # GENERAL BUTTON
    # =========================================================

    @staticmethod
    def _make_button(text, accent):

        button = QPushButton(text)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.setMinimumHeight(39)

        button.setStyleSheet(f"""
            QPushButton {{
                color: white;
                background: rgba(22, 65, 96, 145);
                border: 1px solid {accent};
                border-radius: 7px;
                padding: 8px 13px;
                font-size: 10px;
                font-weight: 900;
                letter-spacing: .5px;
            }}

            QPushButton:hover {{
                background: rgba(42, 112, 150, 195);
            }}

            QPushButton:pressed {{
                background: rgba(15, 48, 76, 220);
            }}

            QPushButton:disabled {{
                color: rgba(170, 195, 215, 90);
                background: rgba(15, 35, 55, 100);
                border: 1px solid rgba(130, 165, 190, 45);
            }}
        """)

        return button

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):

        self.export_csv_button.clicked.connect(self.export_csv)
        self.export_pdf_button.clicked.connect(self.export_pdf)
        self.export_excel_button.clicked.connect(self.export_excel)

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

        self.search_type.currentTextChanged.connect(
            self._update_search_placeholder
        )

        self.previous_button.clicked.connect(self.previous_page)
        self.next_button.clicked.connect(self.next_page)

        self.page_slider.valueChanged.connect(self.go_to_page)

    def _update_search_placeholder(self, search_type):

        if search_type == "ENGINE ID":
            self.search_input.setPlaceholderText(
                "Enter engine ID..."
            )
        else:
            self.search_input.setPlaceholderText(
                "Enter record ID..."
            )

    # =========================================================
    # DATABASE RECORDS
    # =========================================================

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

    # =========================================================
    # FILTER HELPERS
    # =========================================================

    @staticmethod
    def _parse_optional_number(field):

        text = field.text().strip()

        if not text:
            return None

        try:
            return float(text)
        except ValueError:
            return None

    @staticmethod
    def _record_datetime(value):

        if isinstance(value, datetime):
            return value

        text = str(value).strip()

        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%d",
            "%d-%m-%Y %H:%M:%S",
            "%d/%m/%Y %H:%M:%S",
        ]

        for date_format in formats:

            try:
                return datetime.strptime(text, date_format)
            except (ValueError, TypeError):
                continue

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

    # =========================================================
    # FILTER VALIDATION
    # =========================================================

    def _validate_filters(self):

        ranges = [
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
        ]

        for minimum_field, maximum_field, label in ranges:

            minimum = self._parse_optional_number(minimum_field)
            maximum = self._parse_optional_number(maximum_field)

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

    # =========================================================
    # FILTERING
    # =========================================================

    def apply_filters(self):

        if not self._validate_filters():
            return

        selected_dataset = self.dataset_filter.currentText()
        selected_status = self.status_filter.currentText()
        search_text = self.search_input.text().strip().lower()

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

        start_datetime = self.from_datetime.value()
        end_datetime = self.to_datetime.value()

        start_python = (
            start_datetime.toPython()
            if start_datetime else None
        )

        end_python = (
            end_datetime.toPython()
            if end_datetime else None
        )

        records = []

        for record in self.records:

            if len(record) < 8:
                continue

            # Dataset filter.

            if (
                selected_dataset != "ALL DATASETS"
                and str(record[1]).upper() != selected_dataset
            ):
                continue

            # Health status filter.

            if (
                selected_status != "ALL CONDITIONS"
                and not self._status_matches(
                    record[5],
                    selected_status,
                )
            ):
                continue

            # Search filter: exactly one selected identifier.

            if search_text:

                if search_type == "ENGINE ID":
                    searchable = str(record[2]).lower()
                else:
                    searchable = str(record[0]).lower()

                if search_text not in searchable:
                    continue

            # Cycle range.

            try:
                cycle = float(record[3])
            except (ValueError, TypeError):
                continue

            if cycle_min is not None and cycle < cycle_min:
                continue

            if cycle_max is not None and cycle > cycle_max:
                continue

            # Predicted RUL range.

            try:
                rul = float(record[4])
            except (ValueError, TypeError):
                continue

            if rul_min is not None and rul < rul_min:
                continue

            if rul_max is not None and rul > rul_max:
                continue

            # Date/time range.

            record_date = self._record_datetime(record[7])

            if start_python or end_python:

                if record_date is None:
                    continue

                if start_python and record_date < start_python:
                    continue

                if end_python and record_date > end_python:
                    continue

            records.append(record)

        if self.sort_filter_is_oldest():
            records.reverse()

        self.filtered_records = records
        self.current_page = 1

        self._update_pagination()
        self._populate_current_page()

    def sort_filter_is_oldest(self):
        return False

    # =========================================================
    # RESET FILTERS
    # =========================================================

    def reset_filters(self):

        controls = [
            self.search_type,
            self.search_input,
            self.dataset_filter,
            self.status_filter,
            self.cycle_min_input,
            self.cycle_max_input,
            self.rul_min_input,
            self.rul_max_input,
        ]

        for control in controls:
            control.blockSignals(True)

        self.search_type.setCurrentIndex(0)
        self.search_input.clear()

        self.dataset_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)

        self.cycle_min_input.clear()
        self.cycle_max_input.clear()

        self.rul_min_input.clear()
        self.rul_max_input.clear()

        for control in controls:
            control.blockSignals(False)

        self.from_datetime.clear()
        self.to_datetime.clear()

        self.apply_filters()

    # =========================================================
    # PAGINATION LOGIC
    # =========================================================

    def _update_pagination(self):

        total_records = len(self.filtered_records)

        self.total_pages = max(
            1,
            (total_records + self.PAGE_SIZE - 1)
            // self.PAGE_SIZE,
        )

        self.current_page = min(
            self.current_page,
            self.total_pages,
        )

        self.page_slider.blockSignals(True)

        self.page_slider.setRange(1, self.total_pages)
        self.page_slider.setValue(self.current_page)

        self.page_slider.blockSignals(False)

        self.pagination_panel.setVisible(
            total_records > self.PAGE_SIZE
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

        if total_records == 0:
            start = 0
            end = 0
        else:
            start = (
                (self.current_page - 1) * self.PAGE_SIZE
            ) + 1

            end = min(
                self.current_page * self.PAGE_SIZE,
                total_records,
            )

        self.entries_label.setText(
            f"SHOWING {start:,}–{end:,} "
            f"OF {total_records:,} ENTRIES"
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

    # =========================================================
    # TABLE DISPLAY
    # =========================================================

    def _populate_current_page(self):

        start = (self.current_page - 1) * self.PAGE_SIZE
        end = start + self.PAGE_SIZE

        page_records = self.filtered_records[start:end]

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

                    status = value.lower()

                    for key, color in self.STATUS_COLORS.items():

                        if key in status:
                            item.setForeground(QColor(color))
                            break

                self.table.setItem(row, column, item)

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

    # =========================================================
    # EXPORT DATA PREPARATION
    # =========================================================

    def _get_export_records(self):

        return [
            list(record[:8])
            for record in self.filtered_records
            if len(record) >= 8
        ]

    def _get_export_statistics(self, records):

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

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            title,
            filename,
            file_filter,
        )

        if not file_path:
            return None

        if not file_path.lower().endswith(extension):
            file_path += extension

        return file_path

    def _show_export_success(self, file_format, file_path):

        QMessageBox.information(
            self,
            f"{file_format} Export Complete",
            f"{file_format} file exported successfully:\n{file_path}",
        )

    def _show_export_error(self, file_format, error):

        QMessageBox.critical(
            self,
            f"{file_format} Export Failed",
            str(error),
        )

    # =========================================================
    # CSV EXPORT
    # =========================================================

    def export_csv(self):

        records = self._get_export_records()

        if not records:

            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        file_path = self._get_export_path(
            "Export Prediction History as CSV",
            "prediction_history.csv",
            "CSV Files (*.csv)",
            ".csv",
        )

        if not file_path:
            return

        try:

            with open(
                file_path,
                "w",
                newline="",
                encoding="utf-8-sig",
            ) as file:

                writer = csv.writer(file)
                writer.writerow(self.HEADERS)
                writer.writerows(records)

            self._show_export_success("CSV", file_path)

        except Exception as error:
            self._show_export_error("CSV", error)

    # =========================================================
    # EXCEL EXPORT
    # =========================================================

    def export_excel(self):

        records = self._get_export_records()

        if not records:

            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        file_path = self._get_export_path(
            "Export Prediction History as Excel",
            "prediction_history.xlsx",
            "Excel Workbook (*.xlsx)",
            ".xlsx",
        )

        if not file_path:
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
                "solid", fgColor="183D5B"
            )

            header_font = Font(
                name="Arial",
                bold=True,
                color="FFFFFF",
                size=10,
            )

            thin_blue = Side(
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

                cell.border = Border(bottom=thin_blue)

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

                status = str(status_cell.value).lower()

                if "critical" in status or "severe" in status:
                    color = "FCE0E4"
                    font_color = "C62845"

                elif "warning" in status:
                    color = "FFF0D6"
                    font_color = "A96B00"

                elif "caution" in status:
                    color = "FFF8D9"
                    font_color = "927600"

                elif "normal" in status:
                    color = "DDF4E8"
                    font_color = "187548"

                else:
                    color = None
                    font_color = "203448"

                if color:
                    status_cell.fill = PatternFill(
                        "solid",
                        fgColor=color,
                    )

                status_cell.font = Font(
                    name="Arial",
                    size=10,
                    bold=True,
                    color=font_color,
                )

                sheet.row_dimensions[row_index].height = 25

            widths = [
                13, 13, 13, 12, 18, 19, 55, 23,
            ]

            for index, width in enumerate(widths, start=1):
                sheet.column_dimensions[
                    get_column_letter(index)
                ].width = width

            sheet.freeze_panes = "A2"
            sheet.auto_filter.ref = sheet.dimensions

            if sheet.max_row >= 2:

                table = Table(
                    displayName="PredictionHistory",
                    ref=sheet.dimensions,
                )

                table_style = TableStyleInfo(
                    name="TableStyleMedium2",
                    showFirstColumn=False,
                    showLastColumn=False,
                    showRowStripes=True,
                    showColumnStripes=False,
                )

                table.tableStyleInfo = table_style
                sheet.add_table(table)

            summary = workbook.create_sheet("Summary")
            statistics = self._get_export_statistics(records)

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
                ("Total Records", statistics["total"]),
                ("Unique Engines", statistics["engines"]),
                ("Critical / Severe", statistics["critical"]),
                ("Normal Records", statistics["normal"]),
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

            workbook.save(file_path)
            self._show_export_success("Excel", file_path)

        except ImportError:

            QMessageBox.critical(
                self,
                "Missing Dependency",
                "Excel export requires openpyxl.\n\n"
                "Install it using:\n"
                "pip install openpyxl",
            )

        except Exception as error:
            self._show_export_error("Excel", error)

    # =========================================================
    # PDF EXPORT
    # =========================================================

    def export_pdf(self):

        records = self._get_export_records()

        if not records:

            QMessageBox.information(
                self,
                "No Records",
                "There are no valid records to export.",
            )
            return

        file_path = self._get_export_path(
            "Export Prediction History as PDF",
            "prediction_history_report.pdf",
            "PDF Files (*.pdf)",
            ".pdf",
        )

        if not file_path:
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

            statistics = self._get_export_statistics(records)
            page_size = landscape(A4)

            document = SimpleDocTemplate(
                file_path,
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

            subtitle_style = ParagraphStyle(
                "ReportSubtitle",
                parent=styles["Normal"],
                fontName="Helvetica",
                fontSize=9,
                leading=13,
                textColor=colors.HexColor("#52748B"),
                alignment=TA_CENTER,
                spaceAfter=10,
            )

            section_style = ParagraphStyle(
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

            story = []

            story.append(Paragraph(
                "AIRCRAFT ENGINE HEALTH MONITORING SYSTEM",
                report_title,
            ))

            story.append(Paragraph(
                "PREDICTION HISTORY & MAINTENANCE REPORT",
                subtitle_style,
            ))

            generated_at = datetime.now().strftime(
                "%d %B %Y  |  %H:%M:%S"
            )

            story.append(Paragraph(
                f"<b>Report generated:</b> {generated_at}",
                styles["Normal"],
            ))

            story.append(Paragraph(
                f"<b>Records included:</b> {len(records):,}",
                styles["Normal"],
            ))

            story.append(Spacer(1, 7 * mm))

            story.append(Paragraph(
                "EXECUTIVE SUMMARY",
                section_style,
            ))

            summary_data = [
                [
                    "TOTAL RECORDS",
                    "ENGINES ANALYZED",
                    "CRITICAL / SEVERE",
                    "NORMAL RECORDS",
                ],
                [
                    str(statistics["total"]),
                    str(statistics["engines"]),
                    str(statistics["critical"]),
                    str(statistics["normal"]),
                ],
            ]

            summary_table = Table(
                summary_data,
                colWidths=[65 * mm] * 4,
            )

            summary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#183D5B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("BACKGROUND", (0, 1), (-1, 1),
                 colors.HexColor("#EAF3F8")),
                ("GRID", (0, 0), (-1, -1), 0.5,
                 colors.HexColor("#B7D9ED")),
                ("TOPPADDING", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
            ]))

            story.append(summary_table)
            story.append(Spacer(1, 6 * mm))

            story.append(Paragraph(
                "PREDICTION RECORDS",
                section_style,
            ))

            table_data = [[
                Paragraph(header, header_style)
                for header in [
                    "RECORD ID",
                    "DATASET",
                    "ENGINE ID",
                    "CYCLE",
                    "PREDICTED RUL",
                    "HEALTH STATUS",
                    "RECOMMENDATION",
                    "CREATED AT",
                ]
            ]]

            for record in records:

                row = [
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
                ]

                table_data.append(row)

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

            table_commands = [
                ("BACKGROUND", (0, 0), (-1, 0),
                 colors.HexColor("#183D5B")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35,
                 colors.HexColor("#C3D8E5")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (0, 0), (5, -1), "CENTER"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]

            for row_index in range(1, len(table_data)):

                if row_index % 2 == 0:
                    table_commands.append((
                        "BACKGROUND",
                        (0, row_index),
                        (-1, row_index),
                        colors.HexColor("#EEF4F8"),
                    ))

                status = str(
                    records[row_index - 1][5]
                ).lower()

                if "critical" in status or "severe" in status:
                    status_color = colors.HexColor("#C62845")
                elif "warning" in status:
                    status_color = colors.HexColor("#A96B00")
                elif "caution" in status:
                    status_color = colors.HexColor("#927600")
                elif "normal" in status:
                    status_color = colors.HexColor("#187548")
                else:
                    status_color = colors.HexColor("#203448")

                table_commands.append((
                    "TEXTCOLOR",
                    (5, row_index),
                    (5, row_index),
                    status_color,
                ))

            record_table.setStyle(TableStyle(table_commands))
            story.append(record_table)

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

            self._show_export_success("PDF", file_path)

        except ImportError:

            QMessageBox.critical(
                self,
                "Missing Dependency",
                "PDF export requires ReportLab.\n\n"
                "Install it using:\n"
                "pip install reportlab",
            )

        except Exception as error:
            self._show_export_error("PDF", error)
