#!/usr/bin/env python3
"""{{APP_NAME}} — advanced Dayo desktop application.

Tabs + QSettings persistence + status bar. Settings are
stored per-user by Qt (QSettings); nothing touches system
configuration."""
import sys

try:
    from PyQt6.QtCore import QSettings
    from PyQt6.QtWidgets import (QApplication, QLabel, QMainWindow,
                                 QPlainTextEdit, QTabWidget, QWidget,
                                 QVBoxLayout)
except ImportError:
    QApplication = None
    QSettings = None


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    tabs = QTabWidget()
    for title in ("Overview", "Notes", "About"):
        page = QWidget()
        layout = QVBoxLayout(page)
        if title == "Notes":
            editor = QPlainTextEdit()
            if QSettings is not None:
                editor.setPlainText(QSettings().value(
                    "notes", "", type=str) or "")
            layout.addWidget(editor)
            window._editor = editor  # noqa: SLF001
        else:
            layout.addWidget(QLabel(f"{title} — {{APP_NAME}}"))
        tabs.addTab(page, title)
    window.setCentralWidget(tabs)
    window.statusBar().showMessage("Ready")
    window.resize(800, 520)
    return window


def save_notes(window):
    editor = getattr(window, "_editor", None)
    if editor is not None and QSettings is not None:
        QSettings().setValue("notes", editor.toPlainText())


def main(argv=None):
    if QApplication is None:
        print("PyQt6 is not available — install python3-pyqt6.")
        return 1
    app = QApplication(sys.argv if argv is None else argv)
    window = build_window()
    window.show()
    code = app.exec()
    save_notes(window)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
