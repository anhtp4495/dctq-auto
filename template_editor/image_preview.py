"""Interactive image preview with rectangle overlays, selection, zoom and pan."""

from pathlib import Path

from PySide6.QtCore import QPoint, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QWidget


class ImagePreview(QWidget):
    """Display an image and optionally let the user select pixel rectangles."""

    region_selected = Signal(dict)
    point_selected = Signal(dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._pixmap = QPixmap()
        self._replacement_pixmap = QPixmap()
        self._replacement_rect = None
        self._rect = None
        self._source_rect = None
        self._search_rect = None
        self._image_path = ""
        self._zoom = 1.0
        self._pan = QPoint(0, 0)
        self._selection_enabled = False
        self._point_selection_enabled = False
        self._drag_start = None
        self._drag_current = None
        self._pan_start = None
        self._pan_button = None
        self.setMinimumSize(300, 220)
        self.setMouseTracking(True)

    def set_content(
        self, image_path: str | Path | None, rect=None, search_rect=None,
        source_rect=None, preserve_view=False,
    ):
        new_image_path = str(image_path or "")
        keep_view = preserve_view and new_image_path == self._image_path
        self._image_path = new_image_path
        self._pixmap = QPixmap(self._image_path) if self._image_path else QPixmap()
        self._replacement_pixmap = QPixmap()
        self._replacement_rect = None
        self._rect = rect
        self._source_rect = source_rect
        self._search_rect = search_rect
        if not keep_view:
            self._zoom = 1.0
            self._pan = QPoint(0, 0)
        self._drag_start = self._drag_current = None
        self.update()

    def set_overlays(self, rect=None, search_rect=None, source_rect=None):
        self._rect = rect
        self._source_rect = source_rect
        self._search_rect = search_rect
        self.update()

    def set_replacement_preview(self, source_path=None, source_rect=None, target_rect=None):
        """Show the selected source crop at its destination position."""
        self._replacement_pixmap = QPixmap()
        self._replacement_rect = target_rect
        if source_path and source_rect and target_rect:
            source = QPixmap(str(source_path))
            if not source.isNull():
                left = int(source_rect["left"])
                top = int(source_rect["top"])
                width = int(source_rect["right"]) - left
                height = int(source_rect["bottom"]) - top
                if width > 0 and height > 0:
                    self._replacement_pixmap = source.copy(left, top, width, height)
        self.update()

    def image_size(self):
        if self._pixmap.isNull():
            return 0, 0
        return self._pixmap.width(), self._pixmap.height()

    def set_point_selection_enabled(self, enabled: bool):
        self._point_selection_enabled = bool(enabled)
        self._selection_enabled = False
        self._drag_start = self._drag_current = None
        self.setCursor(
            Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor
        )
        self.update()

    def set_selection_enabled(self, enabled: bool):
        self._selection_enabled = bool(enabled)
        self._point_selection_enabled = False
        self._drag_start = self._drag_current = None
        self.setCursor(
            Qt.CursorShape.CrossCursor if enabled else Qt.CursorShape.ArrowCursor
        )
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

    def _target_rect(self):
        if self._pixmap.isNull():
            return QRectF()
        available = self.rect().adjusted(12, 12, -12, -12)
        fit = min(
            available.width() / self._pixmap.width(),
            available.height() / self._pixmap.height(),
        )
        scale = max(0.01, fit * self._zoom)
        width = self._pixmap.width() * scale
        height = self._pixmap.height() * scale
        return QRectF(
            (self.width() - width) / 2 + self._pan.x(),
            (self.height() - height) / 2 + self._pan.y(),
            width,
            height,
        )

    def _image_point(self, point):
        target = self._target_rect()
        if target.isEmpty():
            return None
        x = round((point.x() - target.x()) * self._pixmap.width() / target.width())
        y = round((point.y() - target.y()) * self._pixmap.height() / target.height())
        if not (0 <= x < self._pixmap.width() and 0 <= y < self._pixmap.height()):
            return None
        return x, y

    def wheelEvent(self, event):
        if self._pixmap.isNull():
            return
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self._zoom = min(8.0, max(0.25, self._zoom * factor))
        self.update()
        event.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._point_selection_enabled:
            point = self._image_point(event.position().toPoint())
            if point is not None:
                self._point_selection_enabled = False
                self.setCursor(Qt.CursorShape.ArrowCursor)
                self.point_selected.emit({"x": point[0], "y": point[1]})
                self.update()
                event.accept()
                return
        if (
            event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.RightButton)
            or (
                event.button() == Qt.MouseButton.LeftButton
                and not self._selection_enabled
                and not self._point_selection_enabled
            )
        ):
            self._pan_start = event.position().toPoint()
            self._pan_button = event.button()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._selection_enabled:
            point = self._image_point(event.position().toPoint())
            if point is not None:
                self._drag_start = point
                self._drag_current = point
                self.update()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._pan_start is not None:
            current = event.position().toPoint()
            self._pan += current - self._pan_start
            self._pan_start = current
            self.update()
            event.accept()
            return
        if self._drag_start is not None:
            point = self._image_point(event.position().toPoint())
            if point is not None:
                self._drag_current = point
                self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pan_start is not None and event.button() == self._pan_button:
            self._pan_start = None
            self._pan_button = None
            self.setCursor(
                Qt.CursorShape.CrossCursor if self._selection_enabled
                else Qt.CursorShape.ArrowCursor
            )
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._drag_start is not None:
            end = self._image_point(event.position().toPoint()) or self._drag_current
            start = self._drag_start
            self._drag_start = self._drag_current = None
            if end is not None:
                left, right = sorted((start[0], end[0]))
                top, bottom = sorted((start[1], end[1]))
                right = min(self._pixmap.width(), right + 1)
                bottom = min(self._pixmap.height(), bottom + 1)
                if right > left and bottom > top:
                    self.region_selected.emit({
                        "top": top, "left": left, "right": right, "bottom": bottom
                    })
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#202630"))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if self._pixmap.isNull():
            painter.setPen(QColor("#c5ccd5"))
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter,
                "Chưa tải được source_image\\nKiểm tra đường dẫn ảnh trong JSON.",
            )
            return

        target = self._target_rect()
        painter.drawPixmap(target, self._pixmap, self._pixmap.rect())
        replacement = self._valid_rect(self._replacement_rect)
        if replacement is not None and not self._replacement_pixmap.isNull():
            left, top, width, height = replacement
            replacement_target = QRectF(
                target.x() + left * target.width() / self._pixmap.width(),
                target.y() + top * target.height() / self._pixmap.height(),
                width * target.width() / self._pixmap.width(),
                height * target.height() / self._pixmap.height(),
            )
            painter.drawPixmap(replacement_target, self._replacement_pixmap, self._replacement_pixmap.rect())
        sx = target.width() / self._pixmap.width()
        sy = target.height() / self._pixmap.height()

        for value, color, label in (
            (self._source_rect, QColor("#b58cff"), "SOURCE"),
            (self._search_rect, QColor("#36c5f0"), "SEARCH"),
            (self._rect, QColor("#ffb547"), "RECT"),
        ):
            coords = self._valid_rect(value)
            if coords is None:
                continue
            left, top, width, height = coords
            overlay = QRectF(
                target.x() + left * sx, target.y() + top * sy,
                width * sx, height * sy,
            )
            painter.fillRect(overlay, QColor(color.red(), color.green(), color.blue(), 35))
            painter.setPen(QPen(color, 2))
            painter.drawRect(overlay)
            if label in ("SEARCH", "SOURCE"):
                painter.setPen(QColor("#ffffff"))
                painter.drawText(
                    overlay.adjusted(4, 2, -3, -2),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                    label,
                )

        if self._drag_start is not None and self._drag_current is not None:
            left, right = sorted((self._drag_start[0], self._drag_current[0]))
            top, bottom = sorted((self._drag_start[1], self._drag_current[1]))
            selection = QRectF(
                target.x() + left * sx, target.y() + top * sy,
                max(1, right - left) * sx, max(1, bottom - top) * sy,
            )
            painter.fillRect(selection, QColor(50, 210, 110, 45))
            painter.setPen(QPen(QColor("#32d296"), 2, Qt.PenStyle.DashLine))
            painter.drawRect(selection)

        painter.setPen(QColor("#e5e7eb"))
        painter.drawText(
            12, self.height() - 5,
            f"{self._pixmap.width()} × {self._pixmap.height()} px  ·  {round(self._zoom * 100)}%",
        )
