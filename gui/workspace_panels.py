
from gui.custom_icons import svg_icon

from PySide6.QtCore import (
    Qt, QSize, Signal, QRectF, QEvent,
    QPropertyAnimation, QEasingCurve, QParallelAnimationGroup
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QLinearGradient,
    QIntValidator, QPalette
)
from PySide6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QSizePolicy, QGraphicsDropShadowEffect,
    QFrame, QAbstractItemView
)


def apply_glass_combo_style(combo):
    """Apply the shared dark, rounded glass popup."""
    combo.setMaxVisibleItems(8)

    combo.setStyleSheet("""
        QComboBox {
            color: white;
            background: rgba(12,38,65,105);
            border: 1px solid rgba(170,225,255,125);
            border-radius: 8px;
            padding: 7px 10px;
            min-height: 24px;
            font-size: 12px;
        }

        QComboBox:hover {
            background: rgba(35,95,135,125);
            border: 1px solid rgba(105,217,255,190);
        }

        QComboBox:focus {
            border: 1px solid #69D9FF;
        }

        QComboBox::drop-down {
            border: none;
            width: 27px;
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

    view.setVerticalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAsNeeded
    )
    view.setHorizontalScrollBarPolicy(
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )

    view.setMinimumWidth(max(combo.width(), 145))
    view.setContentsMargins(0, 0, 0, 0)
    view.setViewportMargins(0, 0, 0, 0)

    popup = view.window()

    popup.setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )
    popup.setAutoFillBackground(True)

    popup_palette = popup.palette()

    for role in (
        QPalette.ColorRole.Window,
        QPalette.ColorRole.Base,
        QPalette.ColorRole.Button,
        QPalette.ColorRole.AlternateBase,
    ):
        popup_palette.setColor(
            role, QColor("#0B243B")
        )

    popup_palette.setColor(
        QPalette.ColorRole.WindowText,
        QColor("#EAF7FF")
    )
    popup_palette.setColor(
        QPalette.ColorRole.Text,
        QColor("#EAF7FF")
    )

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

    view.setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )
    view.setAutoFillBackground(True)
    view.viewport().setAutoFillBackground(True)

    view_palette = view.palette()

    view_palette.setColor(
        QPalette.ColorRole.Window,
        QColor("#0B243B")
    )
    view_palette.setColor(
        QPalette.ColorRole.Base,
        QColor("#0B243B")
    )
    view_palette.setColor(
        QPalette.ColorRole.AlternateBase,
        QColor("#102F49")
    )
    view_palette.setColor(
        QPalette.ColorRole.Text,
        QColor("#EAF7FF")
    )
    view_palette.setColor(
        QPalette.ColorRole.WindowText,
        QColor("#EAF7FF")
    )
    view_palette.setColor(
        QPalette.ColorRole.Highlight,
        QColor("#24658A")
    )
    view_palette.setColor(
        QPalette.ColorRole.HighlightedText,
        QColor("#FFFFFF")
    )

    view.setPalette(view_palette)
    view.viewport().setPalette(view_palette)

    view.viewport().setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )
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
            min-height: 20px;
            padding: 2px 9px;
            border: none;
            border-radius: 5px;
        }

        QAbstractItemView::item:hover {
            background: #1B4968;
        }

        QAbstractItemView::item:selected {
            background: #24658A;
        }

        QAbstractItemView::corner {
            background: #0B243B;
            border: none;
        }

        QAbstractScrollArea,
        QAbstractScrollArea::viewport {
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

        QScrollBar::handle:vertical:hover {
            background: #69D9FF;
        }

        QScrollBar::add-line:vertical,
        QScrollBar::sub-line:vertical {
            height: 0;
            border: none;
            background: #0B243B;
        }

        QScrollBar::add-page:vertical,
        QScrollBar::sub-page:vertical {
            background: #071B2D;
            border: none;
        }
    """)


def make_heading_icon():
    icon = QLabel()
    icon.setFixedSize(27, 27)

    icon.setPixmap(
        svg_icon(
            "intelligence",
            "#69D9FF",
            25
        ).pixmap(25, 25)
    )

    icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
    icon.setStyleSheet("background: transparent;")

    return icon


