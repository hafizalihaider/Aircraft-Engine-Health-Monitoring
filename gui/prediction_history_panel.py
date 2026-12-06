
import csv

from PySide6.QtCore import (
    Qt,
    QRectF,
    QSize,
    Signal,
    QVariantAnimation,
    QPropertyAnimation,
    QEasingCurve,
)
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QLinearGradient,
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
)

from gui.custom_icons import svg_icon


# =============================================================
# GLASS SURFACE
# =============================================================

class GlassSurface(QFrame):
    """Translucent glass surface for the history workspace."""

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

        rect = QRectF(self.rect()).adjusted(
            1, 1, -1, -1
        )

        gradient = QLinearGradient(
            0, 0,
            self.width(),
            self.height(),
        )

        gradient.setColorAt(
            0.0, QColor(120, 195, 235, 48)
        )
        gradient.setColorAt(
            0.35, QColor(45, 105, 155, 42)
        )
        gradient.setColorAt(
            0.72, QColor(12, 43, 76, 105)
        )
        gradient.setColorAt(
            1.0, QColor(4, 18, 38, 155)
        )

        painter.setBrush(gradient)
        painter.setPen(
            QPen(
                QColor(155, 220, 255, 95),
                1.2,
            )
        )
        painter.drawRoundedRect(rect, 15, 15)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(QColor(255, 255, 255, 24), 1)
        )

        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2),
            13,
            13,
        )

        reflection = QLinearGradient(
            0, 2, 0, 55
        )

        reflection.setColorAt(
            0, QColor(255, 255, 255, 24)
        )
        reflection.setColorAt(
            1, QColor(255, 255, 255, 0)
        )

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)

        painter.drawRoundedRect(
            QRectF(
                3,
                2,
                self.width() - 6,
                55,
            ),
            13,
            13,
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
        parent=None,
    ):
        super().__init__(parent)

        self.current_value = 0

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
        layout.setContentsMargins(
            16, 11, 16, 10
        )
        layout.setSpacing(5)

        self.title_label = QLabel(title)
        self.title_label.setStyleSheet("""
            color: rgba(175, 205, 228, 215);
            font-size: 10px;
            font-weight: 800;
            letter-spacing: 1px;
            background: transparent;
        """)

        self.value_label = QLabel(str(value))
        self.value_label.setStyleSheet(f"""
            color: {accent};
            font-size: 25px;
            font-weight: 800;
            background: transparent;
        """)

        layout.addWidget(self.title_label)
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
        self.animation.setStartValue(
            self.current_value
        )
        self.animation.setEndValue(value)
        self.animation.start()

        self.current_value = value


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

    def __init__(self, parent=None):
        super().__init__(parent)

        self.records = []
        self.filtered_records = []

        self.current_page = 1
        self.total_pages = 1

        self.setObjectName(
            "predictionHistoryPage"
        )

        # The parent BackgroundWidget supplies the image.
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
        root.setContentsMargins(
            22, 17, 22, 19
        )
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
        layout.setContentsMargins(
            17, 11, 17, 11
        )
        layout.setSpacing(12)

        # -----------------------------------------------------
        # HISTORY ICON
        # -----------------------------------------------------

        icon_container = QFrame()
        icon_container.setFixedSize(48, 48)
        icon_container.setStyleSheet("""
            QFrame {
                background: rgba(35, 112, 155, 75);
                border: 1px solid rgba(105, 217, 255, 150);
                border-radius: 12px;
            }
        """)

        icon_layout = QVBoxLayout(icon_container)
        icon_layout.setContentsMargins(0, 0, 0, 0)

        icon_label = QLabel()
        icon_label.setPixmap(
            svg_icon(
                "history",
                "#69D9FF",
                29,
            ).pixmap(29, 29)
        )
        icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        icon_label.setStyleSheet(
            "background: transparent;"
        )

        icon_layout.addWidget(icon_label)

        layout.addWidget(icon_container)

        # -----------------------------------------------------
        # TITLE AND SUBTITLE
        # -----------------------------------------------------

        title_layout = QVBoxLayout()
        title_layout.setSpacing(4)

        title = QLabel("PREDICTION HISTORY")
        title.setStyleSheet("""
            color: white;
            font-size: 17px;
            font-weight: 900;
            letter-spacing: 1.1px;
            background: transparent;
        """)

        subtitle = QLabel(
            "DATABASE INTELLIGENCE  /  HISTORICAL ENGINE ANALYSIS"
        )
        subtitle.setStyleSheet("""
            color: rgba(155, 205, 235, 215);
            font-size: 8px;
            font-weight: 800;
            letter-spacing: 0.8px;
            background: transparent;
        """)

        activity = QLabel(
            "HISTORICAL DATA MONITORING"
        )
        activity.setStyleSheet("""
            color: #69D9FF;
            font-size: 8px;
            font-weight: 800;
            letter-spacing: 0.9px;
            background: transparent;
        """)

        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)
        title_layout.addWidget(activity)

        layout.addLayout(title_layout, 1)

        # -----------------------------------------------------
        # ACTION BUTTONS
        # -----------------------------------------------------

        self.export_button = self._make_action_button(
            "EXPORT CSV",
            "analyze",
            "#A9D9FF",
            "rgba(35, 91, 135, 155)",
        )

        self.refresh_button = self._make_action_button(
            "REFRESH",
            "reset",
            "#68D6A4",
            "rgba(22, 100, 83, 135)",
        )

        self.back_button = self._make_action_button(
            "BACK",
            "history",
            "#C5A5FF",
            "rgba(82, 55, 125, 145)",
        )

        layout.addWidget(self.export_button)
        layout.addWidget(self.refresh_button)
        layout.addWidget(self.back_button)

        root.addWidget(header)

    # =========================================================
    # ACTION BUTTON FACTORY
    # =========================================================

    @staticmethod
    def _make_action_button(
        text,
        icon_name,
        accent,
        background,
    ):
        button = QPushButton(text)

        # Larger SVG artwork.
        button.setIcon(
            svg_icon(
                icon_name,
                accent,
                26,
            )
        )

        # Explicit display dimensions.
        button.setIconSize(
            QSize(26, 26)
        )

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.setMinimumHeight(42)
        button.setMinimumWidth(105)

        button.setStyleSheet(f"""
            QPushButton {{
                color: {accent};
                background: {background};
                border: 1px solid {accent};
                border-radius: 8px;
                padding: 8px 11px;
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 0.4px;
            }}

            QPushButton:hover {{
                color: white;
                background: rgba(90, 145, 185, 190);
                border: 1px solid white;
            }}

            QPushButton:pressed {{
                background: rgba(15, 35, 60, 220);
                padding-top: 9px;
            }}

            QPushButton:disabled {{
                color: rgba(170, 195, 215, 90);
                background: rgba(15, 35, 55, 100);
                border: 1px solid rgba(130, 165, 190, 45);
            }}
        """)

        return button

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
        )

        self.engines_stat = HistoryStatistic(
            "ENGINES ANALYZED",
            "0",
            "#A9C7E8",
        )

        self.critical_stat = HistoryStatistic(
            "CRITICAL / SEVERE",
            "0",
            "#FF687A",
        )

        self.normal_stat = HistoryStatistic(
            "NORMAL RECORDS",
            "0",
            "#68D6A4",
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

        layout = QHBoxLayout(panel)
        layout.setContentsMargins(
            15, 12, 15, 12
        )
        layout.setSpacing(11)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText(
            "Search record ID, engine ID or recommendation..."
        )
        self.search_input.setMinimumHeight(41)

        self.dataset_filter = QComboBox()
        self.dataset_filter.addItems([
            "ALL DATASETS",
            "FD001",
            "FD002",
            "FD003",
            "FD004",
        ])
        self.dataset_filter.setMinimumHeight(41)
        self.dataset_filter.setMinimumWidth(150)

        self.status_filter = QComboBox()
        self.status_filter.addItems([
            "ALL CONDITIONS",
            "CRITICAL",
            "SEVERE WARNING",
            "WARNING",
            "CAUTION",
            "NORMAL",
        ])
        self.status_filter.setMinimumHeight(41)
        self.status_filter.setMinimumWidth(175)

        self.sort_filter = QComboBox()
        self.sort_filter.addItems([
            "NEWEST FIRST",
            "OLDEST FIRST",
        ])
        self.sort_filter.setMinimumHeight(41)
        self.sort_filter.setMinimumWidth(155)

        self.clear_filters_button = self._make_button(
            "RESET FILTERS",
            "#A9C7E8",
        )

        layout.addWidget(self.search_input, 1)
        layout.addWidget(self.dataset_filter)
        layout.addWidget(self.status_filter)
        layout.addWidget(self.sort_filter)
        layout.addWidget(self.clear_filters_button)

        self._apply_filter_styles()

        root.addWidget(panel)

    # =========================================================
    # RECORD TABLE
    # =========================================================

    def _build_records(self, root):

        panel = GlassSurface()

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(
            15, 13, 15, 13
        )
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

        self.empty_label = QLabel(
            "NO PREDICTION RECORDS FOUND"
        )
        self.empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.empty_label.setStyleSheet("""
            color: rgba(190, 220, 240, 195);
            font-size: 14px;
            font-weight: 800;
            background: transparent;
            padding: 30px;
        """)

        self.table_opacity = QGraphicsOpacityEffect(
            self.table
        )
        self.table_opacity.setOpacity(1.0)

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

    # =========================================================
    # PAGINATION
    # =========================================================

    def _build_pagination(self, root):

        self.pagination_panel = GlassSurface()
        self.pagination_panel.setMinimumHeight(65)

        layout = QHBoxLayout(
            self.pagination_panel
        )
        layout.setContentsMargins(
            15, 9, 15, 9
        )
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

    # =========================================================
    # GENERAL BUTTON
    # =========================================================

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
    # FILTER STYLING
    # =========================================================

    def _apply_filter_styles(self):

        style = """
            QLineEdit, QComboBox {
                color: white;
                background: rgba(7, 30, 52, 155);
                border: 1px solid rgba(150, 205, 235, 85);
                border-radius: 7px;
                padding: 7px 10px;
                font-size: 12px;
                selection-background-color: rgba(40, 145, 190, 180);
            }

            QLineEdit:focus, QComboBox:focus {
                border: 1px solid #69D9FF;
            }

            QComboBox::drop-down {
                border: none;
                width: 25px;
            }

            QComboBox QAbstractItemView {
                color: white;
                background: #102B43;
                border: 1px solid #69D9FF;
                selection-background-color: #245B7B;
                outline: none;
                font-size: 11px;
            }
        """

        self.search_input.setStyleSheet(style)
        self.dataset_filter.setStyleSheet(style)
        self.status_filter.setStyleSheet(style)
        self.sort_filter.setStyleSheet(style)

    # =========================================================
    # SIGNAL CONNECTIONS
    # =========================================================

    def _connect_signals(self):

        self.refresh_button.clicked.connect(
            self.refresh_requested.emit
        )

        self.back_button.clicked.connect(
            self.back_requested.emit
        )

        self.export_button.clicked.connect(
            self.export_csv
        )

        self.clear_filters_button.clicked.connect(
            self.reset_filters
        )

        self.search_input.textChanged.connect(
            self.apply_filters
        )

        self.dataset_filter.currentTextChanged.connect(
            self.apply_filters
        )

        self.status_filter.currentTextChanged.connect(
            self.apply_filters
        )

        self.sort_filter.currentTextChanged.connect(
            self.apply_filters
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

    # =========================================================
    # DATABASE RECORDS
    # =========================================================

    def set_records(self, records):

        self.records = list(records or [])

        self._update_statistics()
        self.apply_filters()

        # No database_status reference here.
        # The database status card was deliberately removed.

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

            status = str(
                record[5]
            ).strip().lower()

            if (
                "critical" in status
                or "severe" in status
            ):
                critical += 1

            elif "normal" in status:
                normal += 1

        self.total_stat.set_value(total)
        self.engines_stat.set_value(len(engines))
        self.critical_stat.set_value(critical)
        self.normal_stat.set_value(normal)

    # =========================================================
    # FILTERING
    # =========================================================

    @staticmethod
    def _status_matches(
        record_status,
        selected_status,
    ):

        status = str(
            record_status
        ).strip().lower()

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

        return target in status

    def apply_filters(self):

        search_text = (
            self.search_input.text()
            .strip()
            .lower()
        )

        selected_dataset = (
            self.dataset_filter.currentText()
        )

        selected_status = (
            self.status_filter.currentText()
        )

        records = list(self.records)

        if selected_dataset != "ALL DATASETS":

            records = [
                record
                for record in records
                if len(record) > 1
                and str(record[1]).upper()
                == selected_dataset
            ]

        if selected_status != "ALL CONDITIONS":

            records = [
                record
                for record in records
                if len(record) > 5
                and self._status_matches(
                    record[5],
                    selected_status,
                )
            ]

        if search_text:

            records = [
                record
                for record in records
                if search_text in " ".join(
                    str(value).lower()
                    for value in record
                )
            ]

        if self.sort_filter.currentText() == "OLDEST FIRST":
            records.reverse()

        self.filtered_records = records
        self.current_page = 1

        self._update_pagination()
        self._populate_current_page()

    def reset_filters(self):

        controls = [
            self.search_input,
            self.dataset_filter,
            self.status_filter,
            self.sort_filter,
        ]

        for control in controls:
            control.blockSignals(True)

        self.search_input.clear()
        self.dataset_filter.setCurrentIndex(0)
        self.status_filter.setCurrentIndex(0)
        self.sort_filter.setCurrentIndex(0)

        for control in controls:
            control.blockSignals(False)

        self.apply_filters()

    # =========================================================
    # PAGINATION LOGIC
    # =========================================================

    def _update_pagination(self):

        total_records = len(
            self.filtered_records
        )

        self.total_pages = max(
            1,
            (
                total_records + self.PAGE_SIZE - 1
            ) // self.PAGE_SIZE,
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
                (self.current_page - 1)
                * self.PAGE_SIZE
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
            self.go_to_page(
                self.current_page - 1
            )

    def next_page(self):

        if self.current_page < self.total_pages:
            self.go_to_page(
                self.current_page + 1
            )

    def go_to_page(self, page):

        page = max(
            1,
            min(
                int(page),
                self.total_pages,
            ),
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

        start = (
            self.current_page - 1
        ) * self.PAGE_SIZE

        end = start + self.PAGE_SIZE

        page_records = (
            self.filtered_records[start:end]
        )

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

        has_records = (
            self.table.rowCount() > 0
        )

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
    # CSV EXPORT
    # =========================================================

    def export_csv(self):

        if not self.filtered_records:

            QMessageBox.information(
                self,
                "No Records",
                "There are no records available to export.",
            )

            return

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Prediction History",
            "prediction_history.csv",
            "CSV Files (*.csv)",
        )

        if not file_path:
            return

        if not file_path.lower().endswith(".csv"):
            file_path += ".csv"

        try:

            with open(
                file_path,
                "w",
                newline="",
                encoding="utf-8-sig",
            ) as file:

                writer = csv.writer(file)

                writer.writerow([
                    "Record ID",
                    "Dataset",
                    "Engine ID",
                    "Cycle",
                    "Predicted RUL",
                    "Status",
                    "Recommendation",
                    "Created At",
                ])

                writer.writerows(
                    self.filtered_records
                )

            QMessageBox.information(
                self,
                "Export Complete",
                "Prediction history exported successfully.",
            )

        except Exception as error:

            QMessageBox.critical(
                self,
                "Export Failed",
                str(error),
            )
