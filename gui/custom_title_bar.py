
from PySide6.QtCore import Qt, QByteArray, QSize
from PySide6.QtGui import QIcon, QPixmap, QPainter
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QLabel,
    QPushButton,
)


class CustomTitleBar(QWidget):
    HEIGHT = 52

    # Precision Geometry SVG Icon Family
    # Shared 32 x 32 coordinate system and consistent stroke language.

    MINIMIZE_SVG = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
        <path
            d="M5 11H27"
            fill="none"
            stroke="#BBD3E2"
            stroke-width="1.7"
            stroke-linecap="square"
        />
        <path
            d="M9 21H23"
            fill="none"
            stroke="#55CBE8"
            stroke-width="2.2"
            stroke-linecap="square"
        />
        <path
            d="M12 26H20"
            fill="none"
            stroke="#BBD3E2"
            stroke-width="1.2"
            stroke-linecap="square"
            opacity="0.65"
        />
    </svg>
    """

    MAXIMIZE_SVG = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
        <path
            d="
                M7 13V7H13
                M19 7H25V13
                M25 19V25H19
                M13 25H7V19
            "
            fill="none"
            stroke="#BBD3E2"
            stroke-width="1.8"
            stroke-linecap="square"
            stroke-linejoin="miter"
        />
        <path
            d="M12 12H20V20H12Z"
            fill="none"
            stroke="#55CBE8"
            stroke-width="1.6"
            stroke-linejoin="miter"
        />
    </svg>
    """

    RESTORE_SVG = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
        <path
            d="M12 7H25V20"
            fill="none"
            stroke="#BBD3E2"
            stroke-width="1.7"
            stroke-linecap="square"
            stroke-linejoin="miter"
        />
        <path
            d="M7 12H20V25H7Z"
            fill="none"
            stroke="#55CBE8"
            stroke-width="1.9"
            stroke-linejoin="miter"
        />
        <path
            d="M12 12V7"
            fill="none"
            stroke="#BBD3E2"
            stroke-width="1.2"
            opacity="0.65"
        />
    </svg>
    """

    CLOSE_SVG = """
    <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
        <path
            d="M8 8L14 14 M18 18L24 24"
            fill="none"
            stroke="#F0F5F8"
            stroke-width="1.9"
            stroke-linecap="square"
        />
        <path
            d="M24 8L18 14 M14 18L8 24"
            fill="none"
            stroke="#F0F5F8"
            stroke-width="1.9"
            stroke-linecap="square"
        />
        <path
            d="M14 14L18 18 M14 18L18 14"
            fill="none"
            stroke="#55CBE8"
            stroke-width="1.4"
            stroke-linecap="square"
        />
    </svg>
    """

    def __init__(self, parent=None):
        super().__init__(parent)

        self._window = parent

        self.setObjectName("customTitleBar")
        self.setFixedHeight(self.HEIGHT)

        root = QHBoxLayout(self)
        root.setContentsMargins(24, 0, 15, 0)
        root.setSpacing(15)

        # Left title accent
        self.accent = QWidget(self)
        self.accent.setObjectName("titleAccent")
        self.accent.setFixedSize(3, 25)
        self.accent.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        root.addWidget(self.accent)

        # Application title
        self.title_label = QLabel(
            "Aircraft Health Monitoring System"
        )
        self.title_label.setObjectName("applicationTitle")
        self.title_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        root.addWidget(self.title_label)

        root.addStretch(1)

        # Window controls
        controls = QWidget(self)
        controls.setObjectName("windowControls")

        controls_layout = QHBoxLayout(controls)
        controls_layout.setContentsMargins(4, 4, 4, 4)
        controls_layout.setSpacing(3)

        self.minimize_button = self._create_button(
            "windowMinimize",
            "Minimize",
            self.MINIMIZE_SVG,
            self._window.showMinimized,
        )

        self.maximize_button = self._create_button(
            "windowMaximize",
            "Maximize",
            self.MAXIMIZE_SVG,
            self.toggle_maximize,
        )

        self.close_button = self._create_button(
            "windowClose",
            "Close",
            self.CLOSE_SVG,
            self._window.close,
        )

        for button in (
            self.minimize_button,
            self.maximize_button,
            self.close_button,
        ):
            controls_layout.addWidget(button)

        root.addWidget(controls)

        # Title bar visual system
        self.setStyleSheet("""
            QWidget#customTitleBar {
                background-color: #091522;
                border-top: 1px solid #1C3448;
                border-bottom: 1px solid #263F53;
            }

            QWidget#titleAccent {
                background-color: #39C6E8;
                border: none;
                border-radius: 1px;
            }

            QLabel#applicationTitle {
                color: #EAF4FA;
                background: transparent;
                border: none;
                font-family: "Segoe UI";
                font-size: 14px;
                font-weight: 600;
            }

            QWidget#windowControls {
                background-color: #102236;
                border: 1px solid #29445B;
                border-radius: 9px;
            }

            QPushButton {
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 6px;
                padding: 0px;
            }

            QPushButton:hover {
                background-color: #1D3A50;
                border: 1px solid #365B72;
            }

            QPushButton:pressed {
                background-color: #294B62;
            }

            QPushButton#windowClose:hover {
                background-color: #A93243;
                border: 1px solid #D14B5D;
            }

            QPushButton#windowClose:pressed {
                background-color: #812B39;
            }
        """)

        self.update_maximize_button()

    @staticmethod
    def _create_svg_icon(svg_data):
        renderer = QSvgRenderer(
            QByteArray(svg_data.encode("utf-8"))
        )

        pixmap = QPixmap(64, 64)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing
        )
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform
        )

        renderer.render(painter)
        painter.end()

        return QIcon(pixmap)

    def _create_button(self, name, tooltip, svg, callback):
        button = QPushButton()
        button.setObjectName(name)
        button.setToolTip(tooltip)
        button.setFixedSize(39, 35)

        button.setIcon(self._create_svg_icon(svg))
        button.setIconSize(QSize(25, 25))

        button.setCursor(
            Qt.CursorShape.PointingHandCursor
        )

        button.clicked.connect(callback)

        return button

    def toggle_maximize(self):
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

        self.update_maximize_button()

    def update_maximize_button(self):
        if not hasattr(self, "maximize_button"):
            return

        if self._window.isMaximized():
            self.maximize_button.setIcon(
                self._create_svg_icon(self.RESTORE_SVG)
            )
            self.maximize_button.setToolTip("Restore")
        else:
            self.maximize_button.setIcon(
                self._create_svg_icon(self.MAXIMIZE_SVG)
            )
            self.maximize_button.setToolTip("Maximize")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            handle = self._window.windowHandle()

            if handle is not None:
                handle.startSystemMove()

            event.accept()
            return

        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle_maximize()
            event.accept()
            return

        super().mouseDoubleClickEvent(event)
