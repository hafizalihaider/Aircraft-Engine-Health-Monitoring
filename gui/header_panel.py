from PySide6.QtCore import Qt, QTimer, QDateTime, QByteArray
from PySide6.QtGui import QPainter, QColor, QPen, QLinearGradient, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel


class HeaderPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedHeight(82)
        self.online = False
        self.blink_visible = True
        self.dot_color = "#FF4545"

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(18, 8, 18, 8)
        main_layout.setSpacing(14)

        # Filled aerospace mark, rendered locally from SVG.
        self.brand_icon = QLabel()
        self.brand_icon.setFixedSize(39, 39)
        self.brand_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.brand_icon.setPixmap(self._svg_icon("""
            <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
              <path fill="#55D9FF" d="M30.1 4.8c1.1-2.1 2.7-2.1 3.8 0l5.2 22.1 17.2 10.3c2.2 1.3 1.5 4.5-1 4.8l-15.2 1.8-4.2 14.1c-.9 2.8-4.9 2.8-5.8 0l-4.2-14.1-15.2-1.8c-2.5-.3-3.2-3.5-1-4.8l17.2-10.3z"/>
              <path fill="#DDF8FF" d="M32 13.5 34.8 31l-2.8 1.7-2.8-1.7z" opacity=".9"/>
            </svg>
        """, 36))
        self.brand_icon.setStyleSheet("background:rgba(30,105,145,55);border:1px solid rgba(110,215,250,65);border-radius:10px;")

        title_layout = QVBoxLayout()
        title_layout.setSpacing(3)
        title_layout.setContentsMargins(0, 0, 0, 0)

        title = QLabel("AIRCRAFT HEALTH MONITORING SYSTEM")
        title.setStyleSheet("""
            color: rgba(255, 255, 255, 248);
            font-size: 19px;
            font-weight: 800;
            letter-spacing: 0.65px;
            background: transparent;
            border: none;
        """)
        subtitle = QLabel("Predictive Maintenance  |  RUL Prediction  |  Real-Time Analytics")
        subtitle.setStyleSheet("""
            color: rgba(205, 230, 248, 205);
            font-size: 10px;
            font-weight: 500;
            letter-spacing: 0.2px;
            background: transparent;
            border: none;
        """)
        title_layout.addWidget(title)
        title_layout.addWidget(subtitle)

        engine_layout = QVBoxLayout()
        engine_layout.setSpacing(4)
        engine_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.engine_caption = QLabel("SELECTED ENGINE")
        self.engine_caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.engine_caption.setStyleSheet("color:rgba(185,218,240,190);font-size:9px;font-weight:700;letter-spacing:1.1px;background:transparent;border:none;")
        self.engine_label = QLabel("NO ENGINE SELECTED")
        self.engine_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.engine_label.setStyleSheet("color:#F2FAFF;font-size:13px;font-weight:800;letter-spacing:.45px;background:transparent;border:none;")
        engine_layout.addWidget(self.engine_caption)
        engine_layout.addWidget(self.engine_label)

        right_layout = QVBoxLayout()
        right_layout.setSpacing(1)
        right_layout.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.date_label = QLabel()
        self.time_label = QLabel()
        self.status_label = QLabel("SYSTEM OFFLINE")
        self.dot = QLabel("●")
        self.date_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.date_label.setStyleSheet("color:rgba(205,229,247,195);font-size:9px;font-weight:500;background:transparent;border:none;")
        self.time_label.setStyleSheet("color:#F4FAFF;font-size:17px;font-weight:800;letter-spacing:.4px;background:transparent;border:none;")
        self.status_label.setStyleSheet("color:#FF7777;font-size:9px;font-weight:700;letter-spacing:.45px;background:transparent;border:none;")
        status_layout = QHBoxLayout()
        status_layout.setSpacing(5)
        status_layout.addStretch(1)
        status_layout.addWidget(self.dot)
        status_layout.addWidget(self.status_label)
        right_layout.addWidget(self.date_label)
        right_layout.addWidget(self.time_label)
        right_layout.addLayout(status_layout)

        main_layout.addWidget(self.brand_icon)
        main_layout.addLayout(title_layout, 4)
        main_layout.addStretch(1)
        main_layout.addLayout(engine_layout, 2)
        main_layout.addStretch(1)
        main_layout.addLayout(right_layout, 1)

        self.clock_timer = QTimer(self)
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)
        self.blink_timer = QTimer(self)
        self.blink_timer.timeout.connect(self.blink_status)
        self.blink_timer.start(550)

        self.update_clock()
        self.set_system_status(False)

    @staticmethod
    def _svg_icon(svg, size):
        renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        pixmap = QPixmap(size, size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return pixmap

    def set_selected_engine(self, engine_id):
        engine_id = str(engine_id).strip()
        self.engine_label.setText(f"ENGINE {engine_id}" if engine_id else "NO ENGINE SELECTED")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)

        gradient = QLinearGradient(0, 0, 0, self.height())
        gradient.setColorAt(0, QColor(170, 220, 250, 38))
        gradient.setColorAt(0.22, QColor(85, 145, 190, 30))
        gradient.setColorAt(0.62, QColor(22, 59, 94, 78))
        gradient.setColorAt(1, QColor(5, 20, 40, 125))
        painter.setBrush(gradient)
        painter.setPen(QPen(QColor(130, 205, 240, 92), 1))
        painter.drawRoundedRect(rect, 15, 15)

        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 27), 1))
        painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 13, 13)

        reflection = QLinearGradient(0, 2, 0, 34)
        reflection.setColorAt(0, QColor(235, 250, 255, 34))
        reflection.setColorAt(1, QColor(235, 250, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(reflection)
        painter.drawRoundedRect(rect.adjusted(2, 1, -2, -48), 13, 13)
        painter.end()

    def update_clock(self):
        now = QDateTime.currentDateTime()
        self.date_label.setText(now.toString("dddd, dd MMM yyyy"))
        self.time_label.setText(now.toString("hh:mm:ss AP"))

    def set_system_status(self, online):
        self.online = bool(online)
        if self.online:
            self.status_label.setText("SYSTEM ONLINE")
            self.status_label.setStyleSheet("color:#65E5A7;font-size:9px;font-weight:700;letter-spacing:.45px;background:transparent;border:none;")
            self.dot_color = "#39E879"
        else:
            self.status_label.setText("SYSTEM OFFLINE")
            self.status_label.setStyleSheet("color:#FF8585;font-size:9px;font-weight:700;letter-spacing:.45px;background:transparent;border:none;")
            self.dot_color = "#FF4545"
        self.blink_visible = True
        self.blink_status()

    def blink_status(self):
        self.blink_visible = not self.blink_visible
        color = self.dot_color if self.blink_visible else "transparent"
        self.dot.setStyleSheet(f"color:{color};font-size:10px;background:transparent;border:none;")
