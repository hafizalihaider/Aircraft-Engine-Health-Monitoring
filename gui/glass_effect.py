
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import (
    QColor,
    QPainter,
    QPen,
    QLinearGradient,
)
from PySide6.QtWidgets import QWidget


class GlassPanel(QWidget):
    """Shared glass panel and reusable inner glass surfaces."""

    @staticmethod
    def draw_surface(
        painter,
        rect,
        radius=9,
    ):
        """
        Draw a subtle inner glass surface.

        The appearance matches the inner cards used by
        SensorValuesPanel.
        """

        rect = QRectF(rect)

        if rect.width() <= 0 or rect.height() <= 0:
            return

        painter.save()

        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            True,
        )

        painter.setBrush(
            QColor(255, 255, 255, 5)
        )

        painter.setPen(
            QPen(
                QColor(150, 195, 225, 55),
                1.0,
            )
        )

        painter.drawRoundedRect(
            rect,
            radius,
            radius,
        )

        painter.restore()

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
