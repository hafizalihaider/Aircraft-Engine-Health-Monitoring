
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QFrame,
)


class CustomTitleBar(QWidget):
    HEIGHT = 58

    def __init__(self, parent=None):
        super().__init__(parent)

        self._window = parent

        self.setObjectName("customTitleBar")
        self.setFixedHeight(self.HEIGHT)

        root = QHBoxLayout(self)
        root.setContentsMargins(18, 0, 10, 0)
        root.setSpacing(14)

        # -------------------------------------------------
        # BRAND
        # -------------------------------------------------

        self.logo = QLabel()
        self.logo.setObjectName("brandLogo")
        self.logo.setFixedSize(36, 36)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "logo"
            / "aircraft_logo.jpg"
        )

        if logo_path.is_file():
            pixmap = QPixmap(str(logo_path))

            if not pixmap.isNull():
                self.logo.setPixmap(
                    pixmap.scaled(
                        34,
                        34,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

        self.logo.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        root.addWidget(self.logo)

        # Branding text
        brand_layout = QVBoxLayout()
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(2)

        self.title_label = QLabel(
            "AIRCRAFT ENGINE"
        )
        self.title_label.setObjectName("brandTitle")

        self.subtitle_label = QLabel(
            "HEALTH MONITORING SYSTEM"
        )
        self.subtitle_label.setObjectName("brandSubtitle")

        for label in (
            self.title_label,
            self.subtitle_label,
        ):
            label.setAttribute(
                Qt.WidgetAttribute.WA_TransparentForMouseEvents
            )

        brand_layout.addWidget(self.title_label)
        brand_layout.addWidget(self.subtitle_label)

        brand_container = QWidget()
        brand_container.setLayout(brand_layout)
        brand_container.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        root.addWidget(brand_container)

        # Accent divider
        divider = QFrame()
        divider.setObjectName("brandDivider")
        divider.setFixedSize(1, 28)

        root.addWidget(divider)

        # Console label
        self.console_label = QLabel(
            "ENGINE INTELLIGENCE CONSOLE"
        )
        self.console_label.setObjectName("consoleLabel")
        self.console_label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents
        )

        root.addWidget(self.console_label)

        root.addStretch(1)

        # -------------------------------------------------
        # WINDOW CONTROLS
        # -------------------------------------------------

        self.minimize_button = QPushButton("−")
        self.minimize_button.setObjectName("windowMinimize")
        self.minimize_button.setToolTip("Minimize")
        self.minimize_button.clicked.connect(
            self._window.showMinimized
        )

        self.maximize_button = QPushButton("□")
        self.maximize_button.setObjectName("windowMaximize")
        self.maximize_button.setToolTip("Maximize")
        self.maximize_button.clicked.connect(
            self.toggle_maximize
        )

        self.close_button = QPushButton("×")
        self.close_button.setObjectName("windowClose")
        self.close_button.setToolTip("Close")
        self.close_button.clicked.connect(
            self._window.close
        )

        for button in (
            self.minimize_button,
            self.maximize_button,
            self.close_button,
        ):
            button.setFixedSize(42, 36)
            button.setCursor(
                Qt.CursorShape.PointingHandCursor
            )
            root.addWidget(button)

        self.setStyleSheet("""
            QWidget#customTitleBar {
                background-color: #071525;
                border-bottom: 1px solid #16334B;
            }

            QLabel#brandLogo {
                background-color: #10283B;
                border: 1px solid #24516B;
                border-radius: 7px;
            }

            QLabel#brandTitle {
                color: #F0F7FC;
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 1.1px;
                background: transparent;
                border: none;
            }

            QLabel#brandSubtitle {
                color: #61CDEB;
                font-family: "Segoe UI";
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 1.4px;
                background: transparent;
                border: none;
            }

            QFrame#brandDivider {
                background-color: #24516B;
                border: none;
            }

            QLabel#consoleLabel {
                color: #7894A9;
                font-family: "Segoe UI";
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 1.5px;
                background: transparent;
                border: none;
            }

            QPushButton {
                color: #C6D8E5;
                background-color: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                font-family: "Segoe UI";
                font-size: 19px;
                font-weight: 400;
            }

            QPushButton:hover {
                color: #FFFFFF;
                background-color: #18354B;
                border: 1px solid #28516B;
            }

            QPushButton#windowClose:hover {
                color: #FFFFFF;
                background-color: #C83949;
                border: 1px solid #E24B5B;
            }
        """)

    def toggle_maximize(self):
        if self._window.isMaximized():
            self._window.showNormal()
        else:
            self._window.showMaximized()

        self.update_maximize_button()

    def update_maximize_button(self):
        if self._window.isMaximized():
            self.maximize_button.setText("❐")
            self.maximize_button.setToolTip("Restore")
        else:
            self.maximize_button.setText("□")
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
