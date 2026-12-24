"""Run the template editor with python -m template_editor."""

import sys

from PySide6.QtWidgets import QApplication

from template_editor.main_window import TemplateEditorWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("DCTQ Template Editor")
    app.setOrganizationName("DCTQAuto")
    window = TemplateEditorWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
