#!/usr/bin/env python3
"""{{APP_NAME}} — file management template.

Native directory dialog + listing over real files. Respects
declared filesystem scopes: the listing is read-only."""
import sys
from pathlib import Path

try:
    from PyQt6.QtWidgets import (QApplication, QFileDialog,
                                 QMainWindow, QPushButton,
                                 QTableWidget, QTableWidgetItem,
                                 QVBoxLayout, QWidget)
except ImportError:
    QApplication = None


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    table = QTableWidget(0, 3)
    table.setHorizontalHeaderLabels(["Name", "Type", "Size (bytes)"])
    button = QPushButton("Choose directory…")

    def _choose():
        chosen = QFileDialog.getExistingDirectory(window)
        if not chosen:
            return
        entries = sorted(Path(chosen).iterdir(),
                         key=lambda p: p.name.lower())
        table.setRowCount(len(entries))
        for row, entry in enumerate(entries):
            try:
                size = entry.stat().st_size
            except OSError:
                size = 0
            table.setItem(row, 0, QTableWidgetItem(entry.name))
            table.setItem(row, 1, QTableWidgetItem(
                "dir" if entry.is_dir() else "file"))
            table.setItem(row, 2, QTableWidgetItem(str(size)))
        table.resizeColumnsToContents()

    button.clicked.connect(_choose)
    layout.addWidget(button)
    layout.addWidget(table)
    window.setCentralWidget(central)
    window.resize(760, 480)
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
