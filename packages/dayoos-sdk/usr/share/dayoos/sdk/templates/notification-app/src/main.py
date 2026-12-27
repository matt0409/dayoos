#!/usr/bin/env python3
"""{{APP_NAME}} — notification-enabled template.

Uses the Dayo SDK Notification API (real notify-send when
the desktop provides it; an honest 'not sent' result
otherwise — never a simulated notification)."""
import sys

try:
    from PyQt6.QtWidgets import QApplication, QMainWindow, QPushButton, QVBoxLayout, QWidget
except ImportError:
    QApplication = None

try:
    from dayo_sdk import notify as dayo_notify
except ImportError:  # running unpackaged: SDK is optional at runtime
    dayo_notify = None


def send_test_notification():
    if dayo_notify is None:
        return {"sent": False, "reason": "dayo_sdk not installed"}
    return dayo_notify.send(
        "{{APP_NAME}}", "Notifications are working.",
        app_name="{{APP_NAME}}")


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    button = QPushButton("Send test notification")
    button.clicked.connect(lambda: send_test_notification())
    layout.addWidget(button)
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