class AnimatedActionButton(QPushButton):
    """Labeled action control with a solid SVG icon and restrained glow."""

    def __init__(self, icon_name, tooltip, accent, parent=None):
        super().__init__(parent)

        self.accent = QColor(accent)

        self.setText({
            "analyze": "ANALYZE",
            "reset": "RESET",
            "history": "HISTORY"
        }.get(icon_name, tooltip.upper()))

        self.setIcon(
            svg_icon(icon_name, accent, 25)
        )
        self.setIconSize(QSize(25, 25))
        self.setFixedSize(104, 42)

        self.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)

        self.setStyleSheet("""
            QPushButton {
                color: rgba(235,247,255,245);
                background: rgba(14,42,67,125);
                border: 1px solid rgba(115,190,225,105);
                border-radius: 10px;
                padding: 5px 10px;
                spacing: 7px;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: .5px;
                text-align: left;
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

        self.shadow.setColor(
            QColor(
                self.accent.red(),
                self.accent.green(),
                self.accent.blue(),
                45
            )
        )

        self.setGraphicsEffect(self.shadow)
        self.shadow.setEnabled(False)

        self.blur_animation = QPropertyAnimation(
            self.shadow,
            b"blurRadius",
            self
        )
        self.blur_animation.setDuration(220)
        self.blur_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.color_animation = QPropertyAnimation(
            self.shadow,
            b"color",
            self
        )
        self.color_animation.setDuration(220)
        self.color_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.animation_group = QParallelAnimationGroup(self)
        self.animation_group.addAnimation(
            self.blur_animation
        )
        self.animation_group.addAnimation(
            self.color_animation
        )

    def animate_glow(self, hovered):
        self.animation_group.stop()

        target = QColor(
            self.accent.red(),
            self.accent.green(),
            self.accent.blue(),
            135 if hovered else 45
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

        self.animation_group.start()

    def enterEvent(self, event):
        self.animate_glow(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.animate_glow(False)
        super().leaveEvent(event)


class GlassPanel(QWidget):
    """Shared glass panel with an optional opaque notification mode."""

    def paintEvent(self, event):
        painter = QPainter(self)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        rect = QRectF(self.rect()).adjusted(
            1, 1, -1, -1
        )

        notification_mode = getattr(
            self,
            "opaque_notification",
            False
        )

        # FIX: Initialize the gradient before setting its color stops.
        gradient = QLinearGradient(
            0, 0, self.width(), self.height()
        )

        if notification_mode:
            gradient.setColorAt(
                0, QColor(5, 18, 35, 245)
            )
            gradient.setColorAt(
                0.3, QColor(5, 18, 35, 245)
            )
            gradient.setColorAt(
                0.7, QColor(5, 18, 35, 245)
            )
            gradient.setColorAt(
                1, QColor(5, 18, 35, 245)
            )

            border_color = QColor(
                105, 160, 195, 180
            )

        else:
            gradient.setColorAt(
                0, QColor(210, 240, 255, 38)
            )
            gradient.setColorAt(
                0.3, QColor(100, 160, 210, 22)
            )
            gradient.setColorAt(
                0.7, QColor(25, 65, 105, 62)
            )
            gradient.setColorAt(
                1, QColor(5, 20, 45, 100)
            )

            border_color = QColor(
                210, 240, 255, 100
            )

        painter.setBrush(gradient)
        painter.setPen(
            QPen(border_color, 1.2)
        )

        painter.drawRoundedRect(
            rect, 18, 18
        )

        painter.setBrush(
            Qt.BrushStyle.NoBrush
        )
        painter.setPen(
            QPen(QColor(255, 255, 255, 28), 1)
        )

        painter.drawRoundedRect(
            rect.adjusted(2, 2, -2, -2),
            16,
            16
        )

        painter.end()


class GlassNotification(QDialog):
    """Solid custom application notification dialog."""

    def __init__(
        self,
        parent,
        title,
        message,
        level="info"
    ):
        super().__init__(parent)

        self.setWindowTitle(title)
        self.setModal(True)

        self.setWindowFlags(
            Qt.WindowType.Dialog |
            Qt.WindowType.FramelessWindowHint
        )

        # Fully opaque notification window.
        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            False
        )
        self.setAutoFillBackground(True)

        self.setMinimumWidth(390)
        self.setMaximumWidth(480)

        accent_colors = {
            "info": "#55C8F5",
            "warning": "#FFBE62",
            "error": "#FF6878",
        }

        accent = accent_colors.get(
            level, "#55C8F5"
        )

        self.setStyleSheet("""
            QDialog {
                background-color: #071525;
                border: 1px solid #29435E;
            }
        """)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)

        container = QFrame()
        container.setObjectName(
            "notificationContainer"
        )

        container.setStyleSheet("""
            QFrame#notificationContainer {
                background-color: #0B1D30;
                border: none;
                border-radius: 12px;
            }
        """)

        root_layout.addWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(
            24, 22, 24, 20
        )
        layout.setSpacing(16)

        # Notification heading.
        heading_layout = QHBoxLayout()
        heading_layout.setSpacing(10)

        indicator = QLabel("●")
        indicator.setStyleSheet(f"""
            QLabel {{
                color: {accent};
                font-size: 13px;
                background: transparent;
                border: none;
            }}
        """)

        heading = QLabel(title.upper())
        heading.setWordWrap(True)

        heading.setStyleSheet(f"""
            QLabel {{
                color: {accent};
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }}
        """)

        heading_layout.addWidget(indicator)
        heading_layout.addWidget(heading, 1)

        layout.addLayout(heading_layout)

        # Separator.
        separator = QFrame()
        separator.setFixedHeight(1)

        separator.setStyleSheet("""
            background-color: #29435E;
            border: none;
        """)

        layout.addWidget(separator)

        # Notification message.
        message_label = QLabel(str(message))
        message_label.setWordWrap(True)

        message_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        message_label.setMinimumHeight(35)

        message_label.setStyleSheet("""
            QLabel {
                color: #F0F4FA;
                font-size: 13px;
                background: transparent;
                border: none;
                padding: 3px 0;
            }
        """)

        layout.addWidget(message_label)

        # Bottom button.
        button_layout = QHBoxLayout()
        button_layout.addStretch()

        ok_button = QPushButton("OK")
        ok_button.setFixedSize(95, 34)

        ok_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        ok_button.setDefault(True)

        ok_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #15334F;
                color: #FFFFFF;
                border: 1px solid {accent};
                border-radius: 6px;
                font-size: 12px;
                font-weight: bold;
            }}

            QPushButton:hover {{
                background-color: #204765;
            }}

            QPushButton:pressed {{
                background-color: #102A40;
            }}
        """)

        ok_button.clicked.connect(self.accept)

        button_layout.addWidget(ok_button)
        layout.addLayout(button_layout)

        self.adjustSize()

        # Center over the parent window.
        if parent is not None:
            center = parent.frameGeometry().center()

            self.move(
                center.x() - self.width() // 2,
                center.y() - self.height() // 2
            )


