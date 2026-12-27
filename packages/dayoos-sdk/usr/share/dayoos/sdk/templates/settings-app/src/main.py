#!/usr/bin/env python3
"""{{APP_NAME}} — settings application template.

A preferences form persisted with QSettings. For reading the
desktop's own theme, use dayo_sdk.settings.theme_info()
(read-only; KDE owns writes)."""
import sys

try:
    from PyQt6.QtCore import QSettings
    from PyQt6.QtWidgets import (QApplication, QCheckBox, QFormLayout,
                                 QMainWindow, QPushButton, QWidget)
except ImportError:
    QApplication = None
    QSettings = None


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}} — Settings")
    central = QWidget()
    form = QFormLayout(central)
    check = QCheckBox("Enable notifications")
    if QSettings is not None:
        check.setChecked(bool(QSettings().value(
            "notifications", True, type=bool)))
    form.addRow(check)
    save = QPushButton("Save")
    save.clicked.connect(lambda: QSettings().setValue(
        "notifications", check.isChecked())
        if QSettings is not None else None)
    form.addRow(save)
    window.setCentralWidget(central)
    window._check = check  # noqa: SLF001
    return window


def main(argv=None):
    if QApplication is None:
        print("PyQt6 is not available — install python3-pyqt6.")
        return 1
    app = QApplication(sys.argv if argv is None else argv)
    window = build_window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
