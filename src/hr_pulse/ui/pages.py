import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from hr_pulse.analytics.dynamics import data_months
from hr_pulse.analytics.memo import build_memo
from hr_pulse.db.storage import DEFAULT_DB, connect
from hr_pulse.money.params import load_params

NO_DATA_TEXT = "Данных пока нет. Загрузите выгрузку из 1С, затем нажмите «Обновить»."


def memo_text(db_path: Path = DEFAULT_DB) -> str:
    """Записка за последний месяц базы или понятное сообщение. Про окно ничего не знает."""
    if not db_path.is_file():
        return NO_DATA_TEXT
    try:
        conn = connect(db_path)
        try:
            bounds = data_months(conn)
            if bounds is None:
                return NO_DATA_TEXT
            params, _unknown = load_params()
            return build_memo(conn, bounds[1], params=params)
        finally:
            conn.close()
    except (ValueError, OSError, sqlite3.Error) as error:
        return f"Не удалось собрать записку: {error}"


class HomePage(QWidget):
    """Страница «Главная»: записка и кнопка «Обновить»."""

    def __init__(self, db_path: Path = DEFAULT_DB) -> None:
        super().__init__()
        self.db_path = db_path
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)  # читать и копировать можно, править нельзя
        self.button = QPushButton("Обновить")
        self.button.clicked.connect(self.refresh)  # пример к задаче 2

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.text)
        layout.addWidget(self.button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.refresh()

    def refresh(self) -> None:
        """Заново прочитать базу и показать записку."""
        self.text.setPlainText(memo_text(self.db_path))


def placeholder(text: str) -> QLabel:
    """Временная страница: только надпись."""
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignTop)
    label.setWordWrap(True)
    return label
