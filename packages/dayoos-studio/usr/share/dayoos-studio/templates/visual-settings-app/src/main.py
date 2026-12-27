"""{{APP_NAME}} — settings utility template.

Preferences persist via QSettings (org: dayo).
"""
import sys

try:
    from PyQt6.QtWidgets import QApplication, QMainWindow
    from PyQt6.QtCore import QSettings
except ImportError:
    raise SystemExit("PyQt6 is required (python3-pyqt6)")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from ui_settings_utility import UiSettingsUtility
        self.ui = UiSettingsUtility()
        self.ui.setupUi(self)
        self.settings = QSettings("dayo", "{{SLUG}}")
        self._load()

    def _load(self):
        s = self.settings
        self.ui.autostart_check.setChecked(s.value("autostart", False, type=bool))
        self.ui.notify_check.setChecked(s.value("notify", True, type=bool))
        self.ui.refresh_spin.setValue(int(s.value("refresh", 5)))

    def save(self):
        s = self.settings
        s.setValue("autostart", self.ui.autostart_check.isChecked())
        s.setValue("notify", self.ui.notify_check.isChecked())
        s.setValue("refresh", self.ui.refresh_spin.value())
        self.ui.saved_label.setText("Saved.")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.ui.save_button.clicked.connect(window.save)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
