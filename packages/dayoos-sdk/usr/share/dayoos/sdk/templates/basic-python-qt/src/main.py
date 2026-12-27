#!/usr/bin/env python3
"""{{APP_NAME}} — basic Dayo desktop application (PyQt6).

Run with:  dayo run .        (needs a display + python3-pyqt6)
Packaged:  dayo package .    (builds a real .deb)
"""
import sys

try:
    from PyQt6.QtWidgets import QApplication, QLabel, QMainWindow, QVBoxLayout, QWidget
except ImportError:  # headless/dev check: stay importable
    QApplication = None


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    layout.addWidget(QLabel("Hello from {{APP_NAME}}!"))
    layout.addWidget(QLabel(
        "Edit src/main.py — this is your Dayo starter app."))
    window.setCentralWidget(central)
    window.resize(640, 420)
    return window


def main(argv=None):
    if QApplication is None:
        print("PyQt6 is not available — install python3-pyqt6 "
              "and run inside a graphical session.")
        return 1
    app = QApplication(sys.argv if argv is None else argv)
    window = build_window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
