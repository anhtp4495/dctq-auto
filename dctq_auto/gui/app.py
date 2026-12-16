"""GUI application bootstrap."""

import sys

from PySide6.QtWidgets import QApplication

from dctq_auto.gui.main_window import MainWindow


def run_gui(log_level: str = "info") -> int:
    app = QApplication([sys.argv[0]])
    app.setApplicationName("DCTQ Auto")
    window = MainWindow(log_level=log_level)
    window.show()
    return app.exec()