def show_glass_notification(
    parent,
    title,
    message,
    level="info"
):
    """
    Display the custom solid notification dialog.

    Returns the dialog's execution result.
    """

    notification = GlassNotification(
        parent,
        title,
        message,
        level
    )

    return notification.exec()


class EngineSelectionPanel(GlassPanel):
    analyze_requested = Signal(str, str)
    reset_requested = Signal()
    history_requested = Signal()
    subset_changed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setMinimumWidth(250)

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )

        self.engine_ids = set()
        self.dataset_loaded = False
        self.current_subset = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            14, 12, 14, 12
        )
        layout.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(2)

        heading = QLabel("ENGINE CONTROL")

        heading.setStyleSheet("""
            color: white;
            font-size: 14px;
            font-weight: 800;
            letter-spacing: .8px;
            background: transparent;
        """)

        subtitle = QLabel(
            "SELECTION & CONFIGURATION"
        )

        subtitle.setStyleSheet("""
            color: rgba(155,205,235,190);
            font-size: 8px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
        """)

        heading_layout.addWidget(heading)
        heading_layout.addWidget(subtitle)

        header.addWidget(make_heading_icon())
        header.addLayout(heading_layout, 1)

        layout.addLayout(header)

        layout.addWidget(
            self.create_label("DATASET SUBSET")
        )

        self.subset_combo = QComboBox()

        self.subset_combo.addItems([
            "FD001",
            "FD002",
            "FD003",
            "FD004"
        ])

        self.subset_combo.setCurrentIndex(-1)

        layout.addWidget(self.subset_combo)

        layout.addWidget(
            self.create_label("ENGINE IDENTIFICATION")
        )

        self.engine_combo = QComboBox()
        self.engine_combo.setEditable(True)
        self.engine_combo.setMaxVisibleItems(8)

        self.engine_combo.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )

        self.engine_combo.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.engine_combo.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )

        self.engine_combo.setPlaceholderText(
            "Select or type engine ID"
        )

        self.engine_combo.lineEdit().setValidator(
            QIntValidator(1, 9999, self)
        )

        self.engine_combo.lineEdit().setClearButtonEnabled(
            True
        )

        self.engine_combo.lineEdit().installEventFilter(
            self
        )

        self.engine_combo.lineEdit().setStyleSheet("""
            QLineEdit {
                color: white;
                background: transparent;
                border: none;
                padding: 0;
                font-size: 12px;
            }
        """)

        layout.addWidget(self.engine_combo)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(
            0, 2, 0, 0
        )
        button_row.setSpacing(9)

        self.analyze_button = AnimatedActionButton(
            "analyze",
            "Analyze engine health",
            "#48D9FF"
        )

        self.reset_button = AnimatedActionButton(
            "reset",
            "Reset engine selection",
            "#A9C7E8"
        )

        self.history_button = AnimatedActionButton(
            "history",
            "Open prediction history",
            "#B99AFF"
        )

        self.analyze_button.setObjectName(
            "analyze"
        )
        self.reset_button.setObjectName(
            "reset"
        )
        self.history_button.setObjectName(
            "history"
        )

        button_row.addStretch(1)
        button_row.addWidget(self.analyze_button)
        button_row.addWidget(self.reset_button)
        button_row.addWidget(self.history_button)
        button_row.addStretch(1)

        layout.addLayout(button_row)

        self.subset_combo.currentTextChanged.connect(
            self._on_subset_changed
        )

        self.engine_combo.lineEdit().textChanged.connect(
            self._on_engine_changed
        )

        self.analyze_button.clicked.connect(
            self.request_analysis
        )

        self.reset_button.clicked.connect(
            self.reset_requested.emit
        )

        self.history_button.clicked.connect(
            self.history_requested.emit
        )

        apply_glass_combo_style(
            self.subset_combo
        )

        apply_glass_combo_style(
            self.engine_combo
        )

        self._update_readiness()

    def eventFilter(self, watched, event):
        if (
            watched is self.engine_combo.lineEdit()
            and event.type() == QEvent.Type.MouseButtonPress
        ):
            self.engine_combo.showPopup()

        return super().eventFilter(
            watched, event
        )

    @staticmethod
    def create_label(text):
        label = QLabel(text)

        label.setStyleSheet("""
            color: rgba(215,235,250,220);
            font-size: 9px;
            font-weight: 800;
            letter-spacing: .8px;
            background: transparent;
        """)

        return label

    def _on_subset_changed(self, subset):
        self.current_subset = subset
        self.dataset_loaded = False
        self.engine_ids.clear()

        self.engine_combo.blockSignals(True)

        self.engine_combo.clear()
        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()

        self.engine_combo.blockSignals(False)

        self._update_readiness()
        self.subset_changed.emit(subset)

    def _on_engine_changed(self, engine_text):
        self._update_readiness()

    def _update_readiness(self):
        text = self.engine_combo.currentText().strip()

        valid = (
            self.dataset_loaded
            and text.isdigit()
            and int(text) in self.engine_ids
        )

        self.analyze_button.setEnabled(
            bool(valid)
        )

    def set_engine_ids(self, engine_ids):
        ids = sorted(
            set(int(value) for value in engine_ids)
        )

        self.engine_ids = set(ids)
        self.dataset_loaded = bool(ids)

        self.engine_combo.blockSignals(True)

        self.engine_combo.clear()

        if ids:
            self.engine_combo.addItems(
                [str(value) for value in ids]
            )

        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()

        self.engine_combo.lineEdit().setPlaceholderText(
            "Select or type engine ID"
        )

        self.engine_combo.blockSignals(False)

        if not ids:
            self._clear_dataset_selection()

        self._update_readiness()

    def _clear_dataset_selection(self):
        self.dataset_loaded = False
        self.engine_ids.clear()
        self.current_subset = ""

        self.subset_combo.blockSignals(True)

        self.subset_combo.clear()
        self.subset_combo.setCurrentIndex(-1)

        self.subset_combo.blockSignals(False)

        self.engine_combo.blockSignals(True)

        self.engine_combo.clear()
        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()

        self.engine_combo.lineEdit().setPlaceholderText(
            "Select or type engine ID"
        )

        self.engine_combo.blockSignals(False)

        self._update_readiness()

    def set_dataset_error(
        self,
        message="Dataset could not be loaded"
    ):
        self._clear_dataset_selection()

        show_glass_notification(
            self,
            "Dataset Error",
            message,
            "error"
        )

    def get_selection(self):
        return (
            self.subset_combo.currentText(),
            self.engine_combo.currentText().strip()
        )

    def request_analysis(self):
        subset, engine_id = self.get_selection()

        if (
            not self.dataset_loaded
            or not subset
            or not engine_id.isdigit()
            or int(engine_id) not in self.engine_ids
        ):
            self._update_readiness()
            return

        self.analyze_requested.emit(
            subset,
            engine_id
        )

    def reset_panel(self):
        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()

        self._update_readiness()


