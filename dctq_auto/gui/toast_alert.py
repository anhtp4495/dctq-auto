"""Non-modal toast notifications for the desktop GUI."""

import sys
from pathlib import Path

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QVBoxLayout, QWidget


class ToastAlert(QWidget):
    """A compact, self-dismissing alert displayed over its parent window."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setObjectName("toastAlert")
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self.setStyleSheet(
            """
            QWidget#toastAlert {
                background: #20242b;
                border: 1px solid #d1242f;
                border-radius: 10px;
            }
            QLabel#toastTitle {
                color: #ffffff;
                font-size: 14px;
                font-weight: 700;
            }
            QLabel#toastMessage {
                color: #e6edf3;
                font-size: 12px;
            }
            """
        )

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 12, 18, 12)
        layout.setSpacing(12)

        self.icon_label = QLabel()
        self.icon_label.setFixedSize(40, 40)
        self.icon_label.setScaledContents(True)
        layout.addWidget(self.icon_label, alignment=Qt.AlignmentFlag.AlignTop)

        text_layout = QVBoxLayout()
        text_layout.setSpacing(5)
        self.title_label = QLabel()
        self.title_label.setObjectName("toastTitle")
        self.message_label = QLabel()
        self.message_label.setObjectName("toastMessage")
        self.message_label.setWordWrap(True)
        self.message_label.setMaximumWidth(330)
        text_layout.addWidget(self.title_label)
        text_layout.addWidget(self.message_label)
        layout.addLayout(text_layout)

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    @staticmethod
    def _icon_path() -> Path:
        bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
        return bundle_root / "resources" / "icons" / "dctq_auto_344.svg"

    def show_alert(
        self,
        title: str,
        message: str,
        duration_ms: int = 8000,
    ) -> None:
        icon = QIcon(str(self._icon_path()))
        self.icon_label.setPixmap(icon.pixmap(40, 40))
        self.title_label.setText(title)
        self.message_label.setText(message)
        self.adjustSize()

        parent = self.parentWidget()
        screen = parent.screen() if parent is not None else QApplication.primaryScreen()
        if screen is None:
            screen = QApplication.primaryScreen()

        if screen is not None:
            available = screen.availableGeometry()
            margin = 20
            x = available.right() - self.width() + 1 - margin
            y = available.bottom() - self.height() + 1 - margin
            self.move(x, y)

        self._hide_timer.start(max(1000, duration_ms))
        self.show()
        self.raise_()
