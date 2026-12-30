import sys

from PySide6.QtWidgets import QApplication

from .main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Mew Media Player")
    window = MainWindow()
    if len(sys.argv) > 1:
        window.set_playlist(sys.argv[1:], play=True)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
