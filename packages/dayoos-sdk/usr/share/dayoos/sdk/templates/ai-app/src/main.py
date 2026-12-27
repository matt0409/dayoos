#!/usr/bin/env python3
"""{{APP_NAME}} — AI-powered application template (Phase 17 hook).

The chat box only enables when Dayo AI (Phase 17) reports a
real, enabled, reachable provider. Otherwise the UI explains
why and offers nothing — answers are never simulated."""
import sys

try:
    from PyQt6.QtWidgets import (QApplication, QLabel,
                                 QMainWindow, QPlainTextEdit,
                                 QPushButton, QVBoxLayout, QWidget)
except ImportError:
    QApplication = None


def ai_status():
    try:
        from dayo_ai import engine as ai_engine
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "detail": f"Dayo AI unavailable: {exc}"}
    try:
        report = ai_engine.Assistant().status_report()
        usable = [p for p in report.get("providers", [])
                  if p.get("enabled") and p.get("available")]
        return {"available": bool(usable),
                "providers": [p["id"] for p in usable],
                "detail": ("live provider(s): "
                           + ", ".join(p["id"] for p in usable)
                           if usable else
                           "no enabled+reachable provider "
                           "(enable one in Dayo AI settings)")}
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "detail": str(exc)}


def build_window():
    status = ai_status()
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    layout.addWidget(QLabel(status["detail"]))
    box = QPlainTextEdit()
    box.setEnabled(status["available"])
    box.setPlaceholderText(
        "Ask Dayo AI…" if status["available"]
        else "AI is unavailable on this system right now.")
    layout.addWidget(box)
    send = QPushButton("Ask")
    send.setEnabled(status["available"])
    layout.addWidget(send)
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
