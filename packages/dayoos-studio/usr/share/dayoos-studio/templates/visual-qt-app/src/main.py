"""{{APP_NAME}} — visual template entry point.

The layout lives in design.json; src/ui_*.py is
generated from it by Dayo Development Studio. Edit
the design (or the USER block), not the generated
widget construction. Your application logic goes
here or in the USER block.
"""
import sys

try:
    from PyQt6.QtWidgets import QApplication, QMainWindow
except ImportError:  # headless/CI
    raise SystemExit(
        "PyQt6 is required — install Dayo OS desktop "
        "packages (python3-pyqt6) to run this app")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        from ui_visual_app import UiVisualApp
        self.ui = UiVisualApp()
        self.ui.setupUi(self)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
