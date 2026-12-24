"""Run the template editor with python -m template_editor."""

import sys

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

from template_editor.main_window import TemplateEditorWindow


def _apply_system_theme(app: QApplication) -> None:
    """Use the OS color preference, with a readable palette for both modes."""
    scheme = app.styleHints().colorScheme()
    dark = scheme == Qt.ColorScheme.Dark
    app.setProperty("theme_mode", "dark" if dark else "light")

    palette = QPalette()
    if dark:
        palette.setColor(QPalette.ColorRole.Window, QColor("#20242b"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#e6e9ef"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#171a20"))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#252a33"))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#252a33"))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#e6e9ef"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#e6e9ef"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#2b313b"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#e6e9ef"))
        palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#2767b1"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8993a2"))
    else:
        palette.setColor(QPalette.ColorRole.Window, QColor("#f4f6f9"))
        palette.setColor(QPalette.ColorRole.WindowText, QColor("#243247"))
        palette.setColor(QPalette.ColorRole.Base, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#f4f6f9"))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#243247"))
        palette.setColor(QPalette.ColorRole.Text, QColor("#243247"))
        palette.setColor(QPalette.ColorRole.Button, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.ButtonText, QColor("#243247"))
        palette.setColor(QPalette.ColorRole.BrightText, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.Highlight, QColor("#2767b1"))
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#ffffff"))
        palette.setColor(QPalette.ColorRole.PlaceholderText, QColor("#8993a2"))
    app.setPalette(palette)


from PySide6.QtCore import Qt


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("DCTQ Template Editor")
    app.setOrganizationName("DCTQAuto")
    app.setStyle("Fusion")
    _apply_system_theme(app)
    window = TemplateEditorWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
