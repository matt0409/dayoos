"""{{APP_NAME}} — file utility template.

Lists a directory chosen by the user (your home by
default). Uses only the standard library.
"""
import sys
from pathlib import Path

try:
    from PyQt6.QtWidgets import QApplication, QMainWindow
except ImportError:
    raise SystemExit("PyQt6 is required (python3-pyqt6)")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from ui_file_utility import UiFileUtility
        self.ui = UiFileUtility()
        self.ui.setupUi(self)
        self.ui.browse_button.clicked.connect(self.list_path)

    def list_path(self):
        target = Path(self.ui.path_edit.text() or Path.home())
        self.ui.entries_list.clear()
        if not target.is_dir():
            self.ui.status_label.setText(f"Not a folder: {target}")
            return
        for entry in sorted(target.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower())):
            self.ui.entries_list.addItem(entry.name + ("/" if entry.is_dir() else ""))
        self.ui.status_label.setText(f"{target} listed.")


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
