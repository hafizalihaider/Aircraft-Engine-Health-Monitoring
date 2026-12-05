
from pathlib import Path
from PySide6.QtCore import Qt, QRect
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtWidgets import QWidget


class BackgroundWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        image_path = (
            Path(__file__).resolve().parent.parent
            / "assets"
            / "background"
            / "background.jpg"
        )

        self.background = QPixmap(str(image_path))
        self.overlay = QColor(5, 15, 30, 125)

    def paintEvent(self, event):
        painter = QPainter(self)

        if not self.background.isNull():
            scaled = self.background.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation
            )

            x = (scaled.width() - self.width()) // 2
            y = (scaled.height() - self.height()) // 2

            source_rect = QRect(
                x, y, self.width(), self.height()
            )

            painter.drawPixmap(
                self.rect(),
                scaled,
                source_rect
            )

        painter.fillRect(self.rect(), self.overlay)
        painter.end()
