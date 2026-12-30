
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
    """Animated circular indicator used while system checks are running."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(18, 18)
        self.angle = 0
        self.running = False

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._rotate)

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
            2, 2, 14, 14,
            self.angle * 16,
            245 * 16,
        )

        painter.end()


class HeaderPanel(GlassPanel):
    """
    Application header.

    Displays:
        1. Brand logo and application heading.
        2. Dataset, Engine, and Cycle context.
        3. Live date and time.
        4. Overall system status.
        5. Individual Dataset, Analysis, and History health.

    This class displays subsystem states supplied by the application.
    It does not simulate or independently perform subsystem checks.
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

    def __init__(self, parent=None):
        super().__init__(parent)

        self.online = False
        self.blink_visible = True
        self.dot_color = "#55D9FF"

        self.context_values = {}
        self.context_icons = {}
        self.context_animations = {}

        self.component_statuses = {
            component: "checking"
            for component in self.COMPONENTS
        }

        self.component_status_labels = {}
        self.component_icon_labels = {}

        self._forced_error = False

        # =====================================================
        # MAIN HEADER LAYOUT
        # Header height and outer margins remain unchanged.
        # =====================================================
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(18, 8, 18, 8)
        main_layout.setSpacing(9)

        # =====================================================
        # BRAND LOGO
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

        # =====================================================
        # BRAND GROUP
        # Logo and title remain vertically centered together.
        # =====================================================
        brand_layout = QHBoxLayout()
        brand_layout.setContentsMargins(0, 0, 0, 0)
        brand_layout.setSpacing(11)
        brand_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        brand_layout.addWidget(self.brand_icon)
        brand_layout.addLayout(title_layout, 1)

        # =====================================================
        # DATASET, ENGINE AND CYCLE
        # Moved closer to the brand section.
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

        (
            self.model_caption,
            self.model_icon,
            self.model_label,
        ) = self._create_context_item("MODEL", "model")

        context_layout = QHBoxLayout()
        context_layout.setContentsMargins(0, 0, 0, 0)
        context_layout.setSpacing(9)

        context_layout.addLayout(
            self._context_column(
                self.model_caption,
                self.model_icon,
                self.model_label,
            ),
            1,
        )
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
        # LIVE DATE AND TIME
        # =====================================================
        datetime_container = QWidget()
        datetime_container.setFixedWidth(190)
        datetime_container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Preferred,
        )

        datetime_widget_layout = QVBoxLayout(datetime_container)
        datetime_widget_layout.setContentsMargins(2, 2, 2, 2)
        datetime_widget_layout.setSpacing(2)
        datetime_widget_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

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

        datetime_widget_layout.addWidget(self.date_label)
        datetime_widget_layout.addWidget(self.time_label)

        # =====================================================
        # OVERALL SYSTEM STATUS
        # This is an independent horizontal section.
        # =====================================================
        self.loading_indicator = CircularLoadingIndicator(self)

        self.dot = QLabel("●")
        self.dot.setFixedSize(17, 20)
        self.dot.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.error_icon = QLabel("✕")
        self.error_icon.setFixedSize(18, 20)
        self.error_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.error_icon.setStyleSheet("""
            QLabel {
                color: #FF5555;
                font-family: "Segoe UI";
                font-size: 19px;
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
            self._status_stylesheet("#55D9FF")
        )

        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(7)
        status_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        status_layout.addWidget(self.loading_indicator)
        status_layout.addWidget(self.dot)
        status_layout.addWidget(self.error_icon)
        status_layout.addWidget(self.status_label)

        # A dedicated container makes vertical centering explicit.
        self.overall_status_container = QWidget()
        self.overall_status_container.setFixedWidth(190)
        self.overall_status_container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )

        overall_status_layout = QVBoxLayout(
            self.overall_status_container
        )
        overall_status_layout.setContentsMargins(0, 0, 0, 0)
        overall_status_layout.setSpacing(0)
        overall_status_layout.addStretch(1)
        overall_status_layout.addLayout(status_layout)
        overall_status_layout.addStretch(1)

        # =====================================================
        # SUBSYSTEM STATUS INDICATORS
        # Independent column containing three vertical rows.
        # =====================================================
        self.component_status_container = QWidget()
        self.component_status_container.setFixedWidth(205)
        self.component_status_container.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Expanding,
        )

        component_layout = QVBoxLayout(
            self.component_status_container
        )

        component_layout.setContentsMargins(0, 0, 0, 0)
        component_layout.setSpacing(3)
        component_layout.setAlignment(Qt.AlignmentFlag.AlignVCenter)

        for component in self.COMPONENTS:
            row = self._create_component_row(component)
            component_layout.addLayout(row)

        # =====================================================
        # ASSEMBLE FIVE INDEPENDENT HORIZONTAL SECTIONS
        #
        # 1. Brand
        # 2. Dataset / Engine / Cycle
        # 3. Date / Time
        # 4. Overall System Status
        # 5. Dataset / Analysis / History
        # =====================================================
        main_layout.addLayout(brand_layout, 5)
        main_layout.addLayout(context_layout, 3)
        main_layout.addWidget(datetime_container, 0)
        main_layout.addWidget(self.overall_status_container, 0)
        main_layout.addWidget(self.component_status_container, 0)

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

        # Initial states are CHECKING.
        # Actual subsystem results must come from the application.
        self.update_clock()
        self._update_overall_status()

    # =====================================================
    # BRAND ICON
    # =====================================================

    def _load_brand_icon(self, logo_path):
        """Load the original aircraft logo."""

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


    # =====================================================
    # ORIGINAL CONTEXT ICON DEFINITIONS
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
            "model": """
                <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
                    <rect x="5" y="5" width="14" height="14" rx="2" fill="none" stroke="#55D9FF" stroke-width="1.8"/>
                    <path d="M9 9h6v6H9zM2 9h3M2 15h3M19 9h3M19 15h3M9 2v3M15 2v3M9 19v3M15 19v3" fill="none" stroke="#55D9FF" stroke-width="1.6" stroke-linecap="round"/>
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
    # SUBSYSTEM ICON DEFINITIONS
    # =====================================================
    @staticmethod
    def _component_icon_svg(component):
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

    # =====================================================
    # SVG RENDERING
    # =====================================================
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

    # =====================================================
    # CREATE CONTEXT ITEM
    # =====================================================
    def _create_context_item(self, caption_text, key):
        caption = QLabel(caption_text)
        caption.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Larger DATASET / ENGINE / CYCLE captions.
        caption.setStyleSheet("""
            QLabel {
                color: rgba(185, 218, 240, 220);
                font-family: "Segoe UI";
                font-size: 12px;
                font-weight: 800;
                letter-spacing: 1.1px;
                background: transparent;
                border: none;
            }
        """)

        icon = QLabel()
        icon.setFixedSize(22, 22)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon.setPixmap(
            self._render_svg(
                self._context_icon_svg(key),
                22,
            )
        )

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
                font-size: 14px;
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
        animation.setEasingCurve(
            QEasingCurve.Type.OutCubic
        )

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
    # CREATE SUBSYSTEM STATUS ROW
    # =====================================================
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
            self._component_status_stylesheet("#55D9FF")
        )

        row.addWidget(icon)
        row.addWidget(name)
        row.addStretch(1)
        row.addWidget(status)

        self.component_icon_labels[component] = icon
        self.component_status_labels[component] = status

        return row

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

    def set_available_models(self, model_identities):
        """Display validated production models in the MODEL tooltip."""

        if not isinstance(model_identities, dict):
            model_identities = {}

        lines = []

        for subset in ("FD001", "FD002", "FD003", "FD004"):
            identity = model_identities.get(subset)

            if not isinstance(identity, dict):
                continue

            model_name = identity.get("name")

            if not model_name:
                continue

            lines.append(f"{subset}: {model_name}")

        tooltip = (
            "Validated production models:\n"
            + "\n".join(lines)
            if lines
            else "No validated production models available."
        )

        for key in ("model",):
            widget = self.context_values.get(key)

            if widget is not None:
                widget.setToolTip(tooltip)

            icon = self.context_icons.get(key)

            if icon is not None:
                icon.setToolTip(tooltip)
                
    # =====================================================
    # PUBLIC DATASET METHOD
    # =====================================================
    def set_selected_dataset(self, dataset):
        self._set_context_value("dataset", dataset)

    # =====================================================
    # PUBLIC ENGINE METHOD
    # =====================================================
    def set_selected_model(self, model_name):
        self._set_context_value("model", model_name)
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
        self.set_selected_model(None)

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
    # OVERALL STATUS STYLE
    # =====================================================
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

    # =====================================================
    # COMPONENT STATUS STYLE
    # =====================================================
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

    # =====================================================
    # UPDATE ONE COMPONENT STATUS
    # =====================================================
    def set_component_status(
        self,
        component,
        state,
        detail=None,
    ):
        """
        Receive the result of a real subsystem check.

        Valid states:
            checking
            ready
            error
            idle

        'idle' is displayed as CHECKING.
        An unchecked subsystem is never displayed as an error.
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

        self._forced_error = False
        self._update_overall_status()

    # =====================================================
    # UPDATE MULTIPLE COMPONENT STATUSES
    # =====================================================
    def set_component_statuses(self, statuses):
        """
        Update multiple subsystem states.

        Example:
            {
                "dataset": "ready",
                "analysis": "checking",
                "history": "ready"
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

            self.set_component_status(
                component,
                state,
            )

    # =====================================================
    # RESET SYSTEM CHECKING
    # =====================================================
    def set_system_checking(self):
        """
        Reset indicators for a genuine initialization cycle.

        The application must initiate its actual subsystem checks
        after calling this method.
        """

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

    # =====================================================
    # SYSTEM ERROR
    # =====================================================
    def set_system_error(self):
        """
        Display a genuine application-level error.

        Prefer set_component_status(component, 'error')
        when the failing subsystem is known.
        """

        self._forced_error = True
        self._update_overall_status()

    # =====================================================
    # OVERALL STATUS SYNCHRONIZATION
    # =====================================================

    def _update_overall_status(self):
        """
        Calculate overall system availability from actual
        subsystem health results.
        """

        states = [
            self.component_statuses[component]
            for component in self.COMPONENTS
        ]

        if self._forced_error or all(
            state == "error" for state in states
        ):
            self._show_error_status()

        elif all(
            state == "ready" for state in states
        ):
            self._show_online_status()

        elif any(
            state == "ready" for state in states
        ):
            self._show_degraded_status()

        else:
            self._show_checking_status()



    def set_system_status(self, online=None):
        """
        Compatibility method.

        The overall state is derived from component states.
        The supplied Boolean must never overwrite those states.
        """

        self._update_overall_status()

    # =====================================================
    # SHOW CHECKING
    # =====================================================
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

    # =====================================================
    # SHOW ONLINE
    # =====================================================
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
        """
        Display DEGRADED when at least one subsystem is
        operational but the entire application is not READY.
        """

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

    # =====================================================
    # SHOW ERROR
    # =====================================================
    def _show_error_status(self):
        self.online = False

        self.status_label.setText("SYSTEM ERROR")
        self.status_label.setStyleSheet(
            self._status_stylesheet("#FF5555")
        )

        self.loading_indicator.stop()
        self.dot.hide()
        self.error_icon.show()

    # =====================================================
    # STATUS BLINKING
    # =====================================================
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
                font-size: 15px;
                font-weight: 900;
                background: transparent;
                border: none;
            }}
        """)

    # =====================================================
    # PAINT EVENT
    # =====================================================
    def paintEvent(self, event):
        super().paintEvent(event)





