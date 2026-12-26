import sys

from PySide6.QtWidgets import QApplication

from hr_pulse.ui.main_window import MainWindow


def run() -> int:
    """Открыть окно и ждать, пока его закроют. Возвращает код завершения."""
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()
