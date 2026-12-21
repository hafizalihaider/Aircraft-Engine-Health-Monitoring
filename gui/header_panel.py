
from pathlib import Path

from PySide6.QtCore import (
    Qt,
    QTimer,
    QDateTime,
    QPropertyAnimation,
    QEasingCurve,
    QByteArray,
)
from PySide6.QtGui import QPainter, QPixmap, QPen, QColor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QGraphicsOpacityEffect,
    QSizePolicy,
    QWidget,
)

from gui.glass_effect import GlassPanel


class CircularLoadingIndicator(QWidget):
    """Compact animated circular indicator for startup diagnostics."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(16, 16)
        self.angle = 0
        self.running = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._rotate)

    def start(self):
        self.running = True
        self.timer.start(45)
        self.show()
        self.update()

    def stop(self):
        self.running = False
        self.timer.stop()
        self.hide()
        self.update()

    def _rotate(self):
        self.angle = (self.angle + 18) % 360
        self.update()

    def paintEvent(self, event):
        if not self.running:
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        pen = QPen(QColor("#55D9FF"))
        pen.setWidth(2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)

        painter.setPen(pen)
        painter.drawArc(2, 2, 12, 12, self.angle * 16, 245 * 16)

        painter.end()

class HeaderPanel(GlassPanel):
    """Application header with context indicators and system status."""

    def __init__(self, parent=None):
        super().__init__(parent)

        # Never assume the application is healthy during construction.
        self.online = False
        self.blink_visible = True
        self.dot_color = "#FF4545"

        self.context_values = {}
        self.context_icons = {}
        self.context_animations = {}

        # =====================================================
        # MAIN LAYOUT
        # =====================================================
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(18, 8, 18, 8)
        main_layout.setSpacing(16)

        # =====================================================
        # AIRCRAFT BRAND ICON
        # =====================================================
        self.brand_icon = QLabel()
        self.brand_icon.setFixedSize(48, 48)
        self.brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        logo_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "logo"
            / "aircraft_logo.jpg"
        )

        self._load_brand_icon(logo_path)

        # =====================================================
        # TITLE AND SUBTITLE
        # =====================================================
        title_layout = QVBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(3)

        self.title_label = QLabel(
            "AIRCRAFT HEALTH MONITORING SYSTEM"
        )

        self.title_label.setStyleSheet("""
            QLabel {
                color: rgba(255, 255, 255, 248);
                font-family: "Segoe UI";
                font-size: 19px;
                font-weight: 800;
                letter-spacing: 0.65px;
                background: transparent;
                border: none;
            }
        """)

        self.subtitle_label = QLabel(
            "Predictive Maintenance  |  RUL Prediction  |  Real-Time Analytics"
        )

        self.subtitle_label.setStyleSheet("""
            QLabel {
                color: rgba(205, 230, 248, 205);
                font-family: "Segoe UI";
                font-size: 10px;
                font-weight: 500;
                letter-spacing: 0.2px;
                background: transparent;
                border: none;
            }
        """)

        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.subtitle_label)

        # =====================================================
        # DATASET, ENGINE AND CYCLE INDICATORS
        # =====================================================
        (
            self.dataset_caption,
            self.dataset_icon,
            self.dataset_label,
        ) = self._create_context_item("DATASET", "dataset")

        (
            self.engine_caption,
            self.engine_icon,
            self.engine_label,
        ) = self._create_context_item("ENGINE", "engine")

        (
            self.cycle_caption,
            self.cycle_icon,
            self.cycle_label,
        ) = self._create_context_item("CYCLE", "cycle")

        context_layout = QHBoxLayout()
        context_layout.setContentsMargins(0, 0, 0, 0)
        context_layout.setSpacing(8)

        context_layout.addLayout(
            self._context_column(
                self.dataset_caption,
                self.dataset_icon,
                self.dataset_label,
            ),
            1,
        )

        context_layout.addLayout(
            self._context_column(
                self.engine_caption,
                self.engine_icon,
                self.engine_label,
            ),
            1,
        )

        context_layout.addLayout(
            self._context_column(
                self.cycle_caption,
                self.cycle_icon,
                self.cycle_label,
            ),
            1,
        )

        # =====================================================
        # DATE AND TIME
        # =====================================================
        datetime_container = QLabel()
        datetime_container.setFixedSize(230, 58)
        datetime_container.setStyleSheet("""
            QLabel {
                background: transparent;
                border: none;
            }
        """)

        datetime_widget_layout = QVBoxLayout(datetime_container)
        datetime_widget_layout.setContentsMargins(4, 2, 4, 2)
        datetime_widget_layout.setSpacing(1)

        self.date_label = QLabel()
        self.time_label = QLabel()

        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.date_label.setMinimumSize(210, 17)
        self.date_label.setMaximumHeight(19)

        self.time_label.setMinimumSize(210, 32)
        self.time_label.setMaximumHeight(34)

        self.date_label.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )

        self.time_label.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )

        self.date_label.setStyleSheet("""
            QLabel {
                color: rgba(205, 229, 247, 220);
                font-family: "Segoe UI";
                font-size: 10px;
                font-weight: 700;
                background: transparent;
                border: none;
                padding: 0px;
            }
        """)

        self.time_label.setStyleSheet("""
            QLabel {
                color: #F4FAFF;
                font-family: "Segoe UI";
                font-size: 16px;
                font-weight: 800;
                background: transparent;
                border: none;
                padding: 2px 0px;
            }
        """)

        datetime_widget_layout.addWidget(
            self.date_label,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )

        datetime_widget_layout.addWidget(
            self.time_label,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )


        # =====================================================
        # SYSTEM STATUS AND DIAGNOSTICS
        # =====================================================
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(7)
        status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.loading_indicator = CircularLoadingIndicator(self)

        self.dot = QLabel("●")
        self.dot.setFixedWidth(13)
        self.dot.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel("SYSTEM CHECKING")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.status_label.setStyleSheet(
            self._status_stylesheet("#55D9FF")
        )

        status_layout.addWidget(self.loading_indicator)
        status_layout.addWidget(self.dot)
        status_layout.addWidget(self.status_label)

        self.component_status_labels = {}

        # =====================================================
        # RIGHT SIDE
        # =====================================================
        right_layout = QHBoxLayout()
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(8)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        right_layout.addWidget(datetime_container)
        right_layout.addLayout(status_layout)

        # =====================================================
        # ASSEMBLE HEADER
        # =====================================================
        main_layout.addWidget(self.brand_icon)
        main_layout.addLayout(title_layout, 4)
        main_layout.addLayout(context_layout, 3)
        main_layout.addLayout(right_layout, 2)

        # =====================================================
        # CLOCK TIMER
        # =====================================================
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

        # =====================================================
        # STATUS BLINK TIMER
        # =====================================================
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.blink_status)
        self.blink_timer.start(550)

        # Initial state remains OFFLINE until MainWindow
        # explicitly confirms application health.
        self.update_clock()
        self.set_system_checking()

    # =====================================================
    # BRAND ICON WITH FALLBACK
    # =====================================================
    def _load_brand_icon(self, logo_path):
        """Load the logo or display a fallback aircraft symbol."""

        try:
            if logo_path.is_file():
                pixmap = QPixmap(str(logo_path))

                if not pixmap.isNull():
                    self.brand_icon.setPixmap(
                        pixmap.scaled(
                            44,
                            44,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
                    self.brand_icon.setStyleSheet("""
                        QLabel {
                            background: transparent;
                            border: none;
                            padding: 0px;
                        }
                    """)
                    return

        except Exception:
            pass

        # Missing or invalid logo must not prevent GUI startup.
        self.brand_icon.setText("✈")
        self.brand_icon.setStyleSheet("""
            QLabel {
                color: #55D9FF;
                font-family: "Segoe UI Symbol";
                font-size: 34px;
                font-weight: 700;
                background: transparent;
                border: none;
                padding: 0px;
            }
        """)

    # =====================================================
    # CONTEXT ICON DEFINITIONS
    # =====================================================
    @staticmethod
    def _context_icon_svg(icon_type):
        icons = {
            "dataset": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <ellipse cx="12" cy="5" rx="8.5" ry="3"
                             fill="none" stroke="#55D9FF"
                             stroke-width="1.8"/>
                    <path d="M3.5 5v7c0 1.7 3.8 3 8.5 3
                             s8.5-1.3 8.5-3V5"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"/>
                    <path d="M3.5 12v7c0 1.7 3.8 3 8.5 3
                             s8.5-1.3 8.5-3v-7"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"/>
                </svg>
            """,
            "engine": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M12 3v3M12 18v3M3 12h3
                             M18 12h3M5.6 5.6l2.1 2.1
                             M16.3 16.3l2.1 2.1
                             M18.4 5.6l-2.1 2.1
                             M7.7 16.3l-2.1 2.1"
                          stroke="#55D9FF" stroke-width="1.8"
                          stroke-linecap="round"/>
                    <circle cx="12" cy="12" r="6"
                            fill="none" stroke="#55D9FF"
                            stroke-width="1.8"/>
                    <circle cx="12" cy="12" r="2"
                            fill="#55D9FF"/>
                </svg>
            """,
            "cycle": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M20 7v5h-5M4 17v-5h5"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"/>
                    <path d="M5.5 9a7 7 0 0 1 12-2
                             L20 12M4 12l2.5 5a7 7 0 0 0
                             12-2"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"/>
                </svg>
            """,
        }

        return icons[icon_type]

    # =====================================================
    # CREATE CONTEXT ITEM
    # =====================================================
    def _create_context_item(self, caption_text, key):
        caption = QLabel(caption_text)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)

        caption.setStyleSheet("""
            QLabel {
                color: rgba(185, 218, 240, 190);
                font-family: "Segoe UI";
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 1.1px;
                background: transparent;
                border: none;
            }
        """)

        icon = QLabel()
        icon.setFixedSize(17, 17)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        svg_renderer = QSvgRenderer(
            QByteArray(self._context_icon_svg(key).encode("utf-8"))
        )

        icon_pixmap = QPixmap(17, 17)
        icon_pixmap.fill(Qt.GlobalColor.transparent)

        if svg_renderer.isValid():
            painter = QPainter(icon_pixmap)
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )
            svg_renderer.render(painter)
            painter.end()

        icon.setPixmap(icon_pixmap)

        value = QLabel("—")
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Preferred,
        )

        value.setStyleSheet("""
            QLabel {
                color: #F2FAFF;
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 0.35px;
                background: transparent;
                border: none;
            }
        """)

        opacity_effect = QGraphicsOpacityEffect(icon)
        opacity_effect.setOpacity(1.0)
        icon.setGraphicsEffect(opacity_effect)

        animation = QPropertyAnimation(
            opacity_effect,
            b"opacity",
            self,
        )

        animation.setDuration(380)
        animation.setStartValue(0.30)
        animation.setEndValue(1.0)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.context_icons[key] = icon
        self.context_values[key] = value
        self.context_animations[key] = animation

        return caption, icon, value

    # =====================================================
    # CONTEXT COLUMN
    # =====================================================
    @staticmethod
    def _context_column(caption, icon, value):
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(5)

        value_row = QHBoxLayout()
        value_row.setContentsMargins(0, 0, 0, 0)
        value_row.setSpacing(6)
        value_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        value_row.addWidget(icon)
        value_row.addWidget(value)

        column.addWidget(
            caption,
            alignment=Qt.AlignmentFlag.AlignCenter,
        )
        column.addLayout(value_row)

        return column

    # =====================================================
    # CONTEXT VALUE UPDATE
    # =====================================================
    def _set_context_value(self, key, value):
        value = str(value).strip() if value is not None else ""

        empty_values = {
            "",
            "NONE",
            "NULL",
            "N/A",
            "NA",
            "NO DATASET SELECTED",
            "NO ENGINE SELECTED",
            "NO CYCLE SELECTED",
            "NOT SELECTED",
            "UNSELECTED",
        }

        if value.upper() in empty_values:
            value = "—"

        label = self.context_values[key]

        if label.text() == value:
            return

        label.setText(value)

        animation = self.context_animations[key]
        animation.stop()
        animation.start()

    # =====================================================
    # PUBLIC DATASET METHOD
    # =====================================================
    def set_selected_dataset(self, dataset):
        self._set_context_value("dataset", dataset)

    # =====================================================
    # PUBLIC ENGINE METHOD
    # =====================================================
    def set_selected_engine(self, engine_id):
        engine_id = (
            str(engine_id).strip()
            if engine_id is not None
            else ""
        )

        if engine_id.upper().startswith("ENGINE "):
            engine_id = engine_id[7:].strip()

        self._set_context_value("engine", engine_id)

    # =====================================================
    # PUBLIC CYCLE METHOD
    # =====================================================
    def set_selected_cycle(self, cycle):
        self._set_context_value("cycle", cycle)

    # =====================================================
    # CLEAR CONTEXT
    # =====================================================
    def clear_context(self):
        self.set_selected_dataset(None)
        self.set_selected_engine(None)
        self.set_selected_cycle(None)

    # =====================================================
    # CLOCK UPDATE
    # =====================================================
    def update_clock(self):
        now = QDateTime.currentDateTime()

        self.date_label.setText(
            now.toString("dddd, dd MMM yyyy")
        )

        self.time_label.setText(
            now.toString("hh:mm:ss AP")
        )

    # =====================================================
    # STATUS STYLE
    # =====================================================
    @staticmethod
    def _status_stylesheet(color):
        return f"""
            QLabel {{
                color: {color};
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 0.65px;
                background: transparent;
                border: none;
            }}
        """


    # =====================================================
    # SYSTEM CHECKING
    # =====================================================
    def set_system_checking(self):
        """Show startup checking state with an animated spinner."""

        self.online = False
        self.dot_color = "#55D9FF"

        self.status_label.setText("SYSTEM CHECKING")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#55D9FF")
        )

        self.loading_indicator.start()

        self.blink_visible = True
        self.blink_status()

    # =====================================================
    # SYSTEM STATUS
    # =====================================================
    def set_system_status(self, online):
        """
        Set the overall system state.

        The caller must determine actual application health.
        """

        self.online = bool(online)
        self.loading_indicator.stop()

        if self.online:
            self.status_label.setText("SYSTEM ONLINE")
            self.status_label.setStyleSheet(
                self._status_stylesheet("#65E5A7")
            )
            self.dot_color = "#39E879"

        else:
            self.status_label.setText("SYSTEM ERROR")
            self.status_label.setStyleSheet(
                self._status_stylesheet("#FF5555")
            )
            self.dot_color = "#FF3030"

        self.blink_visible = True
        self.blink_status()

    # =====================================================
    # SYSTEM ERROR
    # =====================================================
    def set_system_error(self):
        """Show an explicit red system error state."""

        self.online = False
        self.loading_indicator.stop()

        self.status_label.setText("✕ SYSTEM ERROR")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#FF4545")
        )

        self.dot_color = "#FF3030"
        self.blink_visible = True
        self.blink_status()

    # =====================================================
    # STATUS BLINKING
    # =====================================================
    def blink_status(self):
        self.blink_visible = not self.blink_visible

        color = (
            self.dot_color
            if self.blink_visible
            else "transparent"
        )

        self.dot.setStyleSheet(f"""
            QLabel {{
                color: {color};
                font-family: "Segoe UI";
                font-size: 13px;
                font-weight: 800;
                background: transparent;
                border: none;
            }}
        """)


    # =====================================================
    # PAINT EVENT
    # =====================================================
    def paintEvent(self, event):
        super().paintEvent(event)
