"""Image preview with template and search-area overlays."""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget


class ImagePreview(QWidget):
    """Display a source image and its configured rectangles in source pixels."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._rect = None
        self._search_rect = None
        self._image_path = ""
        self.setMinimumSize(420, 300)

    def set_content(self, image_path: str | Path | None, rect=None, search_rect=None):
        self._image_path = str(image_path or "")
        self._pixmap = QPixmap(self._image_path) if self._image_path else QPixmap()
        self._rect = rect
        self._search_rect = search_rect
        self.update()

    @staticmethod
    def _valid_rect(value):
        if not isinstance(value, dict):
            return None
        try:
            top, left, right, bottom = (
                int(value[key]) for key in ("top", "left", "right", "bottom")
            )
        except (KeyError, TypeError, ValueError):
            return None
        if min(top, left, right, bottom) < 0 or right <= left or bottom <= top:
            return None
        return left, top, right - left, bottom - top

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#202630"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._pixmap.isNull():
            painter.setPen(QColor("#c5ccd5"))
            message = "Chưa tải được source_image\nKiểm tra đường dẫn ảnh trong JSON."
            painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, message)
            return

        available = self.rect().adjusted(12, 12, -12, -12)
        scaled = self._pixmap.size()
        scaled.scale(available.size(), Qt.AspectRatioMode.KeepAspectRatio)
        x = available.x() + (available.width() - scaled.width()) / 2
        y = available.y() + (available.height() - scaled.height()) / 2
        target = QRectF(x, y, scaled.width(), scaled.height())
        painter.drawPixmap(target, self._pixmap, self._pixmap.rect())

        sx = target.width() / self._pixmap.width()
        sy = target.height() / self._pixmap.height()
        for value, color, label in (
            (self._search_rect, QColor("#36c5f0"), "SEARCH"),
            (self._rect, QColor("#ffb547"), "RECT"),
        ):
            coords = self._valid_rect(value)
            if coords is None:
                continue
            left, top, width, height = coords
            overlay = QRectF(
                target.x() + left * sx,
                target.y() + top * sy,
                width * sx,
                height * sy,
            )
            painter.fillRect(overlay, QColor(color.red(), color.green(), color.blue(), 35))
            painter.setPen(QPen(color, 2))
            painter.drawRect(overlay)
            if label == "SEARCH":
                painter.setPen(QColor("#ffffff"))
                painter.drawText(
                    overlay.adjusted(4, 2, -3, -2),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                    label,
                )

        painter.setPen(QColor("#e5e7eb"))
        painter.drawText(12, self.height() - 5, f"{self._pixmap.width()} × {self._pixmap.height()} px")
