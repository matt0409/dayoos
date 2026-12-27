#!/usr/bin/env python3
"""{{APP_NAME}} — developer tool template.

Runs `dayo doctor` (or the SDK doctor API) and shows the
real environment state: present tools are OK, missing ones
come with the install hint. Nothing is faked."""
import json
import subprocess
import sys

try:
    from PyQt6.QtWidgets import (QApplication, QMainWindow,
                                 QPlainTextEdit, QPushButton,
                                 QVBoxLayout, QWidget)
except ImportError:
    QApplication = None


def doctor_text():
    try:
        from dayo_sdk import doctor
        report = doctor.run_doctor()
        lines = [f"[{('OK ' if t['present'] else 'MISS')}] "
                 f"{t['tool']}: {t['purpose']}"
                 + (f"  -> {t['hint']}" if not t["present"]
                    else "")
                 for t in report["tools"]]
        lines.append(report["detail"])
        return "\n".join(lines)
    except ImportError:
        proc = subprocess.run(["dayo", "doctor"],
                              capture_output=True, text=True)
        return (proc.stdout or proc.stderr or
                "dayo CLI not found on PATH")


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    output = QPlainTextEdit()
    output.setReadOnly(True)
    button = QPushButton("Run dayo doctor")
    button.clicked.connect(
        lambda: output.setPlainText(doctor_text()))
    layout.addWidget(button)
    layout.addWidget(output)
    window.setCentralWidget(central)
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
