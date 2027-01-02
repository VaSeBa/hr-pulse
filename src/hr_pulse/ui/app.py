import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from hr_pulse.db.storage import DEFAULT_DB
from hr_pulse.ui.main_window import MainWindow
from hr_pulse.ui.theme import load_fonts


def run(db_path: Path | None = None) -> int:
    """Открыть окно и ждать, пока его закроют. Возвращает код завершения."""
    app = QApplication(sys.argv)
    app.setStyle("Fusion")  # одинаковая основа в Linux и Windows
    load_fonts()
    window = MainWindow(db_path or DEFAULT_DB)
    window.show()
    return app.exec()