class PredictionHistoryPanel(GlassPanel):
    refresh_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(
            20, 18, 20, 18
        )
        layout.setSpacing(12)

        top = QHBoxLayout()

        heading = QLabel(
            "PREDICTION HISTORY"
        )

        heading.setStyleSheet("""
            color: white;
            font-size: 17px;
            font-weight: 700;
            letter-spacing: 1px;
            background: transparent;
        """)

        top.addWidget(make_heading_icon())
        top.addWidget(heading)
        top.addStretch()

        self.refresh_button = QPushButton(
            "REFRESH"
        )

        self.back_button = QPushButton(
            "BACK"
        )

        top.addWidget(self.refresh_button)
        top.addWidget(self.back_button)

        layout.addLayout(top)

        self.record_count = QLabel(
            "Saved prediction records"
        )

        self.record_count.setStyleSheet("""
            color: rgba(215,235,250,190);
            font-size: 10px;
            background: transparent;
        """)

        layout.addWidget(self.record_count)

        self.table = QTableWidget(0, 8)

        self.table.setHorizontalHeaderLabels([
            "Record ID",
            "Dataset",
            "Engine ID",
            "Cycle",
            "Predicted RUL",
            "Status",
            "Recommendation",
            "Created At"
        ])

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
        self.table.setWordWrap(True)

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            QHeaderView.ResizeMode.ResizeToContents
        )

        header.setSectionResizeMode(
            6,
            QHeaderView.ResizeMode.Stretch
        )

        self.table.setStyleSheet("""
            QTableWidget {
                color: rgba(240,248,255,235);
                background: rgba(5,25,48,85);
                border: 1px solid rgba(205,235,255,65);
                border-radius: 8px;
                gridline-color: rgba(205,235,255,35);
                font-size: 10px;
            }

            QHeaderView::section {
                color: white;
                background: rgba(55,105,145,150);
                border: none;
                padding: 8px 4px;
                font-size: 10px;
                font-weight: 700;
            }

            QTableWidget::item {
                padding: 6px 4px;
            }

            QTableWidget::item:selected {
                background: rgba(35,145,195,145);
            }
        """)

        layout.addWidget(self.table)

        self.empty_label = QLabel(
            "No saved predictions yet."
        )

        self.empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        self.empty_label.setStyleSheet("""
            color: rgba(215,235,250,170);
            font-size: 12px;
            background: transparent;
        """)

        layout.addWidget(self.empty_label)

        self.setStyleSheet("""
            QPushButton {
                color: white;
                background: rgba(100,145,180,65);
                border: 1px solid rgba(205,235,255,90);
                border-radius: 7px;
                padding: 8px 12px;
                font-size: 10px;
                font-weight: 700;
            }

            QPushButton:hover {
                background: rgba(110,175,215,110);
            }
        """)

        self.refresh_button.clicked.connect(
            self.refresh_requested.emit
        )

        self.back_button.clicked.connect(
            self.back_requested.emit
        )

        self.table.cellDoubleClicked.connect(
            self.show_record_details
        )

        self.records = []

    def set_records(self, records):
        self.records = records
        self.table.setRowCount(len(records))

        for row, record in enumerate(records):
            values = [
                str(record[0]),
                str(record[1]),
                str(record[2]),
                str(record[3]),
                f"{float(record[4]):.2f}",
                str(record[5]),
                str(record[6]),
                str(record[7])
            ]

            for column, value in enumerate(values):
                item = QTableWidgetItem(value)

                item.setFlags(
                    item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )

                self.table.setItem(
                    row,
                    column,
                    item
                )

        self.record_count.setText(
            f"{len(records)} saved prediction record(s)"
        )

        self.empty_label.setVisible(
            not records
        )

        self.table.setVisible(
            bool(records)
        )

    def show_record_details(self, row, column):
        if row < 0 or row >= len(self.records):
            return

        record = self.records[row]

        details = (
            f"Record ID: {record[0]}\n"
            f"Dataset: {record[1]}\n"
            f"Engine ID: {record[2]}\n"
            f"Final cycle: {record[3]}\n"
            f"Predicted RUL: {float(record[4]):.2f} cycles\n"
            f"Maintenance status: {record[5]}\n"
            f"Recommendation: {record[6]}\n"
            f"Created at: {record[7]}"
        )

        show_glass_notification(
            self,
            "Prediction Record Details",
            details,
            "info"
        )
