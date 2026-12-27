
from gui.custom_icons import svg_icon

from PySide6.QtCore import (
    Qt, QSize, Signal, QEvent, QTimer, QByteArray,
    QPropertyAnimation, QEasingCurve, QParallelAnimationGroup
)
from PySide6.QtGui import (
    QColor, QIntValidator, QPalette, QIcon, QPixmap,
    QPainter, QPen
)
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QLabel,
    QComboBox, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QSizePolicy, QGraphicsDropShadowEffect,
    QFrame, QToolButton, QDialog
)
from gui.glass_effect import GlassPanel


def _create_white_clear_icon(size=16):
    """Create a crisp white X icon for editable combo-box clear buttons."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor("#FFFFFF"))
    pen.setWidthF(1.8)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(pen)

    margin = 4
    painter.drawLine(margin, margin, size - margin, size - margin)
    painter.drawLine(size - margin, margin, margin, size - margin)

    painter.end()
    return QIcon(pixmap)


def _style_clear_button(line_edit):
    """Force the QLineEdit clear button to use a white X."""
    clear_button = line_edit.findChild(QToolButton)

    if clear_button is None:
        return

    clear_button.setIcon(_create_white_clear_icon(16))
    clear_button.setIconSize(QSize(14, 14))
    clear_button.setCursor(Qt.CursorShape.PointingHandCursor)
    clear_button.setStyleSheet("""
        QToolButton {
            background: transparent;
            border: none;
            padding: 2px;
        }

        QToolButton:hover {
            background: rgba(255, 255, 255, 18);
            border-radius: 4px;
        }

        QToolButton:pressed {
            background: rgba(255, 255, 255, 35);
            border-radius: 4px;
        }
    """)


def apply_glass_combo_style(combo):
    """Apply the shared dark, rounded glass popup."""
    combo.setMaxVisibleItems(8)

    combo.setStyleSheet("""
        QComboBox {
            background: rgba(12,38,65,105);
            color: #FFFFFF;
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
    """Labeled action control with distinct colors and a restrained glow."""

    def __init__(self, icon_name, tooltip, accent, parent=None):
        super().__init__(parent)

        self.accent = QColor(accent)

        colors = {
            "analyze": {
                "background": "rgba(8, 91, 119, 190)",
                "hover": "rgba(10, 125, 157, 225)",
                "pressed": "rgba(5, 70, 96, 230)",
                "border": "rgba(72, 217, 255, 150)",
            },
            "reset": {
                "background": "rgba(14,42,67,125)",
                "hover": "rgba(30,82,112,155)",
                "pressed": "rgba(22,65,94,190)",
                "border": "rgba(115,190,225,105)",
            },
            "history": {
                "background": "rgba(14,42,67,125)",
                "hover": "rgba(30,82,112,155)",
                "pressed": "rgba(22,65,94,190)",
                "border": "rgba(115,190,225,105)",
            },
        }

        palette = colors.get(icon_name, colors["analyze"])

        self.setText({
            "analyze": "ANALYZE",
            "reset": "RESET",
            "history": "HISTORY",
        }.get(icon_name, tooltip.upper()))

        self.setIcon(svg_icon(icon_name, accent, 25))
        self.setIconSize(QSize(25, 25))

        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed
        )
        self.setMinimumWidth(0)
        self.setFixedHeight(42)

        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)

        self.setStyleSheet(f"""
            QPushButton {{
                color: rgba(245, 250, 255, 245);
                background: {palette["background"]};
                border: 1px solid {palette["border"]};
                border-radius: 10px;
                padding: 5px 8px;
                spacing: 5px;
                font-size: 9px;
                font-weight: 800;
                letter-spacing: .5px;
            }}

            QPushButton:hover {{
                background: {palette["hover"]};
                border: 1px solid rgba(72, 217, 255, 150);
            }}

            QPushButton:pressed {{
                background: {palette["pressed"]};
            }}

            QPushButton:disabled {{
                color: rgba(170, 190, 205, 120);
                background: rgba(40, 60, 75, 65);
                border: 1px solid rgba(130, 160, 180, 45);
            }}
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
        self.animation_group.addAnimation(self.blur_animation)
        self.animation_group.addAnimation(self.color_animation)

    def animate_glow(self, hovered):
        self.animation_group.stop()

        blue = QColor(72, 217, 255)

        target = QColor(
            blue.red(),
            blue.green(),
            blue.blue(),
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
        super().enterEvent(event)

    def leaveEvent(self, event):
        super().leaveEvent(event)


class GlassNotification(QDialog):
    """Centered, non-modal notification using custom SVG icons."""

    DIALOG_WIDTH = 440
    CORNER_RADIUS = 18

    LEVELS = {
        "success": {
            "heading": "Operation successful",
            "subtitle": "Completed successfully",
            "accent": "#55D6A3",
            "icon_bg": "#153E38",
            "button_text": "#071B18",
        },
        "warning": {
            "heading": "Action required",
            "subtitle": "Please review this action",
            "accent": "#FFBE62",
            "icon_bg": "#49351D",
            "button_text": "#1B170D",
        },
        "error": {
            "heading": "Operation unsuccessful",
            "subtitle": "An error occurred",
            "accent": "#FF788B",
            "icon_bg": "#49232D",
            "button_text": "#FFFFFF",
        },
        "info": {
            "heading": "Information",
            "subtitle": "For your information",
            "accent": "#55C8F5",
            "icon_bg": "#18374C",
            "button_text": "#071B28",
        },
    }

    SVG_ICONS = {
        "success": """
            <circle cx="24" cy="24" r="19"/>
            <path d="M14 24 L21 31 L35 16"/>
        """,

        "warning": """
            <path d="M24 5 L46 43 H2 Z"/>
            <path d="M24 17 V27"/>
            <circle cx="24" cy="34" r="1.5"
                    fill="#ACCENT"
                    stroke="none"/>
        """,

        "error": """
            <circle cx="24" cy="24" r="19"/>
            <path d="M17 17 L31 31"/>
            <path d="M31 17 L17 31"/>
        """,

        "info": """
            <circle cx="24" cy="24" r="19"/>
            <path d="M24 22 V33"/>
            <circle cx="24" cy="15" r="1.5"
                    fill="#ACCENT"
                    stroke="none"/>
        """,
    }

    def __init__(
        self,
        parent,
        title,
        message,
        level="info"
    ):
        super().__init__(parent)

        from PySide6.QtCore import QTimer

        self.parent_window = (
            parent.window() if parent is not None else None
        )

        self.level = str(level).lower()

        self.level_config = self.LEVELS.get(
            self.level,
            self.LEVELS["info"]
        )

        self._closing = False
        self._fade_animation = None

        self.setWindowTitle(str(title))

        self.setWindowFlags(
            Qt.WindowType.Tool |
            Qt.WindowType.FramelessWindowHint
        )

        self.setWindowModality(
            Qt.WindowModality.NonModal
        )

        self.setModal(False)

        self.setAttribute(
            Qt.WidgetAttribute.WA_TranslucentBackground,
            True
        )

        self.setAttribute(
            Qt.WidgetAttribute.WA_DeleteOnClose,
            True
        )

        self.setFixedWidth(self.DIALOG_WIDTH)

        self.setStyleSheet("""
            QDialog {
                background: transparent;
                border: none;
            }
        """)

        self._build_ui(title, message)

        self.adjustSize()

        self.dismiss_timer = QTimer(self)
        self.dismiss_timer.setSingleShot(True)

        self.dismiss_timer.timeout.connect(
            self._dismiss
        )

        if self.level != "error":

            duration = (
                6000 if self.level == "warning"
                else 5000
            )

            self.dismiss_timer.start(duration)

    def _create_svg_icon(self, level, color, size=27):
        from PySide6.QtGui import QPixmap, QPainter
        from PySide6.QtSvg import QSvgRenderer

        svg_content = self.SVG_ICONS.get(
            level,
            self.SVG_ICONS["info"]
        )

        svg_content = svg_content.replace(
            "#ACCENT",
            color
        )

        svg = f"""
        <svg xmlns="http://www.w3.org/2000/svg"
             width="48"
             height="48"
             viewBox="0 0 48 48">

            <g
                fill="none"
                stroke="{color}"
                stroke-width="3"
                stroke-linecap="round"
                stroke-linejoin="round">

                {svg_content}

            </g>
        </svg>
        """

        renderer = QSvgRenderer(
            QByteArray(svg.encode("utf-8"))
        )

        pixmap = QPixmap(size, size)

        pixmap.fill(
            Qt.GlobalColor.transparent
        )

        painter = QPainter(pixmap)

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )

        renderer.render(painter)

        painter.end()

        return pixmap

    def _build_ui(self, title, message):

        config = self.level_config
        accent = config["accent"]

        root_layout = QVBoxLayout(self)

        root_layout.setContentsMargins(
            3, 3, 3, 3
        )

        root_layout.setSpacing(0)

        container = QFrame()

        container.setObjectName(
            "notificationContainer"
        )

        container.setStyleSheet("""
            QFrame#notificationContainer {
                background-color: #0B1D30;
                border: 1px solid #29445E;
                border-radius: 18px;
            }
        """)

        shadow = QGraphicsDropShadowEffect(container)

        shadow.setBlurRadius(28)
        shadow.setOffset(0, 5)

        shadow.setColor(
            QColor(0, 0, 0, 150)
        )

        container.setGraphicsEffect(shadow)

        root_layout.addWidget(container)

        layout = QVBoxLayout(container)

        layout.setContentsMargins(
            24, 22, 24, 20
        )

        layout.setSpacing(15)

        header_layout = QHBoxLayout()
        header_layout.setSpacing(13)

        icon_container = QFrame()
        icon_container.setFixedSize(48, 48)

        icon_container.setStyleSheet(f"""
            QFrame {{
                background-color: {config["icon_bg"]};
                border: none;
                border-radius: 12px;
            }}
        """)

        icon_layout = QVBoxLayout(icon_container)

        icon_layout.setContentsMargins(
            0, 0, 0, 0
        )

        icon_label = QLabel()
        icon_label.setFixedSize(48, 48)

        icon_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )

        icon_label.setPixmap(
            self._create_svg_icon(
                self.level,
                accent,
                27
            )
        )

        icon_label.setStyleSheet("""
            QLabel {
                background: transparent;
                border: none;
            }
        """)

        icon_layout.addWidget(icon_label)
        header_layout.addWidget(icon_container)

        heading_layout = QVBoxLayout()
        heading_layout.setSpacing(4)

        heading_label = QLabel(
            config["heading"]
        )

        heading_label.setWordWrap(True)

        heading_label.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 16px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)

        subtitle_label = QLabel(
            config["subtitle"]
        )

        subtitle_label.setStyleSheet(f"""
            QLabel {{
                color: {accent};
                font-size: 11px;
                font-weight: 600;
                background: transparent;
                border: none;
            }}
        """)

        heading_layout.addWidget(heading_label)
        heading_layout.addWidget(subtitle_label)

        header_layout.addLayout(
            heading_layout,
            1
        )

        layout.addLayout(header_layout)

        separator = QFrame()
        separator.setFixedHeight(1)

        separator.setStyleSheet("""
            background-color: #29445E;
            border: none;
        """)

        layout.addWidget(separator)

        content_layout = QVBoxLayout()
        content_layout.setSpacing(6)

        content_title = QLabel(str(title))
        content_title.setWordWrap(True)

        content_title.setStyleSheet("""
            QLabel {
                color: #FFFFFF;
                font-size: 14px;
                font-weight: bold;
                background: transparent;
                border: none;
            }
        """)

        content_layout.addWidget(content_title)

        message_text = str(message)
        saved_path = None

        if (
            self.level == "success"
            and "export complete" in str(title).lower()
            and "\n" in message_text
        ):

            message_lines = message_text.splitlines()

            saved_path = message_lines[-1].strip()

            message_text = "\n".join(
                message_lines[:-1]
            ).strip()

        message_label = QLabel(message_text)
        message_label.setWordWrap(True)

        message_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )

        message_label.setStyleSheet("""
            QLabel {
                color: #B2C4D5;
                font-size: 12px;
                background: transparent;
                border: none;
                padding: 1px 0;
            }
        """)

        content_layout.addWidget(message_label)
        layout.addLayout(content_layout)

        if saved_path:

            path_container = QFrame()

            path_container.setStyleSheet("""
                QFrame {
                    background-color: #122A40;
                    border: 1px solid #25445D;
                    border-radius: 9px;
                }
            """)

            path_layout = QVBoxLayout(path_container)

            path_layout.setContentsMargins(
                12, 9, 12, 9
            )

            path_layout.setSpacing(5)

            path_heading = QLabel(
                "SAVED FILE LOCATION"
            )

            path_heading.setStyleSheet("""
                QLabel {
                    color: #55D6A3;
                    font-size: 9px;
                    font-weight: bold;
                    background: transparent;
                    border: none;
                }
            """)

            path_label = QLabel(saved_path)
            path_label.setWordWrap(True)

            path_label.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse
            )

            path_label.setStyleSheet("""
                QLabel {
                    color: #D5E3EF;
                    font-size: 11px;
                    background: transparent;
                    border: none;
                }
            """)

            path_layout.addWidget(path_heading)
            path_layout.addWidget(path_label)

            layout.addWidget(path_container)

        bottom_separator = QFrame()
        bottom_separator.setFixedHeight(1)

        bottom_separator.setStyleSheet("""
            background-color: #29445E;
            border: none;
        """)

        layout.addWidget(bottom_separator)

        button_layout = QHBoxLayout()
        button_layout.addStretch()

        self.ok_button = QPushButton("OK")
        self.ok_button.setFixedSize(96, 36)

        self.ok_button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        self.ok_button.setDefault(True)

        self.ok_button.setStyleSheet(f"""
            QPushButton {{
                background-color: {accent};
                color: {config["button_text"]};
                border: none;
                border-radius: 8px;
                font-size: 12px;
                font-weight: bold;
            }}

            QPushButton:hover {{
                border: 1px solid #FFFFFF;
            }}

            QPushButton:pressed {{
                background-color: #29445E;
                color: #FFFFFF;
            }}
        """)

        self.ok_button.clicked.connect(
            self._dismiss
        )

        button_layout.addWidget(self.ok_button)
        layout.addLayout(button_layout)

    def position_notification(self, y_offset=0):

        if self.parent_window is None:
            return

        center = (
            self.parent_window.frameGeometry().center()
        )

        x = center.x() - self.width() // 2

        y = (
            center.y()
            - self.height() // 2
            + y_offset
        )

        self.move(x, y)

    def showEvent(self, event):

        super().showEvent(event)

        self.setWindowOpacity(0.0)

        self._fade_animation = QPropertyAnimation(
            self,
            b"windowOpacity",
            self
        )

        self._fade_animation.setDuration(180)
        self._fade_animation.setStartValue(0.0)
        self._fade_animation.setEndValue(1.0)

        self._fade_animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self._fade_animation.start()

    def _dismiss(self):

        if self._closing:
            return

        self._closing = True
        self.dismiss_timer.stop()

        if self._fade_animation is not None:
            self._fade_animation.stop()

        self._fade_animation = QPropertyAnimation(
            self,
            b"windowOpacity",
            self
        )

        self._fade_animation.setDuration(180)

        self._fade_animation.setStartValue(
            self.windowOpacity()
        )

        self._fade_animation.setEndValue(0.0)

        self._fade_animation.setEasingCurve(
            QEasingCurve.Type.InCubic
        )

        self._fade_animation.finished.connect(
            self.accept
        )

        self._fade_animation.start()

    def paintEvent(self, event):
        GlassPanel.paintEvent(self, event)


def _reposition_glass_notifications(parent):
    if parent is None:
        return

    main_window = parent.window()

    notifications = getattr(
        parent, "_glass_notifications", []
    )

    active = [
        notification
        for notification in notifications
        if notification.isVisible()
    ]

    if not active:
        return

    center = main_window.frameGeometry().center()
    spacing = 12

    total_height = (
        sum(notification.height() for notification in active)
        + spacing * (len(active) - 1)
    )

    y = center.y() - total_height // 2

    for notification in active:
        x = center.x() - notification.width() // 2
        notification.move(x, y)
        y += notification.height() + spacing


def _remove_glass_notification(parent, notification):
    if parent is None:
        return

    notifications = getattr(
        parent, "_glass_notifications", []
    )

    if notification in notifications:
        notifications.remove(notification)

    QTimer.singleShot(
        0,
        lambda: _reposition_glass_notifications(parent)
    )


def show_glass_notification(
    parent,
    title,
    message,
    level="info"
):
    """Display a non-modal, reusable application toast."""

    notification = GlassNotification(
        parent,
        title,
        message,
        level
    )

    if parent is not None:
        if not hasattr(parent, "_glass_notifications"):
            parent._glass_notifications = []

        parent._glass_notifications.append(notification)

        notification.finished.connect(
            lambda _result, item=notification:
            _remove_glass_notification(parent, item)
        )

    notification.adjustSize()
    notification.show()
    notification.raise_()

    if parent is not None:
        _reposition_glass_notifications(parent)

    return notification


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

        # Startup subsystem availability.
        # All controls begin unavailable until real checks finish.
        self.system_dataset_ready = False
        self.system_analysis_ready = False
        self.system_history_ready = False
        self.system_checking = True

        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 12, 14, 12)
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

        subtitle = QLabel("SELECTION & CONFIGURATION")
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
        self.subset_combo.setEditable(True)
        self.subset_combo.lineEdit().setReadOnly(True)

        self.subset_combo.addItems([
            "FD001",
            "FD002",
            "FD003",
            "FD004"
        ])

        self.subset_combo.setCurrentIndex(-1)
        self.subset_combo.setEnabled(False)

        self.subset_combo.lineEdit().setPlaceholderText(
            "Select dataset"
        )

        self.subset_combo.lineEdit().setStyleSheet("""
            QLineEdit {
                color: white;
                background: transparent;
                border: none;
                padding: 0;
                font-size: 12px;
            }
        """)

        self.subset_combo.lineEdit().installEventFilter(self)
        layout.addWidget(self.subset_combo)

        layout.addWidget(
            self.create_label("ENGINE IDENTIFICATION")
        )

        self.engine_combo = QComboBox()
        self.engine_combo.setEditable(True)
        self.engine_combo.setMaxVisibleItems(8)
        self.engine_combo.setEnabled(False)

        self.engine_combo.setFocusPolicy(
            Qt.FocusPolicy.StrongFocus
        )
        self.engine_combo.setCursor(
            Qt.CursorShape.PointingHandCursor
        )
        self.engine_combo.setInsertPolicy(
            QComboBox.InsertPolicy.NoInsert
        )

        self.engine_combo.lineEdit().setPlaceholderText(
            "Select or type engine ID"
        )
        self.engine_combo.lineEdit().setValidator(
            QIntValidator(1, 9999, self)
        )
        self.engine_combo.lineEdit().setClearButtonEnabled(True)
        self.engine_combo.lineEdit().installEventFilter(self)

        self.engine_combo.lineEdit().setStyleSheet("""
            QLineEdit {
                color: #FFFFFF;
                background: transparent;
                border: none;
                padding: 0;
                font-size: 12px;
                selection-background-color: #24658A;
                selection-color: #FFFFFF;
            }

            QLineEdit:disabled {
                color: #718096;
                background: transparent;
            }
        """)

        _style_clear_button(self.engine_combo.lineEdit())
        layout.addWidget(self.engine_combo)

        button_row = QHBoxLayout()
        button_row.setContentsMargins(0, 2, 0, 0)
        button_row.setSpacing(8)

        self.analyze_button = AnimatedActionButton(
            "analyze",
            "Analyze engine health",
            "#48D9FF"
        )

        self.reset_button = AnimatedActionButton(
            "reset",
            "Refresh all system health checks",
            "#FFBE62"
        )

        self.history_button = AnimatedActionButton(
            "history",
            "Open prediction history",
            "#B99AFF"
        )

        self.analyze_button.setObjectName("analyze")
        self.reset_button.setObjectName("reset")
        self.history_button.setObjectName("history")

        # Repurpose the existing Reset control.
        self.reset_button.setText("REFRESH")
        self.reset_button.setToolTip(
            "Refresh Dataset, Analysis, and History system health"
        )
        self.reset_button.setAccessibleName(
            "Refresh system health"
        )

        button_row.addWidget(self.analyze_button, 1)
        button_row.addWidget(self.reset_button, 1)
        button_row.addWidget(self.history_button, 1)

        layout.addLayout(button_row)

        self.subset_combo.currentTextChanged.connect(
            self._on_subset_changed
        )
        self.engine_combo.lineEdit().textChanged.connect(
            self._on_engine_changed
        )
        self.analyze_button.clicked.connect(
            self.request_analysis,
            Qt.ConnectionType.UniqueConnection
        )
        self.reset_button.clicked.connect(
            self.reset_requested.emit
        )
        self.history_button.clicked.connect(
            self.history_requested.emit
        )

        apply_glass_combo_style(self.subset_combo)
        apply_glass_combo_style(self.engine_combo)

        self._apply_placeholder_colors()
        self._update_readiness()

    # ---------------------------------------------------------
    # SYSTEM AVAILABILITY
    # ---------------------------------------------------------

    def set_system_availability(
        self,
        dataset_ready,
        analysis_ready,
        history_ready,
        checking=False,
    ):
        """
        Apply actual startup/Refresh results to the controls.

        This method does not perform health checks. MainWindow
        supplies the results after its background worker finishes.
        """

        self.system_dataset_ready = bool(dataset_ready)
        self.system_analysis_ready = bool(analysis_ready)
        self.system_history_ready = bool(history_ready)
        self.system_checking = bool(checking)

        operational_enabled = not self.system_checking

        self.subset_combo.setEnabled(
            operational_enabled
            and self.system_dataset_ready
        )

        self.history_button.setEnabled(
            operational_enabled
            and self.system_history_ready
        )

        # The Refresh button must remain available in every state.
        self.reset_button.setEnabled(True)

        self._update_readiness()

    # ---------------------------------------------------------
    # EVENT FILTER
    # ---------------------------------------------------------

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.MouseButtonPress:

            if (
                watched is self.subset_combo.lineEdit()
                and self.subset_combo.isEnabled()
            ):
                self.subset_combo.showPopup()

            elif (
                watched is self.engine_combo.lineEdit()
                and self.engine_combo.isEnabled()
            ):
                self.engine_combo.showPopup()

        return super().eventFilter(watched, event)

    # ---------------------------------------------------------
    # LABEL
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # PLACEHOLDER COLORS
    # ---------------------------------------------------------

    def _apply_placeholder_colors(self):
        placeholder_color = QColor("#718096")
        normal_text_color = QColor("#FFFFFF")

        for combo in (
            self.subset_combo,
            self.engine_combo,
        ):
            palette = combo.palette()

            for color_group in (
                QPalette.ColorGroup.Active,
                QPalette.ColorGroup.Inactive,
            ):
                palette.setColor(
                    color_group,
                    QPalette.ColorRole.Text,
                    normal_text_color
                )
                palette.setColor(
                    color_group,
                    QPalette.ColorRole.PlaceholderText,
                    placeholder_color
                )

            palette.setColor(
                QPalette.ColorGroup.Disabled,
                QPalette.ColorRole.Text,
                placeholder_color
            )
            palette.setColor(
                QPalette.ColorGroup.Disabled,
                QPalette.ColorRole.PlaceholderText,
                placeholder_color
            )

            combo.setPalette(palette)

            if combo.isEditable():
                line_edit = combo.lineEdit()
                line_palette = line_edit.palette()

                for color_group in (
                    QPalette.ColorGroup.Active,
                    QPalette.ColorGroup.Inactive,
                ):
                    line_palette.setColor(
                        color_group,
                        QPalette.ColorRole.Text,
                        normal_text_color
                    )
                    line_palette.setColor(
                        color_group,
                        QPalette.ColorRole.PlaceholderText,
                        placeholder_color
                    )

                line_palette.setColor(
                    QPalette.ColorGroup.Disabled,
                    QPalette.ColorRole.Text,
                    placeholder_color
                )
                line_palette.setColor(
                    QPalette.ColorGroup.Disabled,
                    QPalette.ColorRole.PlaceholderText,
                    placeholder_color
                )

                line_edit.setPalette(line_palette)

    # ---------------------------------------------------------
    # DATASET SELECTION
    # ---------------------------------------------------------

    def _on_subset_changed(self, subset):
        if not self.system_dataset_ready or self.system_checking:
            return

        self.current_subset = subset
        self.dataset_loaded = False
        self.engine_ids.clear()

        self.engine_combo.blockSignals(True)
        self.engine_combo.clear()
        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()
        self.engine_combo.lineEdit().setPlaceholderText(
            "Select or type engine ID"
        )
        self.engine_combo.blockSignals(False)

        self.engine_combo.setEnabled(False)

        self._update_readiness()
        self.subset_changed.emit(subset)

    # ---------------------------------------------------------
    # ENGINE SELECTION
    # ---------------------------------------------------------

    def _on_engine_changed(self, engine_text):
        self._update_readiness()

    # ---------------------------------------------------------
    # CONTROL READINESS
    # ---------------------------------------------------------

    def _update_readiness(self):
        text = self.engine_combo.currentText().strip()

        valid_engine = (
            text.isdigit()
            and int(text) in self.engine_ids
        )

        can_select_engine = (
            not self.system_checking
            and self.system_dataset_ready
            and self.dataset_loaded
            and bool(self.engine_ids)
        )

        self.engine_combo.setEnabled(
            can_select_engine
        )

        can_analyze = (
            not self.system_checking
            and self.system_dataset_ready
            and self.system_analysis_ready
            and self.dataset_loaded
            and bool(self.current_subset)
            and valid_engine
        )

        self.analyze_button.setEnabled(
            can_analyze
        )

        self.subset_combo.setEnabled(
            not self.system_checking
            and self.system_dataset_ready
        )

        self.history_button.setEnabled(
            not self.system_checking
            and self.system_history_ready
        )

        # Never disable the Refresh control.
        self.reset_button.setEnabled(True)

    # ---------------------------------------------------------
    # SET ENGINE IDS
    # ---------------------------------------------------------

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

        self._apply_placeholder_colors()
        _style_clear_button(self.engine_combo.lineEdit())

        self._update_readiness()

    # ---------------------------------------------------------
    # CLEAR DATASET
    # ---------------------------------------------------------

    def _clear_dataset_selection(self):
        self.dataset_loaded = False
        self.engine_ids.clear()

        self.engine_combo.blockSignals(True)
        self.engine_combo.clear()
        self.engine_combo.setCurrentIndex(-1)
        self.engine_combo.clearEditText()
        self.engine_combo.lineEdit().setPlaceholderText(
            "Select or type engine ID"
        )
        self.engine_combo.blockSignals(False)

        self._apply_placeholder_colors()
        _style_clear_button(self.engine_combo.lineEdit())

        self._update_readiness()

    # ---------------------------------------------------------
    # DATASET ERROR
    # ---------------------------------------------------------

    def set_dataset_error(
        self,
        message="Dataset could not be loaded"
    ):
        self.current_subset = ""
        self._clear_dataset_selection()

        show_glass_notification(
            self,
            "Dataset Error",
            message,
            "error"
        )

    # ---------------------------------------------------------
    # GET SELECTION
    # ---------------------------------------------------------

    def get_selection(self):
        return (
            self.subset_combo.currentText(),
            self.engine_combo.currentText().strip()
        )

    # ---------------------------------------------------------
    # REQUEST ANALYSIS
    # ---------------------------------------------------------

    def request_analysis(self):
        subset, engine_id = self.get_selection()

        if (
            self.system_checking
            or not self.system_dataset_ready
            or not self.system_analysis_ready
            or not self.dataset_loaded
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

    # ---------------------------------------------------------
    # RESET PANEL
    # ---------------------------------------------------------

    def reset_panel(self):
        """
        Clear the current engine selection.

        MainWindow must not connect the Refresh button to this
        method. The button now requests a complete system Refresh.
        """

        self.current_subset = ""
        self.dataset_loaded = False
        self.engine_ids.clear()

        self.subset_combo.blockSignals(True)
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

        self._apply_placeholder_colors()
        _style_clear_button(self.engine_combo.lineEdit())

        self._update_readiness()

class PredictionHistoryPanel(GlassPanel):
    refresh_requested = Signal()
    back_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        top = QHBoxLayout()

        heading = QLabel("PREDICTION HISTORY")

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

        self.refresh_button = QPushButton("REFRESH")
        self.back_button = QPushButton("BACK")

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
                background: rgba(30,82,112,155);
                border: 1px solid #48D9FF;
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
