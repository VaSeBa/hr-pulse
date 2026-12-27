import sys

from PySide6.QtWidgets import QApplication

from hr_pulse.ui.main_window import MainWindow
from hr_pulse.ui.theme import load_fonts


def run() -> int:
    """Открыть окно и ждать, пока его закроют. Возвращает код завершения."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # одинаковая основа в Linux и Windows
    load_fonts()
    window = MainWindow()
    window.show()
    return app.exec()
