from PySide6.QtCore import Qt, QRectF, QByteArray
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QFrame,
    QSizePolicy, QWidget
)

from gui.workspace_panels import GlassPanel
from gui.custom_icons import icon_pixmap


class EngineStatusPanel(GlassPanel):
    STATUS_LEVELS = {
        "normal": (0, "#68D6A4", "NORMAL"),
        "caution": (1, "#E8C66A", "CAUTION"),
        "warning": (2, "#F39A62", "WARNING"),
        "severe": (3, "#E66B79", "SEVERE WARNING"),
        "severe warning": (3, "#E66B79", "SEVERE WARNING"),
        "critical": (4, "#FF526B", "CRITICAL"),
    }

    # Short UI aliases are positional labels, not claims about physical sensor
    # names. Backend keys remain unchanged and continue to identify the data.
    SENSOR_GROUPS = {
        "TEMPERATURE": [
            ("sensor_1", "T1"), ("sensor_2", "T2"),
            ("sensor_3", "T3"), ("sensor_4", "T4"),
        ],
        "PRESSURE": [
            ("sensor_5", "P1"), ("sensor_6", "P2"),
            ("sensor_7", "P3"), ("sensor_11", "P4"),
        ],
        "SPEED": [
            ("sensor_8", "S1"), ("sensor_9", "S2"),
            ("sensor_13", "S3"), ("sensor_14", "S4"),
            ("sensor_18", "S5"), ("sensor_19", "S6"),
        ],
        "OPERATING SETTINGS": [
            ("setting_1", "Setting 1"),
            ("setting_2", "Setting 2"),
            ("setting_3", "Setting 3"),
        ],
    }

    GROUP_ICONS = {
        "TEMPERATURE": ("temperature", "#FF806F"),
        "PRESSURE": ("pressure_gauge", "#55D9FF"),
        "SPEED": ("tachometer", "#B99AFF"),
        "OPERATING SETTINGS": ("settings_sliders", "#F0B85A"),
    }

    GROUP_SVGS = {
        "temperature": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="tg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF0E8"/><stop offset=".48" stop-color="{c}"/><stop offset="1" stop-color="#A93638"/></linearGradient></defs><path fill="url(#tg)" d="M25 10a7 7 0 0 1 14 0v27.2a15 15 0 1 1-14 0z"/><path fill="#10283B" d="M29 15a3 3 0 0 1 6 0v27.1l2.1 1.3a9 9 0 1 1-10.2 0l2.1-1.3z"/><path fill="{c}" d="M32 28a3 3 0 0 1 3 3v13a5 5 0 1 1-6 0V31a3 3 0 0 1 3-3"/></svg>''',
        # Circular dial, calibrated ticks and a central needle: clearly pressure-related.
        "pressure_gauge": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="pg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#EAFBFF"/><stop offset=".48" stop-color="{c}"/><stop offset="1" stop-color="#17648A"/></linearGradient></defs><path fill="url(#pg)" d="M8 38a24 24 0 1 1 48 0v8a6 6 0 0 1-6 6H14a6 6 0 0 1-6-6z"/><path fill="#10283B" d="M14 38a18 18 0 1 1 36 0v7H14z"/><path stroke="#EAF8FF" stroke-width="3" stroke-linecap="round" d="m19 27 4 3M32 17v5m13 5-4 3"/><path fill="{c}" d="m31 38 13-14-8 18a4 4 0 1 1-5-4"/><circle cx="32" cy="39" r="4" fill="#F4FBFF"/><path fill="{c}" d="M25 53h14v5H25z"/></svg>''',
        "tachometer": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="sg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#F1E9FF"/><stop offset=".5" stop-color="{c}"/><stop offset="1" stop-color="#6545A8"/></linearGradient></defs><path fill="url(#sg)" d="M32 7a25 25 0 0 0-25 25c0 7.2 3.1 14.1 8.4 18.8l5.1-5.8A17 17 0 1 1 43.5 45l5.1 5.8A25 25 0 0 0 32 7z"/><path fill="{c}" d="M29 32.5 43.5 17 35 39a4.5 4.5 0 1 1-6-6.5z"/><circle cx="32" cy="32" r="4" fill="#10283B"/><path fill="#EAF8FF" d="M11 31h5v3h-5zm37 0h5v3h-5zM30.5 10h3v5h-3z"/></svg>''',
        "settings_sliders": '''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64"><defs><linearGradient id="og" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#FFF2C9"/><stop offset=".5" stop-color="{c}"/><stop offset="1" stop-color="#A86B19"/></linearGradient></defs><path stroke="url(#og)" stroke-width="6" stroke-linecap="round" d="M12 15h40M12 32h40M12 49h40"/><circle cx="23" cy="15" r="7" fill="#10283B" stroke="{c}" stroke-width="4"/><circle cx="42" cy="32" r="7" fill="#10283B" stroke="{c}" stroke-width="4"/><circle cx="28" cy="49" r="7" fill="#10283B" stroke="{c}" stroke-width="4"/></svg>''',
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumWidth(250)
        self.setMinimumHeight(300)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.level = -1
        self.status_color = QColor("#AAB9C8")
        self.value_labels = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(13, 11, 13, 11)
        layout.setSpacing(8)

        heading_layout = QHBoxLayout()
        heading_layout.setContentsMargins(0, 0, 0, 0)
        heading_layout.setSpacing(7)
        heading_icon = QLabel()
        heading_icon.setFixedSize(27, 27)
        heading_icon.setPixmap(icon_pixmap("intelligence", "#69D9FF", 27))
        heading_icon.setStyleSheet("background:transparent;")
        heading = QLabel("ENGINE HEALTH INTELLIGENCE")
        heading.setStyleSheet("color:white;font-size:14px;font-weight:800;letter-spacing:.8px;background:transparent;")
        heading_layout.addWidget(heading_icon)
        heading_layout.addWidget(heading)
        heading_layout.addStretch()
        layout.addLayout(heading_layout)

        status_row = QHBoxLayout()
        status_row.setSpacing(6)
        self.status_label = QLabel("AWAITING ANALYSIS")
        self.status_label.setStyleSheet("color:#AAB9C8;font-size:16px;font-weight:800;background:transparent;")
        self.description_label = QLabel("RUL-based maintenance status")
        self.description_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.description_label.setStyleSheet("color:rgba(190,215,235,190);font-size:9px;background:transparent;")
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.description_label)
        layout.addLayout(status_row)

        self.indicator = StatusIndicator()
        layout.addWidget(self.indicator)

        groups_layout = QGridLayout()
        groups_layout.setContentsMargins(0, 2, 0, 0)
        groups_layout.setHorizontalSpacing(7)
        groups_layout.setVerticalSpacing(7)
        for group_name, row, column in [
            ("TEMPERATURE", 0, 0), ("PRESSURE", 0, 1),
            ("SPEED", 1, 0), ("OPERATING SETTINGS", 1, 1),
        ]:
            groups_layout.addWidget(self.create_group_card(group_name), row, column)
        groups_layout.setColumnStretch(0, 1)
        groups_layout.setColumnStretch(1, 1)
        groups_layout.setRowStretch(0, 1)
        groups_layout.setRowStretch(1, 1)
        layout.addLayout(groups_layout, 1)

    @classmethod
    def _group_icon_pixmap(cls, icon_name, color, size):
        svg = cls.GROUP_SVGS[icon_name].format(c=color)
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return pixmap

    def create_group_card(self, group_name):
        card = QFrame()
        card.setStyleSheet(
            "QFrame{background:rgba(10,35,60,105);"
            "border:1px solid rgba(190,220,245,55);border-radius:8px;}"
        )
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 9, 10, 9)
        card_layout.setSpacing(7)

        icon_name, accent = self.GROUP_ICONS[group_name]
        heading_row = QHBoxLayout()
        heading_row.setContentsMargins(0, 0, 0, 0)
        heading_row.setSpacing(7)
        icon = QLabel()
        icon.setFixedSize(35, 35)
        icon.setPixmap(self._group_icon_pixmap(icon_name, accent, 33))
        icon.setStyleSheet("background:transparent;border:none;")
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)

        heading = QLabel(group_name)
        heading.setStyleSheet(
            "color:rgba(220,237,250,245);font-size:10px;"
            "font-weight:800;letter-spacing:.55px;background:transparent;border:none;"
        )
        heading_row.addWidget(icon)
        heading_row.addWidget(heading)
        heading_row.addStretch()
        card_layout.addLayout(heading_row)

        entries_layout = QGridLayout()
        entries_layout.setContentsMargins(0, 0, 0, 0)
        entries_layout.setHorizontalSpacing(10)
        entries_layout.setVerticalSpacing(8)

        for index, (data_key, display_name) in enumerate(self.SENSOR_GROUPS[group_name]):
            entry = QWidget()
            entry.setStyleSheet("background:transparent;border:none;")
            entry_layout = QHBoxLayout(entry)
            entry_layout.setContentsMargins(0, 0, 0, 0)
            entry_layout.setSpacing(4)

            name_label = QLabel(display_name)
            name_label.setStyleSheet(
                "color:rgba(215,233,248,245);font-size:11px;"
                "font-weight:800;background:transparent;"
            )
            value_label = QLabel("--")
            value_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            value_label.setStyleSheet(
                "color:#FFFFFF;font-size:13px;font-weight:900;"
                "background:transparent;"
            )
            entry_layout.addWidget(name_label)
            entry_layout.addWidget(value_label, 1)
            entries_layout.addWidget(entry, index // 2, index % 2)
            self.value_labels[data_key] = value_label

        card_layout.addLayout(entries_layout)
        return card

    @staticmethod
    def format_value(value):
        if value is None:
            return "--"
        try:
            return f"{float(value):.3f}"
        except (TypeError, ValueError):
            return "--"

    def update_measurements(self, result):
        sensor_values = result.get("sensor_values") or {}
        operating_settings = result.get("operating_settings") or {}
        for data_key, label in self.value_labels.items():
            value = (
                sensor_values.get(data_key)
                if data_key.startswith("sensor_")
                else operating_settings.get(data_key)
            )
            label.setText(self.format_value(value))

    def set_status(self, backend_status, result=None):
        key = str(backend_status or "").strip().lower()
        if key in self.STATUS_LEVELS:
            self.level, color, display_name = self.STATUS_LEVELS[key]
            self.status_color = QColor(color)
            self.status_label.setText(display_name)
            self.status_label.setStyleSheet(
                f"color:{color};font-size:16px;font-weight:800;background:transparent;"
            )
            self.description_label.setText("Based on predicted RUL")
            self.indicator.set_level(self.level, self.status_color)
        else:
            self.set_neutral_status()
        if result is not None:
            self.update_measurements(result)

    def set_neutral_status(self):
        self.level = -1
        self.status_color = QColor("#AAB9C8")
        self.status_label.setText("AWAITING ANALYSIS")
        self.status_label.setStyleSheet(
            "color:#AAB9C8;font-size:16px;font-weight:800;background:transparent;"
        )
        self.description_label.setText("RUL-based maintenance status")
        self.indicator.set_level(-1, self.status_color)

    def reset_status(self):
        self.set_neutral_status()
        for label in self.value_labels.values():
            label.setText("--")


class StatusIndicator(GlassPanel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(15)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.level = -1
        self.accent = QColor("#AAB9C8")

    def set_level(self, level, accent):
        self.level = level
        self.accent = QColor(accent)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        margin, gap = 2, 5
        segment_width = (self.width() - 2 * margin - 4 * gap) / 5
        colors = [
            QColor("#68D6A4"), QColor("#E8C66A"), QColor("#F39A62"),
            QColor("#E66B79"), QColor("#FF526B"),
        ]
        for index, color in enumerate(colors):
            x = margin + index * (segment_width + gap)
            segment = QRectF(x, 2, segment_width, 10)
            if index <= self.level:
                painter.setBrush(color)
                painter.setPen(Qt.PenStyle.NoPen)
            else:
                painter.setBrush(QColor(150, 180, 205, 35))
                painter.setPen(QPen(QColor(190, 220, 245, 35), 1))
            painter.drawRoundedRect(segment, 4, 4)
        painter.end()
