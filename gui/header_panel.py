from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QDateTime,
    QEasingCurve,
    QPropertyAnimation,
    Qt,
    QTimer,
)
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from gui.glass_effect import GlassPanel


class CircularLoadingIndicator(QWidget):
    """Animated circular indicator displayed during system checks."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(18, 18)
        self.angle = 0
        self.running = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._rotate)

        self.hide()

    def start(self):
        if self.running:
            return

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
        painter.drawArc(
            2,
            2,
            14,
            14,
            self.angle * 16,
            245 * 16,
        )
        painter.end()


class HeaderPanel(GlassPanel):
    """
    Main application header.

    Displays:
        - Application branding.
        - Selected model, dataset, engine, and cycle.
        - Available alternative models.
        - Live date and time.
        - Overall system health.
        - Dataset, analysis, and history subsystem health.

    This widget displays states supplied by the application.
    It does not independently perform subsystem checks.
    """

    COMPONENTS = {
        "dataset": "Dataset",
        "analysis": "Analysis",
        "history": "History",
    }

    STATUS_COLORS = {
        "checking": "#FFFFFF",
        "ready": "#65E5A7",
        "error": "#FF5555",
        "idle": "#8294AA",
    }

    EMPTY_VALUE = "—"

    def __init__(self, parent=None):
        super().__init__(parent)

        self.online = False
        self.blink_visible = True
        self.dot_color = "#55D9FF"
        self._forced_error = False

        self.context_values = {}
        self.context_icons = {}
        self.context_animations = {}

        self.component_statuses = {
            component: "checking"
            for component in self.COMPONENTS
        }

        self.component_status_labels = {}
        self.component_icon_labels = {}

        self._build_ui()
        self._start_timers()

        self.update_clock()
        self._update_overall_status()

    # =========================================================
    # UI CONSTRUCTION
    # =========================================================

    def _build_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(18, 8, 18, 8)
        main_layout.setSpacing(9)

        brand_layout = self._build_brand_section()
        self.model_info_container = self._build_model_information()
        datetime_container = self._build_datetime_section()
        self.overall_status_container = self._build_overall_status()
        self.component_status_container = self._build_component_status()

        main_layout.addLayout(brand_layout, 4)
        main_layout.addWidget(self.model_info_container, 5)
        main_layout.addWidget(datetime_container, 0)
        main_layout.addWidget(self.overall_status_container, 0)
        main_layout.addWidget(self.component_status_container, 0)

    def _build_brand_section(self):
        brand_layout = QHBoxLayout()
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(11)
        brand_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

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

        title_layout = QVBoxLayout()
        title_layout.setContentsMargins(0, 0, 0, 0)
        title_layout.setSpacing(4)
        title_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        self.title_label = QLabel(
            "AIRCRAFT HEALTH MONITORING SYSTEM"
        )
        self.title_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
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
        self.subtitle_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self.subtitle_label.setStyleSheet("""
            QLabel {
                color: rgba(205, 230, 248, 205);
                font-family: "Segoe UI";
                font-size: 10px;
                font-weight: 600;
                letter-spacing: 0.2px;
                background: transparent;
                border: none;
            }
        """)

        title_layout.addWidget(self.title_label)
        title_layout.addWidget(self.subtitle_label)

        brand_layout.addWidget(self.brand_icon)
        brand_layout.addLayout(title_layout, 1)

        return brand_layout

    def _build_model_information(self):
        container = QWidget(self)
        container.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        layout = QHBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        context_layout = QHBoxLayout()
        context_layout.setContentsMargins(0, 0, 0, 0)
        context_layout.setSpacing(9)

        context_items = (
            ("MODEL", "model"),
            ("DATASET", "dataset"),
            ("ENGINE", "engine"),
            ("CYCLE", "cycle"),
        )

        for caption_text, key in context_items:
            caption, icon, value = self._create_context_item(
                caption_text,
                key,
            )
            context_layout.addLayout(
                self._context_column(caption, icon, value),
                1,
            )

        layout.addLayout(context_layout, 4)

        self.available_models_container = QWidget(container)
        alternatives_layout = QVBoxLayout(
            self.available_models_container
        )
        alternatives_layout.setContentsMargins(0, 0, 0, 0)
        alternatives_layout.setSpacing(4)

        self.available_models_title = QLabel("OTHER MODELS")
        self.available_models_title.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.available_models_title.setStyleSheet(
            self._caption_stylesheet()
        )
        alternatives_layout.addWidget(self.available_models_title)

        self.available_models_empty_label = QLabel(self.EMPTY_VALUE)
        self.available_models_empty_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
        self.available_models_empty_label.setStyleSheet(
            self._value_stylesheet()
        )
        alternatives_layout.addWidget(
            self.available_models_empty_label
        )

        self.available_models_host = QWidget(
            self.available_models_container
        )
        self.available_models_grid = QGridLayout(
            self.available_models_host
        )
        self.available_models_grid.setContentsMargins(0, 0, 0, 0)
        self.available_models_grid.setHorizontalSpacing(12)
        self.available_models_grid.setVerticalSpacing(2)

        alternatives_layout.addWidget(self.available_models_host)
        layout.addWidget(self.available_models_container, 3)

        return container

    def _build_datetime_section(self):
        container = QWidget(self)
        container.setFixedWidth(190)
        container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Preferred,
        )

        layout = QVBoxLayout(container)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.date_label = QLabel()
        self.time_label = QLabel()

        self.date_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.date_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )
        self.time_label.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Preferred,
        )

        self.date_label.setStyleSheet("""
            QLabel {
                color: rgba(205, 229, 247, 220);
                font-family: "Segoe UI";
                font-size: 11px;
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
                font-size: 17px;
                font-weight: 800;
                background: transparent;
                border: none;
                padding: 1px 0px;
            }
        """)

        layout.addWidget(self.date_label)
        layout.addWidget(self.time_label)

        return container

    def _build_overall_status(self):
        container = QWidget(self)
        container.setFixedWidth(190)
        container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )

        self.loading_indicator = CircularLoadingIndicator(container)

        self.dot = QLabel("●")
        self.dot.setFixedSize(17, 20)
        self.dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.dot.setStyleSheet("""
            QLabel {
                color: #55D9FF;
                font-size: 13px;
                background: transparent;
                border: none;
            }
        """)

        self.error_icon = QLabel("✕")
        self.error_icon.setFixedSize(18, 20)
        self.error_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_icon.setStyleSheet("""
            QLabel {
                color: #FF5555;
                font-family: "Segoe UI";
                font-size: 17px;
                font-weight: 900;
                background: transparent;
                border: none;
            }
        """)
        self.error_icon.hide()

        self.status_label = QLabel("SYSTEM CHECKING")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Preferred,
        )
        self.status_label.setStyleSheet(
            self._status_stylesheet("#FFFFFF")
        )

        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(7)
        status_row.setAlignment(Qt.AlignmentFlag.AlignCenter)

        status_row.addWidget(self.loading_indicator)
        status_row.addWidget(self.dot)
        status_row.addWidget(self.error_icon)
        status_row.addWidget(self.status_label)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addStretch(1)
        layout.addLayout(status_row)
        layout.addStretch(1)

        return container

    def _build_component_status(self):
        container = QWidget(self)
        container.setFixedWidth(205)
        container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )

        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        for component in self.COMPONENTS:
            layout.addLayout(
                self._create_component_row(component)
            )

        return container

    # =========================================================
    # STYLES
    # =========================================================

    @staticmethod
    def _caption_stylesheet():
        return """
            QLabel {
                color: rgba(185, 218, 240, 220);
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 1.1px;
                background: transparent;
                border: none;
            }
        """

    @staticmethod
    def _value_stylesheet():
        return """
            QLabel {
                color: #F2FAFF;
                font-family: "Segoe UI";
                font-size: 14px;
                font-weight: 800;
                letter-spacing: 0.35px;
                background: transparent;
                border: none;
            }
        """

    @staticmethod
    def _status_stylesheet(color):
        return f"""
            QLabel {{
                color: {color};
                font-family: "Segoe UI";
                font-size: 13px;
                font-weight: 900;
                letter-spacing: 0.65px;
                background: transparent;
                border: none;
            }}
        """

    @staticmethod
    def _component_status_stylesheet(color):
        return f"""
            QLabel {{
                color: {color};
                font-family: "Segoe UI";
                font-size: 9px;
                font-weight: 900;
                letter-spacing: 0.35px;
                background: transparent;
                border: none;
            }}
        """

    # =========================================================
    # BRAND LOGO
    # =========================================================

    def _load_brand_icon(self, logo_path):
        """Load the original aircraft logo or show a fallback."""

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

        except Exception as error:
            from src.error_handler import get_error_handler

            get_error_handler().report_exception(
                error,
                title="Aircraft Logo Loading Error",
                message=(
                    "The aircraft logo could not be loaded. "
                    "The default aircraft icon will be displayed."
                ),
                source="HeaderPanel._load_brand_icon",
                show_notification=False,
            )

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

    # =========================================================
    # SVG ICON DEFINITIONS
    # =========================================================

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
            "model": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <rect x="5" y="5" width="14" height="14"
                          rx="2" fill="none"
                          stroke="#55D9FF" stroke-width="1.8"/>
                    <path d="M9 9h6v6H9zM2 9h3M2 15h3
                             M19 9h3M19 15h3M9 2v3M15 2v3
                             M9 19v3M15 19v3"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.6"
                          stroke-linecap="round"/>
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

    @staticmethod
    def _component_icon_svg(component):
        icons = {
            "dataset": HeaderPanel._context_icon_svg("dataset"),
            "analysis": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M4 19V5M4 19h17"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"/>
                    <path d="M7 15l4-4 3 2 5-6"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"/>
                    <circle cx="7" cy="15" r="1"
                            fill="#55D9FF"/>
                    <circle cx="11" cy="11" r="1"
                            fill="#55D9FF"/>
                    <circle cx="14" cy="13" r="1"
                            fill="#55D9FF"/>
                    <circle cx="19" cy="7" r="1"
                            fill="#55D9FF"/>
                </svg>
            """,
            "history": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M3 12a9 9 0 1 0 2.7-6.4L3 8"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"/>
                    <path d="M3 3v5h5M12 7v5l3 2"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.8"
                          stroke-linecap="round"
                          stroke-linejoin="round"/>
                </svg>
            """,
        }

        return icons[component]

    @staticmethod
    def _render_svg(svg_data, size):
        renderer = QSvgRenderer(
            QByteArray(svg_data.encode("utf-8"))
        )

        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)

        if renderer.isValid():
            painter = QPainter(pixmap)
            painter.setRenderHint(
                QPainter.RenderHint.Antialiasing
            )
            renderer.render(painter)
            painter.end()

        return pixmap

    # =========================================================
    # CONTEXT ITEMS
    # =========================================================

    def _create_context_item(self, caption_text, key):
        caption = QLabel(caption_text)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caption.setStyleSheet(self._caption_stylesheet())

        icon = QLabel()
        icon.setFixedSize(22, 22)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(
            self._render_svg(
                self._context_icon_svg(key),
                22,
            )
        )

        value = QLabel(self.EMPTY_VALUE)
        value.setAlignment(Qt.AlignmentFlag.AlignCenter)
        value.setSizePolicy(
            QSizePolicy.Policy.Preferred,
            QSizePolicy.Policy.Preferred,
        )
        value.setStyleSheet(self._value_stylesheet())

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
        animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

        self.context_icons[key] = icon
        self.context_values[key] = value
        self.context_animations[key] = animation

        return caption, icon, value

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
            value = self.EMPTY_VALUE

        label = self.context_values[key]

        if label.text() == value:
            return

        label.setText(value)

        animation = self.context_animations[key]
        animation.stop()
        animation.start()

    # =========================================================
    # ALTERNATIVE MODEL ICONS
    # =========================================================

    @staticmethod
    def _model_algorithm_icon_svg(slug):
        key = (
            str(slug)
            .strip()
            .lower()
            .replace("-", "_")
            .replace(" ", "_")
        )

        icons = {
            "linear_regression": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M4 20V4M4 20h17"
                          fill="none" stroke="#55D9FF"
                          stroke-width="1.7"
                          stroke-linecap="round"/>
                    <path d="M6 17L18 7"
                          fill="none" stroke="#55D9FF"
                          stroke-width="2.2"
                          stroke-linecap="round"/>
                    <circle cx="6" cy="17" r="1.7"
                            fill="#55D9FF"/>
                    <circle cx="18" cy="7" r="1.7"
                            fill="#55D9FF"/>
                </svg>
            """,
            "random_forest": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M7 3L3 9h3l-2 4h6L8 9h3z
                             M17 3l-4 6h3l-2 4h6l-2-4h3z
                             M12 11l-4 6h3l-2 4h6l-2-4h3z"
                          fill="none" stroke="#72E6A8"
                          stroke-width="1.5"
                          stroke-linejoin="round"/>
                </svg>
            """,
            "xgboost": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <path d="M4 20V14h4v6M10 20V9h4v11
                             M16 20V4h4v16"
                          fill="none" stroke="#FFBD69"
                          stroke-width="1.8"
                          stroke-linejoin="round"/>
                    <path d="M5 10l5-4 4 1 6-5"
                          fill="none" stroke="#FFBD69"
                          stroke-width="1.7"
                          stroke-linecap="round"/>
                </svg>
            """,
            "svr": """
                <svg xmlns="http://www.w3.org/2000/svg"
                     viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="2.3"
                            fill="#C5A3FF"/>
                    <circle cx="5" cy="6" r="1.8"
                            fill="none" stroke="#C5A3FF"
                            stroke-width="1.6"/>
                    <circle cx="19" cy="6" r="1.8"
                            fill="none" stroke="#C5A3FF"
                            stroke-width="1.6"/>
                    <circle cx="5" cy="18" r="1.8"
                            fill="none" stroke="#C5A3FF"
                            stroke-width="1.6"/>
                    <circle cx="19" cy="18" r="1.8"
                            fill="none" stroke="#C5A3FF"
                            stroke-width="1.6"/>
                    <path d="M7 7.5l3.2 3M17 7.5l-3.2 3
                             M7 16.5l3.2-3M17 16.5l-3.2-3"
                          stroke="#C5A3FF"
                          stroke-width="1.5"/>
                </svg>
            """,
        }

        if key in icons:
            return icons[key]

        initials = "".join(
            part[0]
            for part in key.split("_")
            if part
        )[:2].upper() or "ML"

        color_index = sum(ord(char) for char in key) % 3
        colors = ("#55D9FF", "#72E6A8", "#FFBD69")
        color = colors[color_index]

        return f"""
            <svg xmlns="http://www.w3.org/2000/svg"
                 viewBox="0 0 24 24">
                <path d="M12 2.5L21 7.5v9L12 21.5
                         3 16.5v-9z"
                      fill="none" stroke="{color}"
                      stroke-width="1.6"/>
                <text x="12" y="15"
                      text-anchor="middle"
                      font-family="Segoe UI"
                      font-size="8"
                      font-weight="700"
                      fill="{color}">{initials}</text>
            </svg>
        """

    def set_available_models(
        self,
        selected_model,
        available_models,
    ):
        """
        Display validated alternative models.

        Two model entries are placed in each column.
        The first two occupy column one, the next two column two.
        """

        while self.available_models_grid.count():
            item = self.available_models_grid.takeAt(0)
            widget = item.widget()

            if widget is not None:
                widget.deleteLater()

        models = sorted(
            (available_models or {}).items(),
            key=lambda item: (
                str(item[1]).lower(),
                str(item[0]).lower(),
            ),
        )

        self.model_label = self.context_values["model"]
        self.model_label.setToolTip(
            f"Selected production model: "
            f"{selected_model or 'Not selected'}"
        )

        self.available_models_container.setVisible(True)

        if not models:
            self.available_models_empty_label.show()
            self.available_models_host.hide()
            return

        self.available_models_empty_label.hide()
        self.available_models_host.show()

        for index, (slug, model_name) in enumerate(models):
            entry = QWidget(self.available_models_host)

            entry_layout = QHBoxLayout(entry)
            entry_layout.setContentsMargins(0, 0, 0, 0)
            entry_layout.setSpacing(5)

            icon = QLabel(entry)
            icon.setFixedSize(17, 17)
            icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            icon.setPixmap(
                self._render_svg(
                    self._model_algorithm_icon_svg(slug),
                    17,
                )
            )

            name = QLabel(str(model_name), entry)
            name.setAlignment(Qt.AlignmentFlag.AlignVCenter)
            name.setStyleSheet("""
                QLabel {
                    color: rgba(225, 239, 250, 235);
                    font-family: "Segoe UI";
                    font-size: 10px;
                    font-weight: 650;
                    background: transparent;
                    border: none;
                }
            """)

            entry.setToolTip(
                f"Validated alternative model: "
                f"{model_name} ({slug})"
            )

            entry_layout.addWidget(icon)
            entry_layout.addWidget(name)
            entry_layout.addStretch(1)

            row = index % 2
            column = index // 2

            self.available_models_grid.addWidget(
                entry,
                row,
                column,
            )

    # =========================================================
    # SUBSYSTEM STATUS ROWS
    # =========================================================

    def _create_component_row(self, component):
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(6)

        icon = QLabel()
        icon.setFixedSize(17, 17)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setPixmap(
            self._render_svg(
                self._component_icon_svg(component),
                17,
            )
        )

        name = QLabel(self.COMPONENTS[component].upper())
        name.setMinimumWidth(63)
        name.setAlignment(Qt.AlignmentFlag.AlignVCenter)
        name.setStyleSheet("""
            QLabel {
                color: rgba(220, 235, 248, 225);
                font-family: "Segoe UI";
                font-size: 10px;
                font-weight: 700;
                background: transparent;
                border: none;
            }
        """)

        status = QLabel("CHECKING")
        status.setMinimumWidth(67)
        status.setAlignment(
            Qt.AlignmentFlag.AlignRight
            | Qt.AlignmentFlag.AlignVCenter
        )
        status.setStyleSheet(
            self._component_status_stylesheet(
                self.STATUS_COLORS["checking"]
            )
        )

        row.addWidget(icon)
        row.addWidget(name)
        row.addStretch(1)
        row.addWidget(status)

        self.component_icon_labels[component] = icon
        self.component_status_labels[component] = status

        return row

    # =========================================================
    # PUBLIC CONTEXT METHODS
    # =========================================================

    def set_selected_model(self, model_name):
        self._set_context_value("model", model_name)

    def set_selected_dataset(self, dataset):
        self._set_context_value("dataset", dataset)

    def set_selected_engine(self, engine_id):
        engine_id = (
            str(engine_id).strip()
            if engine_id is not None
            else ""
        )

        if engine_id.upper().startswith("ENGINE "):
            engine_id = engine_id[7:].strip()

        self._set_context_value("engine", engine_id)

    def set_selected_cycle(self, cycle):
        self._set_context_value("cycle", cycle)

    def clear_context(self):
        self.set_selected_model(None)
        self.set_selected_dataset(None)
        self.set_selected_engine(None)
        self.set_selected_cycle(None)
        self.set_available_models(None, {})

    # =========================================================
    # CLOCK
    # =========================================================

    def _start_timers(self):
        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.blink_status)
        self.blink_timer.start(550)

    def update_clock(self):
        now = QDateTime.currentDateTime()

        self.date_label.setText(
            now.toString("dddd, dd MMM yyyy")
        )
        self.time_label.setText(
            now.toString("hh:mm:ss AP")
        )

    # =========================================================
    # COMPONENT STATUS UPDATES
    # =========================================================

    def set_component_status(
        self,
        component,
        state,
        detail=None,
    ):
        """
        Update one subsystem using an actual application result.

        Supported states:
            checking
            ready
            error
            idle

        Idle is displayed as CHECKING.
        """

        component = str(component).strip().lower()
        state = str(state).strip().lower()

        if component not in self.COMPONENTS:
            raise ValueError(
                f"Unknown subsystem: {component}"
            )

        if state not in self.STATUS_COLORS:
            raise ValueError(
                f"Invalid subsystem state: {state}"
            )

        if state == "idle":
            state = "checking"

        self.component_statuses[component] = state

        label = self.component_status_labels[component]

        display_text = {
            "checking": "CHECKING",
            "ready": "READY",
            "error": "ERROR",
        }[state]

        label.setText(display_text)
        label.setStyleSheet(
            self._component_status_stylesheet(
                self.STATUS_COLORS[state]
            )
        )

        self._update_overall_status()

    def set_component_statuses(self, statuses):
        """
        Update multiple subsystem states.

        Example:
            {
                "dataset": "ready",
                "analysis": "checking",
                "history": "ready",
            }

        Only supplied subsystem states are changed.
        """

        if not isinstance(statuses, dict):
            raise TypeError(
                "statuses must be a dictionary"
            )

        for component, state in statuses.items():
            if isinstance(state, dict):
                state = state.get("state", "checking")

            self.set_component_status(component, state)

    # =========================================================
    # SYSTEM STATUS CONTROL
    # =========================================================

    def set_system_checking(self):
        """Reset all subsystem indicators to CHECKING."""

        self._forced_error = False

        for component in self.COMPONENTS:
            self.component_statuses[component] = "checking"

            label = self.component_status_labels[component]
            label.setText("CHECKING")
            label.setStyleSheet(
                self._component_status_stylesheet(
                    self.STATUS_COLORS["checking"]
                )
            )

        self._update_overall_status()

    def set_system_error(self):
        """Display an application-level error."""

        self._forced_error = True
        self._update_overall_status()

    def set_system_status(self, online=None):
        """
        Compatibility method.

        Overall status is derived from subsystem states.
        The supplied Boolean does not overwrite subsystem states.
        """

        self._update_overall_status()

    def _update_overall_status(self):
        states = [
            self.component_statuses[component]
            for component in self.COMPONENTS
        ]

        if self._forced_error or all(
            state == "error" for state in states
        ):
            self._show_error_status()
            return

        if all(state == "ready" for state in states):
            self._show_online_status()
            return

        if any(state == "checking" for state in states):
            self._show_checking_status()
            return

        if any(state == "ready" for state in states):
            self._show_degraded_status()
            return

        self._show_checking_status()

    # =========================================================
    # OVERALL STATUS PRESENTATION
    # =========================================================

    def _show_checking_status(self):
        self.online = False
        self.dot_color = "#55D9FF"

        self.status_label.setText("SYSTEM CHECKING")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#FFFFFF")
        )

        self.loading_indicator.start()
        self.dot.hide()
        self.error_icon.hide()

    def _show_online_status(self):
        self.online = True
        self.dot_color = "#39E879"

        self.status_label.setText("SYSTEM ONLINE")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#65E5A7")
        )

        self.loading_indicator.stop()
        self.error_icon.hide()
        self.dot.show()

        self.blink_visible = True
        self.blink_status()

    def _show_degraded_status(self):
        self.online = True
        self.dot_color = "#F4BD65"

        self.status_label.setText("SYSTEM DEGRADED")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#F4BD65")
        )

        self.loading_indicator.stop()
        self.error_icon.hide()
        self.dot.show()

        self.blink_visible = True
        self.blink_status()

    def _show_error_status(self):
        self.online = False

        self.status_label.setText("SYSTEM ERROR")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#FF5555")
        )

        self.loading_indicator.stop()
        self.dot.hide()
        self.error_icon.show()

    # =========================================================
    # STATUS BLINKING
    # =========================================================

    def blink_status(self):
        if not self.online:
            return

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
                font-weight: 900;
                background: transparent;
                border: none;
            }}
        """)

    # =========================================================
    # PAINT EVENT
    # =========================================================

    def paintEvent(self, event):
        super().paintEvent(event)
