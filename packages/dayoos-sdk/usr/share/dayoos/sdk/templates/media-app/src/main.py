#!/usr/bin/env python3
"""{{APP_NAME}} — media application template.

Playback is delegated to a real external player (mpv or
vlc) found on PATH. When neither exists the Play button is
disabled with an explanation — playback is never faked."""
import shutil
import subprocess
import sys

try:
    from PyQt6.QtWidgets import (QApplication, QFileDialog,
                                 QLabel, QMainWindow, QPushButton,
                                 QVBoxLayout, QWidget)
except ImportError:
    QApplication = None


def find_player():
    for name in ("mpv", "vlc"):
        path = shutil.which(name)
        if path:
            return path
    return None


def build_window():
    window = QMainWindow()
    window.setWindowTitle("{{APP_NAME}}")
    central = QWidget()
    layout = QVBoxLayout(central)
    player = find_player()
    label = QLabel(f"Player: {player or 'none found (install mpv or vlc)'}")
    layout.addWidget(label)
    button = QPushButton("Open media file…")
    button.setEnabled(player is not None)

    def _open():
        path, _ = QFileDialog.getOpenFileName(
            window, "Open media", "",
            "Media (*.mp3 *.wav *.mp4 *.mkv *.ogg);;All (*)")
        if path:
            subprocess.Popen([player, path],
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL,
                             start_new_session=True)

    button.clicked.connect(_open)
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
