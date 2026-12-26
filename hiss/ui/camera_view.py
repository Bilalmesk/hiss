"""The camera pane: frames, and the boxes the detector puts on them."""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import theme


class CameraView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._image: QImage | None = None
        self._boxes: list = []
        self._placeholder = ""
        self.setMinimumSize(320, 200)

    def set_frame(self, image: QImage, boxes: list) -> None:
        self._image = image
        self._boxes = boxes or []
        self.update()

    def set_placeholder(self, text: str) -> None:
        self._placeholder = text
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt naming
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        area = self.rect()
        painter.fillRect(area, QColor("#080b0f"))

        if self._image is None:
            painter.setPen(QPen(theme.MUTED))
            painter.setFont(theme.latin_font(13))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, self._placeholder)
            return

        scaled = self._image.size().scaled(area.size(), Qt.AspectRatioMode.KeepAspectRatio)
        target = QRect(
            area.x() + (area.width() - scaled.width()) // 2,
            area.y() + (area.height() - scaled.height()) // 2,
            scaled.width(),
            scaled.height(),
        )
        painter.drawImage(target, self._image)

        sx = target.width() / max(1, self._image.width())
        sy = target.height() / max(1, self._image.height())
        painter.setFont(theme.latin_font(11, QFont.Weight.DemiBold))
        for box in self._boxes:
            rect = QRectF(
                target.x() + box.x * sx,
                target.y() + box.y * sy,
                box.w * sx,
                box.h * sy,
            )
            painter.setPen(QPen(theme.BOX, 2))
            painter.drawRoundedRect(rect, 6, 6)
            label = f"{box.label} {box.score:.2f}"
            metrics = painter.fontMetrics()
            text_width = metrics.horizontalAdvance(label) + 10
            tag = QRectF(rect.x(), max(target.y(), rect.y() - 20), text_width, 18)
            painter.fillRect(tag, QColor(10, 14, 20, 210))
            painter.setPen(QPen(theme.ACCENT))
            painter.drawText(tag.adjusted(5, 0, -3, 0), Qt.AlignmentFlag.AlignVCenter, label)
